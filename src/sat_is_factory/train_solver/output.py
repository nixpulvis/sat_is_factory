"""The text that the command line prints for a solution."""

import math

from sat_is_factory.train_solver.train_solver import (
    ABSOLUTE_MAX_CARS,
    ABSOLUTE_MAX_TRAINS,
    CAR_CAPACITY,
    DOCK_DURATION,
)
from sat_is_factory.util import fmt_number, fmt_time, pluralize


def format_solution(solver, solution, unit):
    """Return the whole output as text. `unit` is "items" or "m^3"."""
    sections = [
        [field("Goal", format_goal(solver, unit))],
        format_train(solution, unit),
    ]
    if "source" in solution:
        sections.append(format_source_and_sink(solution, unit))
    return "\n\n".join("\n".join(lines) for lines in sections)


def field(label, value):
    return f"{label:<14}{value}"


def format_rate(rate, unit):
    return f"{fmt_number(rate)} {unit}/min"


def format_goal(solver, unit):
    # The most throughput depends on the limits, so they are part of this goal.
    if solver.needed is None and solver.args.rtd is not None:
        return f"most throughput with {format_limits(solver.args)}"

    if solver.needed is not None:
        goal = f"at least {format_rate(solver.needed, unit)}"
    else:
        goal = "best round trip"

    if solver.minimized:
        goal += f", with the fewest {', then '.join(solver.minimized)}"
    if solver.needed is not None and solver.args.rtd is None:
        goal += ", then the shortest round trip"
    return goal


def format_train(solution, unit):
    maximum = fmt_number(solution["station_rate"])
    efficiency = fmt_number(solution["efficiency"])
    return [
        field("Trains", solution["trains"]),
        field("Cars", f"{solution['cars']} per train"),
        field("Round trip", fmt_time(solution["rtd"])),
        field("Load", format_load(solution, unit)),
        field(
            "Throughput",
            f"{format_rate(solution['throughput'], unit)} "
            f"({efficiency}% of the {maximum} maximum)",
        ),
    ]


def format_load(solution, unit):
    loaded = solution["loaded"]
    capacity = CAR_CAPACITY * solution["stack_size"]
    is_full = loaded >= capacity

    if unit == "items":
        stacks = math.ceil(loaded / solution["stack_size"])
        if is_full:
            filled = f"{stacks} stacks, full"
        else:
            filled = f"{stacks} of {CAR_CAPACITY} stacks"
    elif is_full:
        filled = "full"
    else:
        filled = f"{fmt_number(loaded / capacity * 100)}% full"

    load = f"{round(loaded)} {unit} per car ({filled})"
    # What the sink doesn't take stays behind until every car is full.
    if not is_full and solution.get("fill_rate", 0) > solution.get("drain_rate", 0):
        load += ", full over time"
    return load


def format_source_and_sink(solution, unit):
    source, sink = solution["source"], solution["sink"]
    moved = solution["drain_rate"]
    if source["rate"] == sink["rate"] == moved:
        return format_end("Source, sink", source, "all of it moved", solution, unit)

    if source["rate"] == moved:
        source_status = "all of it moved"
    else:
        sink_is_limit = sink["rate"] == moved
        limit = "the sink takes" if sink_is_limit else "the trains move"
        extra = fmt_number(source["rate"] - moved)
        source_status = f"{extra} more than {limit}"

    if sink["rate"] == moved:
        sink_status = "fully supplied"
    else:
        sink_status = f"{fmt_number(sink['rate'] - moved)} short"

    return [
        *format_end("Source", source, source_status, solution, unit),
        *format_end("Sink", sink, sink_status, solution, unit),
    ]


def format_end(label, end, status, solution, unit):
    lines = [field(label, f"{format_rate(end['rate'], unit)}, {status}")]
    if needs_buffer(end, solution):
        size = math.ceil(end["buffer"]["size"])
        buffer = f"{size} {unit} per platform to cover docking"
        # With too much or too little to move, it never recovers completely.
        if end["rate"] == solution["drain_rate"]:
            buffer += f", recovers in {fmt_time(end['buffer']['time'])}"
        lines.append(field("  Buffer", buffer))
    return lines


def needs_buffer(end, solution):
    """Without a buffer, the source or sink stops while a train is docked. That
    is fine if it's fast enough to catch up between the trains."""
    docked = DOCK_DURATION * solution["trains"] / solution["rtd"]
    return end["rate"] * (1 - docked) < solution["drain_rate"]


def format_no_solution(solver, unit):
    """Say why there is no solution, and which arguments could help."""
    args = solver.args
    if args.trains and args.rtd and args.trains * DOCK_DURATION >= args.rtd:
        trains = pluralize("train", args.trains)
        return f"No time to dock {trains} within {fmt_time(args.rtd)} round trips."

    message = f"No setup with {format_limits(args)}"
    message += f" moves {format_rate(solver.needed, unit)}"
    if args.rtd is not None:
        message += f" with {fmt_time(args.rtd)} round trips"
    message += "."

    # Without a round trip time, more trains don't raise the throughput.
    flags = []
    if args.rtd is not None and (args.trains or args.max_trains) < ABSOLUTE_MAX_TRAINS:
        flags.append("--trains" if args.trains else "--max-trains")
    if (args.cars or args.max_cars) < ABSOLUTE_MAX_CARS:
        flags.append("--cars" if args.cars else "--max-cars")
    if flags:
        message += f"\nA higher {' or '.join(flags)} may help."
    return message


def format_limits(args):
    trains = format_limit("train", args.trains, args.max_trains, ABSOLUTE_MAX_TRAINS)
    cars = format_limit("car", args.cars, args.max_cars, ABSOLUTE_MAX_CARS)
    return f"{trains} of {cars}"


def format_limit(name, count, maximum, absolute_maximum):
    if count is not None:
        return pluralize(name, count)
    return f"up to {pluralize(name, min(maximum, absolute_maximum))}"
