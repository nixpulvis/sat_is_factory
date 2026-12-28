import argparse
import sys

from sat_is_factory.train_solver import Solver
from sat_is_factory.train_solver.output import format_no_solution, format_solution
from sat_is_factory.train_solver.train_solver import CAR_CAPACITY, FLUID_CAR_CAPACITY
from sat_is_factory.util import time

HELP = """
This program can be used to solve the train throughput equations for single or
multiple train/car setups.

Depending on the input flags, the program will either:

- Solve the optimal RTD and throughput, when no rates or RTD are provided
- Minimize the system while achieving a given --throughput (or --source rate)
- Maximize the throughput for a given --rtd, within --max-trains and --max-cars

It then uses as few cars and trains as possible to do so, unless they are given
by --cars and --trains.

Throughput (given by --throughput) is the total amount a train system can
handle with all trains and cars in the system. This value may be larger than the
given --source and --sink values if specified.

RTD (given by --rtd) is the Round Trip Duration for any one specific train. This
is most easily measured by timing the duration of a train from "toot-to-toot".
If there is congestion on the tracks, then an average should be used for closest
results. It is in minutes, and can be written as 5.5, 5:30 or 1:02:30.

The platform rate (given by --platform) is the total input/output rate for a
single platform. This is usually 2x the speed of whatever kind of belt/pipe you
have connected to it.

The --source argument allows calculating source platform(s) buffer information.
Without --throughput, it is also the least throughput to achieve.
The --sink option further allows ensuring a final consistent rate to downstream
consumers of the unloading platform(s). If you pass just --sink, it will set
--source to be equal. These calculations assume each platform has the same
platform rate and that the source and sink are properly balanced. Balancing
train stations is sometimes needed to achieve maximum throughput when using the
wait until fully loaded/unloaded option in game.

A platform's belts or pipes stop while a train is docked. The buffer is how much
a platform's container must hold to keep its source or sink running meanwhile.
Because of this docking delay it is impossible to reach 100% of the maximum
throughput. This tool can help you move 100% of the source rate however.

Take note of the default values, which assume common stack sizes of 100 and
maximum platform speeds of 2,400 items/min (or 1,200 m^3/min for fluids). There
are also somewhat reasonable default maximum values for the number of trains and
cars per train, which can be raised to 50 at most.

Use the `--minimize trains` flag if you wish to solve for routes with fewer
trains while increasing the number of cars per train. The default is to minimize
cars, since A) it's much easier to add trains (ignoring congestion) and B) the
math for adding cars is much simpler.

For results with more than one train, it is assumed that they are evenly spaced
and doing so is up to you to implement correctly in-game. If the result calls
for fully loaded trains, one method to achieve this to set the train to wait
until it's fully loaded/unloaded AND 0 seconds. A more generic method, if the
train is partially loaded, or carrying other items, is to set the train to wait
until one load/unload AND `RTD / number of trains` (TODO: test this).

For pipes, use --fluid, which sets --stack size appropriately to 75.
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
        help="Item stack size",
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
        help="Using fluids",
    )

    train = parser.add_argument_group("train constraints")
    train.add_argument(
        "--trains", type=int, help="Number of trains, otherwise minimized"
    )
    train.add_argument(
        "--max-trains",
        type=int,
        default=argparse.SUPPRESS,
        help=f"Maximum number of trains (default: {DEFAULT_MAX}, or --trains if given)",
    )
    train.add_argument("--cars", type=int, help="Number of cars, otherwise minimized")
    train.add_argument(
        "--max-cars",
        type=int,
        default=argparse.SUPPRESS,
        help=f"Maximum number of cars (default: {DEFAULT_MAX}, or --cars if given)",
    )
    train.add_argument(
        "--minimize",
        choices=["cars", "trains"],
        default="cars",
        help="Prioritize minimizing either `cars` or `trains`",
    )

    route = parser.add_argument_group("route constraints")
    route.add_argument(
        "--rtd",
        type=time,
        help="Round trip duration in minutes or m:ss, otherwise minimized",
    )
    route.add_argument("--throughput", type=float, help="Minimum throughput")

    io = parser.add_argument_group("source and sink values")
    io.add_argument(
        "--input",
        "--source",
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
        if value == 0:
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
