from z3 import Implies, Int, IntVal, Optimize, Real, sat, unsat

from sat_is_factory.z3_ext import Min, z3_to_python

DOCK_DURATION = 0.45133333  # 27.08 sec
CAR_CAPACITY = 32  # stacks
FLUID_CAR_CAPACITY = 2400  # m^3, was 1600 before patch 1.2.0.0

ABSOLUTE_MAX_TRAINS = 50
ABSOLUTE_MAX_CARS = 50


class Buffer:
    def __init__(self, external_rate, cars, platform_rate):
        self.size = DOCK_DURATION * external_rate / cars
        self.time = self.size / (platform_rate - external_rate / cars)


class Io:
    def __init__(self, kind, ratio_rate, cars, platform_rate):
        self.rate = Real(f"{kind}_rate")
        self.ratio = self.rate / ratio_rate
        self.buffer = Buffer(self.rate, cars, platform_rate)


class Solver:
    def __init__(self, args):
        self.args = args
        self.setup()
        self.optimize()

    def setup(self):
        # These are plain numbers rather than variables, because a product of two
        # variables is much harder for Z3.
        self.stack_size = IntVal(self.args.stack_size)
        self.platform_rate = IntVal(self.args.platform_rate)

        self.trains = Int("trains")
        self.cars = Int("cars")
        self.train_cars = Int("train_cars")  # trains * cars
        self.station_rate = self.platform_rate * self.cars

        # Cars docking per minute at the whole station, counting every train.
        # The equations below are linear in this, but not in the RTD.
        self.car_rate = Real("car_rate")

        self.rtd = self.train_cars / self.car_rate

        # Train equations
        #
        # A platform moves nothing while a car is docked.
        self.partial = self.platform_rate * (self.cars - DOCK_DURATION * self.car_rate)
        # Each car takes at most a full load.
        self.full = CAR_CAPACITY * self.stack_size * self.car_rate
        self.throughput = Min(self.partial, self.full)
        self.efficiency = self.throughput / self.platform_rate / self.cars * 100

        # Without one of the source and sink rates, they are the same.
        source_rate, sink_rate = self.args.source_rate, self.args.sink_rate
        self.source_rate = sink_rate if source_rate is None else source_rate
        self.sink_rate = source_rate if sink_rate is None else sink_rate

        if self.source_rate is None:
            self.fill_rate = self.drain_rate = self.throughput
        else:
            self.source = Io("source", self.throughput, self.cars, self.platform_rate)
            self.fill_rate = Min(self.source.rate, self.throughput)
            self.sink = Io("sink", self.fill_rate, self.cars, self.platform_rate)
            self.drain_rate = Min(self.sink.rate, self.fill_rate)

        self.loaded = self.fill_rate / self.car_rate

    def optimize(self):
        self.opt = Optimize()
        self.optimize_train()
        self.optimize_station()
        if self.source_rate is not None:
            self.optimize_source_sink()

    def optimize_train(self):
        self.opt.add(self.car_rate > 0)

        # NOTE: This is the same as:
        #
        #     self.opt.add(self.train_cars == self.trains * self.cars)
        #
        # That multiplies two variables, which is nonlinear and slow in Z3. Here
        # `trains` is a plain number in each constraint, so they are all linear.
        # This only works because ABSOLUTE_MAX_TRAINS is reasonably small, as it
        # adds one constraint for each possible number of trains.
        for trains in range(1, ABSOLUTE_MAX_TRAINS + 1):
            self.opt.add(
                Implies(self.trains == trains, self.train_cars == trains * self.cars)
            )

        if self.args.rtd is not None:
            if self.args.rtd <= DOCK_DURATION:
                raise ValueError(
                    "invalid rtd, docking alone takes "
                    f"{round(DOCK_DURATION * 60, 2)} seconds"
                )
            # The same as `rtd == args.rtd`, without the division.
            self.opt.add(self.car_rate * self.args.rtd == self.train_cars)

        for name, limit in [
            ("trains", ABSOLUTE_MAX_TRAINS),
            ("cars", ABSOLUTE_MAX_CARS),
        ]:
            count = getattr(self.args, name)
            if count is not None and not 1 <= count <= limit:
                raise ValueError(f"--{name} must be from 1 to {limit}")

        self.opt.add(self.trains > 0)
        self.opt.add(self.trains <= ABSOLUTE_MAX_TRAINS)
        if (
            self.args.max_trains
            and self.args.trains
            and self.args.max_trains < self.args.trains
        ):
            raise ValueError("invalid --trains and --max-trains arguments")
        if self.args.max_trains is not None:
            self.opt.add(self.trains <= self.args.max_trains)
        if self.args.trains is not None:
            self.opt.add(self.trains == self.args.trains)

        self.opt.add(self.cars > 0)
        self.opt.add(self.cars <= ABSOLUTE_MAX_CARS)
        if (
            self.args.max_cars
            and self.args.cars
            and self.args.max_cars < self.args.cars
        ):
            raise ValueError("invalid --cars and --max-cars arguments")
        if self.args.max_cars is not None:
            self.opt.add(self.cars <= self.args.max_cars)
        if self.args.cars is not None:
            self.opt.add(self.cars == self.args.cars)

        self.info = []

        minimize = ["cars", "trains"]
        if self.args.minimize is not None:
            try:
                minimize.remove(self.args.minimize)
            except ValueError:
                raise ValueError(
                    "invalid minimization priority, must be one of 'cars' or 'trains'"
                )
            minimize.insert(0, self.args.minimize)

        for var in minimize:
            if getattr(self.args, var) is None:
                self.info.append(f"minimize {var}")
                self.opt.minimize(getattr(self, var))

        if self.args.rtd is None:
            self.info.append("minimize rtd")
            # NOTE: This is the same as:
            #
            #     self.opt.minimize(self.rtd)
            #
            # But `rtd` is `train_cars / car_rate`, which is nonlinear. Z3 works
            # through the objectives in order, so trains and cars are already
            # decided here, and the highest `car_rate` gives the lowest `rtd`.
            # This must stay after the objectives for trains and cars.
            self.opt.maximize(self.car_rate)

    def optimize_station(self):
        self.opt.add(self.throughput > 0)  # pyright: ignore[reportOperatorIssue]

        # If neither RTD or throughput are given, we can assume we want a
        # solution for the optimal values of both.
        if (
            self.args.rtd is None
            and self.args.throughput is None
            and self.source_rate is None
        ):
            self.info.append("optimal")
            self.opt.add(self.partial == self.full)
        # If a throughput is given, we use that.
        elif self.args.throughput is not None:
            self.info.append(f"minimize throughput >= {self.args.throughput}")
            self.opt.add(self.throughput >= self.args.throughput)
            self.opt.minimize(self.throughput)
        # Otherwise we try to solve for the given source (or sink) rate.
        elif self.source_rate is not None:
            self.info.append(f"minimize throughput >= {self.source_rate}")
            self.opt.add(self.throughput >= self.source_rate)
            self.opt.minimize(self.throughput)
        # If neither are given, but we have a round trip time, we find the
        # maximum value.
        else:
            self.info.append("maximizing throughput")
            self.opt.maximize(self.throughput)

    def optimize_source_sink(self):
        self.opt.add(self.source.rate == self.source_rate)
        self.opt.add(self.sink.rate == self.sink_rate)

    def solve(self):
        result = self.opt.check()
        if result == sat:
            model = self.opt.model()

            def value(expr):
                return z3_to_python(model, expr)

            if self.args.trains is None and value(self.trains) == ABSOLUTE_MAX_TRAINS:
                print("warning: absolute maximum train limit reached in solver")
            if self.args.cars is None and value(self.cars) == ABSOLUTE_MAX_CARS:
                print("warning: absolute maximum car limit reached in solver")

            solution = {
                "info": self.info,
                "stack_size": value(self.stack_size),
                "trains": value(self.trains),
                "cars": value(self.cars),
                "platform_rate": value(self.platform_rate),
                "station_rate": value(self.station_rate),
                "loaded": value(self.loaded),
                "rtd": value(self.rtd),
                "throughput": value(self.throughput),
                "efficiency": value(self.efficiency),
            }

            if self.source_rate is not None:
                solution |= {
                    "source": {
                        "rate": value(self.source.rate),
                        "ratio": value(self.source.ratio),
                        "buffer": {
                            "size": value(self.source.buffer.size),
                            "time": value(self.source.buffer.time),
                        },
                    },
                    "fill_rate": value(self.fill_rate),
                    "sink": {
                        "rate": value(self.sink.rate),
                        "ratio": value(self.sink.ratio),
                        "buffer": {
                            "size": value(self.sink.buffer.size),
                            "time": value(self.sink.buffer.time),
                        },
                    },
                    "drain_rate": value(self.drain_rate),
                }

            return solution

        if result != unsat:
            raise RuntimeError(f"Z3 gave up: {self.opt.reason_unknown()}")
