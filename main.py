#!/usr/bin/env python3
"""
Blood Moon Werewolf - Terminal Game
AI Werewolf game with 10 AI players + 1 human player
"""
import sys
import asyncio
import logging
from pathlib import Path
from typing import Optional

# Add project root to path
project_root = Path(__file__).parent
sys.path.insert(0, str(project_root))

from rich.console import Console
from rich.panel import Panel
from rich.table import Table
from rich.text import Text
from rich.align import Align

from config.settings import get_settings
from core.game_engine import GameEngine
from save.save_manager import SaveManager
from replay.replay_engine import ReplayEngine
from replay.analyzer import GameAnalyzer


# Configure logging
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s',
    handlers=[
        logging.FileHandler(project_root / 'game.log', encoding='utf-8'),
    ]
)
logger = logging.getLogger(__name__)


class MainMenu:
    """Main Menu"""

    def __init__(self):
        self.console = Console()
        self.save_manager = SaveManager()

    def show_logo(self) -> None:
        """Show game logo"""
        logo_text = """
[bold red]
  ____  _                 _   __  __
 | __ )| | ___   ___   __| | |  \/  | ___   ___  _ __
 |  _ \| |/ _ \ / _ \ / _` | | |\/| |/ _ \ / _ \| '_ \
 | |_) | | (_) | (_) | (_| | | |  | | (_) | (_) | | | |
 |____/|_|\___/ \___/ \__,_| |_|  |_|\___/ \___/|_| |_|

 __        __                            _  __
 \ \      / /__ _ __ _____      _____| |/ _|
  \ \ /\ / / _ \ '__/ _ \ \ /\ / / _ \ | |_
   \ V  V /  __/ | |  __/\ V  V / (_) | |  _|
    \_/\_/ \___|_|  \___| \_/\_/ \___/|_|_|
[/bold red]
"""
        self.console.print(logo_text)
        self.console.print(Align.center(
            Text("Blood Moon Werewolf - AI Terminal Edition v1.0", style="bold yellow")
        ))
        self.console.print(Align.center(
            Text("11 Players Standard | 10 AI + 1 Human", style="dim")
        ))
        self.console.print()

    def show_menu(self) -> str:
        """Show main menu"""
        menu = """
[bold cyan]Game Menu[/bold cyan]

  [1] Start New Game
  [2] Load Save
  [3] Replay History
  [4] Settings
  [5] Help
  [0] Exit
"""
        self.console.print(Panel(menu, border_style="cyan"))

        while True:
            choice = input("\nSelect (0-5): ").strip()
            if choice in ['0', '1', '2', '3', '4', '5']:
                return choice
            self.console.print("[red]Invalid choice, please try again[/red]")

    def show_role_info(self) -> None:
        """Show role information"""
        table = Table(title="Role Guide", show_header=True, header_style="bold")
        table.add_column("Role", justify="center", width=10)
        table.add_column("Faction", justify="center", width=10)
        table.add_column("Count", justify="center", width=6)
        table.add_column("Ability", justify="left", width=40)

        table.add_row("Werewolf", "[red]Wolf[/red]", "3", "Kill one player each night")
        table.add_row("Seer", "[green]Good[/green]", "1", "Check one player's identity each night")
        table.add_row("Witch", "[green]Good[/green]", "1", "Has one save potion and one poison potion")
        table.add_row("Guard", "[green]Good[/green]", "1", "Protect one player each night")
        table.add_row("Hunter", "[green]Good[/green]", "1", "Can shoot one player when dying")
        table.add_row("Villager", "[green]Good[/green]", "4", "No special ability, vote wisely")

        self.console.print(table)

    def show_help(self) -> None:
        """Show help information"""
        self.console.clear()

        help_text = """
[bold]Game Rules[/bold]

Werewolf is a social deduction game where players are divided into werewolf and villager factions.

[bold cyan]Game Flow:[/bold cyan]
1. Night Phase: Guard -> Werewolves -> Witch -> Seer (in order)
2. Day Phase: Death announcement -> Last words -> Discussion -> Vote
3. Sheriff election on first day, sheriff has 1.5 vote weight

[bold cyan]Win Conditions:[/bold cyan]
- Villagers: Eliminate all werewolves
- Werewolves: Number of wolves >= number of villagers

[bold cyan]Controls:[/bold cyan]
- During night, select targets based on prompts
- During day, type your speech
- During vote, select player number to vote

[bold cyan]Special Rules:[/bold cyan]
- Witch can self-save on first night only
- Witch cannot use both potions in same night
- Guard cannot protect same player two nights in a row
- Hunter cannot shoot if poisoned
"""
        self.console.print(Panel(help_text, title="Game Help", border_style="cyan"))
        self.show_role_info()
        input("\nPress Enter to return...")

    def show_settings(self) -> None:
        """Show settings"""
        settings = get_settings()

        self.console.clear()
        self.console.print("[bold]Game Settings[/bold]\n")

        table = Table(show_header=True, header_style="bold")
        table.add_column("Setting", justify="left")
        table.add_column("Value", justify="right")

        table.add_row("Total Players", str(settings.game.total_players))
        table.add_row("Werewolf Count", str(settings.game.werewolf_count))
        table.add_row("Seer Count", str(settings.game.seer_count))
        table.add_row("Witch Count", str(settings.game.witch_count))
        table.add_row("Guard Count", str(settings.game.guard_count))
        table.add_row("Hunter Count", str(settings.game.hunter_count))
        table.add_row("Villager Count", str(settings.game.villager_count))
        table.add_row("Sheriff System", "Enabled" if settings.game.enable_sheriff else "Disabled")
        table.add_row("Sheriff Vote Weight", str(settings.game.sheriff_vote_weight))
        table.add_row("Animations", "Enabled" if settings.ui.enable_animations else "Disabled")

        self.console.print(table)
        self.console.print("\n[dim]Settings modification not yet supported[/dim]")
        input("\nPress Enter to return...")

    def show_saves(self) -> Optional[str]:
        """Show save list"""
        saves = self.save_manager.list_saves()

        if not saves:
            self.console.print("[yellow]No save files found[/yellow]")
            input("\nPress Enter to return...")
            return None

        self.console.print("[bold]Save Files[/bold]\n")

        table = Table(show_header=True, header_style="bold")
        table.add_column("No.", justify="center", width=6)
        table.add_column("Game ID", justify="left", width=12)
        table.add_column("Save Time", justify="left", width=20)
        table.add_column("Round", justify="center", width=6)

        for i, save in enumerate(saves, 1):
            table.add_row(
                str(i),
                save["game_id"],
                save["save_time"][:19] if save["save_time"] != "Unknown" else "Unknown",
                str(save["round_number"]),
            )

        self.console.print(table)

        choice = input("\nEnter number to load (0 to return): ").strip()
        if choice == '0' or not choice.isdigit():
            return None

        idx = int(choice) - 1
        if 0 <= idx < len(saves):
            return saves[idx]["filepath"]

        return None

    def show_replays(self) -> Optional[str]:
        """Show replay list"""
        replays = self.save_manager.list_replays()

        if not replays:
            self.console.print("[yellow]No replay files found[/yellow]")
            input("\nPress Enter to return...")
            return None

        self.console.print("[bold]Replay Files[/bold]\n")

        table = Table(show_header=True, header_style="bold")
        table.add_column("No.", justify="center", width=6)
        table.add_column("Game ID", justify="left", width=12)
        table.add_column("Start Time", justify="left", width=20)
        table.add_column("Winner", justify="center", width=10)

        for i, replay in enumerate(replays, 1):
            winner = "Wolves" if replay["winner"] == "werewolf_win" else "Villagers"
            table.add_row(
                str(i),
                replay["game_id"],
                replay["start_time"][:19] if replay["start_time"] != "Unknown" else "Unknown",
                winner,
            )

        self.console.print(table)

        choice = input("\nEnter number to view (0 to return): ").strip()
        if choice == '0' or not choice.isdigit():
            return None

        idx = int(choice) - 1
        if 0 <= idx < len(replays):
            return replays[idx]["filepath"]

        return None

    async def run_replay(self, filepath: str) -> None:
        """Run replay"""
        replay_engine = ReplayEngine(self.console)
        if not replay_engine.load_from_file(filepath):
            return

        # Analyze game
        analyzer = GameAnalyzer(self.console)
        analyzer.load_record(replay_engine.record)
        analyzer.analyze()

        # Interactive replay menu
        while True:
            self.console.clear()
            self.console.print("[bold]Replay Analysis[/bold]\n")
            self.console.print("1. View Game Info")
            self.console.print("2. View Player List")
            self.console.print("3. View Round Summary")
            self.console.print("4. View Player Timeline")
            self.console.print("5. Key Moments Analysis")
            self.console.print("6. Player Performance Ranking")
            self.console.print("7. Generate Report")
            self.console.print("0. Return to Main Menu")

            choice = input("\nSelect: ").strip()

            if choice == "1":
                replay_engine.show_game_info()
            elif choice == "2":
                replay_engine.show_players()
            elif choice == "3":
                round_num = input("Enter round number: ").strip()
                if round_num.isdigit():
                    replay_engine.show_round_summary(int(round_num))
            elif choice == "4":
                player_id = input("Enter player ID: ").strip()
                if player_id.isdigit():
                    replay_engine.show_player_timeline(int(player_id))
            elif choice == "5":
                analyzer.show_key_moments()
            elif choice == "6":
                analyzer.show_player_performances()
            elif choice == "7":
                report = analyzer.generate_report()
                self.console.print(report)
            elif choice == "0":
                break

            input("\nPress Enter to continue...")


