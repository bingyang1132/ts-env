"""Rulings of 2026-12-09 that align ts-env with the DeepStruggle engine (second round).

Each class is one ruling, found by playing both engines through the same positions
decision by decision. Where the rulebook, the FAQ or the printed Deluxe card settles the
point, the docstring quotes it ("PD" = printed Deluxe card, "R" = rule); the rest are
user rulings. Classes marked *pinned* hold behaviour that stays as it was.
"""

from __future__ import annotations

from _table import USA, USSR, Table
from twilight.decisions import DecisionType


# --------------------------------------------------------------------------- #
# N4: Red Scare/Purge and Latin American Death Squads go to the discard pile at once
# --------------------------------------------------------------------------- #


class TestTurnLongEventsAreDiscardedAtOnce:
    """R 2.2.5 / 7.3: only a card whose event title is underlined is displayed on the
    table while its effect lasts. Red Scare/Purge and Latin American Death Squads are
    neither underlined nor starred, so once played as an event they go to the discard
    pile while the effect lasts to the end of the turn (user ruling 2026-12-09). Shuttle
    Diplomacy, underlined, stays on the table."""

    def test_red_scare_is_discarded_and_its_effect_lasts(self):
        t = Table(turn=2)
        t.play(USSR, "Red Scare/Purge", "event")
        assert t.done
        assert t.where("Red Scare/Purge") == "discard+in_play"
        t.hand(USA, "Duck and Cover")
        assert t.g.effective_ops("Duck and Cover", USA) == 2
        t.turn_end()
        assert not t.s.in_play("Red Scare/Purge")
        assert t.s.discard.count("Red Scare/Purge") == 1

    def test_death_squads_is_discarded_and_its_effect_lasts(self):
        from twilight import rules

        t = Table(turn=4)
        t.play(USSR, "Latin American Death Squads", "event")
        assert t.where("Latin American Death Squads") == "discard+in_play"
        assert rules.coup_modifier(t.s, USSR, "Panama") == 1
        t.turn_end()
        assert t.in_cycle("Latin American Death Squads")

    def test_shuttle_diplomacy_stays_on_the_table(self):
        t = Table(turn=4)
        t.play(USA, "Shuttle Diplomacy", "event")
        assert t.where("Shuttle Diplomacy") == "in_play"

    def test_salt_negotiations_can_reclaim_it_the_same_turn(self):
        """PD #43: "reclaim one non-scoring card" from the discard pile."""
        t = Table(turn=4)
        t.play(USSR, "Red Scare/Purge", "event")
        t.play(USA, "Salt Negotiations", "event")
        assert "card:Red Scare/Purge" in t.keys()
        t.answer("card:Red Scare/Purge")
        assert t.where("Red Scare/Purge") == "usa_hand+in_play"

    def test_played_by_both_players_both_apply(self):
        """Reclaimed and played back by the other player in the same turn: each play's
        -1 applies to its own opponent (PD #31 "your opponent")."""
        t = Table(turn=4)
        t.hand(USSR, "Duck and Cover")
        t.hand(USA, "Decolonization")
        t.event(USSR, "Red Scare/Purge")
        t.event(USA, "Red Scare/Purge")
        assert t.g.effective_ops("Decolonization", USA) == 1
        assert t.g.effective_ops("Duck and Cover", USSR) == 2
        t.turn_end()
        assert not t.s.in_play("Red Scare/Purge")

    def test_played_for_operations_while_in_effect_is_discarded(self):
        """The card itself played again for operations while its effect lasts goes to
        the discard pile like any card (it used to vanish)."""
        t = Table(turn=2)
        t.effect("Red Scare/Purge", USSR, expires="end_of_turn")
        t.inf(usa={"Japan": 1})
        t.play(USA, "Red Scare/Purge", "influence", "country:Japan", "country:Japan", "country:Japan")
        assert t.done
        assert t.where("Red Scare/Purge") == "discard+in_play"

    def test_reshuffled_into_the_deck_it_is_unseen(self):
        """A card whose effect lasts but which sits in the draw pile is hidden."""
        from twilight.observe import observe

        t = Table(turn=2)
        t.effect("Red Scare/Purge", USSR, expires="end_of_turn")
        t.deck("Red Scare/Purge", "Duck and Cover")
        assert "Red Scare/Purge" in observe(t.s, USA).unseen
