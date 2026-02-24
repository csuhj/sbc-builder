from __future__ import annotations

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

from src.models import Squad, SBCDefinition

console = Console()


def display_squad(squad: Squad) -> None:
    table = Table(title=f"Squad: {squad.sbc_name}  |  Formation: {squad.formation}")
    table.add_column("Slot", justify="right", style="dim")
    table.add_column("Pos", style="cyan bold")
    table.add_column("Player", style="white")
    table.add_column("OVR", justify="right", style="yellow bold")
    table.add_column("Nation", style="green")
    table.add_column("League", style="blue")
    table.add_column("Club", style="magenta")

    for slot in sorted(squad.slots, key=lambda s: s.slot_index):
        p = slot.player
        table.add_row(
            str(slot.slot_index + 1),
            slot.position,
            p.name,
            str(p.ovr),
            p.nation,
            p.league,
            p.team,
        )

    avg_ovr = sum(p.ovr for p in squad.players) / 11
    table.caption = f"Team Rating: {squad.team_rating}  |  Avg OVR: {avg_ovr:.1f}"
    console.print(table)


def display_sbc_definition(sbc: SBCDefinition) -> None:
    lines = [f"[bold]Formation:[/bold] {sbc.formation}", ""]
    if sbc.constraints:
        lines.append("[bold]Constraints:[/bold]")
        for i, c in enumerate(sbc.constraints, 1):
            lines.append(f"  {i}. {c.describe()}")
    else:
        lines.append("[dim]No constraints defined.[/dim]")
    console.print(Panel("\n".join(lines), title=f"[bold]{sbc.name}[/bold]", expand=False))


def display_error(msg: str) -> None:
    console.print(f"[bold red]Error:[/bold red] {msg}")


def display_success(msg: str) -> None:
    console.print(f"[bold green]✓[/bold green] {msg}")


def display_info(msg: str) -> None:
    console.print(f"[dim]{msg}[/dim]")
