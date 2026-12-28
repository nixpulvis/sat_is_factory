import unittest
from unittest import mock

from z3 import unknown

from sat_is_factory.train_solver import Solver
from sat_is_factory.train_solver.train_solver import CAR_CAPACITY


class TestArgs:
    def __init__(self, dict):
        self.stack_size = None
        self.source_rate = None
        self.sink_rate = None
        self.platform_rate = None
        self.trains = None
        self.max_trains = None
        self.cars = None
        self.max_cars = None
        self.rtd = None
        self.throughput = None
        self.minimize = None
        for key, value in dict.items():
            setattr(self, key, value)


# Solves for optimal RTD and Throughput when neither is provided.
class TestOptimal(unittest.TestCase):
    def test_single_train(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "trains": 1,
                    "cars": 1,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertAlmostEqual(solution["loaded"], 3200)
        self.assertAlmostEqual(solution["rtd"], 1.7847, places=4)
        self.assertAlmostEqual(solution["throughput"], 1793.0519, places=4)

    # Solves for optimal RTD and Throughput when neither is provided.
    def test_multiple_train(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "trains": 2,
                    "cars": 1,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertAlmostEqual(solution["loaded"], 3200)
        self.assertAlmostEqual(solution["rtd"], 1.7847 * 2, places=3)
        self.assertAlmostEqual(solution["throughput"], 1793.0519, places=4)

    def test_multiple_car(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "trains": 1,
                    "cars": 2,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertAlmostEqual(solution["loaded"], 3200)
        self.assertAlmostEqual(solution["rtd"], 1.7847, places=4)
        self.assertAlmostEqual(solution["throughput"], 1793.0519 * 2, places=3)

    # Test values from https://satisfactory.wiki.gg/wiki/Tutorial:Train_throughput
    def test_wiki(self):
        cases = [
            {
                "stack_size": 50,
                "platform_rate": 1560,
                "rtd": 88.62 / 60,
                "throughput": 1083.3,
            },
            {
                "stack_size": 50,
                "platform_rate": 2400,
                "rtd": 67.08 / 60,
                "throughput": 1431.17,
            },
            {
                "stack_size": 100,
                "platform_rate": 1560,
                "rtd": 150.16 / 60,
                "throughput": 1278.66,
            },
            {
                "stack_size": 100,
                "platform_rate": 2400,
                # The wiki says 102.08, but that doesn't fit its own throughput:
                # 3200 items / 2400 per min is 80 s, plus 27.08 s to dock.
                "rtd": 107.08 / 60,
                "throughput": 1793.08,
            },
            {
                "stack_size": 200,
                "platform_rate": 1560,
                "rtd": 273.23 / 60,
                "throughput": 1405.4,
            },
            {
                "stack_size": 200,
                "platform_rate": 2400,
                "rtd": 187.08 / 60,
                "throughput": 2052.62,
            },
            {
                "stack_size": 500,
                "platform_rate": 1560,
                "rtd": 642.46 / 60,
                "throughput": 1494.25,
            },
            {
                "stack_size": 500,
                "platform_rate": 2400,
                "rtd": 427.08 / 60,
                "throughput": 2247.83,
            },
            {
                # Fluid, 2400 m^3 in a car.
                "stack_size": 75,
                "platform_rate": 1200,
                "rtd": 147.08 / 60,
                "throughput": 979.06,
            },
        ]
        for case in cases:
            solver = Solver(
                TestArgs(
                    {k: case[k] for k in ["stack_size", "platform_rate"] if k in case}
                )
            )
            solution = solver.solve()
            self.assertIsNotNone(solution)
            self.assertAlmostEqual(
                solution["loaded"], CAR_CAPACITY * solution["stack_size"]
            )
            self.assertAlmostEqual(solution["rtd"], case["rtd"], delta=0.01 / 60)
            self.assertAlmostEqual(
                solution["throughput"], case["throughput"], delta=0.05
            )


# Minimizing to get >= throughput
class TestMinimizingThroughput(unittest.TestCase):
    def test_many_trains_and_cars(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "rtd": 9,
                    "throughput": 3000,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertEqual(solution["trains"], 5)
        self.assertEqual(solution["cars"], 2)
        self.assertAlmostEqual(solution["loaded"], 3200)
        self.assertAlmostEqual(solution["rtd"], 9, places=4)
        self.assertAlmostEqual(solution["throughput"], 3555.5556, places=4)

    def test_many_trains_and_cars_minimize_trains(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "rtd": 9,
                    "throughput": 3000,
                    "minimize": "trains",
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertEqual(solution["trains"], 1)
        self.assertEqual(solution["cars"], 9)
        self.assertAlmostEqual(solution["loaded"], 3200)
        self.assertAlmostEqual(solution["rtd"], 9, places=4)
        self.assertAlmostEqual(solution["throughput"], 3200, places=4)

    def test_many_trains_and_max_cars_minimizing_trains(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "rtd": 9,
                    "throughput": 3000,
                    "max_cars": 4,
                    "minimize": "trains",
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertEqual(solution["trains"], 3)
        self.assertEqual(solution["cars"], 3)
        self.assertAlmostEqual(solution["loaded"], 3200)
        self.assertAlmostEqual(solution["rtd"], 9, places=4)
        self.assertAlmostEqual(solution["throughput"], 3200, places=4)

    def test_many_max_trains_and_cars(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "rtd": 13,
                    "throughput": 3000,
                    "max_trains": 2,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertEqual(solution["trains"], 2)
        self.assertEqual(solution["cars"], 7)
        self.assertAlmostEqual(solution["loaded"], 3200)
        self.assertAlmostEqual(solution["rtd"], 13, places=4)
        self.assertAlmostEqual(solution["throughput"], 3446.1538, places=4)

    def test_cars_effects_rtd(self):
        params = {
            "stack_size": 100,
            "platform_rate": 2400,
            "trains": 1,
            "throughput": 1000.0,
        }
        solver_a = Solver(TestArgs(params))
        solution_a = solver_a.solve()
        solver_b = Solver(TestArgs({**params, "cars": 1}))
        solution_b = solver_b.solve()
        self.assertEqual(solution_a, solution_b)

    # Both took minutes or never ended when the RTD was a free variable.
    def test_free_rtd_is_fast(self):
        for values, cars in [
            ({"stack_size": 75, "platform_rate": 960, "throughput": 1007}, 2),
            ({"stack_size": 50, "platform_rate": 540, "throughput": 8116}, 18),
        ]:
            with self.subTest(**values):
                solver = Solver(TestArgs(values))
                solver.opt.set("timeout", 20000)
                solution = solver.solve()
                self.assertEqual((solution["cars"], solution["trains"]), (cars, 1))
                self.assertAlmostEqual(solution["throughput"], values["throughput"])


class TestSourceAndSink(unittest.TestCase):
    def solve(self, **values):
        args = {"stack_size": 100, "platform_rate": 2400, "rtd": 5, **values}
        return Solver(TestArgs(args)).solve()

    def test_only_sink(self):
        solution = self.solve(sink_rate=600)
        self.assertEqual(solution["source"]["rate"], 600)
        self.assertEqual(solution["sink"]["rate"], 600)
        self.assertEqual(solution["throughput"], 640)

    def test_only_source(self):
        solution = self.solve(source_rate=600)
        self.assertEqual(solution["sink"]["rate"], 600)

    # No more can leave the sink than what arrives from the source.
    def test_sink_larger_than_source(self):
        solution = self.solve(source_rate=600, sink_rate=1000)
        self.assertEqual(solution["fill_rate"], 600)
        self.assertEqual(solution["drain_rate"], 600)

    def test_sink_smaller_than_source(self):
        solution = self.solve(source_rate=600, sink_rate=400)
        self.assertEqual(solution["fill_rate"], 600)
        self.assertEqual(solution["drain_rate"], 400)


class TestLimits(unittest.TestCase):
    def test_out_of_range(self):
        for values in [{"trains": 0}, {"trains": 51}, {"cars": 51}, {"rtd": 0.4}]:
            with self.subTest(**values), self.assertRaises(ValueError):
                Solver(TestArgs({"stack_size": 100, "platform_rate": 2400, **values}))

    def test_given_up_is_not_unsolvable(self):
        solver = Solver(TestArgs({"stack_size": 100, "platform_rate": 2400, "rtd": 5}))
        with mock.patch.object(solver.opt, "check", return_value=unknown):
            with self.assertRaises(RuntimeError):
                solver.solve()


# Maximizing throughput for a given RTD.
class TestMaximizingThroughput(unittest.TestCase):
    # The most throughput comes first, and only then the fewest trains and cars.
    def test_max_within_limits(self):
        for values, cars, trains, throughput in [
            ({"max_trains": 10, "max_cars": 10}, 10, 6, 17500.8),
            ({"max_trains": 10, "cars": 1}, 1, 6, 1750.08),
            ({"max_trains": 3, "max_cars": 2}, 2, 3, 1920),
        ]:
            with self.subTest(**values):
                args = {"stack_size": 100, "platform_rate": 2400, "rtd": 10, **values}
                solution = Solver(TestArgs(args)).solve()
                self.assertEqual((solution["cars"], solution["trains"]), (cars, trains))
                self.assertAlmostEqual(solution["throughput"], throughput, places=3)

    def test_max_is_partial(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "trains": 1,
                    "cars": 1,
                    "rtd": 1.65,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertAlmostEqual(solution["loaded"], 2876.8, places=4)
        self.assertAlmostEqual(solution["throughput"], 1743.5152, places=4)

    def test_max_is_full(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "trains": 1,
                    "cars": 1,
                    "rtd": 1.95,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertAlmostEqual(solution["loaded"], 3200)
        self.assertAlmostEqual(solution["throughput"], 1641.0256, places=4)

    def test_max_multiple_trains(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "trains": 2,
                    "cars": 1,
                    "rtd": 1.95,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertAlmostEqual(solution["loaded"], 1256.8, places=4)
        self.assertAlmostEqual(solution["throughput"], 1289.0256, places=4)

    def test_max_multiple_cars(self):
        solver = Solver(
            TestArgs(
                {
                    "stack_size": 100,
                    "platform_rate": 2400,
                    "trains": 2,
                    "cars": 2,
                    "rtd": 1.95,
                }
            )
        )
        solution = solver.solve()
        self.assertIsNotNone(solution)
        self.assertAlmostEqual(solution["loaded"], 1256.8, places=4)
        self.assertAlmostEqual(solution["throughput"], 1289.0256 * 2, places=3)


if __name__ == "__main__":
    unittest.main()
