"""Entry point for the poker simulator."""

import sys
import os

# Add project root to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import click


def _find_strategy_file(explicit_path: str | None) -> str | None:
    """Find a strategy file from explicit path, env var, or common locations."""
    # 1. Explicit CLI path
    if explicit_path:
        if os.path.isfile(explicit_path):
            return explicit_path
        click.echo(f"Warning: Strategy file not found: {explicit_path}")
        return None

    # 2. Environment variable
    env_path = os.environ.get("GTO_STRATEGY_PATH")
    if env_path and os.path.isfile(env_path):
        click.echo(f"Using strategy from GTO_STRATEGY_PATH: {env_path}")
        return env_path

    # 3. Common locations (auto-detect)
    project_root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    candidates = [
        os.path.join(project_root, "checkpoints", "final_strategy.pkl"),
        os.path.join(project_root, "checkpoints", "final_strategy.json"),
    ]
    # Also scan checkpoints/ for any .pkl files
    ckpt_dir = os.path.join(project_root, "checkpoints")
    if os.path.isdir(ckpt_dir):
        for fname in sorted(os.listdir(ckpt_dir), reverse=True):
            if fname.endswith(".pkl"):
                candidates.append(os.path.join(ckpt_dir, fname))

    for path in candidates:
        if os.path.isfile(path):
            click.echo(f"Auto-detected strategy file: {path}")
            return path

    return None


@click.group(invoke_without_command=True)
@click.pass_context
@click.option("--players", "-p", default=6, help="Number of players (2-9)")
@click.option("--chips", "-c", default=1000, help="Starting chips per player")
@click.option("--sb", default=1, help="Small blind")
@click.option("--bb", default=2, help="Big blind")
@click.option("--strategy", "-s", default=None, help="Path to trained GTO strategy (.pkl)")
@click.option(
    "--ai", "-a", multiple=True,
    help="AI strategy for each seat (tag, lag, calling_station, random, gto). Repeatable."
)
@click.option(
    "--player-chips", default=None,
    help="Comma-separated starting chips per player, e.g. '1000,500,2000'. "
         "Unspecified seats use the --chips default."
)
@click.option(
    "--seed", default=None, type=int,
    help="RNG seed for reproducible games. Omit for random each run."
)
def main(ctx, players, chips, sb, bb, strategy, ai, player_chips, seed):
    """Launch the GTO Poker Simulator.

    Controls:
        SPACE  - Start/next hand
        G      - Toggle GTO overlay panel
        Q      - Query current GTO analysis (prints to console)
        ESC    - Quit

    Examples:
        python simulator/main.py -p 4 -a tag -a lag -a random
        python simulator/main.py --strategy checkpoints/final_strategy.pkl
        python simulator/main.py --seed 42  (reproducible game)
        python simulator/main.py -p 4 --player-chips 1000,500,2000,800
    """
    # If a subcommand was invoked, don't run the GUI
    if ctx.invoked_subcommand is not None:
        return

    if players < 2 or players > 9:
        click.echo("Players must be between 2 and 9.")
        return

    ai_list = list(ai) if ai else None

    # Parse per-player chip amounts
    chips_list = None
    if player_chips:
        try:
            chips_list = [int(x.strip()) for x in player_chips.split(",")]
            if len(chips_list) > players:
                click.echo(f"Warning: {len(chips_list)} chip amounts given for {players} players. Extra values ignored.")
                chips_list = chips_list[:players]
            # Pad with default if fewer values given
            while len(chips_list) < players:
                chips_list.append(chips)
        except ValueError:
            click.echo("Invalid --player-chips format. Use comma-separated integers, e.g. '1000,500,2000'")
            return

    # Auto-detect strategy file
    strategy_path = _find_strategy_file(strategy)
    if strategy_path:
        click.echo(f"Strategy loaded: {strategy_path}")
    else:
        click.echo("No strategy file found. GTO overlay will show EHS only. GTO AI will fall back to TAG.")
        click.echo("Train one with: python run_solver.py train --iterations 10000")

    # Generate a random seed if not specified (makes each run unique)
    if seed is None:
        import time
        seed = int(time.time() * 1000) % (2**31)
        click.echo(f"Random seed: {seed} (use --seed {seed} to replay this exact game)")

    from simulator.gui.app import App
    app = App(
        num_players=players,
        starting_chips=chips,
        small_blind=sb,
        big_blind=bb,
        strategy_path=strategy_path,
        ai_strategies=ai_list,
        player_chips=chips_list,
        seed=seed,
    )
    app.run()


