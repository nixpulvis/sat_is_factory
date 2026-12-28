# SAT is Factory

SAT solving for Satisfactory.

Using Python with [`z3-solver`](https://pypi.org/project/z3-solver/) for
[Z3](https://github.com/Z3Prover/z3).

## `train-solver`

Consistent with the maximum throughputs of
https://satisfactory.wiki.gg/wiki/Tutorial:Train_throughput, but works with
multiple trains and cars. See `test_wiki` in [the unit
tests](tests/test_train_solver.py) which verifies this.

For more information read the `--help` message.

### Setup

Install the package. It needs Python 3.10 or newer.

```sh
pip3 install .

# Use `--editable` if you plan to edit this package.
```

<details>
<summary>Optionally set up a virtual environment (venv) first, then install
inside the venv.</summary>

```sh
# On Windows, use `python` instead of `python3`.
python3 -m venv .venv

# Bash
source .venv/bin/activate
# Git Bash (Windows)
source .venv/Scripts/activate
# Fish
source .venv/bin/activate.fish
# CMD (Windows)
.\.venv\Scripts\activate
# PowerShell (Windows)
.\.venv\Scripts\activate.ps1
```
</details>

### Usage

What it solves for depends on what you give:

| Given | Solves for |
| --- | --- |
| nothing | the best round trip for a single train and car |
| `--rtd` | the most throughput within `--max-trains` and `--max-cars` |
| `--throughput`, `--source` or `--sink` | the smallest setup and shortest round trip that move that many items/min |
| `--rtd`, with `--throughput`, `--source` or `--sink` | the smallest setup that moves that many items/min with that round trip |

If you give more than one of `--throughput`, `--source` and `--sink`, the setup is
made for the first of them, in that order. `--input` is another name for
`--source`. With `--fluid`, all rates are in m^3/min.

For a real route, measure the round trip duration (RTD) and give it with `--rtd`.
Without it, a single train is always enough, unless you set `--trains`.

The smallest setup has the fewest cars per train, and then the fewest trains.
`--minimize trains` turns that around.

See `train-solver --help` for all the options, and for what the results mean in
the game.

### Examples

Find the trains and cars that a route needs to reach a throughput.
```sh
$ train-solver --rtd 9 --throughput 3000
Goal          at least 3000 items/min, with the fewest cars, then trains

Trains        5
Cars          2 per train
Round trip    9 min
Load          3200 items per car (32 stacks, full)
Throughput    3555.56 items/min (74.07% of the 4800 maximum)
```

The same, but with the fewest trains.
```sh
$ train-solver --rtd 9 --throughput 3000 --minimize trains
Goal          at least 3000 items/min, with the fewest trains, then cars

Trains        1
Cars          9 per train
Round trip    9 min
Load          3200 items per car (32 stacks, full)
Throughput    3200 items/min (14.81% of the 21600 maximum)
```

Find how much a route can move with one car per train.
```sh
$ train-solver --rtd 9 --cars 1
Goal          most throughput with up to 10 trains of 1 car

Trains        5
Cars          1 per train
Round trip    9 min
Load          3200 items per car (32 stacks, full)
Throughput    1777.78 items/min (74.07% of the 2400 maximum)
```

Find the best round trip for an item and belt speed.
```sh
$ train-solver --stack 500 --platform 1560
Goal          best round trip, with the fewest cars, then trains

Trains        1
Cars          1 per train
Round trip    10 min 42.46 sec
Load          16000 items per car (32 stacks, full)
Throughput    1494.25 items/min (95.78% of the 1560 maximum)
```

See if a source and sink keep running, and what buffers they need.
```sh
$ train-solver --platform 960 --source 800 --sink 600 --rtd 5
Goal          at least 800 items/min, with the fewest cars, then trains

Trains        1
Cars          2 per train
Round trip    5 min
Load          2000 items per car (20 of 32 stacks), full over time
Throughput    1280 items/min (66.67% of the 1920 maximum)

Source        800 items/min, 200 more than the sink takes
Sink          600 items/min, fully supplied
  Buffer      136 items per platform to cover docking
```

### Testing

```sh
# On Windows, use `python` instead of `python3`.
python3 -m unittest
python3 -m unittest tests.test_train_solver.TestMaximizingThroughput.test_max_multiple_trains
```
