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

```
usage: train-solver [-h]
  [--stack STACK_SIZE]
  [--platform PLATFORM_RATE] [--fluid]
  [--trains TRAINS] [--max-trains MAX_TRAINS] [--cars CARS] [--max-cars MAX_CARS] [--minimize {cars,trains}]
  [--rtd RTD] [--throughput THROUGHPUT]
  [--source SOURCE_RATE | --input SOURCE_RATE] [--sink SINK_RATE]
```

### Examples

Solve for trains and cars needed given a fixed RTD and needed throughput.
```sh
$ train-solver --rtd 9 --throughput 3000
Goal          at least 3000 items/min, with the fewest cars, then trains

Trains        5
Cars          2 per train
Round trip    9 min
Load          3200 items per car (32 stacks, full)
Throughput    3555.56 items/min (74.07% of the 4800 maximum)
```

Solve for optimal RTD and throughput.
```sh
$ train-solver --stack 500 --platform 1560
Goal          best round trip, with the fewest cars, then trains

Trains        1
Cars          1 per train
Round trip    10 min 42.46 sec
Load          16000 items per car (32 stacks, full)
Throughput    1494.25 items/min (95.78% of the 1560 maximum)
```

Solve with source and sink rates.
```sh
$ train-solver --platform 960 --source 800 --sink 600 --rtd 5
Goal          at least 800 items/min, with the fewest cars, then trains

Trains        1
Cars          2 per train
Round trip    5 min
Load          2000 items per car (20 of 32 stacks), full over time
Throughput    1280 items/min (66.67% of the 1920 maximum)

Source        800 items/min, 200 more than the sink takes
  Buffer      fills up
Sink          600 items/min, fully supplied
  Buffer      136 items per platform, refills in 12.31 sec
```

### Testing

```sh
# In a venv on Windows, use `python` instead of `python3`.
python3 -m unittest
python3 -m unittest tests.test_train_solver.TestMaximizingThroughput.test_max_multiple_trains
```
