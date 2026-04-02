# GTO Poker Simulator - Complete Documentation

## Overview

The GTO Poker Simulator is a fully interactive, multi-player (2-9 players) No-Limit Hold'em poker simulator built with Pygame. It supports a human player seated at position 0 alongside configurable AI opponents, each using distinct playing strategies. A toggleable GTO (Game Theory Optimal) overlay panel provides real-time hand analysis, including Expected Hand Strength (EHS), card abstraction buckets, and trained strategy action probabilities.

The simulator integrates directly with the GTO engine's CFR+ trained strategies, allowing players to study optimal play and compare their decisions against the solver's recommendations.

---

## Table of Contents

1. [Quick Start](#quick-start)
2. [Installation](#installation)
3. [CLI Reference](#cli-reference)
4. [In-Game Controls](#in-game-controls)
5. [Architecture](#architecture)
6. [Game Logic](#game-logic)
7. [AI Strategies](#ai-strategies)
8. [GTO Engine Integration](#gto-engine-integration)
9. [GUI Components](#gui-components)
10. [Strategy Interaction](#strategy-interaction)
11. [Configuration](#configuration)
12. [File Reference](#file-reference)

---

## Quick Start

```bash
# Basic 6-player game
python simulator/main.py

# 4 players with specific AI strategies
python simulator/main.py -p 4 -a tag -a lag -a random

# Load a trained GTO strategy for overlay + AI
python simulator/main.py --strategy checkpoints/final_strategy.pkl

# Custom chips per player
python simulator/main.py -p 4 --player-chips 1000,500,2000,800

# Custom blinds
python simulator/main.py --sb 5 --bb 10 --chips 5000

# Query a specific spot in the strategy
python simulator/main.py query checkpoints/final_strategy.pkl --hand AhKd --board Ts9h2c

# Full example: 6 players, mixed AI, custom blinds, GTO strategy
python simulator/main.py -p 6 -a gto -a tag -a lag -a calling_station -a random \
    --strategy checkpoints/final_strategy.pkl --sb 5 --bb 10 --chips 2000
```

---

## Installation

### Prerequisites
- Python 3.10+
- The GTO engine (`gto/` package) in the project root

### Install Dependencies
```bash
# Core dependencies
pip install numpy click treys tqdm

# Simulator GUI
pip install pygame-ce

# Or install everything via pyproject.toml
pip install -e ".[simulator]"
```

### Training a Strategy (Optional)
The simulator works without a trained strategy (GTO overlay shows EHS only), but for full GTO analysis:

```bash
# Train for 10,000 iterations (~1.7 hours)
python run_solver.py train --iterations 10000

# Quick test strategy (1,000 iterations, ~10 minutes)
python run_solver.py train --iterations 1000

# Strategy saved to: checkpoints/final_strategy.pkl
```

---

## CLI Reference

### `python simulator/main.py` - Launch Simulator

| Option | Short | Default | Description |
|---|---|---|---|
| `--players` | `-p` | `6` | Number of players (2-9) |
| `--chips` | `-c` | `1000` | Default starting chips per player |
| `--sb` | | `1` | Small blind amount |
| `--bb` | | `2` | Big blind amount |
| `--strategy` | `-s` | `None` | Path to trained GTO strategy file (`.pkl` or `.json`) |
| `--ai` | `-a` | auto | AI strategy per seat (repeatable). Options: `tag`, `lag`, `calling_station`, `random`, `gto` |
| `--player-chips` | | `None` | Comma-separated starting chips per player, e.g. `1000,500,2000` |
| `--seed` | | random | RNG seed for reproducibility. Omit for unique random games each run |

#### AI Strategy Assignment
AI strategies are assigned to seats 1 through N-1 (seat 0 is always the human). If fewer `--ai` flags are given than AI seats, the remaining seats cycle through defaults: `tag`, `lag`, `calling_station`, `random`, `tag`, `lag`, `random`, `calling_station`.

```bash
# Seat 0: YOU (human)
# Seat 1: TAG     (specified)
# Seat 2: LAG     (specified)
# Seat 3: random  (default)
# Seat 4: tag     (default)
# Seat 5: lag     (default)
python simulator/main.py -p 6 -a tag -a lag
```

#### Per-Player Chips
```bash
# Seat 0 (YOU): $2000, Seat 1: $500, Seat 2: $1500, Seat 3: default ($1000)
python simulator/main.py -p 4 --player-chips 2000,500,1500 --chips 1000
```

### `python simulator/main.py query` - Query Strategy

Interactive strategy lookup from the command line:

```bash
python simulator/main.py query <strategy_path> --hand <cards> [--board <cards>] [--history <keys>] [--player <0|1>]
```

| Argument/Option | Required | Description |
|---|---|---|
| `strategy_path` | Yes | Path to `.pkl` or `.json` strategy file |
| `--hand` | Yes | Hole cards, e.g. `AhKd`, `TsTc` |
| `--board` | No | Board cards, e.g. `Ts9h2c`, `Ts9h2cJd` |
| `--history` | No | Action history keys, comma-separated, e.g. `c,b100,c` |
| `--player` | No | Player index: `0` (SB/first) or `1` (BB/second). Default: `0` |
| `--top` | No | Show top N actions only. Default: all |

#### Action History Keys
| Key | Meaning |
|---|---|
| `f` | Fold |
| `c` | Call |
| `C` | Check |
| `A` | All-in |
| `b<N>` | Bet/raise of amount N (e.g., `b100`, `b50`) |

#### Examples
```bash
# Preflop with pocket aces
python simulator/main.py query strategy.pkl --hand AhAd

# After a flop bet and call
python simulator/main.py query strategy.pkl --hand KsQs --board Ts9h2c --history "b50,c"

# As the big blind facing a raise
python simulator/main.py query strategy.pkl --hand 7h6h --history "b6" --player 1
```

---

## In-Game Controls

| Key | Action |
|---|---|
| `SPACE` | Start a new hand / Advance after showdown |
| `G` | Toggle GTO overlay panel |
| `Q` | Query mode: print current hand's GTO analysis to console |
| `ESC` | Quit the simulator |
| Mouse | Click buttons, drag bet slider |

### Action Panel (during your turn)
- **FOLD** - Surrender your hand
- **CHECK** / **CALL $X** - Check (no bet to call) or call the current bet
- **BET $X** / **RAISE $X** - Bet or raise; amount set by slider
- **Slider** - Drag to set bet/raise amount between minimum and all-in
- **Preset Buttons** - Quick bet sizing: 1/3 pot, 1/2 pot, 3/4 pot, Pot, 2x pot, All-In

---

## Architecture

### Directory Structure
```
simulator/
├── main.py                  # CLI entry point
├── game/                    # Core game logic
│   ├── player.py            # Player class + PlayerStatus enum
│   ├── pot.py               # Side pot calculation
│   ├── table_state.py       # Mutable multi-player game state
│   └── hand_manager.py      # Hand lifecycle orchestrator
├── ai/                      # AI opponent strategies
│   ├── base_strategy.py     # Abstract base class
│   ├── hand_ranges.py       # 169 preflop hand rankings
│   ├── gto_strategy.py      # Trained CFR+ strategy
│   ├── tag_strategy.py      # Tight-Aggressive
│   ├── lag_strategy.py      # Loose-Aggressive
│   ├── calling_station.py   # Calling Station
│   └── random_strategy.py   # Uniform Random
├── gui/                     # Pygame GUI rendering
│   ├── app.py               # Main loop + state machine
│   ├── renderer.py          # Top-level draw orchestrator
│   ├── layout.py            # Dynamic seat/element positioning
│   ├── table_view.py        # Felt, dealer button, blind chips
│   ├── card_view.py         # Programmatic card rendering
│   ├── player_view.py       # Player seats (name, chips, cards)
│   ├── action_panel.py      # Human input buttons + slider
│   ├── gto_panel.py         # GTO overlay panel
│   ├── hud.py               # Community cards, pot, street
│   └── colors.py            # Color constants
└── overlay/
    └── gto_advisor.py       # GTO engine bridge
```

### Design Decisions

1. **Mutable vs Immutable State**: The GTO solver uses an immutable `GameState` (frozen dataclass) for functional CFR+ traversals. The simulator uses a mutable `TableState` for real-time interactive play. Both share the engine's `Action`, `ActionType`, `Deck`, `Street`, and `hand_eval` modules.

2. **Card Rendering**: Cards are drawn programmatically using white rectangles with rank text and Unicode suit symbols (♣♦♥♠). No image assets are required.

3. **Seat Positioning**: Players are arranged on an ellipse using trigonometric calculations. The human player (seat 0) is always at the bottom center. Seats are distributed clockwise.

4. **AI Pacing**: AI actions have a 500ms delay between moves for readability. The human never waits — the game pauses during `WAITING_FOR_HUMAN` phase.

5. **Randomness**: By default, each run uses a time-based random seed, producing different shuffles and AI decisions every time. Use `--seed <N>` for reproducible games.

---

## Game Logic

### Player (`simulator/game/player.py`)

```python
class PlayerStatus(Enum):
    ACTIVE       # Can bet, raise, call, fold
    FOLDED       # Out of current hand
    ALL_IN       # All chips committed, no more decisions
    SITTING_OUT  # Not participating
    ELIMINATED   # No chips remaining, permanently out

class Player:
    seat: int              # Position at table (0-8)
    name: str              # Display name
    chips: int             # Current chip stack
    is_human: bool         # True for seat 0
    strategy_name: str     # AI strategy identifier
    hole_cards: list[int]  # Two cards (int encoding)
    bet_this_street: int   # Chips bet on current street
    total_invested: int    # Total chips invested this hand
    status: PlayerStatus
```

**Key Methods:**
- `reset_for_hand()` — Clears hole cards, resets bets. Sets ELIMINATED if chips == 0.
- `place_bet(amount)` → `int` — Deducts from chips (capped at stack), updates bets. Returns actual amount. Auto-sets ALL_IN if chips hit 0.
- `is_in_hand` — True if ACTIVE or ALL_IN
- `can_act` — True if ACTIVE only

### Table State (`simulator/game/table_state.py`)

The central game state manager. Handles dealing, blinds, betting, street transitions, and showdown.

```python
class TableState:
    players: list[Player]          # All players at table
    small_blind: int               # SB amount
    big_blind: int                 # BB amount
    deck: Deck                     # Card deck with RNG
    dealer_seat: int               # Current dealer position
    community_cards: list[int]     # 0-5 board cards
    pot: int                       # Total pot
    street: Street                 # PREFLOP/FLOP/TURN/RIVER
    current_actor_idx: int         # Seat index of current actor
    hand_over: bool                # True when hand is complete
    action_log: list               # History of (name, Action) pairs
    showdown_results: list | None  # (Player, rank, hand_name) tuples
    winners: list | None           # (Player, chips_won) tuples
```

**Key Methods:**
- `start_hand()` — Resets state, shuffles deck, deals 2 cards per active player, posts SB/BB, sets first actor (left of BB preflop)
- `legal_actions()` → `list[Action]` — Returns valid actions for current player:
  - Facing a bet: FOLD, CALL (capped at stack), RAISE (min raise), ALL_IN
  - No bet: CHECK, BET (min = BB), ALL_IN
- `apply_action(action)` — Applies action, updates pot/bets/status, auto-advances
- `rotate_dealer()` — Moves button to next non-eliminated player

**Street Transitions:**
After each betting round completes (all players have acted and bets are equal):
- PREFLOP → FLOP (deal 3 cards)
- FLOP → TURN (deal 1 card)
- TURN → RIVER (deal 1 card)
- RIVER → Showdown

If only one player remains (everyone else folded), the hand ends immediately.

If all remaining players are all-in (≤1 can act), streets run out automatically with no betting.

### Side Pots (`simulator/game/pot.py`)

Handles multi-way all-ins correctly:

```python
@dataclass
class SidePot:
    amount: int              # Chips in this pot
    eligible_seats: set[int] # Players who can win this pot

def calculate_side_pots(investments) -> list[SidePot]
```

**Example**: Three players all-in for 100, 300, 500:
- Main pot: 300 (100×3), eligible: all three
- Side pot 1: 400 (200×2), eligible: players 2 and 3
- Side pot 2: 200 (200×1), eligible: player 3 only

### Hand Manager (`simulator/game/hand_manager.py`)

Thin orchestrator that wraps `TableState`:
- `start_new_hand()` — Rotates dealer, calls `table.start_hand()`, increments hand counter
- `enough_players()` — True if ≥2 players have chips

### Showdown Evaluation

Uses the engine's `gto.core.hand_eval` module (wrapping the `treys` library):
- `evaluate(hole_cards, board)` → rank (lower = better)
- `rank_to_string(rank)` → "Full House", "Two Pair", etc.

Each side pot is awarded to the player(s) with the lowest rank among eligible players. Ties split the pot evenly (with remainder to earliest seat).

---

## AI Strategies

All strategies inherit from `BaseStrategy` and implement `choose_action(player, table, legal_actions) → Action`.

### Tight-Aggressive (TAG)

**Philosophy**: Play few hands, play them aggressively.

| Situation | Decision |
|---|---|
| **Preflop top 10%** | Raise 3× BB |
| **Preflop top 25%** | Call |
| **Preflop bottom 75%** | Fold (or check if free) |
| **Postflop EHS > 0.80** | Bet 66% pot |
| **Postflop EHS 0.50-0.80** | Check/Call |
| **Postflop EHS < 0.50** | Fold (or check if free) |

### Loose-Aggressive (LAG)

**Philosophy**: Play many hands aggressively with frequent bluffs.

| Situation | Decision |
|---|---|
| **Preflop top 25%** | Raise 3× BB |
| **Preflop top 40%** | Call |
| **Preflop bottom 60%** | Fold (or check if free) |
| **Postflop EHS > 0.60** | Bet 75-100% pot |
| **Postflop EHS 0.30-0.60** | Check/Call (15% bluff-raise) |
| **Postflop EHS < 0.30** | Bluff 30% (pot-sized), else fold |

### Calling Station

**Philosophy**: Call almost everything, rarely raise.

| Situation | Decision |
|---|---|
| **Preflop top 60%** | Call |
| **Preflop bottom 40%** | Fold (or check if free) |
| **Postflop EHS > 0.85** | Raise 50% pot |
| **Postflop EHS 0.25-0.85** | Call |
| **Postflop EHS < 0.25** | Check if free, call 40%, fold 60% |

### Random

**Philosophy**: Uniformly random action selection. Bet/raise amounts are also random within the legal range.

### GTO (Trained Strategy)

**Philosophy**: Play according to trained CFR+ Nash equilibrium strategy.

**Requires**: A trained strategy file (`.pkl`) loaded via `--strategy`.

**How it works**:
1. Computes the card abstraction bucket for the current hand + board
2. Builds an information set key: `(player=0, street, bucket, action_history)`
3. Looks up the average strategy in the trained InfoSetStore
4. Samples an action from the probability distribution

**Fallback**: If no strategy file is loaded, or the current spot isn't in the strategy, falls back to TAG.

### Hand Percentile System

Preflop decisions use `hand_percentile()` from `hand_ranges.py`, which maps any 2-card hand to a strength percentile:
- 0.00 = AA (strongest)
- 1.00 = 72o (weakest)

The 169 canonical hand classes are ordered by approximate preflop equity. Suited/offsuit and pair distinctions are preserved.

### EHS (Expected Hand Strength)

Postflop decisions use Monte Carlo EHS from `gto.abstraction.ehs`:
- Samples random opponent hands + remaining board cards
- Returns P(win) + 0.5×P(tie) ∈ [0.0, 1.0]
- AI strategies use 200 samples for speed; GTO overlay uses 300 for accuracy

---

## GTO Engine Integration

### Strategy File Format

The simulator reads strategy files produced by the GTO solver:

| Format | Extension | Contents | Size |
|---|---|---|---|
| Pickle | `.pkl` | Full `InfoSetStore` with regret/strategy sums | Larger, full fidelity |
| JSON | `.json` | Dict of string keys → probability arrays | Human-readable |

### Information Set Key Structure

```
key = (
    player_index,          # 0 or 1 (SB or BB in heads-up)
    street_value,          # 0=preflop, 1=flop, 2=turn, 3=river
    bucket,                # 0-168 preflop, 0-49 postflop
    action_history_keys    # Tuple of action key strings
)
```

### Strategy Lookup Flow

```
Human's Turn
    ↓
GTOAdvisor.analyze()
    ↓
expected_hand_strength(hole_cards, board)  →  EHS
CardAbstraction.bucket(hole_cards, board)  →  bucket
InfoSetStore.get_or_create(key)            →  InfoSetData
InfoSetData.average_strategy()             →  probability array
    ↓
GTOAnalysis dataclass
    ↓
GTOPanel renders: EHS bar, bucket, action probabilities, recommendation
```

### Card Abstraction

**Preflop**: Maps all 1,326 possible 2-card hands to 169 canonical classes:
- 13 pairs (AA through 22)
- 78 suited combos (AKs through 32s)
- 78 offsuit combos (AKo through 32o)

**Postflop**: Quantizes EHS into N buckets (default 50):
- `bucket = int(EHS × N)`, clamped to [0, N-1]

### Using the Strategy Without Training

The simulator works without a trained strategy file:
- The GTO overlay shows EHS and bucket information
- Action probabilities are labeled "No strategy file loaded"
- AI players using `gto` strategy fall back to TAG behavior

### Auto-Detection of Strategy Files

The simulator automatically searches for strategy files in common locations:
1. The path specified by `--strategy`
2. `checkpoints/final_strategy.pkl` (default training output)
3. `checkpoints/` directory (any `.pkl` file)

---

## GUI Components

### Window Layout (1280×800 default, resizable)

```
+----------------------------------------------------+-------------+
|                                                    |  GTO PANEL  |
|              [Player 3]    [Player 4]              |  (280px)    |
|         [P2]                      [P5]             |  Toggle: G  |
|                                                    |             |
|              [  Flop  Turn  River  ]               |  EHS: 67%   |
|                   Pot: $450                        |  Bucket: 34 |
|         [P1]                      [P6]             |             |
|              [Player 8]    [Player 7]              |  RAISE 58%  |
|                                                    |  CALL  32%  |
|            [YOU - Seat 0]                          |  FOLD  10%  |
|   [Fold] [Check/Call] [Bet/Raise] [====slider====] |             |
|   [1/3]  [1/2]  [3/4]  [Pot]  [2x]  [All-In]     |             |
+----------------------------------------------------+-------------+
```

### App State Machine (`simulator/gui/app.py`)

```
BETWEEN_HANDS ──(SPACE)──→ DEALING ──→ _advance_game()
                                            │
                         ┌──────────────────┤
                         ↓                  ↓
                  WAITING_FOR_HUMAN    AI_THINKING
                    (mouse click)      (500ms timer)
                         │                  │
                         └──────┬───────────┘
                                ↓
                         apply_action()
                                ↓
                         _advance_game()
                                │
                    ┌───────────┼───────────┐
                    ↓           ↓           ↓
              next player   next street   hand over
                                            │
                               ┌────────────┤
                               ↓            ↓
                          SHOWDOWN    BETWEEN_HANDS
                          (3s timer)
                               │
                               ↓
                         BETWEEN_HANDS
                               │
                               ↓
                          GAME_OVER (if <2 players with chips)
```

### Renderer (`simulator/gui/renderer.py`)

Draw order (back to front):
1. Background fill (dark gray)
2. Table felt (green ellipse with border)
3. Player seats (name, chips, status badge, hole cards)
4. Dealer button (yellow puck with "D", to the right of player box)
5. Blind chips (SB blue, BB orange, to the right of player box)
6. Community cards (centered on table)
7. Pot amount + street indicator
8. Action log (last 3 actions, top-left corner)
9. Winner/showdown message
10. Action panel (only during human's turn)
11. GTO panel (only when toggled on with G)

### Card Rendering (`simulator/gui/card_view.py`)

Cards are drawn programmatically:
- **Face up**: White rectangle with rounded corners, rank (top-left), suit symbol (center), small rank+suit (bottom-right)
- **Face down**: Blue rectangle with inner pattern
- **Suits**: ♣ (black), ♦ (red), ♥ (red), ♠ (black)
- **Dimensions**: 48×68 pixels (configurable)

### Layout System (`simulator/gui/layout.py`)

The `Layout` class computes all positions dynamically based on window size and player count:

- **Table ellipse**: Centered in the play area (excluding GTO panel width)
- **Seat positions**: Distributed on an ellipse, 115% of table radius, starting from bottom (seat 0)
- **Player cards**: Positioned above the player name/chips box
- **Dealer button**: To the right of the player box, slightly above center
- **Blind chips**: To the right of the player box, slightly below the dealer button
- **Community cards**: Centered horizontally on the table
- **Pot text**: Below community cards
- **Action panel**: Bottom strip, full width minus margins

### Player View (`simulator/gui/player_view.py`)

Each player seat shows:
- **Background box** (110×50px): Color-coded by status
  - Blue: Human player
  - Green: Current actor (gold border)
  - Dark gray: Other active players
  - Darker: Folded
- **Name**: Bold, white (muted if folded)
- **Chips**: Gold text, formatted with commas
- **Status badge**: "FOLD" (gray) or "ALL IN" (red)
- **Bet this street**: Shown below the box if > 0
- **Hole cards**: Two cards above the box. Face up for human, face down for AI (unless showdown)

### GTO Panel (`simulator/gui/gto_panel.py`)

Right-side overlay (280px wide) showing:
1. **Your Hand**: Card notation (e.g., "Ah Kd")
2. **Hand Class**: "Preflop", "One Pair", "Flush", etc.
3. **EHS**: Percentage with color bar (0-100%)
4. **Bucket**: Card abstraction bucket number
5. **Action Probabilities** (if strategy loaded):
   - Sorted by probability, descending
   - Bar chart for each action
   - Recommended action highlighted in gold
6. **Fallback message** if no strategy loaded

### Action Panel (`simulator/gui/action_panel.py`)

Bottom bar with:
- **Fold button** (red)
- **Check/Call button** (green), shows call amount
- **Bet/Raise button** (gold), shows current slider amount
- **Bet slider**: Drag to set amount from minimum to all-in
- **Preset buttons**: 1/3 pot, 1/2 pot, 3/4 pot, Pot, 2× pot, All-In

---

## Strategy Interaction

### In-Game Query (Q key)

Press `Q` during your turn to print the current GTO analysis to the console:

```
=== GTO Analysis ===
Hand: Ah Kd
Board: Ts 9h 2c
Street: FLOP
EHS: 0.4523 (45.2%)
Bucket: 22
Hand Class: High Card

Strategy (trained):
  check/call  : 58.3%  ████████████████████████
  fold        : 31.2%  ████████████
  bet/raise #1: 10.5%  ████

Recommended: CHECK/CALL
========================
```

### CLI Query Command

Query any spot without launching the GUI:

```bash
# What does the strategy say about AhKd on a Ts9h2c flop?
python simulator/main.py query checkpoints/final_strategy.pkl \
    --hand AhKd --board Ts9h2c

# Preflop strategy for pocket aces
python simulator/main.py query checkpoints/final_strategy.pkl --hand AhAd

# Facing a raise as big blind
python simulator/main.py query checkpoints/final_strategy.pkl \
    --hand 7h6h --history "b6" --player 1
```

### Strategy File Workflow

```
1. Train strategy:
   python run_solver.py train --iterations 10000
   → checkpoints/final_strategy.pkl

2. Launch simulator with strategy:
   python simulator/main.py --strategy checkpoints/final_strategy.pkl

3. Play hands and observe GTO overlay

4. Press Q to query specific spots during play

5. Use CLI query for offline analysis:
   python simulator/main.py query checkpoints/final_strategy.pkl --hand AhKd
```

---

## Configuration

### Environment Variables

| Variable | Default | Description |
|---|---|---|
| `GTO_STRATEGY_PATH` | None | Default strategy file path (overridden by `--strategy`) |

### Blind Structure

Blinds are fixed throughout the session (no blind increases). Set via `--sb` and `--bb`:

```bash
# Micro stakes
python simulator/main.py --sb 1 --bb 2 --chips 200

# Cash game style
python simulator/main.py --sb 5 --bb 10 --chips 1000

# Deep stacked
python simulator/main.py --sb 1 --bb 2 --chips 5000
```

### Randomness & Reproducibility

**Default behavior**: Each run produces different shuffles and AI decisions using a time-based random seed. This means:
- The deck shuffles differently each hand
- AI strategies with random elements (LAG bluffs, Random strategy) make different choices
- EHS Monte Carlo sampling varies

**Reproducible runs**: Use `--seed <N>` for identical game sequences:
```bash
# These two runs will be identical
python simulator/main.py --seed 12345
python simulator/main.py --seed 12345
```

The seed propagates to:
- `Deck` (card shuffling)
- All AI strategy RNGs
- EHS Monte Carlo sampling in AI strategies

---

## File Reference

### `simulator/main.py`
CLI entry point using Click. Parses command-line arguments, creates the `App` instance, and runs the game loop. Also contains the `query` subcommand for offline strategy lookup.

### `simulator/game/player.py`
`Player` class (mutable) and `PlayerStatus` enum. Tracks chips, bets, hole cards, and status per player.

### `simulator/game/pot.py`
`calculate_side_pots()` function. Takes player investment data and returns correctly split `SidePot` objects for multi-way all-in scenarios.

### `simulator/game/table_state.py`
`TableState` — the core game state. Manages dealing, blind posting, legal action computation, action application, street transitions, and showdown evaluation.

### `simulator/game/hand_manager.py`
`HandManager` — thin orchestrator. Handles dealer rotation, hand counting, and player elimination checks.

### `simulator/ai/base_strategy.py`
`BaseStrategy` abstract base class. Defines the `choose_action()` interface and helper methods (`_find_action`, `_make_bet`).

### `simulator/ai/hand_ranges.py`
169 preflop hand rankings and `hand_percentile()` function. Maps any 2-card hand to a strength percentile (0.0 = AA, 1.0 = 72o).

### `simulator/ai/tag_strategy.py`
Tight-Aggressive strategy. Top 10% raise, top 25% call preflop. EHS-based postflop decisions.

### `simulator/ai/lag_strategy.py`
Loose-Aggressive strategy. Top 25% raise, top 40% call preflop. Frequent bluffs postflop (30% bluff with weak hands, 15% bluff-raise with medium).

### `simulator/ai/calling_station.py`
Calling Station strategy. Top 60% call preflop. Calls almost everything postflop above EHS 0.25. Rarely raises.

### `simulator/ai/random_strategy.py`
Random strategy. Uniformly selects from legal actions. Randomizes bet/raise amounts.

### `simulator/ai/gto_strategy.py`
GTO strategy using trained CFR+ model. Looks up average strategy in InfoSetStore, samples action by probability. Falls back to TAG if strategy unavailable.

### `simulator/gui/app.py`
Main Pygame application. Contains the `GamePhase` state machine, event handling, AI timing, and draw loop. Coordinates all GUI components.

### `simulator/gui/renderer.py`
`Renderer` — orchestrates all drawing. Calls table_view, player_view, hud, and other draw functions in correct order.

### `simulator/gui/layout.py`
`Layout` — computes screen positions for all elements based on window size and player count. Handles seat positioning, card placement, dealer button location, and panel regions.

### `simulator/gui/table_view.py`
Draws the green felt table (ellipse), dealer button (yellow puck), and blind chips (SB blue, BB orange).

### `simulator/gui/card_view.py`
Programmatic card rendering. `draw_card()` draws face-up or face-down cards at any position. Uses Unicode suit symbols.

### `simulator/gui/player_view.py`
`draw_player()` renders a complete player seat: background box, name, chips, status badge, bet amount, and hole cards.

### `simulator/gui/action_panel.py`
`ActionPanel` — renders Fold/Check/Call/Bet/Raise buttons with a bet slider and pot-fraction presets. Handles all mouse interaction for human input.

### `simulator/gui/gto_panel.py`
`GTOPanel` — toggleable right-side overlay. Displays EHS, bucket, action probabilities, and recommended action from the GTO analysis.

### `simulator/gui/hud.py`
`draw_hud()` — renders community cards, pot amount, and street indicator on the table.

### `simulator/gui/colors.py`
All color constants used throughout the GUI (table, cards, text, buttons, panels, etc.).

### `simulator/overlay/gto_advisor.py`
`GTOAdvisor` + `GTOAnalysis` dataclass. Bridges the engine's EHS, card abstraction, and strategy lookup to produce live analysis for the GTO panel.

---

## Troubleshooting

### "No module named 'pygame'"
Install pygame-ce (community edition): `pip install pygame-ce`

### "No strategy file loaded" in GTO panel
Train a strategy first: `python run_solver.py train --iterations 1000`
Then pass it: `python simulator/main.py --strategy checkpoints/final_strategy.pkl`

### Game feels deterministic / same hands every time
Ensure you're NOT passing `--seed`. Without it, each run uses a unique time-based seed.

### GTO AI falls back to TAG
The trained strategy only covers heads-up (2 player) scenarios. In multi-player games, many action histories won't match the strategy's information sets. The GTO AI gracefully falls back to TAG for unrecognized situations.

### Side pots seem wrong
Side pots are calculated from total investments, not per-street bets. All-in players are eligible for pots up to their investment level.

### Window too small
The window is resizable. Drag to resize. Default is 1280×800. All elements scale with the table width.
