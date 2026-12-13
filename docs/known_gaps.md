# Known gaps

All 110 cards have an event handler, and `Game(strict_events=True)` raises if any card
lacks one. This page lists what is **not** faithfully implemented, the rulings the engine
follows where sources are silent or disagree, and what no test covers yet. A documented
gap is useful, a silent approximation is not.

The rules audit of 2026-11 (branch `rules-fix`) fixed every item it found; the fixes and
the rule behind each are listed in the README's *Changes* section. Regression tests:
`tests/test_engine_rules_fix.py` (named after the audit items, `test_b10_...`) and the
card-by-card suite `tests/cards/` (every expectation cites the card's event, restated in
our own words, or the rulebook or FAQ).

The rule alignment of 2026-12-03 to 12-10 (branch `rules/ops-after-event`, merged into
main as `1ff530e`) settled the points where the written sources allow two readings, by
user rulings that follow the open-source DeepStruggle engine; the two engines were
compared decision by decision from the same positions. Its rulings are marked with
their dates below; tests: `tests/cards/test_mech_ops_after_event.py` and
`tests/cards/test_mech_rule_alignment{,_2,_3}.py`. Two known differences from that
engine remain: when Star Wars itself may be played as an event (see *Star Wars*) and
when the Cuban Missile Crisis cancel is asked (see the table below; outcomes are the
same).

## Not implemented / simplified

| Item | What the engine does | Rule |
|---|---|---|
| Cuban Missile Crisis cancel timing | Offered at the start of the threatened player's action round and again before any coup they could be given (their own operations, an event's operations, a free coup), in either player's round. Not offered at other moments, where cancelling cannot change anything. | Card: "at any time"; FAQ #40 |
| "may" on beneficial effects | Some "may" / "up to" effects that can never hurt the player have no decline option: NORAD's and Cambridge Five's influence, Chernobyl naming a region, an "as if N Ops" operations play. De-Stalinization, Pershing II, Puppet Governments (stop after any point; user ruling 2026-12-09), Wargames, The Reformer, Summit, Junta, Che, Ortega, Tear Down This Wall, SALT and Our Man in Tehran do offer the choice. | Card texts |
| Forced choices | A decision with exactly one country and no pass is auto-resolved; card choices (`choose_card`) are always asked, even with one option. | Engine simplification |
| `Game.clone()` | Replays the action history (live generator frames cannot be copied). Exact, O(game length). | Engine |
| Turn Zero, promo cards | Not included in `twilight/data/cards.json` and not playable. Optional cards 104-110 are off unless `Game(optional_cards=True)`. | - |
| Cards in play are not in `state.removed` | A starred card that stays on the table (NATO, Formosan Resolution, The Iron Lady...) lives in `state.effects` until its effect ends; `test_every_card_is_always_accounted_for` checks every card is somewhere. Red Scare/Purge and Latin American Death Squads are in `state.effects` and, at the same time, in the discard pile (or wherever they went from there). | Engine convention |

## Rulings the engine follows

Sources: the 2nd-edition Deluxe rulebook (R), the designer-approved FAQ v5, the card
texts, and rulings given by the user on 2026-11-25 where the written sources could not
be found (the Deluxe rule 7.4.3 cited by the FAQ is not in any available copy).

- **"As if they played an N Ops card"** (CIA Created, Lone Gunman, ABM Treaty, Olympic
  Games boycott, Glasnost, KAL-007) is a normal operations play outside one's own round:
  the player's ops modifiers apply as to a card of that value (see *Operations
  modifiers*), DEFCON geography applies, a coup counts toward military operations
  and degrades DEFCON in a battleground, and DEFCON 1 loses for the phasing player (the
  player of the card). Grain Sales' own operations, UN Intervention and a card taken by
  Missile Envy are normal plays too. *User ruling, 2026-11-25.*
- **Free coups** in a named region (Junta, Ortega Elected, Tear Down This Wall)
  ignore DEFCON geography, still degrade DEFCON in a battleground, and do not count toward
  military operations. Che's coups are not free ("a Coup attempt using this card's
  Operations value"): they count toward the USSR's military operations. *R 6.3.5, 8.2.5;
  FAQ #47, #96; Che: user ruling 2026-12-03, replacing that of 2026-11-25.*
- **Nuclear Subs** spares every US coup attempt in a battleground: operations coups
  (including "as if N Ops" operations) and free coups (Tear Down This Wall) alike. *Card
  text "US Coup attempts"; user ruling 2026-12-03, replacing that of 2026-11-25.*
- **Latin American Death Squads** played by both players in one turn: both plays apply
  (+1 and -1 each way), so every coup there nets 0; a later play does not replace an
  earlier one. *User ruling 2026-12-03.* The same holds for **Red Scare/Purge**: each
  play takes one off its own opponent's cards. *User ruling 2026-12-09.*
