"""Rulings of 2026-12-10 that align ts-env with the DeepStruggle engine (fourth round).

The last three differences the second ten-thousand-game cross-check of the two engines
found (N20, N23, N11o). Each class is one ruling; where the rulebook, the FAQ or the
card's event settles the point, the docstring cites it ("R" = rule, quoted;
``Card #n`` = card number n, restated in our own words, the cards' own wording not
reproduced); the rest are user rulings. Classes marked *pinned* hold behaviour that
stays as it was (the copy of the DeepStruggle engine used for the cross-check was
changed to match).
"""

from __future__ import annotations

from _table import USA, USSR, Table
from twilight.decisions import DecisionType


# --------------------------------------------------------------------------- #
# N20: a trapped player may forgo an extra action round
# --------------------------------------------------------------------------- #


def _trapped_in_round(side, action_round: int, *, turn: int = 4) -> Table:
    """*side* trapped (Quagmire / Bear Trap) in *action_round*, with the Space Station."""
    t = Table(turn=turn, action_round=action_round)
    t.s.space_race = [8, 0] if side is USSR else [0, 8]
    t.effect("Quagmire" if side is USA else "Bear Trap", side)
    return t


class TestTrappedPlayerMayForgoAnExtraRound:
    """Space Station (R 6.4.8) and North Sea Oil (card #86) give an eighth action round a
    player "may" take; an extra round may be forgone (user ruling 2026-11-25). Under
    Quagmire / Bear Trap that holds too (user ruling 2026-12-10, as in the DeepStruggle
    engine): passing the extra round discards nothing, rolls nothing, and the trap
    stays. Only the extra rounds -- the eighth from turn 4, the seventh and eighth on
    turns 1-3 -- are optional; a trapped player's ordinary round is not."""

    def test_quagmire_in_the_eighth_round_may_pass(self):
        t = _trapped_in_round(USA, 8)
        t.hand(USA, "Duck and Cover", "Nasser")
        t.action_round(USA)
        assert t.d.type is DecisionType.DISCARD_CARD
        assert set(t.keys()) == {"card:Duck and Cover", "pass"}
        t.answer("pass")
        assert t.done
        assert sorted(t.s.hands[USA]) == ["Duck and Cover", "Nasser"], "nothing discarded"
        assert t.s.rng.rolls_made == [], "no escape roll"
        assert t.s.in_play("Quagmire"), "the trap stays"

    def test_the_discard_is_still_open_in_the_eighth_round(self):
        t = _trapped_in_round(USA, 8)
        t.hand(USA, "Duck and Cover", "Nasser")
        t.dice(3)
        t.action_round(USA).answer("card:Duck and Cover")
        assert t.done and not t.s.in_play("Quagmire")
        assert t.in_cycle("Duck and Cover")

    def test_bear_trap_in_the_eighth_round_may_pass(self):
        t = _trapped_in_round(USSR, 8)
        t.hand(USSR, "Fidel", "Decolonization")
        t.action_round(USSR)
        assert "pass" in t.keys()
        t.answer("pass")
        assert t.done and t.s.in_play("Bear Trap")
        assert sorted(t.s.hands[USSR]) == ["Decolonization", "Fidel"]

    def test_north_sea_oil_round_may_pass(self):
        t = Table(turn=8, action_round=8)
        t.effect("North Sea Oil", USA, extra_action_round_turn=8)
        t.effect("Quagmire", USA)
        t.hand(USA, "Duck and Cover")
        t.action_round(USA)
        assert set(t.keys()) == {"card:Duck and Cover", "pass"}

    def test_the_seventh_round_of_turn_two_is_extra_too(self):
        """U12: the Space Station gives rounds 7 and 8 on turns 1-3; both are extra."""
        t = _trapped_in_round(USA, 7, turn=2)
        t.hand(USA, "Duck and Cover")
        t.action_round(USA)
        assert "pass" in t.keys()

    def test_an_ordinary_round_may_not_pass(self):
        t = _trapped_in_round(USA, 7)
        t.hand(USA, "Duck and Cover", "Nasser")
        t.action_round(USA)
        assert set(t.keys()) == {"card:Duck and Cover"}

    def test_a_scoring_card_due_in_the_eighth_round_may_be_passed_too(self):
        """As outside a trap: the round is optional, holding the card is the player's
        risk (a scoring card held at the end of the turn loses)."""
        t = _trapped_in_round(USA, 8)
        t.hand(USA, "Duck and Cover", "Asia Scoring")
        t.action_round(USA)
        assert t.d.type is DecisionType.PLAY_CARD
        assert set(t.keys()) == {"card:Asia Scoring", "pass"}

    def test_no_qualifying_card_with_a_scoring_card_may_pass(self):
        t = _trapped_in_round(USA, 8)
        t.hand(USA, "Nasser", "Asia Scoring")
        t.action_round(USA)
        assert set(t.keys()) == {"card:Asia Scoring", "pass"}

    def test_compelled_missile_envy_stays_owed_when_the_round_is_passed(self):
        t = _trapped_in_round(USA, 8)
        t.hand(USA, "Missile Envy", "Duck and Cover")
        t.s.must_play[int(USA)] = "Missile Envy"
        t.action_round(USA)
        assert set(t.keys()) == {"card:Missile Envy", "pass"}
        t.answer("pass")
        assert t.done and t.s.must_play[int(USA)] == "Missile Envy"
        assert "Missile Envy" in t.s.hands[USA]


