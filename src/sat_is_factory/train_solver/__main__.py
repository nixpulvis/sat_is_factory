import argparse
import math
import sys

from sat_is_factory.train_solver import Solver
from sat_is_factory.train_solver.output import format_no_solution, format_solution
from sat_is_factory.train_solver.train_solver import CAR_CAPACITY, FLUID_CAR_CAPACITY
from sat_is_factory.util import time

HELP = """
Work out how many trains and cars a route needs, or how much it can move.

What it solves for depends on what you give:

  nothing
      The best round trip for a single train and car.
  `--rtd`
      The most throughput within `--max-trains` and `--max-cars`.
  `--throughput`, `--source` or `--sink`
      The smallest setup and shortest round trip that move that many items/min.
  `--rtd`, with `--throughput`, `--source` or `--sink`
      The smallest setup that moves that many items/min with that round trip.

If you give more than one of `--throughput`, `--source` and `--sink`, the setup
is made for the first of them, in that order. `--input` is another name for
`--source`. With `--fluid`, all rates are in m^3/min.

For a real route, measure the round trip and give it with `--rtd`. Without it
the solver assumes that the route can be as short as it needs, so a single train
is always enough, unless you set `--trains`.

The smallest setup has the fewest cars per train, and then the fewest trains.
It's usually easier to add trains than cars, if there is no congestion. With
`--minimize trains` it's the other way around. For something in between, lower
`--max-trains` or `--max-cars`. If you know one of the numbers, set `--trains`
or `--cars`. The solver never uses more than 50 of either.

Round trip
  The Round Trip Duration (RTD) is the time that one train takes from its "toot"
  at a station until its next one there. If there is congestion on the tracks,
  use an average. Write it in one of these ways:

    5.5      minutes
    5:30     minutes:seconds
    1:02:30  hours:minutes:seconds

Platforms
  The rate of a platform (`--platform`) is that of both its belts or pipes
  together, so usually twice the speed of one. Every platform is assumed to have
  the same rate. The belts and pipes stop for 27 seconds while a train is
  docked, so the throughput is always lower than the maximum.

Source and sink
  The source is what goes into the loading platforms, and the sink is what comes
  out of the unloading platforms. If you give only one, the other is the same.
  The result says if the source moves completely and if the sink gets enough.

  The buffer is what the containers at each platform must hold to keep the
  source or sink running while a train is docked. It isn't shown for an end that
  is fast enough to catch up between the trains without one. This assumes that
  the platforms are balanced. In the game, that can take some work.

In the game
  With more than one train, the answer assumes that they are evenly spaced. If
  the cars are full, one way to do this is to let the trains wait until they are
  fully loaded/unloaded AND 0 seconds. A way that also works for partly filled
  cars, or trains that carry other items too, is to wait until one load/unload
  AND RTD / number of trains (TODO: test this).
"""


class StackSizeSentinal:
    def items(self):
        return 100

    def fluids(self):
        return FLUID_CAR_CAPACITY // CAR_CAPACITY

    def __str__(self):
        return str(self.items())


class PlatformRateSentinal:
    def item_rate(self):
        return 2400

    def fluid_rate(self):
        return 1200

    def __str__(self):
        return f"{self.item_rate()} items/min or {self.fluid_rate()} m^3/min"


DEFAULT_MAX = 10
STACK_SIZE_SENTINAL = StackSizeSentinal()
PLATFORM_RATE_SENTINAL = PlatformRateSentinal()


class Formatter(
    argparse.ArgumentDefaultsHelpFormatter, argparse.RawDescriptionHelpFormatter
):
    def _get_help_string(self, action):
        # Only show defaults that say something.
        if action.default is None or action.default is False:
            return action.help
        return super()._get_help_string(action)


