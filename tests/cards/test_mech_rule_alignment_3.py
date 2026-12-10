"""Rulings of 2026-12-10 that align ts-env with the DeepStruggle engine (fourth round).

The last three differences the second ten-thousand-game cross-check of the two engines
found (N20, N23, N11o). Each class is one ruling; where the rulebook, the FAQ or the
printed Deluxe card settles the point, the docstring quotes it ("PD" = printed Deluxe
card, "R" = rule); the rest are user rulings. Classes marked *pinned* hold behaviour that
stays as it was (the DeepStruggle engine was changed to match).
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
    """Space Station (R 6.4.8) and North Sea Oil (PD #86) give an eighth action round a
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
