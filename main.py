from src.display import console
from src.data_loader import get_players
from src.cli import main_menu


def main():
    console.print("[bold cyan]SBC Builder[/bold cyan] - Loading player data...")
    players = get_players()
    console.print(f"Loaded [bold]{len(players)}[/bold] players.")
    main_menu(players)


if __name__ == '__main__':
    main()