# --------------------------------------------------------------------------- #
# N23: Defectors resolves first only when the US headlines it
# --------------------------------------------------------------------------- #


def _headline(t: Table, ussr_card: str, usa_card: str) -> Table:
    t.headline_phase()
    picks = {USSR: ussr_card, USA: usa_card}
    while t.d is not None and t.d.type is DecisionType.HEADLINE:
        t.answer(f"card:{picks[t.d.player]}")
    return t


def _resolved_order(t: Table, *names: str) -> list[str]:
    seen = []
    for entry in t.s.log:
        for name in names:
            if f"headline resolves: {name}" in entry.text and name not in seen:
                seen.append(name)
    return seen


class TestDefectorsHeadlineOrder:
    """Card #103: a US headline of Defectors cancels the USSR headline, a scoring card
    included. Resolving first is how the US headline does that. Headlined by the
    USSR (FAQ #103: "Nothing") Defectors takes its place in the usual order -- the higher
    Headline Value first, the US on a tie (R 4.5 C) -- so a US headline of 2 or more Ops
    resolves before it, and SALT Negotiations or Star Wars cannot reclaim it (user
    ruling 2026-12-10, as in the DeepStruggle engine)."""

    def test_ussr_defectors_after_a_higher_us_headline(self):
        t = Table(turn=5)
        t.discard("Fidel", "Nasser")
        t.hand(USSR, "Defectors", "Blockade")
        t.hand(USA, "Salt Negotiations", "Decolonization")
        _headline(t, "Defectors", "Salt Negotiations")
        assert t.d is not None and t.d.player is USA
        assert "card:Defectors" not in t.keys(), "Defectors has not resolved yet"
        assert {"card:Fidel", "card:Nasser"} <= set(t.keys())
        t.finish_with()
        assert _resolved_order(t, "Defectors", "Salt Negotiations") == [
            "Salt Negotiations", "Defectors"
        ]
        assert t.in_cycle("Defectors")

    def test_ussr_defectors_and_star_wars(self):
        """Star Wars (2) ties with Defectors (2): the US first."""
        t = Table(turn=8)
        t.s.space_race = [1, 3]
        t.discard("Duck and Cover")
        t.hand(USSR, "Defectors", "Blockade")
        t.hand(USA, "Star Wars", "Decolonization")
        _headline(t, "Defectors", "Star Wars")
        assert t.d is not None and set(t.keys()) == {"card:Duck and Cover"}

    def test_ussr_defectors_ties_go_to_the_us(self):
        """Both 2 Ops: the US headline first."""
        t = Table(turn=2)
        t.inf(ussr={"Italy": 1})
        t.hand(USSR, "Defectors", "Fidel")
        t.hand(USA, "Truman Doctrine", "Duck and Cover")
        t.s.hands[USA].remove("Truman Doctrine")
        t.hand(USA, "Independent Reds")
        _headline(t, "Defectors", "Independent Reds")
        t.finish_with()
        assert _resolved_order(t, "Defectors", "Independent Reds") == [
            "Independent Reds", "Defectors"
        ]

    def test_ussr_defectors_before_a_lower_us_headline(self):
        """Defectors (2) still goes before a 1-Op US headline."""
        t = Table(turn=2)
        t.inf(ussr={"Italy": 1})
        t.hand(USSR, "Defectors", "Fidel")
        t.hand(USA, "Truman Doctrine", "Duck and Cover")
        _headline(t, "Defectors", "Truman Doctrine")
        t.finish_with()
        assert _resolved_order(t, "Defectors", "Truman Doctrine") == [
            "Defectors", "Truman Doctrine"
        ]

    def test_us_defectors_still_goes_first_and_cancels(self):
        """Unchanged: the US's Defectors cancels even a higher USSR headline (FAQ #103)."""
        t = Table(turn=2)
        t.inf(usa={"Italy": 3, "France": 2})
        t.hand(USSR, "Socialist Governments", "Fidel")
        t.hand(USA, "Defectors", "Duck and Cover")
        _headline(t, "Socialist Governments", "Defectors")
        assert t.done
        assert t.s.inf(USA, "Italy") == 3 and t.s.inf(USA, "France") == 2
        assert t.in_cycle("Socialist Governments") and t.in_cycle("Defectors")


