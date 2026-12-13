# Twilight Struggle agent environment

English | [简体中文](README.md)

A rules engine for *Twilight Struggle* (GMT Games, Deluxe edition) built to test and
train agents — reinforcement learning policies, language-model agents, and language
models being post-trained on the game.

The board and card data (`twilight/data/*.json`) are a structured record of public game
facts: country stability, battleground flags, regions and adjacency, and each card's
number, operations value, side, war period and similar attributes. Every event also
carries a one-line description written for this project; the cards' own text is not
included. The facts have been checked item by item against an independent
implementation; see "Game data and licence" at the end.

```
python -m pytest tests -q       # 965 tests
python tools/random_play.py --games 200
python tools/demo_views.py      # see both agent views of one position
```

## Design

### One state, three views

Everything an agent sees is a pure function of `GameState`. Information hiding happens
once, in `observe(state, player)` — so the numeric view used by an RL policy and the
text view used by a language model can never disagree about the facts or leak different
amounts.

```
GameState  ──►  observe(state, player)  ──►  Observation
                (hides opponent hand,          │
                 hides draw-pile order)         ├──►  encode(obs)  → numpy dict + action mask
                                                └──►  render(obs)  → text + numbered menu
```

### Factored action space

This is the single most important design decision. A Twilight Struggle turn is a *tree*
of micro-decisions: play a card → choose how to use it → choose targets one at a time.
If one step were a whole turn, the action space would be combinatorial (spending 4
operations points across 84 countries is millions of options).

Instead the engine yields a **stream of atomic decisions**, each with a small legal set
— typically 5–200 options. One atomic action ≈ one click in the real game.

```python
game = Game(seed=0)
while game.decision is not None:
    d = game.decision          # d.player, d.type, d.prompt, d.options
    game.step(pick(d))         # an Action, its canonical key, or a vocabulary index
```

The action vocabulary is **closed and ordered** (237 entries), so index *i* means the
same thing in every game:

| Family | Example key | Count |
|---|---|---|
| pick a card | `card:Duck and Cover` | 110 |
| pick how to use it | `use:coup` | 6 |
| pick a country | `country:West Germany` | 84 |
| pick a region | `region:Middle East` | 9 |
| pick a quantity | `number:3` | 13 |
| event-specific choice | `option:1` | 12 |
| `yes` / `no` / `pass` | `pass` | 3 |

That serves all three routes at once: RL gets a fixed head plus a boolean mask, and a
language model gets a short menu it can read and a stable grammar for constrained
decoding.

### Card events as generators

The whole game is one Python generator. Card effects `yield` decisions and receive the
choice back, so a deeply nested event needs no explicit state machine:

```python
@register("Socialist Governments", playable_if=_not_while_iron_lady)
def socialist_governments(game, ctx):
    """Remove 3 US influence from Western Europe, at most 2 per country."""
    yield from game.remove_influence(
        Side.USA, 3,
        allowed=in_region(Region.WESTERN_EUROPE),
        max_per_country=2,
        chooser=ctx.player,
    )
```

The cost of this choice: a running game holds live generator frames, which cannot be
deep-copied. `Game.clone()` therefore replays the action history against the same seed
— exact, but O(game length). Tree search over long games would want its own snapshotting.

## Using it

### Language-model agent

```python
from twilight import TwilightStruggleEnv

env = TwilightStruggleEnv(seed=0, encode_observations=False)
while env.decision is not None:
    prompt = env.text()                    # board + derived facts + numbered menu
    key = llm(prompt)                      # e.g. "country:Iran"
    env.step(key)
```

The text view deliberately precomputes what models get wrong from raw influence counts:
region control tiers, what each region would score **right now**, control thresholds per
country, coup success odds, and which regions DEFCON has closed.

```
=== You are USSR | Turn 1/10, action round 5 | action_round ===
VP +7 (you lead, +20 wins) | DEFCON 3 | space race you 1 vs 0 (attempts left 0)
military ops you 5 vs 0, need 3 by end of turn or opponent scores the shortfall
DEFCON 3 forbids coups and realignment in: Asia, Europe

BOARD (only countries with influence; ctrl = who controls)
  Europe -- you presence (1c/1bg), opponent presence (1c/0bg), 5 bg total; scoring now: +1 VP to you
    East Germany           BG stab3  USSR  4 / US  0  ctrl USSR
    UK                        stab5  USSR  0 / US  5  ctrl US
    ...

IF SCORED NOW (net VP to you)
    Europe                 +1   (you presence)
    Central America        +2   (you presence)
```