@main.command()
@click.argument("strategy_path")
@click.option("--hand", required=True, help="Hole cards, e.g. AhKd")
@click.option("--board", default="", help="Board cards, e.g. Ts9h2c")
@click.option("--history", default="", help="Action history keys, comma-separated (f,c,C,A,b<N>)")
@click.option("--player", default=0, help="Player index (0=SB, 1=BB)")
@click.option("--top", default=0, help="Show only top N actions (0=all)")
def query(strategy_path, hand, board, history, player, top):
    """Query a trained strategy for a specific spot.

    Examples:
        python simulator/main.py query strategy.pkl --hand AhKd
        python simulator/main.py query strategy.pkl --hand KsQs --board Ts9h2c --history "b50,c"
    """
    if not os.path.isfile(strategy_path):
        click.echo(f"Strategy file not found: {strategy_path}")
        return

    from gto.core.card import parse_cards, int_to_str
    from gto.game.state import Street
    from gto.abstraction.card_abstraction import CardAbstraction
    from gto.abstraction.ehs import expected_hand_strength

    hole_cards = tuple(parse_cards(hand))
    board_cards = tuple(parse_cards(board)) if board else ()
    history_keys = tuple(h.strip() for h in history.split(",")) if history else ()

    # Determine street
    if len(board_cards) >= 5:
        street = Street.RIVER
    elif len(board_cards) >= 4:
        street = Street.TURN
    elif len(board_cards) >= 3:
        street = Street.FLOP
    else:
        street = Street.PREFLOP

    street_names = {Street.PREFLOP: "PREFLOP", Street.FLOP: "FLOP",
                    Street.TURN: "TURN", Street.RIVER: "RIVER"}

    # Compute EHS
    ehs = expected_hand_strength(hole_cards, board_cards, n_samples=500)

    # Card abstraction bucket
    card_abs = CardAbstraction()
    bucket = card_abs.bucket(hole_cards, board_cards, street)

    # Hand class
    if len(board_cards) >= 3:
        from gto.core import hand_eval
        rank = hand_eval.evaluate(list(hole_cards), list(board_cards))
        hand_class = hand_eval.rank_to_string(rank)
    else:
        hand_class = "Preflop"

    # Strategy lookup
    from gto.strategy.lookup import StrategyLookup
    lookup = StrategyLookup(strategy_path)
    strategy = lookup.get_strategy(hole_cards, board_cards, history_keys, player)

    # Display
    hand_str = " ".join(int_to_str(c) for c in hole_cards)
    board_str = " ".join(int_to_str(c) for c in board_cards) if board_cards else "(none)"

    click.echo("")
    click.echo("=" * 50)
    click.echo("  GTO STRATEGY QUERY")
    click.echo("=" * 50)
    click.echo(f"  Hand      : {hand_str}")
    click.echo(f"  Board     : {board_str}")
    click.echo(f"  Street    : {street_names[street]}")
    click.echo(f"  Player    : {'SB (0)' if player == 0 else 'BB (1)'}")
    if history_keys:
        click.echo(f"  History   : {' -> '.join(history_keys)}")
    click.echo(f"  EHS       : {ehs:.1%}")
    click.echo(f"  Bucket    : {bucket}")
    click.echo(f"  Hand Class: {hand_class}")
    click.echo("-" * 50)

    if not strategy:
        click.echo("  No strategy found for this spot.")
        click.echo("  (The action history may not exist in the trained model)")
    else:
        # Map action indices to labels
        action_labels = {0: "FOLD", 1: "CHECK/CALL"}
        for i in range(2, max(strategy.keys()) + 1):
            action_labels[i] = f"BET/RAISE #{i - 1}"

        sorted_actions = sorted(strategy.items(), key=lambda x: x[1], reverse=True)
        if top > 0:
            sorted_actions = sorted_actions[:top]

        click.echo("  Action Probabilities:")
        click.echo("")
        for idx, prob in sorted_actions:
            label = action_labels.get(idx, f"ACTION {idx}")
            bar = "\u2588" * int(prob * 30)
            click.echo(f"    {label:<16s} {prob:6.1%}  {bar}")

        # Best action
        best_idx = max(strategy, key=strategy.get)
        best_label = action_labels.get(best_idx, f"ACTION {best_idx}")
        click.echo("")
        click.echo(f"  Recommended: {best_label} ({strategy[best_idx]:.1%})")

    click.echo("=" * 50)
    click.echo("")


if __name__ == "__main__":
    main()
