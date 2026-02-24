from __future__ import annotations

import threading

from rich.progress import Progress, SpinnerColumn, TextColumn

from src.models import Player, Constraint, SBCDefinition
from src.formations import list_formations
from src.data_loader import save_sbc, load_sbc, delete_sbc, list_saved_sbcs
from src.solver import solve_sbc
from src.display import console, display_squad, display_sbc_definition, display_error, display_success, display_info


# ---------------------------------------------------------------------------
# Validation helpers
# ---------------------------------------------------------------------------

def _unique_values(players: list[Player], attr: str) -> set[str]:
    return {getattr(p, attr) for p in players}


def validate_against_set(value: str, valid_set: set[str], label: str) -> str | None:
    """Return matched value or None if not found. Prints candidates on partial match."""
    # Exact match
    if value in valid_set:
        return value
    # Case-insensitive exact
    lower_map = {v.lower(): v for v in valid_set}
    if value.lower() in lower_map:
        return lower_map[value.lower()]
    # Substring match
    candidates = [v for v in valid_set if value.lower() in v.lower()]
    if len(candidates) == 1:
        return candidates[0]
    if candidates:
        display_info(f"No exact match for '{value}'. Did you mean one of these {label}s?")
        for c in sorted(candidates)[:10]:
            console.print(f"  - {c}")
        if len(candidates) > 10:
            display_info(f"  ...and {len(candidates) - 10} more.")
    else:
        display_error(f"No {label} matching '{value}' found in player data.")
    return None


# ---------------------------------------------------------------------------
# Input helpers
# ---------------------------------------------------------------------------

def _prompt(msg: str) -> str:
    return console.input(f"[bold cyan]{msg}[/bold cyan] ").strip()


def _pick_from_list(label: str, options: list[str]) -> str:
    for i, opt in enumerate(options, 1):
        console.print(f"  {i}. {opt}")
    while True:
        raw = _prompt(f"Enter number (1-{len(options)}):")
        if raw.isdigit() and 1 <= int(raw) <= len(options):
            return options[int(raw) - 1]
        display_error(f"Please enter a number between 1 and {len(options)}.")


def _prompt_int(msg: str, min_val: int = 1, max_val: int = 99999) -> int:
    while True:
        raw = _prompt(msg)
        if raw.isdigit() and min_val <= int(raw) <= max_val:
            return int(raw)
        display_error(f"Please enter a number between {min_val} and {max_val}.")


# ---------------------------------------------------------------------------
# Constraint builder
# ---------------------------------------------------------------------------

def _add_constraints(sbc: SBCDefinition, players: list[Player]) -> None:
    nations = _unique_values(players, 'nation')
    leagues = _unique_values(players, 'league')
    clubs = _unique_values(players, 'team')

    constraint_types = [
        'Min team OVR',
        'Min players from a nation',
        'Min players from a league',
        'Min players from a club',
        'Min players with OVR >= threshold',
        'Done',
    ]

    while True:
        console.print("\n[bold]Add constraint:[/bold]")
        choice = _pick_from_list("Type", constraint_types)

        if choice == 'Done':
            break

        if choice == 'Min team OVR':
            target = _prompt_int("Target team OVR:", min_val=1, max_val=99)
            sbc.constraints.append(Constraint(type='min_team_ovr', min_team_ovr=target))
            display_success(f"Added: Min team OVR {target}")

        elif choice == 'Min players from a nation':
            while True:
                raw = _prompt("Nation name:")
                matched = validate_against_set(raw, nations, 'nation')
                if matched:
                    break
            count = _prompt_int(f"Min players from {matched}:", min_val=1, max_val=11)
            sbc.constraints.append(Constraint(type='min_nation', nation=matched, min_nation_count=count))
            display_success(f"Added: Min {count} players from {matched}")

        elif choice == 'Min players from a league':
            while True:
                raw = _prompt("League name:")
                matched = validate_against_set(raw, leagues, 'league')
                if matched:
                    break
            count = _prompt_int(f"Min players from {matched}:", min_val=1, max_val=11)
            sbc.constraints.append(Constraint(type='min_league', league=matched, min_league_count=count))
            display_success(f"Added: Min {count} players from {matched}")

        elif choice == 'Min players from a club':
            while True:
                raw = _prompt("Club name:")
                matched = validate_against_set(raw, clubs, 'club')
                if matched:
                    break
            count = _prompt_int(f"Min players from {matched}:", min_val=1, max_val=11)
            sbc.constraints.append(Constraint(type='min_club', club=matched, min_club_count=count))
            display_success(f"Added: Min {count} players from {matched}")

        elif choice == 'Min players with OVR >= threshold':
            threshold = _prompt_int("OVR threshold:", min_val=1, max_val=99)
            count = _prompt_int(f"Min players with OVR >= {threshold}:", min_val=1, max_val=11)
            sbc.constraints.append(Constraint(type='min_ovr_count', ovr_threshold=threshold, min_ovr_count=count))
            display_success(f"Added: Min {count} players with OVR >= {threshold}")


