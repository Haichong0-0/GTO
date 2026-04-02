"""CLI entry point for GTO poker engine."""

import click


@click.group()
def cli():
    """GTO Poker Engine - CFR+ Solver for No-Limit Hold'em."""
    pass


@cli.command()
@click.option("--iterations", "-n", default=10000, help="Number of CFR+ iterations")
@click.option("--stacks", default=200, help="Starting stack size in chips (both players)")
@click.option("--sb", default=1, help="Small blind size")
@click.option("--bb", default=2, help="Big blind size")
@click.option("--bet-sizes", default="0.5,1.0", help="Pot fraction bet sizes (comma-separated)")
@click.option("--raise-sizes", default="1.0", help="Pot fraction raise sizes (comma-separated)")
@click.option("--postflop-buckets", default=50, help="Number of postflop card buckets")
@click.option("--ehs-samples", default=300, help="Monte Carlo samples for EHS calculation")
@click.option("--checkpoint-dir", default="checkpoints", help="Directory for checkpoints")
@click.option("--checkpoint-every", default=5000, help="Checkpoint interval")
@click.option("--log-every", default=1000, help="Logging interval")
@click.option("--seed", default=42, help="Random seed")
def train(iterations, stacks, sb, bb, bet_sizes, raise_sizes, postflop_buckets,
          ehs_samples, checkpoint_dir, checkpoint_every, log_every, seed):
    """Run CFR+ training on heads-up NLHE."""
    from gto.abstraction.card_abstraction import CardAbstraction
    from gto.abstraction.action_abstraction import ActionAbstraction
    from gto.solver.trainer import NLHETrainer

    bet_fracs = [float(x) for x in bet_sizes.split(",")]
    raise_fracs = [float(x) for x in raise_sizes.split(",")]

    card_abs = CardAbstraction(
        postflop_buckets=postflop_buckets,
        ehs_samples=ehs_samples,
        seed=seed,
    )
    action_abs = ActionAbstraction(
        bet_sizes=bet_fracs,
        raise_sizes=raise_fracs,
    )

    trainer = NLHETrainer(
        stacks=(stacks, stacks),
        blinds=(sb, bb),
        card_abstraction=card_abs,
        action_abstraction=action_abs,
        seed=seed,
    )

    trainer.train(
        n_iterations=iterations,
        checkpoint_every=checkpoint_every,
        checkpoint_dir=checkpoint_dir,
        log_every=log_every,
    )

    # Save final strategy
    from gto.strategy.export import save_strategy
    save_strategy(trainer.store, f"{checkpoint_dir}/final_strategy.pkl")
    print(f"\nFinal strategy saved to {checkpoint_dir}/final_strategy.pkl")


@cli.command()
@click.argument("strategy_path")
@click.option("--hand", required=True, help="Hole cards, e.g. AhKd")
@click.option("--board", default="", help="Board cards, e.g. Ts9h2c")
@click.option("--history", default="", help="Action history keys, comma-separated")
@click.option("--player", default=0, help="Player index (0=SB, 1=BB)")
def query(strategy_path, hand, board, history, player):
    """Query a trained strategy for a specific spot."""
    from gto.core.card import parse_cards
    from gto.strategy.lookup import StrategyLookup

    hole_cards = tuple(parse_cards(hand))
    board_cards = tuple(parse_cards(board)) if board else ()
    history_keys = tuple(history.split(",")) if history else ()

    lookup = StrategyLookup(strategy_path)
    strategy = lookup.get_strategy(hole_cards, board_cards, history_keys, player)

    if not strategy:
        print("No strategy found for this spot.")
        return

    print(f"\nStrategy for {hand} on {board or 'preflop'} (Player {player}):")
    print("-" * 40)
    for action_idx, prob in sorted(strategy.items()):
        bar = "#" * int(prob * 40)
        print(f"  Action {action_idx}: {prob:6.1%}  {bar}")


if __name__ == "__main__":
    cli()