# --------------------------------------------------------------------------- #
# N11o (pinned): Flower Power and a war card Missile Envy takes for its operations
# --------------------------------------------------------------------------- #


class TestPinnedFlowerPowerOnAWarMissileEnvyTakesForOperations:
    """Card #59: each later US play of a war card, for its event or its ops, gives the
    USSR 2 VP. A USSR war card the US takes with Missile Envy is used for its
    Operations (card #49): a US play of the war card for Operations, so the USSR gains
    2 VP, at once, as for any war card played for Operations (user ruling 2026-12-10;
    ts-env already did this; the copy of the DeepStruggle engine used for the
    cross-check was changed to match)."""

    def test_action_round(self):
        t = Table(turn=6)
        t.effect("Flower Power", USSR)
        t.hand(USSR, "Arab-Israeli War")
        t.inf(usa={"Japan": 1})
        t.play(USA, "Missile Envy", "event", "card:Arab-Israeli War")
        assert t.s.vp == 2, "scored when the card is played, before its operations"
        t.finish_with(lambda d: "country:Japan" if "country:Japan" in d.legal_keys
                      else d.legal_keys[0])
        assert t.s.vp == 2
        assert t.s.inf(USA, "Japan") > 1

    def test_headline(self):
        t = Table(turn=6)
        t.effect("Flower Power", USSR)
        t.hand(USSR, "Arab-Israeli War", "Nasser")
        t.hand(USA, "Missile Envy", "Decolonization")
        t.inf(usa={"Japan": 1})
        _headline(t, "Nasser", "Missile Envy")
        t.finish_with(lambda d: "country:Japan" if "country:Japan" in d.legal_keys
                      else d.legal_keys[0])
        assert t.s.vp == 2

    def test_twenty_ends_the_game_before_the_operations(self):
        t = Table(turn=6, vp=18)
        t.effect("Flower Power", USSR)
        t.hand(USSR, "Arab-Israeli War")
        t.play(USA, "Missile Envy", "event", "card:Arab-Israeli War")
        assert t.s.is_over and t.s.winner is USSR

    def test_after_camp_david_nothing(self):
        """FAQ #59 "unless made unplayable": Arab-Israeli War after Camp David Accords."""
        t = Table(turn=6)
        t.effect("Flower Power", USSR)
        t.effect("Camp David Accords", USA)
        t.hand(USSR, "Arab-Israeli War")
        t.inf(usa={"Japan": 1})
        t.play(USA, "Missile Envy", "event", "card:Arab-Israeli War")
        t.finish_with(lambda d: "country:Japan" if "country:Japan" in d.legal_keys
                      else d.legal_keys[0])
        assert t.s.vp == 0


# --------------------------------------------------------------------------- #
# N20b: the extra round may be forgone with a compelled Missile Envy too
# --------------------------------------------------------------------------- #


class TestCompelledMissileEnvyInAnExtraRound:
    """The ruling of 2026-11-25 (an extra action round may be forgone) did not reach a
    round in which Missile Envy is owed: the card was played at once. The opponent must
    spend Missile Envy for operations in its next action round (card #49) -- forgone, the
    extra round plays nothing, and Missile Envy stays owed for the next one, as in the
    DeepStruggle engine (found while aligning N20, 2026-12-10)."""

    def _table(self, action_round: int) -> Table:
        t = Table(turn=4, action_round=action_round)
        t.s.space_race = [0, 8]
        t.hand(USA, "Missile Envy", "Duck and Cover")
        t.s.must_play[int(USA)] = "Missile Envy"
        return t

    def test_the_eighth_round_offers_missile_envy_or_pass(self):
        t = self._table(8)
        t.action_round(USA)
        assert t.d.type is DecisionType.PLAY_CARD
        assert set(t.keys()) == {"card:Missile Envy", "pass"}
        t.answer("pass")
        assert t.done
        assert t.s.must_play[int(USA)] == "Missile Envy" and "Missile Envy" in t.s.hands[USA]

    def test_played_it_is_still_for_operations(self):
        t = self._table(8)
        t.action_round(USA).answer("card:Missile Envy")
        assert t.d.type is DecisionType.CARD_USE
        assert "use:event" not in t.keys()

    def test_an_ordinary_round_still_plays_it_at_once(self):
        t = self._table(7)
        t.action_round(USA)
        assert t.d.type is DecisionType.CARD_USE, "no card choice: Missile Envy is compelled"
