# GTO Poker Engine: Project Report

## Table of Contents

1. [Project Overview](#1-project-overview)
2. [System Architecture](#2-system-architecture)
3. [Algorithms from First Principles](#3-algorithms-from-first-principles)
   - 3.1 [Game Theory and Nash Equilibrium](#31-game-theory-and-nash-equilibrium)
   - 3.2 [Extensive-Form Games](#32-extensive-form-games)
   - 3.3 [Information Sets](#33-information-sets)
   - 3.4 [Regret and Regret Matching](#34-regret-and-regret-matching)
   - 3.5 [Counterfactual Regret Minimization (CFR)](#35-counterfactual-regret-minimization-cfr)
   - 3.6 [CFR+ (Plus)](#36-cfr-plus)
   - 3.7 [Monte Carlo CFR and External Sampling](#37-monte-carlo-cfr-and-external-sampling)
   - 3.8 [Card Abstraction](#38-card-abstraction)
   - 3.9 [Action Abstraction](#39-action-abstraction)
   - 3.10 [Expected Hand Strength (EHS)](#310-expected-hand-strength-ehs)
   - 3.11 [Hand Evaluation](#311-hand-evaluation)
4. [Implementation Details](#4-implementation-details)
5. [Performance and Optimization](#5-performance-and-optimization)
6. [Verification and Results](#6-verification-and-results)
7. [Limitations and Future Work](#7-limitations-and-future-work)

---

## 1. Project Overview

This project implements a **Game Theory Optimal (GTO)** poker engine for **heads-up (two-player) No-Limit Texas Hold'em (NLHE)** using the **CFR+ (Counterfactual Regret Minimization Plus)** algorithm. The engine computes an approximate Nash equilibrium strategy --- a strategy that cannot be exploited by any opponent in the long run.

### What does "GTO" mean?

In poker, a GTO strategy is one that is theoretically unexploitable. If you play a GTO strategy perfectly, no opponent can have a positive expected value against you over infinitely many hands. This is formalized as a **Nash equilibrium**: a pair of strategies where neither player can improve their expected payoff by unilaterally changing their strategy.

### Why is this hard?

No-Limit Hold'em has approximately **10^164** game states (more than atoms in the observable universe). Even heads-up (two players) with a fixed deck has billions of distinct decision points. The game tree is far too large to solve exactly. This engine uses **abstraction** (grouping similar situations together) and **sampling** (not traversing the full tree each iteration) to make the problem tractable.

### Tech Stack

| Component | Technology |
|-----------|-----------|
| Language | Python 3.10+ |
| Numerical computation | NumPy |
| Hand evaluation | treys |
| CLI framework | Click |
| Progress display | tqdm |
| Testing | pytest |

---

## 2. System Architecture

```
gto/
├── core/                     # Foundation layer
│   ├── card.py               # Card encoding (ints 0-51), Deck
│   ├── hand_eval.py          # Hand evaluation (wraps treys)
│   └── constants.py          # Ranks, suits, hand class names
│
├── game/                     # Game logic layer
│   ├── action.py             # ActionType enum, Action dataclass
│   └── state.py              # Immutable GameState with full NLHE rules
│
├── abstraction/              # Abstraction layer
│   ├── card_abstraction.py   # 169 preflop classes + EHS postflop bucketing
│   ├── action_abstraction.py # Pot-fraction bet sizing with raise cap
│   └── ehs.py                # Monte Carlo Expected Hand Strength
│
├── solver/                   # CFR+ engine
│   ├── infoset.py            # InfoSetData + InfoSetStore
│   ├── cfr.py                # Generic CFR+ traversal
│   └── trainer.py            # NLHE training orchestrator
│
└── strategy/                 # Output layer
    ├── export.py             # Save/load strategies
    └── lookup.py             # Query strategies at play time
```

### Data Flow

```
Deal random cards
       |
       v
Precompute card buckets (8 EHS calculations: 2 players x 4 streets)
       |
       v
For each player (alternating traversal):
       |
       v
CFR+ traversal of game tree
  |-- Terminal node: return payoff
  |-- Chance node: deal board cards, recurse
  |-- Action node (traversing player): compute counterfactual regrets
  |-- Action node (opponent): traverse all actions weighted by strategy
       |
       v
Update regret sums (floored at 0) and strategy sums (linearly weighted)
       |
       v
After N iterations: average strategy converges to Nash equilibrium
```

---

## 3. Algorithms from First Principles

### 3.1 Game Theory and Nash Equilibrium

#### The Setup

Consider a two-player zero-sum game. "Zero-sum" means one player's gain is exactly the other player's loss. Poker is (approximately) zero-sum: ignoring rake, the chips one player wins are the chips the other loses.

Each player has a set of **strategies** (complete plans for how to act in every possible situation). A **mixed strategy** assigns a probability distribution over actions at each decision point.

#### The Key Insight: Nash Equilibrium

In 1950, John Nash proved that every finite game has at least one **Nash equilibrium** --- a pair of strategies (one per player) where:

> Neither player can increase their expected payoff by unilaterally changing their strategy.

Formally, strategies (s1*, s2*) form a Nash equilibrium if:

```
For all strategies s1:  u1(s1*, s2*) >= u1(s1, s2*)
For all strategies s2:  u2(s1*, s2*) >= u2(s1*, s2)
```

where u_i is the expected payoff (utility) for player i.

#### Why Nash Equilibrium Matters in Poker

If you play a Nash equilibrium strategy:
- You **guarantee** a certain expected value regardless of what your opponent does
- Your opponent **cannot exploit** you --- there is no counter-strategy that beats you in expectation
- Against a non-equilibrium opponent, you do at least as well as the equilibrium value (and often better)

#### Exploitability

The **exploitability** of a strategy profile measures how far it is from Nash equilibrium. It is defined as the sum of what each player could gain by switching to their best response:

```
exploitability(s1, s2) = max_{s1'} u1(s1', s2) - u1(s1, s2)
                       + max_{s2'} u2(s1, s2') - u2(s1, s2)
```

At a Nash equilibrium, exploitability = 0. Our solver aims to minimize this value.

---

### 3.2 Extensive-Form Games

Poker is modeled as an **extensive-form game** --- a game represented as a tree where:

- **Nodes** represent game states
- **Edges** represent actions (player choices or chance events)
- **Leaves** (terminal nodes) have payoff values

There are three types of nodes:

1. **Player nodes**: A player chooses an action (bet, call, fold, etc.)
2. **Chance nodes**: Nature acts randomly (dealing cards)
3. **Terminal nodes**: The hand is over, payoffs are determined

#### Example: A Single Hand

```
         [Chance: Deal cards]
                |
         [P0: SB acts]
        /       |        \
    Fold     Call(limp)   Raise
      |         |           |
   Terminal  [P1: BB]    [P1: BB]
             /    \      /    \
          Check  Raise  Fold  Call
            |      |     |      |
         [Chance] ...  Terminal [Chance: Flop]
         [Flop]               ...
```

The full NLHE tree for a single hand has billions of nodes due to:
- 1,326 possible hole card combinations per player
- Multiple betting rounds with variable bet sizes
- 5 community cards dealt across 3 rounds (flop/turn/river)

---

### 3.3 Information Sets

Poker is a game of **imperfect information** --- you cannot see your opponent's cards. An **information set** groups together all game states that are indistinguishable to a player.

#### Formal Definition

An information set for player i is a set of game states where:
1. It is player i's turn to act
2. Player i has the **same observable information** in all states in the set
3. The **same actions** are available in all states

In poker, player i can observe:
- Their own hole cards
- The community board cards
- The complete betting history

They **cannot** observe:
- The opponent's hole cards

#### Example

If you hold A-K and the flop is T-9-2, your opponent could hold any of ~1,000 possible hands. All of these game states (one for each possible opponent hand) belong to the **same information set** from your perspective. You must play the same strategy in all of them because you cannot distinguish between them.

#### Why Information Sets Matter

A valid strategy in an imperfect information game must specify the same action probabilities for all states within an information set. The strategy is defined over information sets, not individual game states.

#### Information Set Key

In our engine, an information set is identified by:

```
key = (player, street, card_bucket, action_history)
```

- `player`: which player is acting (0 or 1)
- `street`: preflop/flop/turn/river
- `card_bucket`: abstract bucket for the player's hand (see Section 3.8)
- `action_history`: the sequence of actions taken so far

---

### 3.4 Regret and Regret Matching

#### What is Regret?

**Regret** measures how much better you could have done by choosing a different action. After observing the outcome, the regret for not choosing action `a` is:

```
regret(a) = value(a) - value(action_chosen)
```

where `value(a)` is the payoff you would have received if you had chosen action `a`.

#### Cumulative Regret

Over many rounds, we accumulate regret:

```
R_T(a) = sum_{t=1}^{T} regret_t(a)
```

If cumulative regret for an action is high and positive, it means we've been "missing out" on that action.

#### Regret Matching Algorithm

Regret matching converts cumulative regrets into a strategy. The idea is simple: play actions in proportion to how much you regret not playing them.

```
                R_T(a)^+
sigma(a) = ─────────────────    if sum of positive regrets > 0
            sum_a' R_T(a')^+

sigma(a) = 1/|A|                otherwise (uniform)
```

where `R^+ = max(R, 0)` (only positive regrets contribute).

#### Why Regret Matching Works

**Theorem (Blackwell, 1956; Hart & Mas-Colell, 2000)**: If both players use regret matching, the average strategies converge to a Nash equilibrium (in two-player zero-sum games).

More precisely, if both players minimize their average regret to o(T), then the time-averaged strategy profile is an epsilon-Nash equilibrium where epsilon -> 0 as T -> infinity.

#### Intuition

- Actions you regret not taking get higher probability next round
- Actions you regret taking get lower probability
- Over time, you "balance" your strategy until there's nothing to regret
- This balance point is the Nash equilibrium

---

### 3.5 Counterfactual Regret Minimization (CFR)

CFR (Zinkevich et al., 2007) extends regret matching to extensive-form games (trees) like poker.

#### The Challenge

In a simple one-shot game, regret matching is straightforward. But poker has sequential decisions --- your current choice affects what situations you face later. We need a notion of regret that accounts for the tree structure.

#### Counterfactual Value

The **counterfactual value** of an information set is the expected payoff **assuming the player tries to reach that information set** (i.e., plays to reach it with probability 1) while all other players play according to their current strategies.

Formally, for information set `I` belonging to player `i`:

```
v_i(I) = sum_{h in I} (pi_{-i}(h) * sum_a sigma(I,a) * v_i(h,a)) / sum_{h in I} pi_{-i}(h)
```

where:
- `h` is a game state in information set `I`
- `pi_{-i}(h)` is the probability of reaching `h` due to **all players other than i** (and chance)
- `sigma(I,a)` is the probability of taking action `a` at information set `I`
- `v_i(h,a)` is the expected value for player `i` after taking action `a` at state `h`

#### Counterfactual Regret

The counterfactual regret for not choosing action `a` at information set `I` on iteration `t` is:

```
r_t(I, a) = v_i(I, a) - v_i(I)
```

where:
- `v_i(I, a)` = counterfactual value of always choosing `a` at `I`
- `v_i(I)` = counterfactual value under the current strategy at `I`

The **cumulative counterfactual regret** is:

```
R_T(I, a) = sum_{t=1}^{T} r_t(I, a)
```

#### The CFR Algorithm

```
function CFR(state, reach_probabilities, traversing_player):
    if state is terminal:
        return payoff for traversing_player

    if state is chance node:
        sample/enumerate chance outcomes, recurse

    player = acting player at state
    I = information set for (player, state)
    strategy = regret_matching(cumulative_regrets[I])

    for each action a:
        new_reach = update reach probabilities with strategy[a]
        values[a] = CFR(apply(state, a), new_reach, traversing_player)

    node_value = sum_a strategy[a] * values[a]

    if player == traversing_player:
        for each action a:
            regret[a] = opponent_reach * (values[a] - node_value)
            cumulative_regrets[I][a] += regret[a]

    else:
        cumulative_strategy[I] += my_reach * strategy * t

    return node_value
```

#### Reach Probabilities

A critical concept in CFR is **reach probability** --- the probability of reaching a particular game state given the players' strategies.

```
pi(h) = pi_0(h) * pi_1(h) * pi_c(h)
```

- `pi_0(h)`: probability that player 0's actions lead to `h`
- `pi_1(h)`: probability that player 1's actions lead to `h`
- `pi_c(h)`: probability that chance events lead to `h`

The counterfactual regret uses only the **opponent's** reach probability (`pi_{-i}`). This is because we want to measure: "given that the opponent played to reach this point, how much do I regret not choosing action `a`?"

#### Convergence Guarantee

**Theorem**: In a two-player zero-sum game, if both players use CFR, the **average strategy** (not the current strategy) converges to a Nash equilibrium. Specifically, the exploitability after T iterations is bounded by:

```
exploitability <= O(sqrt(|I| * |A|) / sqrt(T))
```

where `|I|` is the number of information sets and `|A|` is the maximum number of actions.

---

### 3.6 CFR+ (Plus)

CFR+ (Tammelin, 2014) is an improvement to vanilla CFR that converges faster in practice. It makes two modifications:

#### Modification 1: Regret Floor at Zero

In vanilla CFR, cumulative regrets can become very negative. An action with -10,000 cumulative regret needs +10,000 positive regret before it's considered again. This slows convergence.

CFR+ floors regrets at zero after each update:

```
R_{T+1}(I, a) = max(R_T(I, a) + r_{T+1}(I, a), 0)
```

This means: if an action accumulates negative regret, it immediately "resets" and can be reconsidered. Bad past decisions don't haunt the algorithm forever.

#### Modification 2: Linear Averaging

Vanilla CFR uses uniform averaging (each iteration's strategy counts equally). CFR+ uses **linear averaging** where later iterations count more:

```
strategy_sum[I][a] += t * reach_probability * strategy[I][a]
```

The factor `t` (iteration number) gives more weight to later strategies, which are closer to the equilibrium. This accelerates convergence because early strategies (which are essentially random) get down-weighted.

#### Why CFR+ is Better

| Property | Vanilla CFR | CFR+ |
|----------|-------------|------|
| Regret storage | Can be negative | Always >= 0 |
| Averaging | Uniform | Linear (later iterations weighted more) |
| Convergence | O(1/sqrt(T)) | O(1/sqrt(T)) theoretical, ~2-10x faster empirical |
| Memory | Same | Same |

The convergence rate has the same theoretical bound, but in practice CFR+ converges 2-10x faster because:
1. The regret floor prevents "wasted" iterations catching up from deep negative regret
2. Linear averaging reduces the influence of early random play

---

### 3.7 Monte Carlo CFR and External Sampling

#### The Problem with Full Traversal

Standard CFR traverses the **entire game tree** every iteration. For NLHE, this is impossible --- the tree has billions of nodes. Even with abstractions, full traversal per iteration is too slow.

#### Monte Carlo CFR (MCCFR)

MCCFR (Lanctot et al., 2009) samples parts of the tree instead of traversing all of it. Each iteration only visits a subset of nodes, but the regret updates remain unbiased in expectation.

#### External Sampling

Our engine uses **external sampling**, a specific MCCFR variant:

1. **Chance nodes**: Sample one outcome (one random deal) instead of enumerating all possible deals
2. **Opponent nodes**: Traverse ALL opponent actions (weighted by strategy)
3. **Traversing player nodes**: Traverse ALL actions (to compute regrets)

```
Each iteration:
  1. Deal one random set of cards (hole cards + board)        <- sampled
  2. For traversing player: explore all their actions          <- full
  3. For opponent: explore all their actions weighted           <- full
  4. Only the chance events are sampled
```

#### Why External Sampling?

The main source of tree width in poker is **chance** (dealing cards). There are:
- ~1,326 possible hole card pairs per player
- ~19,600 possible flops
- ~47 possible turns
- ~46 possible rivers

Enumerating all of these at every iteration is infeasible. By sampling one deal per iteration, we reduce the per-iteration cost enormously while maintaining unbiased regret estimates.

#### Convergence with Sampling

MCCFR still converges to Nash equilibrium, but with higher variance per iteration. The convergence rate becomes:

```
exploitability <= O(1 / sqrt(T))  (same asymptotic rate, higher constant)
```

The tradeoff: each iteration is **much faster** (you can do millions of iterations) but each individual regret update is noisier. In practice, this is a massive win for large games.

---

### 3.8 Card Abstraction

#### The Problem

In NLHE, the number of distinct "hand situations" is enormous:
- Preflop: 169 strategically distinct hands (ignoring suit permutations)
- Flop: 169 * ~19,600 boards = millions of situations
- Turn/River: even more

Without abstraction, the information set space is too large to store or converge.

#### The Solution: Bucketing

Card abstraction groups similar hands into **buckets**. Instead of tracking a separate strategy for "As-Kh on a Td-9h-2c flop," we track a strategy for "strong top-pair type hand on a low-connected flop."

#### Preflop Abstraction: 169 Canonical Classes

Preflop, many hands are strategically equivalent. A-K suited in hearts plays the same as A-K suited in spades. We exploit this symmetry:

**Pairs** (13 classes): AA, KK, QQ, ..., 22

**Suited non-pairs** (78 classes): AKs, AQs, ..., 32s
- "Suited" means both cards share a suit
- The specific suit doesn't matter preflop

**Offsuit non-pairs** (78 classes): AKo, AQo, ..., 32o
- "Offsuit" means different suits

Total: 13 + 78 + 78 = **169 buckets**

The mapping function:
```
1. Extract ranks of both cards
2. Sort so higher rank comes first
3. Check if suited (same suit)
4. Map to index:
   - Pairs: 0-12 (AA=0, KK=1, ..., 22=12)
   - Suited: 13-90
   - Offsuit: 91-168
```

#### Postflop Abstraction: EHS Bucketing

Postflop, suit symmetry breaks (the board has specific suits for flush draws). We use **Expected Hand Strength** (see Section 3.10) to quantize hands:

```
1. Compute EHS for the hand (float in [0, 1])
2. Multiply by number of buckets (e.g., 50)
3. Floor to get bucket index
```

This maps the continuous hand strength into discrete buckets. A hand with EHS 0.82 and 50 buckets goes to bucket 41.

#### Tradeoff

More buckets = finer granularity = better strategy quality, but:
- More information sets = more memory
- Slower convergence (more parameters to learn)
- Typical settings: 50-200 postflop buckets per street

---

### 3.9 Action Abstraction

#### The Problem

In No-Limit Hold'em, a player can bet **any amount** from the minimum (1 big blind) up to their entire stack. With 200BB stacks, there are ~200 possible bet sizes. At each decision point, this creates a branching factor of ~200, making the tree explode.

#### The Solution: Pot-Fraction Bet Sizes

Instead of allowing all possible bet sizes, we restrict to a small set of **pot-relative sizes**:

```
Available bet sizes = {0.5x pot, 1.0x pot, all-in}
Available raise sizes = {1.0x pot, all-in}
```

For example, if the pot is 10 chips:
- 0.5x pot = bet 5
- 1.0x pot = bet 10
- All-in = bet remaining stack

This reduces the branching factor from ~200 to ~4-5 at each node.

#### Raise Cap

To further limit tree depth, we cap the number of raises per betting round at 3. After 3 raises, the only options are fold, call, or all-in. This prevents the infinite re-raise loop:

```
Without cap: bet -> raise -> re-raise -> re-re-raise -> ... (unbounded depth)
With cap: bet -> raise -> re-raise -> (fold/call/all-in only)
```

#### Action Mapping

When a bet amount doesn't exactly match an abstract size, we map to the nearest one:

```
Bet amount = max(pot_fraction * pot_size, minimum_legal_bet)
```

The mapping clips to legal bounds:
- Minimum: at least the minimum raise (last bet + last raise increment, or 1 BB)
- Maximum: player's remaining stack

---

### 3.10 Expected Hand Strength (EHS)

#### Definition

Expected Hand Strength is the probability that your hand will win (or tie) at showdown against a uniformly random opponent hand, given the current board.

```
EHS(hand, board) = P(win) + 0.5 * P(tie)
```

EHS ranges from 0.0 (guaranteed loser) to 1.0 (guaranteed winner).

#### Monte Carlo Estimation

Computing EHS exactly requires enumerating all possible opponent hands and remaining board cards. For the flop (with 2 cards dealt to you and 3 on the board), the opponent can hold any of C(47,2) = 1,081 hands, and there are C(44,2) = 946 possible turn+river runouts. That's over 1 million combinations.

Instead, we estimate EHS via **Monte Carlo sampling**:

```
function estimate_EHS(my_hand, board, N_samples):
    wins = 0
    for i in 1 to N_samples:
        remaining_deck = deck - my_hand - board
        shuffle(remaining_deck)

        # Deal remaining board cards
        full_board = board + remaining_deck[0 : 5 - len(board)]

        # Deal opponent hand
        opponent = remaining_deck[5 - len(board) : 7 - len(board)]

        # Evaluate both hands
        my_rank = evaluate(my_hand, full_board)
        opp_rank = evaluate(opponent, full_board)

        if my_rank < opp_rank:    # lower rank = better
            wins += 1.0
        elif my_rank == opp_rank:
            wins += 0.5

    return wins / N_samples
```

With 300 samples, we get an estimate accurate to within ~3% of the true EHS, which is sufficient for bucketing purposes.

#### Example EHS Values

| Hand | Board | Approximate EHS | Interpretation |
|------|-------|----------------|----------------|
| A-A | (preflop) | 0.85 | Premium pair, wins ~85% |
| 7-2o | (preflop) | 0.32 | Worst hand, wins ~32% |
| A-K | T-9-2 | 0.55 | Two overcards, ~55% |
| T-T | T-9-2 | 0.90 | Top set, ~90% |
| 7-2o | A-K-Q-J | 0.02 | Drawing nearly dead |

---

### 3.11 Hand Evaluation

#### The Problem

Given 7 cards (2 hole + 5 board), determine the best 5-card poker hand and assign it a rank for comparison.

#### Poker Hand Rankings (Strongest to Weakest)

1. **Straight Flush**: Five consecutive cards of the same suit (e.g., 5h-6h-7h-8h-9h)
2. **Four of a Kind**: Four cards of the same rank (e.g., K-K-K-K-x)
3. **Full House**: Three of a kind + a pair (e.g., A-A-A-K-K)
4. **Flush**: Five cards of the same suit (e.g., 2h-5h-8h-Jh-Ah)
5. **Straight**: Five consecutive cards (e.g., 4-5-6-7-8)
6. **Three of a Kind**: Three cards of the same rank (e.g., Q-Q-Q-x-y)
7. **Two Pair**: Two different pairs (e.g., J-J-7-7-x)
8. **One Pair**: One pair (e.g., 9-9-x-y-z)
9. **High Card**: No combination; highest card plays

#### Lookup Table Approach

There are exactly **7,462** distinct hand ranks in poker (from the best straight flush to the worst high card). The evaluator maps each hand to a rank in [1, 7462] where:
- Rank 1 = Royal flush (A-K-Q-J-T of same suit)
- Rank 7462 = 7-5-4-3-2 offsuit (worst possible high card)

Our engine wraps the **treys** library, which uses a highly optimized evaluation approach:

1. **Card encoding**: Each card is a 32-bit integer with bits representing rank and suit
2. **Prime product**: Each rank is assigned a prime number; the product of primes uniquely identifies a hand's rank composition
3. **Lookup tables**: Pre-computed tables map prime products to hand ranks

For 7-card evaluation, it checks all C(7,5) = 21 possible 5-card combinations and returns the best (lowest) rank.

#### Comparison

To compare two hands on the same board:
```
rank_A = evaluate(hand_A, board)
rank_B = evaluate(hand_B, board)

if rank_A < rank_B: A wins     # lower rank = stronger
if rank_A > rank_B: B wins
if rank_A == rank_B: tie
```

---

## 4. Implementation Details

### Card Representation

Cards are integers 0-51:
```
card = rank * 4 + suit
rank: 0=2, 1=3, ..., 12=A
suit: 0=clubs, 1=diamonds, 2=hearts, 3=spades

Example: Ah = 12*4 + 2 = 50
Example: 2c = 0*4 + 0 = 0
```

Integer encoding is fast for arithmetic, set operations, and lookup table indexing.

### Immutable Game State

The `GameState` dataclass is **frozen** (immutable). Every `apply_action()` returns a **new** GameState rather than modifying the existing one. This is critical for the recursive CFR traversal:

```python
@dataclass(frozen=True)
class GameState:
    stacks: tuple[int, int]
    pot: int
    bets: tuple[int, int]
    board: tuple[int, ...]
    history: tuple[Action, ...]
    total_invested: tuple[int, int]
    ...

    def apply_action(self, action) -> GameState:
        # Returns NEW state, self is unchanged
        return GameState(...)
```

If we mutated the state, we would need to "undo" actions when backtracking up the tree, which is error-prone.

### Information Set Storage

Information sets are stored in a Python dictionary:

```python
key = (player, street_value, card_bucket, action_history_tuple)
value = InfoSetData(regret_sum: ndarray, strategy_sum: ndarray)
```

Each `InfoSetData` stores two NumPy arrays:
- `regret_sum`: cumulative counterfactual regrets per action
- `strategy_sum`: weighted sum of strategies per action (for computing the average strategy)

### Precomputed Buckets

The biggest optimization: precompute all card buckets **once per deal** instead of during tree traversal:

```python
def _precompute_buckets(self, p0_cards, p1_cards, board):
    for player, hole in enumerate((p0_cards, p1_cards)):
        for street in (PREFLOP, FLOP, TURN, RIVER):
            board_slice = board[:expected_cards[street]]
            self._precomputed_buckets[(player, street)] = bucket(hole, board_slice, street)
```

This runs 8 EHS calculations per iteration (2 players x 4 streets) instead of thousands.

### All-In Runout

When a player goes all-in before the river, the hand isn't immediately resolved. The game advances through remaining streets as chance nodes, dealing board cards until all 5 community cards are out. The `total_invested` field tracks cumulative investment across all streets so payoffs are correct after bets reset to (0,0) on each new street.

---

## 5. Performance and Optimization

### Bottleneck Analysis

| Component | Cost per call | Calls per iteration | Impact |
|-----------|---------------|-------------------|--------|
| EHS (Monte Carlo) | ~1ms | 8 (precomputed) | Low (was major bottleneck before optimization) |
| Hand evaluation | ~0.01ms | ~50 (at terminals) | Low |
| GameState creation | ~0.005ms | ~100 (tree nodes) | Medium |
| Dict lookup (infosets) | ~0.001ms | ~100 | Low |

### Key Optimizations

1. **Precomputed buckets**: Moved EHS calculation from per-node to per-deal. Reduced from ~10,000 EHS calls/iteration to 8. **~200x speedup**.

2. **Raise cap (3 per street)**: Prevents exponential tree blowup from unlimited re-raising. Reduces tree depth from unbounded to ~12 actions per street.

3. **Frozen dataclasses**: Immutable states avoid copy-on-write overhead and enable potential hash caching.

4. **NumPy arrays for regrets**: Vectorized operations for regret matching and strategy computation.

### Performance Results

| Metric | Before optimization | After optimization |
|--------|-------------------|-------------------|
| Speed | 0.008 it/s (129s/it) | 1.64 it/s (0.6s/it) |
| 10K iterations | ~14 days | ~1.7 hours |
| Memory (100 iter) | N/A (too slow) | 4.8 MB |
| Info sets (100 iter) | N/A | 149,380 |

---

## 6. Verification and Results

### Kuhn Poker Validation

Kuhn poker is a simplified 3-card poker game with a known Nash equilibrium. We use it to verify that our CFR+ implementation is correct.

**Game rules**:
- 3-card deck: Jack, Queen, King
- Each player antes 1 chip and receives 1 card
- One round of betting (check/bet, then fold/call)
- Higher card wins at showdown

**Known Nash equilibrium** (with alpha = 1/3):
- Player 0 with King: bet with probability ~2/3
- Player 0 with Jack: bluff with probability ~1/3
- Player 0 with Queen: always check
- Player 1 with King: always call bets, always bet after check
- Player 1 with Jack: always fold to bets

**Our CFR+ results after 50,000 iterations**:

```
P0 K [root]: check=0.381, bet=0.619      (theory: bet ~2/3)
P0 J [root]: check=0.798, bet=0.202      (theory: bluff ~1/3)
P0 Q [root]: check=0.990, bet=0.010      (theory: check always)
P1 K [bet]:  fold=0.000, call=1.000      (theory: always call)
P1 J [bet]:  fold=1.000, call=0.000      (theory: always fold)
P1 K [check]: check=0.000, bet=1.000     (theory: always bet)
```

All values closely match the theoretical Nash equilibrium, confirming correctness.

### Full NLHE Training

With 200BB stacks, 1/2 blinds, and bet sizes {1.0x, 2.0x pot}:
- After 100 iterations: 149,380 information sets, 4.8 MB memory
- Expected behaviors observed: premium hands raise, weak hands fold

---

## 7. Limitations and Future Work

### Current Limitations

1. **Abstraction quality**: Simple EHS bucketing loses strategic nuance. Hands with the same EHS but different draw potential (e.g., flush draw vs. made pair) are grouped together.

2. **Action abstraction coarseness**: With only 2-3 bet sizes, the strategy cannot express fine-grained sizing tells (e.g., 1/3 pot vs 2/3 pot).

3. **Python speed**: Pure Python limits iteration speed to ~1.6/s. Production solvers in C++ achieve 100,000+/s.

4. **No multi-way support**: Heads-up only (2 players). Multi-way pots have no known efficient solution.

5. **No real-time solving**: The engine pre-solves the game; it doesn't do real-time subgame solving during play.

### Future Improvements

1. **Better card abstraction**: Use Earth Mover's Distance (EMD) to cluster hands by their full equity distribution (not just mean EHS). This captures draw potential.

2. **Opponent-specific play**: Layer an exploitative adjustment on top of the GTO baseline, increasing bet sizes against players who call too much.

3. **Subgame solving**: At play time, re-solve the current subtree with the exact cards (no abstraction on the current street) for higher resolution.

4. **C/C++ core**: Port the inner loop (CFR traversal, regret updates) to C or Cython for 100x speedup.

5. **Depth-limited solving**: Use a learned value function to evaluate leaf nodes instead of playing out to the river. This allows deeper re-solving.

6. **GPU acceleration**: Parallelize independent CFR traversals across thousands of deals simultaneously on GPU.

---

## References

1. Nash, J. (1950). "Equilibrium points in n-person games." *Proceedings of the National Academy of Sciences*.

2. Zinkevich, M., Johanson, M., Bowling, M., & Piccione, C. (2007). "Regret Minimization in Games with Incomplete Information." *NeurIPS*.

3. Tammelin, O. (2014). "Solving Large Imperfect Information Games Using CFR+." *arXiv:1407.5042*.

4. Lanctot, M., Waugh, K., Zinkevich, M., & Bowling, M. (2009). "Monte Carlo Sampling for Regret Minimization in Extensive Games." *NeurIPS*.

5. Bowling, M., Burch, N., Johanson, M., & Tammelin, O. (2015). "Heads-up limit hold'em poker is solved." *Science*.

6. Brown, N. & Sandholm, T. (2019). "Superhuman AI for multiplayer poker." *Science*.

7. Johanson, M. (2007). "Robust Strategies and Counter-Strategies: From Superhuman to Optimal Play." *M.Sc. Thesis, University of Alberta*.