### Reinforcement learning

```python
env = TwilightStruggleEnv(seed=0, reward_mode="sparse")
obs, info = env.reset()
while True:
    logits = policy(obs["countries"], obs["global"], obs["hand"])
    action = sample(logits, mask=obs["action_mask"])
    obs, reward, terminated, truncated, info = env.step(action)
    if terminated:
        break
```

The board arrives as an `(84, 27)` matrix — one row per country, fixed order — so a
network can share weights across countries and attend over them, rather than being
handed a flat blob. `flatten()` concatenates everything (3081 dims) for an MLP baseline.

| Component | Shape |
|---|---|
| `countries` | `(84, 27)` |
| `global` | `(153,)` |
| `hand` / `discard` / `removed` / `effects` / `unseen` / `unseen_mask` / `opponent_hand` | `(110,)` each |
| `action_mask` | `(237,)` |

`unseen` (cards not yet seen, weighted by the odds they are still in the deck), `unseen_mask` (the same set as 0/1) and `opponent_hand` (opponent cards revealed by events) are deliberate: discard and removed piles are public in the real game, so
deck composition is inferable. Card counting is a genuine skill, and the observation
hands the agent that inference instead of making it re-derive it.

**Two-player convention.** Decisions alternate irregularly and the same side often acts
several times running, so this follows PettingZoo's turn-based convention rather than
pretending to be single-agent: `info["to_move"]` names the side to act, `step()` returns
the reward **from that side's point of view**, and `info["rewards"]` sums to zero.

**Reward modes.** `sparse` is ±1 at the end and 0 elsewhere — the honest objective.
`vp_delta` adds the victory-point change each step, scaled by 1/20. Note that VP shaping
is *not* policy-invariant here: Europe control, DEFCON 1 and a held scoring card all end
games without a matching VP move, so a policy trained only on `vp_delta` will
systematically mishandle them.

### Post-training a language model

Use `encode_observations=False` and `render()`. The text is deterministic — canonical
ordering, integers not floats, stable headers — so the same position tokenizes
identically every time. Actions are short canonical strings (`use:coup`, `country:Iran` style keys), so
you can constrain decoding to a grammar and assign credit at the token level.
`Decision.resolve()` accepts an action key, an `Action`, or a vocabulary index, and
raises `IllegalAction` with the legal set in the message — usable directly as
environment feedback for malformed output.

## Playing and watching

**In a terminal** — also the most useful debugging tool in the repo:

```bash
python tools/play.py                             # you are the USSR, greedy plays the US
python tools/play.py --side both                 # hotseat
python tools/play.py --side none --pause         # watch two agents, step by step
python tools/play.py --record game.json          # record a game for the visualiser
```

At any prompt: a menu number, an action key, or `b` (board), `l` (log), `c <card>` (look
up a card, partial match works), `u` (undo), `?`, `q`. Undo replays the action history, so
it is exact but costs time proportional to how far in you are.

**Decision rationales — the thing that makes agent debugging possible**

A trajectory of actions tells you *what* an agent did. It does not tell you *why*, and for
a language model that reasoning exists only at the moment it replies — it is not
recoverable afterwards. So an agent may annotate each choice, and the note is stored beside
the move and shown in the replay **against the board it was made on**.

Three conventions are accepted, and an agent that does not care needs no changes:

```python
def act(self, game, decision):
    return action                       # as before, no note
    return action, "holding East Germany"   # or return a tuple
    self.rationale = "holding East Germany" # or set an attribute while choosing
    return action
```

The channel lives deliberately outside the engine (`twilight/record.py`): the rules do not
care why a move was made, and a rationale must never be able to affect play. A test asserts
exactly that — the same choices with and without notes produce an identical trajectory.

Annotate your own moves with `#`:

```
country:Iran # take the battleground before they consolidate
```

That builds a commented game to read back, or to train on. The `greedy` baseline explains
itself too (`scored 1.2, next best 0.6, 7 tied so picked at random`), which makes the
baseline itself debuggable.

```bash
python examples/llm_agent.py --games 1 --record game.json   # keeps the model's reasons
python tools/viz.py game.json                               # step through its thinking
```

**Graphical board with full replay:**

```bash
python tools/viz.py --open                       # play a game now and open it
python tools/viz.py game.json                    # replay a recording
python tools/viz.py --seed 7 --agents greedy safe_random
```