async def main():
    """Main function"""
    menu = MainMenu()

    while True:
        menu.console.clear()
        menu.show_logo()
        choice = menu.show_menu()

        if choice == '0':
            menu.console.print("\n[bold yellow]Thanks for playing! Goodbye![/bold yellow]\n")
            break

        elif choice == '1':
            # Start new game
            try:
                engine = GameEngine()
                await engine.start_new_game()

                # Save replay after game ends
                menu.save_manager.save_replay(engine.game_record)

                input("\nPress Enter to return to main menu...")
            except KeyboardInterrupt:
                menu.console.print("\n[yellow]Game interrupted[/yellow]")
                input("\nPress Enter to return to main menu...")
            except Exception as e:
                logger.exception("Game error")
                menu.console.print(f"\n[red]Game error: {e}[/red]")
                input("\nPress Enter to return to main menu...")

        elif choice == '2':
            # Load save
            menu.console.clear()
            filepath = menu.show_saves()
            if filepath:
                try:
                    engine = menu.save_manager.load_game(filepath)
                    if engine:
                        menu.console.print("[yellow]Save loading feature in development...[/yellow]")
                        input("\nPress Enter to return to main menu...")
                except Exception as e:
                    menu.console.print(f"\n[red]Load failed: {e}[/red]")
                    input("\nPress Enter to return to main menu...")

        elif choice == '3':
            # Replay
            menu.console.clear()
            filepath = menu.show_replays()
            if filepath:
                try:
                    await menu.run_replay(filepath)
                except Exception as e:
                    menu.console.print(f"\n[red]Replay failed: {e}[/red]")
                    input("\nPress Enter to return to main menu...")

        elif choice == '4':
            # Settings
            menu.show_settings()

        elif choice == '5':
            # Help
            menu.show_help()


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\nGame exited")
    except EOFError:
        print("\n[Error] Cannot read user input.")
        print("Please run with one of the following methods:")
        print("  1. conda run --no-capture-output -n ai_werewolf python main.py")
        print("  2. conda activate ai_werewolf && python main.py")
    except Exception as e:
        print(f"\nProgram error: {e}")
        logger.exception("Program error")