def get_arguments():
    parser = argparse.ArgumentParser(
        description=HELP,
        formatter_class=Formatter,
    )

    constants = parser.add_argument_group("constants")
    constants.add_argument(
        "--stack",
        type=int,
        dest="stack_size",
        default=STACK_SIZE_SENTINAL,
        help="Items in one stack",
    )
    constants.add_argument(
        "--platform",
        type=int,
        dest="platform_rate",
        default=PLATFORM_RATE_SENTINAL,
        help="Rate of one platform, with both of its belts or pipes",
    )
    constants.add_argument(
        "--fluid",
        action="store_true",
        help="Move fluids, with cars of 2400 m^3 and pipes instead of belts",
    )

    train = parser.add_argument_group("train constraints")
    train.add_argument("--trains", type=int, help="Exact number of trains")
    train.add_argument(
        "--max-trains",
        type=int,
        default=argparse.SUPPRESS,
        help=f"Maximum number of trains (default: {DEFAULT_MAX} or `--trains`)",
    )
    train.add_argument("--cars", type=int, help="Exact number of cars per train")
    train.add_argument(
        "--max-cars",
        type=int,
        default=argparse.SUPPRESS,
        help=f"Maximum cars per train (default: {DEFAULT_MAX} or `--cars`)",
    )
    train.add_argument(
        "--minimize",
        choices=["cars", "trains"],
        default="cars",
        help="What to use the fewest of first",
    )

    route = parser.add_argument_group("route constraints")
    route.add_argument(
        "--rtd",
        type=time,
        help="Round trip duration, such as 5.5 (minutes), 5:30 or 1:02:30",
    )
    route.add_argument(
        "--throughput", type=float, help="Rate that the trains must be able to move"
    )

    io = parser.add_argument_group("source and sink values")
    io.add_argument(
        "--source",
        "--input",
        type=float,
        dest="source_rate",
        help="Rate into the loading platform(s)",
    )
    io.add_argument(
        "--sink",
        type=float,
        dest="sink_rate",
        help="Rate out of the unloading platform(s)",
    )

    args = parser.parse_args()

    check_positive(parser, args)
    set_io_defaults(args)
    set_additional_defaults(parser, args)

    return args


def check_positive(parser, args):
    for flag, name in [
        ("--stack", "stack_size"),
        ("--platform", "platform_rate"),
        ("--trains", "trains"),
        ("--max-trains", "max_trains"),
        ("--cars", "cars"),
        ("--max-cars", "max_cars"),
        ("--throughput", "throughput"),
        ("--source", "source_rate"),
        ("--sink", "sink_rate"),
    ]:
        value = getattr(args, name, None)
        if not isinstance(value, (int, float)):
            continue
        if not math.isfinite(value):
            parser.error(f"{flag} must be a normal number")
        elif value == 0:
            parser.error(f"{flag} cannot be 0")
        elif value < 0:
            parser.error(f"{flag} cannot be negative")


def set_io_defaults(args):
    if args.sink_rate is not None and args.source_rate is None:
        args.source_rate = args.sink_rate


def set_additional_defaults(parser, args):
    # A number given by hand may be larger than the default maximum.
    if not hasattr(args, "max_trains"):
        args.max_trains = max(DEFAULT_MAX, args.trains or 0)
    if not hasattr(args, "max_cars"):
        args.max_cars = max(DEFAULT_MAX, args.cars or 0)

    if args.fluid:
        if args.stack_size == STACK_SIZE_SENTINAL:
            args.stack_size = STACK_SIZE_SENTINAL.fluids()
        else:
            parser.error("cannot use --stack with --fluid")
        if args.platform_rate == PLATFORM_RATE_SENTINAL:
            args.platform_rate = PLATFORM_RATE_SENTINAL.fluid_rate()
    else:
        if args.stack_size == STACK_SIZE_SENTINAL:
            args.stack_size = STACK_SIZE_SENTINAL.items()
        if args.platform_rate == PLATFORM_RATE_SENTINAL:
            args.platform_rate = PLATFORM_RATE_SENTINAL.item_rate()


def main():
    args = get_arguments()
    unit = "m^3" if args.fluid else "items"

    try:
        solver = Solver(args)
        solution = solver.solve()
    except (ValueError, RuntimeError) as e:
        sys.exit(f"Error: {e}")

    if solution is None:
        sys.exit(format_no_solution(solver, unit))
    print(format_solution(solver, solution, unit))


if __name__ == "__main__":
    main()
