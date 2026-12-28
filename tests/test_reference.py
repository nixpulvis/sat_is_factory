"""Compare the solver with a plain search over the same equations.

The search works the train equations out in exact fractions without Z3, so the
two only agree if the constraints and the order of the objectives are right.
"""

import itertools
import unittest
from fractions import Fraction

from sat_is_factory.train_solver import Solver
from tests.test_train_solver import TestArgs

DOCK = Fraction("0.45133333")
STACKS = 32
MAX = 10


def search(args):
    """Return (cars, trains, rtd, throughput) of the best setup, or None."""
    platform = Fraction(args.platform_rate)
    capacity = Fraction(STACKS * args.stack_size)
    needed = args.throughput
    if needed is None:
        needed = args.source_rate
    if needed is not None:
        needed = Fraction(needed)

    all_cars = [args.cars] if args.cars else range(1, args.max_cars + 1)
    all_trains = [args.trains] if args.trains else range(1, args.max_trains + 1)
    if args.minimize == "trains":
        setups = [(c, t) for t, c in itertools.product(all_trains, all_cars)]
    else:
        setups = list(itertools.product(all_cars, all_trains))

    best = None
    for cars, trains in setups:
        if args.rtd is not None:
            rtd = Fraction(str(args.rtd))
        elif needed is None:
            # Each train arrives just when the platform has filled one car.
            rtd = trains * (capacity / platform + DOCK)
        elif needed < platform * cars:
            # The shortest trip that leaves enough time between docks.
            rtd = trains * DOCK / (1 - needed / (platform * cars))
        else:
            continue

        interval = rtd / trains
        per_visit = min(platform * (interval - DOCK), capacity)
        throughput = per_visit * cars / interval
        if throughput <= 0 or (needed is not None and throughput < needed):
            continue
        if best is None or throughput > best[3]:
            best = cars, trains, rtd, throughput
        # Only with a round trip time and nothing else, the most throughput
        # matters more than a small setup.
        if args.rtd is None or needed is not None:
            break
    return best


class TestAgainstSearch(unittest.TestCase):
    def check(self, **values):
        args = TestArgs({"max_trains": MAX, "max_cars": MAX, **values})
        with self.subTest(**values):
            expected = search(args)
            solution = Solver(args).solve()
            if expected is None:
                self.assertIsNone(solution)
                return
            self.assertIsNotNone(solution)
            cars, trains, rtd, throughput = expected
            self.assertEqual((solution["cars"], solution["trains"]), (cars, trains))
            self.assertAlmostEqual(solution["rtd"], rtd, places=6)
            self.assertAlmostEqual(solution["throughput"], throughput, places=6)

    def test_rtd(self):
        for rtd, trains, cars in itertools.product(
            [0.5, 1.7, 5, 19.25], [None, 1, 4], [None, 3]
        ):
            self.check(
                stack_size=100, platform_rate=2400, rtd=rtd, trains=trains, cars=cars
            )

    def test_rtd_and_throughput(self):
        for stack_size, rtd, throughput, minimize in itertools.product(
            [50, 200], [2.5, 9, 18], [100, 2500, 9000, 50000], ["cars", "trains"]
        ):
            self.check(
                stack_size=stack_size,
                platform_rate=1560,
                rtd=rtd,
                throughput=throughput,
                minimize=minimize,
            )

    def test_rtd_and_source(self):
        for rtd, source_rate in itertools.product([3, 12], [450, 3000]):
            self.check(
                stack_size=100,
                platform_rate=960,
                rtd=rtd,
                source_rate=source_rate,
                sink_rate=400,
            )

    def test_optimal(self):
        for stack_size, trains, cars in itertools.product(
            [50, 500], [None, 3], [None, 4]
        ):
            self.check(
                stack_size=stack_size, platform_rate=1200, trains=trains, cars=cars
            )


if __name__ == "__main__":
    unittest.main()
