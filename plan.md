# SBC Builder - Implementation Plan

## Context
Build a Python console application to help solve EA FC Squad Building Challenges (SBCs). The user has 17,737 player records in `data/all_players.csv` with attributes including OVR, position, nation, league, and team. The app will let users define SBC constraints interactively, save them to JSON files, and find any valid 11-player squad from the full player pool using an Integer Linear Programming solver.

---

## Project Structure (all new files)

```
sbc-builder/
├── data/                         # existing - do not modify
├── sbcs/                         # NEW: saved SBC JSON files (auto-created)
├── src/
│   ├── __init__.py
│   ├── models.py                 # Player, Constraint, SBCDefinition, Squad dataclasses
│   ├── data_loader.py            # CSV/JSON loading + sbc save/load
│   ├── formations.py             # Formation definitions and helpers
│   ├── rating_calculator.py      # EA FC team rating formula
│   ├── solver.py                 # PuLP ILP solver
│   ├── cli.py                    # Interactive console interface
│   └── display.py                # rich-based output formatting
├── main.py                       # Entry point
└── requirements.txt
```

---

## Task Breakdown

### Task 1 - Project Scaffolding
Create the directory structure, `requirements.txt`, and empty `__init__.py`. Install dependencies.

**`requirements.txt`:**
```
pandas>=2.0
pulp>=2.7
rich>=13.0
```

Setup: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`

**Gotcha:** PuLP ships with the CBC solver bundled - no separate install needed.

---

### Task 2 - Data Models (`src/models.py`)

```python
@dataclass
class Player:
    id: int
    name: str
    ovr: int
    position: str           # primary position abbreviation
    alt_positions: list[str]  # from CSV "Alternative positions" column (comma-separated)
    nation: str
    league: str
    team: str
    age: int
    gender: str

    @property
    def all_positions(self) -> set[str]:
        return {self.position} | set(self.alt_positions)

    def can_play(self, position: str) -> bool:
        return position in self.all_positions


@dataclass
class Constraint:
    type: str  # 'min_team_ovr' | 'min_nation' | 'min_league' | 'min_club' | 'min_ovr_count'
    min_team_ovr: Optional[int] = None
    nation: Optional[str] = None
    min_nation_count: Optional[int] = None
    league: Optional[str] = None
    min_league_count: Optional[int] = None
    club: Optional[str] = None
    min_club_count: Optional[int] = None
    ovr_threshold: Optional[int] = None
    min_ovr_count: Optional[int] = None

    def describe(self) -> str: ...
    def to_dict(self) -> dict: ...
    @classmethod
    def from_dict(cls, data): ...


@dataclass
class SBCDefinition:
    name: str
    formation: str
    constraints: list[Constraint] = field(default_factory=list)

    def to_dict(self) -> dict: ...
    @classmethod
    def from_dict(cls, data): ...


@dataclass
class SquadSlot:
    slot_index: int
    position: str
    player: Player


@dataclass
class Squad:
    sbc_name: str
    formation: str
    slots: list[SquadSlot]  # exactly 11, sorted by slot_index

    @property
    def players(self) -> list[Player]: ...

    @property
    def team_rating(self) -> int: ...