- **Turn-long events that are not underlined** (Red Scare/Purge, Latin American Death
  Squads) go to the discard pile as soon as they are played; the effect lasts to the end
  of the turn. So SALT Negotiations or Star Wars can reclaim them in the same turn, and
  a reshuffle in mid-turn takes them into the new draw pile. Only an underlined card
  (Shuttle Diplomacy) is displayed on the table while its effect lasts; starred cards
  with a lasting effect stay on the table until it ends and then leave the game. *R
  2.2.5, 7.3; user ruling 2026-12-09.*
- **DEFCON 1** always loses for the phasing player (the headline's player in the headline
  phase); the only exception is the Cuban Missile Crisis, which loses for whoever
  initiates the coup. *R 8.1.3, FAQ #40, #62, #67.*
- **Quagmire / Bear Trap**: a held card with *modified* ops >= 2 must be discarded (a
  compelled Missile Envy first); with no such card the trap stays and only a scoring card
  may be played; with as many scoring cards as rounds left a scoring card is played
  instead of the discard. *Card text, FAQ #42/#44, R 7.4.2; scoring-card exceptions: user
  ruling 2026-11-25.* An extra action round (see *Extra action rounds*) may be forgone
  under a trap too: no discard, no roll, the trap stays. *User ruling 2026-12-10; as in
  the DeepStruggle engine.*
- **An opponent's event first**: when a card carrying the opponent's event is played for
  operations with the event first, the operations use (influence, coup, realignment) is
  chosen after the event has resolved, against the position it left; a player threatened
  by the Cuban Missile Crisis may cancel it again before that choice. At the card-use
  decision, `use:event` on such a card means event first and an operations use means
  operations first. *R 5.2; user ruling, 2026-12-03.* The order is offered even when the
  event's own condition is not met at the moment (Special Relationship without the UK,
  Kitchen Debates without a battleground lead), and the condition is judged when the
  event resolves: operations first may make it occur or stop it. An event that cannot
  occur then does nothing and a starred card is discarded, not removed. No order is
  offered when a prerequisite card has not been played (NATO, Solidarity) or another
  card bans the event (Socialist Governments after The Iron Lady), which the operations
  cannot change. *R 5.2; user ruling 2026-12-09.* The operations are worth what the
  modifiers give when they are conducted: an event resolved first that puts a modifier
  in force (Brezhnev Doctrine played through Grain Sales to Soviets) counts, one resolved
  after does not. *User ruling 2026-12-09.*
- **An own or neutral event that cannot occur now** may still be played as an event,
  to no effect: One Small Step when not behind, Kitchen Debates without the battleground
  lead, Our Man in Tehran without a Middle East country, Special Relationship without
  the UK, Wargames above DEFCON 2 (and Ask Not with nothing else in hand, which has no
  condition and so occurs, discarding nothing). A starred card played so is discarded,
  not removed. Only a missing prerequisite card (Solidarity, NATO) or a ban by another
  card bars the event. *R 7.1, FAQ #100; user ruling 2026-12-09.*
