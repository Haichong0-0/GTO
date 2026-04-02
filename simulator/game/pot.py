"""Side pot calculation for multi-way all-ins."""

from __future__ import annotations

from dataclasses import dataclass


@dataclass
class SidePot:
    amount: int
    eligible_seats: set[int]


def calculate_side_pots(
    investments: list[tuple[int, int, bool]]
) -> list[SidePot]:
    """Calculate side pots from player investments.

    Args:
        investments: list of (seat, total_invested, is_in_hand).
                     is_in_hand is False for folded players.

    Returns:
        List of SidePots ordered from main pot to smallest side pot.
    """
    # Only non-zero investments matter
    entries = [(seat, inv, in_hand) for seat, inv, in_hand in investments if inv > 0]
    if not entries:
        return []

    # Get unique investment levels from non-folded players
    active_levels = sorted(set(inv for _, inv, in_hand in entries if in_hand))
    if not active_levels:
        # Everyone folded - shouldn't happen but handle gracefully
        total = sum(inv for _, inv, _ in entries)
        alive = [seat for seat, _, in_hand in entries if in_hand]
        return [SidePot(total, set(alive) if alive else {entries[0][0]})]

    pots: list[SidePot] = []
    prev_level = 0

    for level in active_levels:
        contribution_per_player = level - prev_level
        if contribution_per_player <= 0:
            continue

        pot_amount = 0
        eligible = set()

        for seat, inv, in_hand in entries:
            player_can_contribute = min(inv - prev_level, contribution_per_player)
            if player_can_contribute > 0:
                pot_amount += player_can_contribute
            if in_hand and inv >= level:
                eligible.add(seat)

        if pot_amount > 0 and eligible:
            pots.append(SidePot(pot_amount, eligible))

        prev_level = level

    # Any remaining chips from players who invested more than the highest all-in
    max_active = max(active_levels)
    remaining = 0
    eligible = set()
    for seat, inv, in_hand in entries:
        if inv > max_active:
            remaining += inv - max_active
        if in_hand and inv >= max_active:
            eligible.add(seat)

    if remaining > 0 and eligible:
        if pots and pots[-1].eligible_seats == eligible:
            pots[-1].amount += remaining
        else:
            pots.append(SidePot(remaining, eligible))

    return pots
