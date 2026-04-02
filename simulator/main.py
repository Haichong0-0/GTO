"""Entry point for the poker simulator."""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import click


@click.command()
@click.option("--players", "-p", default=6, help="Number of players (2-9)")
@click.option("--chips", "-c", default=1000, help="Starting chips per player")
@click.option("--sb", default=1, help="Small blind")
@click.option("--bb", default=2, help="Big blind")
@click.option("--strategy", "-s", default=None, help="Path to trained GTO strategy (.pkl)")
@click.option(
    "--ai", "-a", multiple=True,
    help="AI strategy for each seat (tag, lag, calling_station, random, gto). Repeatable."
)
def main(players, chips, sb, bb, strategy, ai):
    """Launch the GTO Poker Simulator.

    Controls:
        SPACE  - Start/next hand
        G      - Toggle GTO overlay panel
        ESC    - Quit

    Example:
        python simulator/main.py -p 4 -a tag -a lag -a random
    """
    if players < 2 or players > 9:
        click.echo("Players must be between 2 and 9.")
        return

    ai_list = list(ai) if ai else None

    from simulator.gui.app import App
    app = App(
        num_players=players,
        starting_chips=chips,
        small_blind=sb,
        big_blind=bb,
        strategy_path=strategy,
        ai_strategies=ai_list,
    )
    app.run()


if __name__ == "__main__":
    main()