- **Realignment with no target** is offered as a card's use (the card-use question, a
  compelled Missile Envy included); choosing it forgoes the points, as passing at the
  first target already did. A coup is offered only with a target. Operations chosen
  after an opponent's event resolved first, or granted by an event, offer only what can
  be done. *R 6.0 ("all" keeps one card's operations from being divided); user ruling
  2026-12-09.*
- **Missile Envy** takes the holder's highest *modified* ops card. *User ruling,
  2026-11-25.* A card carrying the taker's opponent's event is used for a normal
  operations play; the compulsion lasts until Missile Envy is spent and gives way to a
  scoring card that must be played (FAQ). With nothing to take (an empty hand, or only
  scoring cards) the player gets nothing, but Missile Envy still passes to the opponent
  with the same compulsion. A taken card carrying the player's own or a neutral event
  whose event cannot occur now (Wargames above DEFCON 2, an event another card bans) does
  nothing and is discarded; it is not used for operations. UN Intervention taken in the
  headline phase, where it is never an event, is used for its operations. *User ruling
  2026-12-03.* Missile Envy drawn by Grain Sales to Soviets and returned is still owed.
  *Card text "this card"; user ruling 2026-12-09.*
- **Reshuffle**: the discard pile becomes the new draw pile the moment the last card is
  drawn -- in the deal, Ask Not or Our Man in Tehran -- not when a card is next needed;
  cards discarded afterwards wait for the following reshuffle. *R 4.3; user ruling
  2026-12-03.* At that moment both hands become known to the opponent (only the USSR's
  when Our Man in Tehran runs the pile out): every other card is public, so a perfect
  card counter could name them anyway. The observation lists those cards, while they
  stay in the hand, as `opponent_known_cards`, encoded in the existing `opponent_hand`
  channel; cards drawn later are hidden again. The `unseen` set is unchanged (still the
  opponent's hand plus the draw pile). *User ruling 2026-12-03.*
- **Extra action rounds** (Space Station, North Sea Oil: eight in all, not nine) may be
  forgone, trapped by Quagmire / Bear Trap or not, and with a compelled Missile Envy
  (which then stays owed for the next action round). *R 6.4.4; user ruling 2026-11-25;
  under a trap, 2026-12-10.*
- **Vietnam Revolts'** +1 applies to any USSR operations play spent entirely in Southeast
  Asia, "as if N Ops" events included, not to event placements (Decolonization,
  De-Stalinization). Stacks with the China Card (R 7.4 example). *User ruling,
  2026-11-25.*
- **Operations modifiers** are applied in aggregate: the printed value (or the "as if
  N Ops" value) plus Containment / Brezhnev Doctrine +1 (to a maximum of 4, or 5 for the
  China Card in Asia), Red Scare/Purge -1, the China Card's +1 in Asia and Vietnam
  Revolts' +1 in Southeast Asia, and only then Red Scare/Purge's minimum of 1. So a 1-Op
  card under Red Scare/Purge and Vietnam Revolts is worth 1 in Southeast Asia, and an
  "as if 4 Ops" play under Containment and Red Scare/Purge is worth 4. *R 7.4 and its
  example, 2015 Deluxe R 7.4.3; user ruling 2026-12-09.*
- **Region bonuses** (the China Card in Asia, Vietnam Revolts in Southeast Asia) are in
  the operations budget from the start: the last printed point and the bonus may pay
  together for a 2-point placement into an enemy-controlled country. A point spent
  outside the region withdraws that region's bonus and is offered only if the points
  spent so far still fit the budget without it. A coup takes the bonus when its target
  is in the region. *FAQ #6, R 7.4 example; user ruling 2026-12-03.*
- **NORAD** fires after an action round in which DEFCON moved to 2 at any point; a drop
  in the headline phase does not count. *Card text; headline: user ruling 2026-11-25.*
- **Chernobyl** names one of the six scoring regions, not a sub-region. *User ruling,
  2026-11-25.*
- **Wargames** at DEFCON 2: the player chooses to give 6 VP and end the game, give 6 VP
  and go on, or neither; the card leaves the game in every case, and level VP after the
  6 is a draw. Above DEFCON 2 the event does not occur and the card is discarded, not
  removed. *FAQ #100, R 5.2; user ruling 2026-11-25.*
- **The Reformer** adds 4 influence, or 6 if the USSR leads on VP and chooses 6; either
  way the chosen amount is placed in full (up to 2 per country; if fewer legal points
  exist, placement stops when none is left). *User ruling, 2026-11-25.*
- **Star Wars** fetching a USSR event: the US chooses the card, the USSR resolves it,
  and the US (phasing) carries DEFCON blame. *User ruling, 2026-11-25.* The US may take
  any non-scoring card whose prerequisite is met, one whose event's own condition is
  not met now included: that event does not occur and a starred card is discarded, not
  removed. Star Wars itself is playable as an event only with an event in the pile that
  can occur. *User ruling 2026-12-09.*
- **Grain Sales with UN Intervention**: a USSR card Grain Sales to Soviets draws (with
  operations, outside the headline) may be played with UN Intervention from the US
  hand: a second yes/no question after "play it?", asked only when possible. The drawn
  card's event does not occur, it and UN Intervention are discarded, and the US spends
  the drawn card's operations; Grain Sales' own operations are not used. *FAQ #32; user
  ruling 2026-12-03.*
- **Grain Sales drawing UN Intervention** in the headline phase returns it to the USSR
  hand without a question, and the US uses Grain Sales' own operations. *FAQ #32 Note;
  user ruling 2026-12-09.* Any other card drawn there may be played as usual (FAQ #67).
- **A card Grain Sales to Soviets draws** is played while Grain Sales is still
  resolving, so Grain Sales is not yet in the discard pile: Salt Negotiations played so
  cannot reclaim it. *User ruling 2026-12-09.*
- **Latin American Debt Crisis**: unless the US discards, the USSR doubles its
  influence in up to two different South American countries: it may stop after the
  first or before any (a `pass` in the country choice), and one country cannot be
  doubled twice. *User ruling 2026-12-09, revised the same day (it had been "two, no
  early stop"); as in the DeepStruggle engine.*
- **Defectors headlined by the US** resolves first and cancels the USSR headline, even
  one with more operations (FAQ #103). **Headlined by the USSR** it does nothing (FAQ
  #103) and takes its place by operations value like any headline (the US first on a
  tie): a US headline of SALT Negotiations (3) or Star Wars (2) resolves before it and
  cannot reclaim it. *User ruling 2026-12-10; as in the DeepStruggle engine.*
- **Grain Sales drawing Defectors** in the headline phase cancels the USSR headline if it
  has not resolved yet. *User ruling, 2026-11-25.*
- **Defectors in a Soviet action round** gives the US 1 VP whenever its event occurs
  there, whoever's card set it off: the USSR playing it for operations, Five-Year Plan
  discarding it, or the US itself playing it through Grain Sales to Soviets or Star
  Wars. Never on the space race, under UN Intervention, in the headline, or in the US's
  own action round (where the US may play it as an event with no effect). *User ruling
  2026-12-03.*
- **The Reformer / Glasnost**: Glasnost does not remove The Reformer (card text).
- **We Will Bury You**: the 3 VP are scored the moment the US's next action round
  commits to anything but a UN Intervention event -- its card choice, or, when that card
  is UN Intervention / Missile Envy / Star Wars / Grain Sales (which can still fetch UN
  Intervention), the first event, card use or operations play inside the chain that is
  not one -- before any US VP. With no such moment the end of the round settles them.
  *Card text; FAQ #50.*
- **Flower Power** scores every war card the US plays for operations or whose event
  occurs as a US play: as its own or neutral event, in the headline, taken by Missile
  Envy, or taken from the discard pile by Star Wars (a USSR war card included). A USSR
  war card Missile Envy takes is used for its operations: that is a US play of it for
  operations, scored when it is taken. Not on the space race, and not a war card whose
  event is banned (Arab-Israeli War after Camp David Accords). *Card #59, FAQ #59; user
  rulings 2026-12-09 and, for Missile Envy's operations, 2026-12-10.*
- **Olympic Games boycott** at DEFCON 2 loses for the sponsor (R 8.1.3 example).
- **Both players holding a scoring card** at turn end: the US wins (FAQ 8.5).
- **VP track**: every award is applied the moment it happens and reaching +/-20 ends
  the game on the spot (R 10.3.1); nothing is awarded after the game has ended, so the
  clip at +/-20 never changes a result. Settlements that score both sides at once apply
  the net difference: scoring cards (per region), the military operations check (R
  8.2.1) and final scoring (all regions plus the China Card, unclipped). Flower Power's
  2 VP for a war card whose event occurs as a US play are settled with the war's own VP
  as one net award, before the 20 VP check (a war that scores nothing pays them alone
  once it has resolved); a war card played for operations pays them when played. *User
  ruling 2026-12-09.* Other awards to both sides inside one card play (U2 Incident with
  UN Intervention) are separate awards in card order.
- **Final scoring**: 20 VP is not an automatic victory and the total is not clipped
  between regions; Europe control still wins outright. The China Card's turn-10 point is
  part of final scoring (R 10.3.2).

## Not verified / not covered

- **Space race box values: verified 2026-11-25.** The track graphic printed with rule
  6.4.1 in GMT's 20th Anniversary Hall of Fame Edition rulebook (p. 12; same box names and
  abilities as the Deluxe rule 6.4.4) reads, box 1 to 8: Earth Satellite 2 ops roll 1-3
  2/1; Animal in Space 2 ops 1-4 (two space cards per turn); Man in Space 2 ops 1-3 2/0;
  Man in Earth Orbit 2 ops 1-4 (opponent shows headline first); Lunar Orbit 3 ops 1-3
  3/1; Eagle/Bear Has Landed 3 ops 1-4 (discard a held card); Space Shuttle 3 ops 1-3
  4/2; Space Station 4 ops 1-2 2/0 (eight action rounds). The engine matches every box
  (`tests/cards/test_mech_space.py::TestTrackValues::test_full_track_table`). Source:
  <https://gmtwebsiteassets.s3.us-west-2.amazonaws.com/Twilight+Struggle+20th+Anniversary+HOF+Edition/Twilight+Struggle+20th+Ann_Rule+Book_WEB.pdf>.
  The Deluxe PDFs available here carry only the rule text, not the graphic.
- **Untested boundaries**: no tests yet for an event awarding VP after a DEFCON drop to
  1 in the same card.
- **Not yet ruled -- Flower Power and UN Intervention**: when the US plays UN
  Intervention with a USSR war card (cancelling its event and using its operations),
  Flower Power gives the USSR no VP. A war card taken by Missile Envy and used for its
  operations does score (see *Flower Power*), and the same reading could apply here;
  the DeepStruggle engine also gives nothing. Open question.

## Verifying coverage yourself

```bash
# every card has a handler, and strict mode never trips
python -m pytest tests/test_engine.py -q -k "event_handler or strict_mode"

# the card-by-card suite and the audit regression tests
python -m pytest tests/cards tests/test_engine_rules_fix.py -q

# 400 games with full invariant checking, including card conservation
python tools/random_play.py --games 400
```
