"""Pygame GUI components for the poker simulator.

Modules:
    app           - Main Pygame loop, state machine, event handling
    renderer      - Top-level draw orchestrator
    layout        - Dynamic seat/element positioning for N players
    table_view    - Green felt table, dealer button, blind chips
    card_view     - Programmatic card rendering (no image assets)
    player_view   - Player seats (name, chips, cards, status)
    action_panel  - Human input: Fold/Check/Call/Raise buttons + bet slider
    gto_panel     - Toggleable GTO overlay (EHS, buckets, action probabilities)
    hud           - Community cards, pot display, street indicator
    colors        - Color constants for all GUI elements
"""