One self-contained HTML file, no dependencies. The board is this project's own schematic
layout: each of the 84 countries has a grid cell, grouped by region and placed roughly by
geography (`board_cell` in `map.json`); countries are coloured by controller, show both influence totals, and battlegrounds get
a gold outline. The side panel has the VP / DEFCON / turn / military-ops / space-race
tracks, an "if scored now" preview per region, the cards in play, and **both players' full
hands** with each event's description on hover. A slider scrubs the whole game (arrow keys and play/pause
work too), and you can jump straight between annotated steps.

Every frame is a full snapshot taken by replaying the action history — the same mechanism
as `Game.clone()`, so it is exact. Frames are delta-encoded (a 1048-step game drops from
1.8 MB to about 500 KB), and `tests/test_tools.py` checks the encoding frame by frame with
an independently written decoder, so a delta bug cannot quietly draw a board that never
existed.

## Baselines

```bash
python -m twilight.baselines --games 40 --ussr greedy --usa safe_random
python examples/baselines.py --games 40 --ussr greedy --usa safe_random   # same (thin shim)
python examples/llm_agent.py --show-prompt      # inspect what a model would see
python examples/llm_agent.py --games 3          # run the loop with a stub model
```

Three reference agents: `random` (the floor), `safe_random` (random but refuses the two
instantly-losing moves), and `greedy` (a positional heuristic). They ship with the package:
`from twilight.baselines import GreedyAgent, AGENTS`. `examples/baselines.py` is a thin shim
that re-exports `twilight.baselines`, so the older `from baselines import GreedyAgent` with
`examples/` on `sys.path` keeps working.

Measured over 100 games per pairing, both sides (2026-09-30): `greedy` beats `random`
88% / 93% (as USSR / as US); `safe_random` vs itself wins 58% as the USSR. `greedy` beats
`safe_random` **81.5%** on the current engine (with the 2026-10-08 realignment fix, see
"Changes"; 200 games, seeds 7000 to 7099 once per side; 79% as USSR / 84% as US). On the
engine before the fix (`515622c`) the same seeds gave 75.5% (measured 2026-10-07). The
difference is not `greedy`, which never spends operations on realignment, but `safe_random`:
the old engine did not charge realignment rolls against the operations budget, so a random
agent rolled far past it (13,457 realignment-target choices in these 200 games, 2,295 after
the fix), and the free rolls made it harder to beat. **The first-player advantage is real** (8–16 points in symmetric pairings), so
always evaluate on both sides. Qwen3.8-27B zero-shot (text view, thinking off) against
`greedy`: 0 wins in 4 games on both sides, 98.7% first-try legal replies — for a language
model legality is not the problem, play strength is.

Games between `safe_random` agents last ~7 turns and reach final scoring; games involving
plain `random` end on turn 1–2, which makes it a poor yardstick.

A retraction. An earlier version of this README reported that `greedy` **did not reliably
beat `safe_random`** (40–55%) and called it a real result rather than a bug. It was a bug:
the Nuclear Test Ban event degraded DEFCON instead of improving it. `greedy` happily plays
its own and neutral events, so at DEFCON 2–3 this supposedly safe card lost it the game on
the spot, while `safe_random`, which only filters on DEFCON labels, dodged it. 248 tests and
the random-play invariant checks did not catch it; a language-model agent that explains its
moves did ("the event improves DEFCON to 4" — and the engine declared it the loser).
`tests/test_defcon_cards.py` now checks every event handler's DEFCON direction against
the card data (`defcon_change`).

One parsing note worth internalising if you write your own LLM loop: **action keys contain
spaces** (`country:West Germany`). Splitting a model's reply on whitespace truncates the
key and turns a correct answer into an illegal one — this silently rejected 27% of valid
replies until fixed. Match against `decision.legal_keys` instead; see
`examples/llm_agent.py::extract_key`. A second one of the same kind: the menu is numbered,
and models often answer `ACTION: [3]` rather than with the key — refusing the number
rejected 82% of first replies from Qwen3.8-27B; accepting it brought legality to 99%.

## Layout