# ---------------------------------------------------------------------------
# Solve with spinner
# ---------------------------------------------------------------------------

def _solve_with_spinner(players: list[Player], sbc: SBCDefinition):
    result_holder = [None]

    def _run():
        result_holder[0] = solve_sbc(players, sbc)

    t = threading.Thread(target=_run)
    t.start()
    with Progress(SpinnerColumn(), TextColumn("[progress.description]{task.description}"), transient=True) as progress:
        progress.add_task("Solving...", total=None)
        t.join()

    return result_holder[0]


# ---------------------------------------------------------------------------
# Flows
# ---------------------------------------------------------------------------

def _create_sbc_flow(players: list[Player]) -> None:
    name = _prompt("SBC name:")
    if not name:
        display_error("Name cannot be empty.")
        return

    console.print("\n[bold]Select formation:[/bold]")
    formation = _pick_from_list("Formation", list_formations())

    sbc = SBCDefinition(name=name, formation=formation)
    _add_constraints(sbc, players)

    display_sbc_definition(sbc)

    save_choice = _prompt("Save this SBC? (y/n):").lower()
    if save_choice == 'y':
        path = save_sbc(sbc)
        display_success(f"Saved to {path}")

    solve_choice = _prompt("Solve now? (y/n):").lower()
    if solve_choice == 'y':
        squad = _solve_with_spinner(players, sbc)
        if squad:
            display_squad(squad)
        else:
            display_error("No solution found for this SBC.")


def _load_sbc_flow(players: list[Player]) -> None:
    saved = list_saved_sbcs()
    if not saved:
        display_info("No saved SBCs found.")
        return

    console.print("\n[bold]Saved SBCs:[/bold]")
    name = _pick_from_list("SBC", saved)
    sbc = load_sbc(name)
    display_sbc_definition(sbc)

    sub_options = ['Solve', 'Add constraints', 'Delete', 'Back']
    while True:
        console.print("\n[bold]Options:[/bold]")
        choice = _pick_from_list("Action", sub_options)

        if choice == 'Solve':
            squad = _solve_with_spinner(players, sbc)
            if squad:
                display_squad(squad)
            else:
                display_error("No solution found for this SBC.")

        elif choice == 'Add constraints':
            _add_constraints(sbc, players)
            display_sbc_definition(sbc)
            if _prompt("Save changes? (y/n):").lower() == 'y':
                save_sbc(sbc)
                display_success("Saved.")

        elif choice == 'Delete':
            confirm = _prompt(f"Delete '{name}'? (y/n):").lower()
            if confirm == 'y':
                delete_sbc(name)
                display_success(f"Deleted '{name}'.")
                return

        elif choice == 'Back':
            return


def _list_sbcs_flow() -> None:
    saved = list_saved_sbcs()
    if not saved:
        display_info("No saved SBCs.")
        return
    console.print("\n[bold]Saved SBCs:[/bold]")
    for name in saved:
        console.print(f"  - {name}")


# ---------------------------------------------------------------------------
# Main menu
# ---------------------------------------------------------------------------

def main_menu(players: list[Player]) -> None:
    menu_options = [
        'Create new SBC',
        'Load saved SBC',
        'List saved SBCs',
        'Quit',
    ]

    while True:
        console.print("\n[bold cyan]== SBC Builder ==[/bold cyan]")
        choice = _pick_from_list("Menu", menu_options)

        if choice == 'Create new SBC':
            _create_sbc_flow(players)
        elif choice == 'Load saved SBC':
            _load_sbc_flow(players)
        elif choice == 'List saved SBCs':
            _list_sbcs_flow()
        elif choice == 'Quit':
            display_info("Goodbye.")
            break
