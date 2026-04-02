"""AI opponent strategies for the poker simulator.

All strategies inherit from BaseStrategy and implement choose_action().

Available strategies:
    tag_strategy       - Tight-Aggressive (top 10% raise, EHS-based postflop)
    lag_strategy       - Loose-Aggressive (top 25% raise, frequent bluffs)
    calling_station    - Calls almost everything, rarely raises
    random_strategy    - Uniform random action selection
    gto_strategy       - Trained CFR+ strategy (falls back to TAG)

Supporting modules:
    base_strategy      - Abstract base class with helper methods
    hand_ranges        - 169 preflop hand rankings and percentile lookup
"""