```
twilight/
  data.py         frozen Country / Card records + indices, loaded from data/*.json
  state.py        GameState: the single source of truth
  rules.py        control, region scoring, coup, realignment, placement legality
  spacerace.py    the 8-box track (Deluxe values) and its four abilities
  decisions.py    the closed action vocabulary and Decision objects
  engine.py       the game as one generator; the API card events are written against
  events/         one handler per card, keyed by name
  observe.py      state -> what one player may know, including card counting
  encode.py       Observation -> numpy arrays for learned policies
  render.py       Observation -> text for language models
  record.py       game records and the agent-rationale channel
  baselines.py    random / safe-random / greedy agents and a tournament runner (`python -m twilight.baselines`)
  env.py          reset/step wrapper, reward modes
tools/
  random_play.py  soak test with invariant checking
  demo_views.py   show both views side by side
  play.py         interactive terminal play: human, watch, record
  viz.py          export a self-contained HTML board and game replay
examples/
  baselines.py    thin shim re-exporting twilight.baselines (old `from baselines import ...`)
  llm_agent.py    prompt loop, retry-on-illegal-output, key extraction
tests/            965 tests (tests/cards: card-by-card suite)
docs/
  known_gaps.md   what is NOT faithfully implemented, and why
```

## Rules fidelity

All 110 cards have an event implementation. Constants were verified against the 2015
GMT Deluxe rulebook, the official FAQ v5, and cross-checked against four independent
open-source implementations; in 2026-12 it was compared decision by decision with the
open-source DeepStruggle engine in four rounds (see *Changes*). Details that are commonly implemented wrongly and are
handled correctly here:

- **Space race** uses Deluxe values, not 1st/2nd edition (which swap boxes 6–8 and pay
  4/2 for Lunar Orbit). Abilities belong to the first player to a box and are cancelled
  when the opponent arrives.
- **DEFCON restrictions apply to realignment as well as coups**, and Southeast Asia
  counts as Asia. The old printed board track omitted realignment and was wrong.
- **Military operations are netted**: when both players fall short only the difference is
  scored, not each shortfall separately.
- **Domination requires more countries *and* more battlegrounds**, plus at least one
  battleground and one non-battleground. The printed scoring-summary card was incomplete.
- **Influence placement reach is a snapshot** taken at the start of the action round, so
  influence placed this round cannot be chained outward to reach further countries.
- **A losing realignment costs the attacker** influence — the roll is symmetric.
- **Each realignment roll spends one operations point**: a 4-op card buys at most four
  rolls (the same country may be chosen again, and the player may pass early); the China
  Card's Asia bonus adds a fifth only when every roll was in Asia.
- **Free coups** in a named region (Junta, Ortega, Tear Down This Wall) ignore
  DEFCON geography and do not count toward required military operations, but still
  degrade DEFCON in a battleground (not a US one under Nuclear Subs). Che's coups are
  not free: they count toward military operations. "As if they played an N Ops card" events are normal
  operations: they do count, and DEFCON geography applies.
- **Final scoring** scores every region, excludes Southeast Asia (already inside Asia),
  and Europe control still wins outright.
- **An opponent's event taken first comes before the choice of operations**: playing a
  card that carries the opponent's event for operations, the phasing player picks the
  order (R 5.2); with the event first, influence / coup / realignment is chosen only
  after the event has resolved, against the DEFCON, map and hands it left.
- US setup is 25 influence **including Canada 2**, which is easy to miss.

### Known gaps

`docs/known_gaps.md` lists the remaining simplifications, the rulings taken where the
sources are silent or allow two readings (by the user, 2026-11-25 and 2026-12-03 to 12-10), and what is not yet covered (the
space race box values are checked against the track graphic in GMT's 20th Anniversary
rulebook). Nothing is silently approximated —
`Game(strict_events=True)` raises on any card with no handler, and the test suite asserts
full coverage.

Cards worded "on your opponent's next action round ..." go through a general deferred
trigger mechanism (`GameState.defer` / `Game._fire_deferred`) rather than per-card hacks;
We Will Bury You's cancellable victory points and Missile Envy's forced play both use it.

## Changes

**2026-12-10: the rule alignment merged into main (merge commit
`1ff530e`) -- read this first.** The four entries of 2026-12-03 to 12-10 below (branch
`rules/ops-after-event`, 37 commits, one ruling per commit) are now all on main.