```

**Gotchas:**
- Alt positions in CSV are **comma-separated** (e.g. `"LW, CAM, RM"`), not semicolons. Split on `","` and strip whitespace.
- Use `from __future__ import annotations` at the top of each src file for Python 3.9 forward-reference support.

---

### Task 3 - Formation Definitions (`src/formations.py`)

Define formations as ordered lists of 11 position abbreviations. Each list position corresponds to a slot index (slot 0 is always GK).

Formations to include: `4-3-3`, `4-4-2`, `4-2-3-1`, `4-5-1`, `3-5-2`, `5-3-2`, `4-1-2-1-2`, `5-2-2-1`, `4-3-2-1`.

Example:
```python
FORMATIONS: dict[str, list[str]] = {
    '4-3-3':   ['GK', 'RB', 'CB', 'CB', 'LB', 'CM', 'CM', 'CM', 'RW', 'ST', 'LW'],
    '4-4-2':   ['GK', 'RB', 'CB', 'CB', 'LB', 'RM', 'CM', 'CM', 'LM', 'ST', 'ST'],
    ...
}
```

**Gotcha:** Formations with duplicate positions (e.g. two CBs) are intentional - each is a distinct slot requiring a different player.

---

### Task 4 - Data Loader (`src/data_loader.py`)

Load `data/all_players.csv` into `list[Player]`. Also handle SBC save/load from `sbcs/`.

Key details:
- Read CSV with `dtype=str` to prevent pandas silently converting integer columns to floats
- Parse alt positions by splitting on `","` and stripping whitespace; guard against empty strings
- Cache players in a module-level variable via `get_players()` - called once at startup
- SBC save: sanitize name to filename (lowercase, spaces→underscores), write JSON to `sbcs/`
- SBC load: read JSON from `sbcs/`, reconstruct via `SBCDefinition.from_dict()`
- `list_saved_sbcs()`: glob `sbcs/*.json` and return sorted stem names

---

### Task 5 - Team Rating Calculator (`src/rating_calculator.py`)

The EA FC team rating formula (not a simple average):

```python
def calculate_team_rating(ovr_values: list[int]) -> int:
    base = sum(ovr_values)          # sum of all 11 OVRs
    floor_avg = base // 11
    excess = sum(
        ovr - floor_avg
        for ovr in ovr_values
        if ovr > floor_avg
    )
    return (base + excess) // 11
```

Also provide `min_sum_for_rating(T) -> int` which returns `11 * T` - the conservative linear bound used by the ILP. This is proven correct: if `sum >= 11*T`, then `team_rating >= T`.

---

### Task 6 - ILP Solver (`src/solver.py`)

**Formulation:**
- Binary `x[i]` = 1 if player `i` selected (one per player)
- Binary `y[i][j]` = 1 if player `i` fills slot `j` (only created if `player.can_play(slot_pos)`)

**Constraints:**
1. `Σ x[i] = 11` (exactly 11 players)
2. `Σᵢ y[i][j] = 1` for each slot `j` (each slot filled by exactly one player)
3. `Σⱼ y[i][j] <= x[i]` for each player `i` (at most one slot per player, only if selected)
4. **Min team OVR:** `Σ ovr[i]*x[i] >= 11 * target` (conservative linear bound)
5. **Min nation:** `Σ x[i] for i where nation matches >= k`
6. **Min league:** `Σ x[i] for i where league matches >= k`
7. **Min club:** `Σ x[i] for i where team matches >= k`
8. **Min OVR count:** `Σ x[i] for i where ovr[i] >= threshold >= k` (no aux vars needed)

**No objective** (feasibility problem). PuLP/CBC stops at the first feasible solution.

Post-hoc verification: after solving, compute `calculate_team_rating()` on the chosen 11 and confirm it meets the target. (The linear bound guarantees this but verify for robustness.)

**Solver call:** `pulp.PULP_CBC_CMD(msg=0)` to suppress CBC output.

**Gotchas:**
- ~17,737 x-variables + sparse y-variables (~33K). CBC handles this well for feasibility.
- If a constraint references an unknown nation/league/club, the eligible list is empty and the problem is immediately infeasible. The CLI should validate names before calling the solver.
- Run the solver in a thread so the rich spinner can animate during the solve:
  ```python
  import threading
  result_holder = [None]
  t = threading.Thread(target=lambda: result_holder.__setitem__(0, solve_sbc(players, sbc)))
  t.start()
  with Progress(SpinnerColumn(), ...) as p:
      p.add_task("Solving...", total=None)
      t.join()
  ```

---

### Task 7 - Display Module (`src/display.py`)

Use `rich` to render:
- `display_squad(squad)`: table with columns Slot | Pos | Player | OVR | Nation | League | Club, plus a caption showing Team Rating and Avg OVR
- `display_sbc_definition(sbc)`: Panel showing formation and numbered constraint list
- `display_error / display_success / display_info`: coloured single-line messages

Use a single module-level `Console()` instance.

---

### Task 8 - CLI Module (`src/cli.py`)

**Main menu loop:**
```
1. Create new SBC
2. Load saved SBC
3. List saved SBCs
4. Quit
```

**Create SBC flow:**
1. Prompt for name
2. Pick formation from numbered list
3. Add constraint loop (repeat until "Done"):
   - Menu: Min team OVR / Min nation / Min league / Min club / Min OVR count / Done
   - For nation/league/club: validate input against the actual values in the player data; fuzzy-match on case-insensitive substring if exact match fails, show candidates and re-prompt
4. Optionally save to `sbcs/`
5. Optionally solve immediately

**Load SBC flow:**
1. Show numbered list of saved SBCs
2. Load and display definition
3. Sub-menu: Solve / Edit (add more constraints) / Delete / Back

**Nation/league/club validation helper:**
```python
def validate_against_set(value: str, valid_set: set[str], label: str) -> str:
    # Try exact match, then case-insensitive, then substring
    # Re-prompt with candidates on ambiguity
```

---

### Task 9 - Entry Point (`main.py`)

```python
from src.data_loader import get_players
from src.cli import main_menu

def main():
    console.print("SBC Builder - Loading player data...")
    players = get_players()
    console.print(f"Loaded {len(players)} players.")
    main_menu(players)
```

Load players once at startup before entering the menu, so there's no delay during interaction.

---

## Implementation Order

Dependencies flow left to right:

```
Task 1 (scaffold)
  -> Task 2 (models)
       -> Task 3 (formations)     \
       -> Task 4 (data_loader)     |-> Task 6 (solver)
       -> Task 5 (rating_calc)    /       \
                                           -> Task 7 (display)
                                           -> Task 8 (cli)
                                                  -> Task 9 (main.py)
```

Tasks 3, 4, and 5 can be written in parallel after Task 2. Tasks 7 and 8 can be written in parallel after Task 6.

---

## Verification

1. Install deps: `pip install -r requirements.txt` - should complete without errors
2. Run `python main.py` - should print "Loaded 17737 players."
3. Create an SBC with formation `4-3-3`, constraint "Min team OVR = 85", solve
4. Verify the returned squad has exactly 11 players, each filling a valid position slot, and `calculate_team_rating([p.ovr for p in squad.players]) >= 85`
5. Save the SBC, quit, re-run, load the saved SBC, verify all constraints are restored
6. Create an SBC with an impossible constraint (e.g., "15 players from England") - verify "No solution found" message

---

## Key Implementation Notes

- **Alt positions**: CSV uses commas not semicolons. Parse with `split(',')` not `split(';')`.
- **Gender filter**: Data has 16,161 male + 1,576 female players. No gender filter in v1 - include all.
- **Player IDs**: Use Python list index `i` from `enumerate(players)` as the ILP variable index. `Player.id` is for display only.
- **Infeasibility**: The conservative OVR bound (`sum >= 11*T`) is mathematically sound and will not cause false infeasibility for real SBCs. The post-hoc check is a safety net only.
