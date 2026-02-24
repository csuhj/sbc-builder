# SBC Builder

A Python console application that solves EA FC Squad Building Challenges (SBCs) using
Integer Linear Programming. Define constraints interactively, save them to JSON, and
let the solver find a valid 11-player squad from a pool of 17,737 players.

## How It Works

The solver uses [PuLP](https://coin-or.github.io/pulp/) with the bundled CBC solver to
formulate a binary ILP: each player is either selected or not, and each formation slot
is filled by exactly one eligible player. It finds the first feasible solution — no
objective, just constraint satisfaction.

The EA FC team rating formula is **not** a simple average — high-rated players pull
the rating up beyond the mean, so a squad of mostly 80s with a few 90s rates higher
than its average OVR suggests.

---

## Requirements

- Python 3.9+
- Dependencies listed in `requirements.txt`

---

## Installation

```bash
# Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate      # macOS / Linux
# .venv\Scripts\activate       # Windows

# Install dependencies
pip install -r requirements.txt
```

The virtual environment is gitignored. You'll need to activate it each time you open a
new terminal session before running the app or tests.

---

## Running the Application

```bash
# Ensure the virtual environment is active first
source .venv/bin/activate      # macOS / Linux

python3 main.py
```

On startup the app loads all 17,737 players from `data/all_players.csv`, then presents
the main menu:

```
== SBC Builder ==
  1. Create new SBC
  2. Load saved SBC
  3. List saved SBCs
  4. Quit
```

### Creating an SBC

1. Enter a name for the SBC
2. Choose a formation from the list:
   `4-3-3`, `4-4-2`, `4-2-3-1`, `4-5-1`, `3-5-2`, `5-3-2`, `4-1-2-1-2`, `5-2-2-1`, `4-3-2-1`
3. Add one or more constraints:

| Constraint | What it does |
|---|---|
| Min team OVR | Squad must achieve at least this EA FC team rating |
| Min players from a nation | e.g. at least 3 players from France |
| Min players from a league | e.g. at least 5 players from Premier League |
| Min players from a club | e.g. at least 2 players from Arsenal |
| Min players with OVR >= threshold | e.g. at least 4 players with OVR >= 85 |

4. Optionally save the SBC to `sbcs/` as a JSON file
5. Optionally solve immediately — the solver runs in the background with a spinner

**Nation, league, and club names** are validated against the player data. Partial or
case-insensitive matches are shown as candidates if an exact match isn't found.

### Loading a Saved SBC

Saved SBCs are stored as JSON files in the `sbcs/` directory. From the load menu you
can solve, add more constraints, or delete a saved SBC.

### Example Session

```
== SBC Builder ==
  1. Create new SBC
> 1

SBC name: > La Liga Hybrid
Select formation:
  1. 4-3-3
> 1

Add constraint:
  3. Min players from a league
> 3
League name: > la liga
Min players from LALIGA EA SPORTS: > 7

Add constraint:
  1. Min team OVR
> 1
Target team OVR: > 85

Add constraint:
  6. Done
> 6

Save this SBC? (y/n): > y
Solve now? (y/n): > y

┏━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━━┓
┃            Squad: La Liga Hybrid  |  Formation: 4-3-3      ┃
┣━━━━━┳━━━━━┳━━━━━━━━━━━━━━━━┳━━━━━┳━━━━━━━━┳━━━━━━━━━┳━━━━━┫
┃ Slot┃ Pos ┃ Player         ┃ OVR ┃ Nation ┃ League  ┃Club ┃
┡━━━━━╇━━━━━╇━━━━━━━━━━━━━━━━╇━━━━━╇━━━━━━━━╇━━━━━━━━━╇━━━━━┩
│    1│ GK  │ ...            │  xx │ ...    │ ...     │ ... │
...
```

---

## Project Structure

```
sbc-builder/
├── data/                       # Player data (read-only)
│   └── all_players.csv         # 17,737 players with OVR, position, nation, league, club
├── sbcs/                       # Saved SBC definitions (auto-created, gitignored)
├── src/
│   ├── models.py               # Player, Constraint, SBCDefinition, Squad dataclasses
│   ├── formations.py           # Formation slot definitions
│   ├── data_loader.py          # CSV loader and SBC JSON save/load
│   ├── rating_calculator.py    # EA FC team rating formula
│   ├── solver.py               # PuLP ILP solver
│   ├── cli.py                  # Interactive console interface
│   └── display.py              # rich-based output formatting
├── tests/
│   ├── test_solver.py          # 24 tests for the ILP solver
│   └── test_rating_calculator.py  # 14 tests for the rating formula
├── main.py                     # Entry point
└── requirements.txt
```

---

## Running the Tests

```bash
# Ensure the virtual environment is active first
source .venv/bin/activate      # macOS / Linux

python3 -m pytest tests/
```

The test suite uses a small synthetic player pool — no dependency on the CSV — so it
runs in under a second.

To run a specific test file:

```bash
python3 -m pytest tests/test_solver.py
python3 -m pytest tests/test_rating_calculator.py
```

To run with verbose output:

```bash
python3 -m pytest tests/ -v
```

### What Is Tested

**`test_solver.py`** (24 tests)
- Basic structure: exactly 11 players selected, no duplicates, each player fills a
  valid position, all formation slots covered
- Alt-position handling: a player can fill a slot via their alternative positions
- All 5 constraint types: min team OVR, nation, league, club, OVR count
- Infeasibility detection for each constraint type
- Combined constraints (multiple active simultaneously)

**`test_rating_calculator.py`** (14 tests)
- Uniform squads return that exact OVR as the team rating
- Hand-verified mixed-squad example
- High-rated players boost the rating above a simple average
- Single low-rated player does not drag down a predominantly high-rated squad
- Rating is monotonically non-decreasing as individual OVRs improve
- Boundary values (OVR 1 and 99)
- ILP bound correctness: `sum >= 11 × T` guarantees `team_rating >= T` for targets 70–95