- **What changed**: (1) with an opponent's event resolved first, the operations use
  (influence / coup / realignment) is chosen after the event (R 5.2); (2) 23 further
  changes where the rulebook, the FAQ and the printed cards allow two readings, each
  ruled by the user (more rulings keep the existing behaviour, pinned by tests): free coups and Nuclear Subs, Che, Red Scare/Purge and Latin
  American Death Squads discarded at once, the order of operations modifiers, the order
  and condition of an opponent's event, events that cannot occur now, realignment with
  no target, early stops in Puppet Governments and Latin American Debt Crisis, Star
  Wars, Flower Power, Grain Sales and UN Intervention, Missile Envy, region bonuses, the
  reshuffle moment and revealed hands, Defectors, traps and extra action rounds. Each
  is listed in the entries below and in `docs/known_gaps.md`.
- **On what basis**: the rulebook (R), FAQ v5 and the printed cards first; where they
  allow two readings, the user's ruling, choosing the reading of the open-source
  DeepStruggle engine so that the two engines can play each other under one rule set.
  The two engines were compared decision by decision from the same positions in four
  rounds (thousands to tens of thousands of games each). After the fourth, every rule
  difference the comparison found agrees except two known ones: when Star Wars itself
  may be played as an event (here: only with an event in the pile that can occur now),
  and when the Cuban Missile Crisis cancel is asked (same outcomes).
- **Interface**: the action vocabulary (237 keys) and the flat observation (3,081
  dimensions) are unchanged; some decisions gain options (`use:event`, `pass`, ...),
  and the observation gains `opponent_known_cards`; new API in the 2026-12-09 entry.
  Tests: 961 passed, 4 skipped.
- **Old game records**: `(seed, history)` recorded on `544e59a` or earlier almost
  always diverges on this version: after the first change alone 0.3% of 6,200 sampled
  games replayed as recorded, and even through a converter that maps old decisions to
  new ones only about 53% replayed exactly after the second round of rulings, fewer
  after the later two. **Replay old histories on `544e59a`**; data generated and models
  trained on the old engine should be regenerated on the new one where it matters.

**2026-12-10: the last three differences from the DeepStruggle engine ruled (behaviour
change; branch `rules/ops-after-event`).** A second cross-check of both engines over
10,000 games left three rule differences; the user ruled each, and
`tests/cards/test_mech_rule_alignment_3.py` pins them down.

- **Quagmire / Bear Trap** in an extra action round (Space Station, North Sea Oil): the
  round may be forgone, as outside a trap -- no discard, no roll, the trap stays. So may
  an extra round in which Missile Envy is owed; it then stays owed.
- **Defectors** resolves before the other headline only when the US headlines it (to
  cancel the USSR headline). Headlined by the USSR it takes its place by operations value,
  so a US SALT Negotiations or Star Wars headline resolves first and cannot reclaim it.
- **Unchanged, now pinned**: Flower Power scores a USSR war card the US takes with
  Missile Envy and uses for its operations (the copy of the DeepStruggle engine used for
  the cross-check was changed to match).

- **Decisions**: `pass` in the trap's questions in an extra round; a card choice (Missile
  Envy or `pass`) in an extra round with Missile Envy owed, which was played without one;
  the headline order above. **Vocabulary and encoding**: unchanged (237 keys, 3,081 dimensions).
- **Histories**: recorded histories diverge where a trapped player reaches an extra
  round or one with Missile Envy owed, or the USSR headlines Defectors against a US
  headline of 2 or more operations.

**2026-12-09: a second round of rulings aligned with the DeepStruggle engine (behaviour
change; branch `rules/ops-after-event`).** Playing both engines through the same
positions decision by decision found further differences; the user ruled each. One commit
per ruling; `tests/cards/test_mech_rule_alignment_2.py` pins each down (including the
rulings that keep ts-env as it was), and `docs/known_gaps.md` lists them.

- **Red Scare/Purge, Latin American Death Squads** go to the discard pile as soon as they
  are played (not underlined, R 2.2.5 / 7.3); the effect lasts to the end of the turn, so
  SALT Negotiations or Star Wars can reclaim them and a mid-turn reshuffle takes them
  along. Played by both players in one turn, both apply.
- **Operations modifiers** aggregate before the minimum of 1 (R 7.4): a 1-Op card under
  Red Scare/Purge and Vietnam Revolts is worth 1 in Southeast Asia; "as if 4 Ops" under
  Containment and Red Scare/Purge is worth 4.
- **An opponent's event**: "event first" is offered whenever its prerequisite is met, and
  its own condition is judged when it resolves (R 5.2): operations first may make it occur
  or stop it; unmet, a starred card is discarded, not removed.
