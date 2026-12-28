import contextlib
import io
import unittest
from unittest import mock

from sat_is_factory.train_solver.__main__ import get_arguments, main


def run(command):
    """Run the command line and return (exit status, stdout, stderr)."""
    out, err = io.StringIO(), io.StringIO()
    status = 0
    with mock.patch("sys.argv", ["train-solver", *command.split()]):
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            try:
                main()
            except SystemExit as e:
                status = e.code
    return status, out.getvalue(), err.getvalue()


def parse(command):
    with mock.patch("sys.argv", ["train-solver", *command.split()]):
        return get_arguments()


class TestArguments(unittest.TestCase):
    def test_item_defaults(self):
        args = parse("--rtd 5:30")
        self.assertEqual(args.stack_size, 100)
        self.assertEqual(args.platform_rate, 2400)
        self.assertEqual(args.rtd, 5.5)

    def test_fluid_defaults(self):
        args = parse("--fluid")
        self.assertEqual(args.stack_size * 32, 2400)
        self.assertEqual(args.platform_rate, 1200)

    def test_default_maximum(self):
        args = parse("--trains 12")
        self.assertEqual((args.max_trains, args.max_cars), (12, 10))
        args = parse("--cars 12 --max-trains 3")
        self.assertEqual((args.max_trains, args.max_cars), (3, 12))

    def test_sink_sets_source(self):
        args = parse("--sink 600")
        self.assertEqual(args.source_rate, 600)

    def test_source_is_kept(self):
        args = parse("--source 800 --sink 600")
        self.assertEqual((args.source_rate, args.sink_rate), (800, 600))

    def assertRejected(self, command, message):
        status, _, err = run(command)
        self.assertEqual(status, 2, command)
        self.assertIn(message, err)

    def test_rejects(self):
        self.assertRejected("--fluid --stack 100", "cannot use --stack with --fluid")
        self.assertRejected("--source 0", "--source cannot be 0")
        self.assertRejected("--source 800 --sink -1", "--sink cannot be negative")
        self.assertRejected("--sink -1", "--sink cannot be negative")
        self.assertRejected("--throughput -5", "--throughput cannot be negative")
        self.assertRejected("--trains 0", "--trains cannot be 0")
        self.assertRejected("--platform 0", "--platform cannot be 0")
        self.assertRejected("--minimize rtd", "--minimize")
        self.assertRejected("--rtd soon", "--rtd")
        self.assertRejected("--rtd 5:30abc", "--rtd")

    def test_error_status(self):
        for command in ["--rtd 0.3", "--trains 5 --max-trains 3", "--trains 60"]:
            with self.subTest(command):
                status, _, _ = run(command)
                self.assertIn("Error: ", status)


class TestOutput(unittest.TestCase):
    maxDiff = None

    # The examples of the README.
    def test_rtd_and_throughput(self):
        _, out, _ = run("--rtd 9 --throughput 3000")
        self.assertEqual(
            out,
            """\
minimize cars, minimize trains, minimize throughput >= 3000.0

5 trains
2 cars
full with 3200 items in 32 stacks
9 min 0.0 sec per round trip.
4800 items/min total active rate of platforms
3555.56 items/min throughput (74.07% platform efficiency)
""",
        )

    def test_optimal(self):
        _, out, _ = run("--stack 500 --platform 1560")
        self.assertEqual(
            out,
            """\
minimize cars, minimize trains, minimize rtd, optimal

1 train
1 car
full with 16000 items in 32 stacks
10 min 42.46 sec per round trip.
1560 items/min total active rate of platform
1494.25 items/min throughput (95.78% platform efficiency)
""",
        )

    def test_source_and_sink(self):
        _, out, _ = run("--platform 960 --source 800 --sink 600 --rtd 5")
        self.assertEqual(
            out,
            """\
minimize cars, minimize trains, minimize throughput >= 800.0

1 train
2 cars
partially filled with 2000 items in 20 stacks (eventually filled)
5 min 0.0 sec per round trip.
1920 items/min total active rate of platforms
1280.0 items/min throughput (66.67% platform efficiency)

800.0 items/min source rate (62.5% of throughput)
source buffer would be full
800.0 items/min available
600.0 items/min sink rate (75.0% of available)
136 items in sink buffers fills after 12.31 sec
""",
        )

    def test_sink_larger_than_source(self):
        _, out, _ = run("--source 600 --sink 1000 --rtd 5")
        self.assertIn("271 items in source buffer empties after 9.03 sec", out)
        self.assertIn("sink buffer would be empty", out)

    def test_no_solution(self):
        _, out, _ = run("--rtd 9 --throughput 100000")
        self.assertIn("No solution found.", out)


if __name__ == "__main__":
    unittest.main()
