import contextlib
import io
import re
import unittest
from pathlib import Path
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
        self.assertRejected("--source nan", "--source must be a normal number")
        self.assertRejected("--throughput inf", "--throughput must be a normal number")
        self.assertRejected("--rtd inf", "invalid time value")
        self.assertRejected("--trains 0", "--trains cannot be 0")
        self.assertRejected("--platform 0", "--platform cannot be 0")
        self.assertRejected("--minimize rtd", "--minimize")
        self.assertRejected("--rtd soon", "--rtd")
        self.assertRejected("--rtd 5:30abc", "--rtd")

    def test_help_marks_flags(self):
        # Python 3.15 and newer color what is between backticks.
        _, out, _ = run("--help")
        description = out[out.index("Work out") : out.index("\noptions:")]
        self.assertNotIn("--", re.sub("`--[^`]+`", "", description))
        for marked in re.findall("`([^`]*)`", out):
            self.assertRegex(marked, "^--")

    def test_error_status(self):
        for command in ["--rtd 0.3", "--trains 5 --max-trains 3", "--trains 60"]:
            with self.subTest(command):
                status, _, _ = run(command)
                self.assertIn("Error: ", status)


class TestOutput(unittest.TestCase):
    maxDiff = None

    def test_readme_examples(self):
        readme = (Path(__file__).parent.parent / "README.md").read_text("utf-8")
        examples = re.findall(r"\$ train-solver (.*)\n((?:(?!```).*\n)*)", readme)
        self.assertGreater(len(examples), 0)
        for command, expected in examples:
            with self.subTest(command):
                self.assertEqual(run(command), (0, expected, ""))

    def assertLines(self, command, *lines):
        _, out, _ = run(command)
        for line in lines:
            with self.subTest(command, line=line):
                self.assertIn(line, out.splitlines())

    def test_goal(self):
        for command, goal in [
            ("--rtd 9", "most throughput with up to 10 trains of up to 10 cars"),
            ("--rtd 9 --cars 1", "most throughput with up to 10 trains of 1 car"),
            ("--rtd 9 --cars 1 --trains 1", "most throughput with 1 train of 1 car"),
            (
                "--rtd 9 --max-cars 4",
                "most throughput with up to 10 trains of up to 4 cars",
            ),
            (
                "--throughput 1000 --minimize trains",
                "at least 1000 items/min, with the fewest trains, then cars, "
                "then the shortest round trip",
            ),
        ]:
            self.assertLines(command, f"Goal          {goal}")

    def assertSourceAndSink(self, command, *lines):
        _, out, _ = run(command)
        self.assertEqual(out.split("\n\n")[-1].splitlines(), list(lines))

    def test_equal_source_and_sink(self):
        self.assertSourceAndSink(
            "--sink 120 --rtd 5:30",
            "Source, sink  120 items/min, all of it moved",
            "  Buffer      55 items per platform to cover docking",
        )

    def test_source_larger_than_sink(self):
        self.assertSourceAndSink(
            "--source 240 --sink 120 --rtd 5:30",
            "Source        240 items/min, 120 more than the sink takes",
            "Sink          120 items/min, fully supplied",
            "  Buffer      55 items per platform to cover docking",
        )

    def test_sink_larger_than_source(self):
        self.assertSourceAndSink(
            "--source 120 --sink 240 --rtd 5:30",
            "Source        120 items/min, all of it moved",
            "  Buffer      55 items per platform to cover docking",
            "Sink          240 items/min, 120 short",
        )

    # At 125 it can't make up for the time when a train is docked.
    def test_sink_slightly_larger_than_source(self):
        self.assertSourceAndSink(
            "--source 120 --sink 125 --rtd 5:30",
            "Source        120 items/min, all of it moved",
            "  Buffer      55 items per platform to cover docking",
            "Sink          125 items/min, 5 short",
            "  Buffer      57 items per platform to cover docking",
        )

    def test_source_and_sink_larger_than_throughput(self):
        self.assertSourceAndSink(
            "--source 3000 --throughput 1000 --rtd 5",
            "Source        3000 items/min, 1720 more than the trains move",
            "Sink          3000 items/min, 1720 short",
        )

    def test_no_buffer_at_the_platform_rate(self):
        # A belt that is as fast as the platform can't use a buffer. These rates
        # are equal, but not after rounding.
        for command in [
            "--throughput 1000 --source 2400",
            "--platform 1200 --throughput 119 --source 1200",
            "--platform 1560 --cars 1 --source 1015 --sink 1560",
        ]:
            with self.subTest(command):
                _, out, _ = run(command)
                end = out[out.rindex("\nS") :]
                self.assertNotIn("Buffer", end)

    def test_fluid(self):
        self.assertLines(
            "--fluid",
            "Load          2400 m^3 per car (full)",
            "Throughput    979.06 m^3/min (81.59% of the 1200 maximum)",
        )
        self.assertLines(
            "--fluid --rtd 5 --source 800",
            "Load          2000 m^3 per car (83.33% full)",
        )

    def test_no_solution(self):
        for command, message in [
            (
                "--rtd 9 --throughput 100000",
                "No setup with up to 10 trains of up to 10 cars moves "
                "100000 items/min with 9 min round trips.\n"
                "A higher --max-trains or --max-cars may help.",
            ),
            (
                "--throughput 90000 --trains 1",
                "No setup with 1 train of up to 10 cars moves 90000 items/min.\n"
                "A higher --max-cars may help.",
            ),
            (
                "--rtd 5 --trains 40",
                "No time to dock 40 trains within 5 min round trips.",
            ),
        ]:
            with self.subTest(command):
                self.assertEqual(run(command), (message, "", ""))


if __name__ == "__main__":
    unittest.main()