- **An own or neutral event that cannot occur now** may be played to no effect (R 7.1,
  FAQ #100); a starred card is then discarded. Ask Not with nothing else in hand occurs.
- **Realignment** is offered as a card's use even with no target (forgoing the points).
- **Puppet Governments** may stop after any point.
- **Latin American Debt Crisis**: the USSR may double one country only, or none (two
  different countries at most).
- **Star Wars** may take a card whose event cannot occur now (no effect).
- **Flower Power** scores war cards whose event Missile Envy or Star Wars sets off, and its
  2 VP are settled with the war's own VP as one net award before the 20 VP check.
- **Grain Sales to Soviets** drawing UN Intervention in the headline returns it (FAQ #32).
- **Unchanged, now pinned**: an event resolved first that changes the player's modifiers
  counts for the operations after it; the Cuban Missile Crisis is offered for cancelling
  before an event's coup; Missile Envy returned by Grain Sales is still owed; SALT played
  through Grain Sales cannot reclaim it.

- **Decisions**: new options inside existing decisions only -- `use:event` in more
  card-use questions, `use:realign` with no target, `pass` in Puppet Governments and in
  Latin American Debt Crisis' doubling, more cards in Star Wars' choice -- and one
  question fewer (Grain Sales drawing UN Intervention in the headline). Events report the
  new outcomes in the log.
- **Vocabulary and encoding**: unchanged (237 keys, 3,081-dimensional flat encoding).
  Red Scare/Purge and Latin American Death Squads now show in the `effects` channel and
  the discard (or wherever they go next) at the same time; `unseen` counts such a card as
  hidden once it is back in the draw pile or the opponent's hand.
- **API**: `Game.raw_ops`, `card_raw_ops`, `ops_with_bonus`; `raw_ops=` on the operations
  helpers; `register(condition=...)` and `events.can_trigger` beside `playable_if` /
  `is_playable`; `Game.add_influence(allow_pass=...)`; `GameState.flower_power_due`.
- **Histories**: action histories recorded before this change diverge wherever one of
  these situations occurs, and a card discarded at once changes later reshuffles.

**2026-12-03: ten rulings aligned with the DeepStruggle engine (behaviour change; branch
`rules/ops-after-event`).** Ten points where the rulebook, FAQ and printed cards leave room
for two readings were ruled by the user the way the open-source DeepStruggle engine plays
them, so that the two engines can play and train against each other on the same rules.
One commit per ruling; `tests/cards/test_mech_rule_alignment.py` pins each down, and
`docs/known_gaps.md` lists them under the rulings.

- **Nuclear Subs** spares free coups too (Tear Down This Wall).
- **Che**'s coups count toward military operations (not "free" coups).
- **Latin American Death Squads** played by both players in one turn: both apply.
- **Defectors** gives the US 1 VP whenever its event occurs in a Soviet action round,
  whoever's card set it off (Five-Year Plan, Grain Sales, Star Wars included).
- **Missile Envy** with nothing to take still passes to the opponent, with the compulsion;
  a taken own or neutral event that cannot occur does nothing (no operations instead).
- **Region bonuses** (China Card, Vietnam Revolts) are in the budget from the start: the
  last printed point and the bonus may pay together for a 2-point placement.
- **Grain Sales to Soviets**: a USSR card it draws may be played with UN Intervention
  from the US hand.
- **Reshuffle** the moment the draw pile runs out, and both hands become known to the
  opponent at that moment (only the USSR's when Our Man in Tehran runs it out).

- **Decisions**: one new question, a yes/no "Play UN Intervention from your hand with
  <card>?" after Grain Sales' "play it?", asked only when possible. The `remaining`
  count of influence placements and realignments includes a region bonus from the start.
- **Vocabulary and encoding**: unchanged (237 keys, 3,081-dimensional flat encoding). The
  observation gains `opponent_known_cards`; the existing `opponent_hand` channel now also
  carries those cards, not only a hand revealed whole by a card in play.
- **Histories**: action histories recorded before this change diverge wherever one of the
  ten situations occurs; a reshuffle at a different moment changes every later draw.

**2026-12-03: with an opponent's event first, operations are chosen after it (behaviour
change; branch `rules/ops-after-event`).** R 5.2 lets the phasing player resolve the
opponent's event before or after the operations of the card that carries it. The engine
used to fix the operations use (influence, coup, realignment) first and only then ask
about the order, so after an event that lowered DEFCON a player could be held to a coup
chosen before it. The use is now chosen after the event (user ruling 2026-12-03).
`tests/cards/test_mech_ops_after_event.py` pins it down.

- **Decisions**: for a card carrying the opponent's playable event, the card-use decision
  offers `use:event` (the event first) next to the operations uses (operations first,
  event after) and the space race (no event). The separate yes/no question "Resolve the
  event before your operations?" is gone. After the event, a second card-use decision
  (`context["after_event"] = True`) offers the operations uses legal at that point; a
  single legal use is not asked. Before that choice, a player threatened by the Cuban
  Missile Crisis may cancel it again if a coup is possible. A player's own and neutral
  cards, the space race, the headline and the ops-first order are unchanged.
- **Vocabulary**: unchanged, no new key or decision type; `use:event` has the new
  meaning above on an opponent's card. Flat encoding unchanged.
- **Baselines**: `greedy` values an opponent's event first like its best operations use
  (a tie, so the order stays random, as before) and re-scores the use after the event;
  `safe_random` no longer treats an opponent's event first as riskier than after.
- **Histories are not replayable**: action histories recorded on `544e59a` or earlier
  diverge wherever an opponent's card was played for operations with its event playable,
  which is nearly every game.

**2026-11-25: rules audit (behaviour change; `rules-fix`).** An audit of the engine against
the Deluxe rulebook, FAQ v5 and the card texts, plus rulings from the user where the written
sources are missing, fixed the items below. `tests/test_engine_rules_fix.py` (one or more
tests per item) and the card-by-card suite `tests/cards/` (455 tests) pin them down; see
`docs/known_gaps.md` for the rulings and what remains.

- **Game end**: 20 VP ends the game the instant it is reached, from any source (the space
  race and Yuri and Samantha used to be missed); no decision is issued once the game is
  over; turn end checks military operations before held scoring cards; 20 VP at the end of
  turn 10 (China Card point, final scoring) is not an automatic win and final scoring is
  not clipped at 20.
- **DEFCON 1** from a coup loses for the phasing player (was: the coup maker), Cuban
  Missile Crisis aside.
- **Operations**: events worded "as if they played an N Ops card" are normal operations
  plays (ops modifiers, DEFCON geography, military operations); free coups in a named
  region ignore DEFCON geography (Tear Down This Wall in Europe); realignment needs
  opponent influence in the target; Vietnam Revolts' +1 in Southeast Asia is implemented;
  placement reach is the start-of-round snapshot even when an event resolves first.
- **Space race**: box 6 (discard a held card) is implemented; Man in Earth Orbit reveals
  the opponent's headline; Space Station / North Sea Oil give eight rounds (never nine),
  take effect mid-turn, and the extra round may be forgone.
- **Cards**: Warsaw Pact gives no protection; Shuttle Diplomacy only affects the Asia /
  Middle East scoring card, removes the battleground (chosen by the US) entirely and is
  ignored by final scoring and Summit; Formosan Resolution counts only for scoring; Quagmire / Bear Trap
  use modified ops, persist with no qualifying card and let scoring cards be played;
  NATO shields against Brush War and protects West Germany again after Tear Down This
  Wall; war cards count an adjacent superpower; De-Stalinization may stop early and
  relocate into USSR-controlled countries; Five-Year Plan only fires a playable US event;
  East European Unrest hits three countries; Cuban Missile Crisis needs 2 from one
  country and can be cancelled before any coup; Missile Envy uses modified ops, is a
  normal play, is discarded when spent, and its compulsion gives way to scoring cards;
  We Will Bury You scores before any US VP; Flower Power scores headlined war cards but
  not banned ones; China Card is never compelled (9.8) nor played over a due scoring card
  (9.5); Junta's realignments stay in one region; Che is a free coup; Nuclear Subs spares
  only operations coups; Wargames offers its "may"; The Reformer is 4 or 6; NORAD fires if
  DEFCON touched 2 during the round; Grain Sales can fetch Defectors to cancel an
  unresolved USSR headline.

- **Vocabulary**: unchanged (3,081-dimensional flat encoding unchanged). New uses of
  existing keys: `pass` on PLAY_CARD (China Card alone, optional extra round) and on
  REMOVE_INFLUENCE (De-Stalinization), DISCARD_CARD at turn end (box 6), CHOOSE_OPTION
  for Wargames and The Reformer, CHOOSE_COUNTRY for the US inside an Asia / Middle East
  scoring card (Shuttle Diplomacy's battleground, when there is more than one). The observation gains `own_headline` /
  `opponent_headline` (text view: a HEADLINES section), and some feature values change
  meaning slightly (`can_realign`, `can_place`, the `unseen` channel, region previews
  under Shuttle Diplomacy / Formosan Resolution).
- **Histories are not replayable**: action histories recorded on `6791b34` or earlier
  diverge on this engine. Keep a worktree of `6791b34` to rebuild positions from them.

**2026-10-08: realignment rolls count against the operations budget (behaviour change).**
`Game._realign_operation` never decremented its remaining count, so one realignment
operation offered unlimited rolls until the player passed (the prompt kept saying "4 roll(s)
left"), and the China Card's "+1 if all in Asia" branch was unreachable. Now each roll spends
one operations point and the operation ends after `ops` rolls (the same country may be chosen
again, and the player may pass early); the China Card's bonus roll is granted only when every
roll was in Asia. This covers card play, the China Card and events that grant operations
(free_operations, Grain Sales and others); the region-limited event realignments in `events/`
already counted down and are unchanged. New tests in `tests/test_realign_ops.py`.

- **Who is affected**: any agent that did not pass promptly inside a realignment rolled
  beyond its budget. `greedy` never chooses realignment as an operation, so its own play is unchanged,
  but results against opponents that do realign (`safe_random`, value-greedy agents, some
  language models) change, e.g. `greedy` vs `safe_random` above, 75.5% -> 81.5%.
- **Older recorded games may not replay**: an action history recorded on an earlier commit
  that contains a realignment beyond the budget (or exactly `ops` rolls followed by a `pass`)
  reaches a different decision or an illegal action on this version. To replay such records,
  or rebuild positions from `(seed, history)`, use the pre-fix commit **`515622c`** as a
  legacy checkout, e.g. `git worktree add ../ts-env-legacy 515622c`.
- **Baseline agents moved into the package**: `examples/baselines.py` moved to
  `twilight/baselines.py`, so a pip install provides `from twilight.baselines import
  GreedyAgent`; `examples/baselines.py` stays as a re-export shim.

## Game data and licence

The code is MIT licensed (see `LICENSE`).

**What the data is.** `twilight/data/map.json` and `twilight/data/cards.json` are a
structured record of public game facts of *Twilight Struggle* (Deluxe edition) -- the
information printed on the cards and in the rulebook: for the 84 countries, stability,
battleground status, regions (including Eastern, Western and Southeast Asian
sub-regions) and adjacency; for the 110 cards, number, name, operations value, side, war
period, whether the event removes the card from the game (asterisk), scoring region,
whether it may be headlined or held, and any fixed DEFCON change the event makes. Two
fields are this project's own: `summary`, a one-line description of each event written
for the text view and the tools, which is neither the card's wording nor a substitute
for it (the engine and the card-by-card tests in `tests/cards/` define the rules); and
`board_cell`, the schematic layout used by the visualiser, which does not reproduce the
board art.

**How far it has been checked.**

| Check | Scope | Result |
|---|---|---|
| Item-by-item programmatic comparison with the card and map data of DeepStruggle, an independent Twilight Struggle implementation (MIT) | 110 cards: number, name (ignoring case and punctuation), operations value, side, war period, removal, scoring card or not; 84 countries: stability, battleground, regions, adjacency, plus both superpowers' neighbours; 1,108 items | 0 differences; adjacency is symmetric, 84 countries, 29 battlegrounds, 121 adjacencies |
| Decision-by-decision differential test of the two engines (the same decisions replayed in both) | 10,000 games, about 2.5 million decision points | legal action sets agree at 99.94%, positions after resolution at 100.00%; every remaining difference was traced to a reading of the rules or a difference of representation and ruled on (one kept as a known difference by ruling), none to card or map data |
| Card-by-card behaviour tests | all 110 cards, `tests/cards/` | expectations follow the Deluxe rulebook (rule numbers), FAQ v5 and the card events; where those are silent the project's rulings apply, listed in `docs/known_gaps.md` |

The fields outside the comparison (may be headlined, may be held, resolves first in the
headline, optional-card flag, fixed DEFCON change) have no independent data source to
compare with and are covered only indirectly, by the card tests and the differential
test. We have not checked the data against physical cards one by one.

**Licence.** *Twilight Struggle*, its card text, board and artwork are the copyright and
trademarks of GMT Games and the designers. This project is not affiliated with or
endorsed by GMT Games. The repository contains no card text and no artwork; the MIT
licence covers this repository's code and its own writing and grants no rights in the
game itself.
