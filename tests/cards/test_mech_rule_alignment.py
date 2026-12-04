"""Rulings of 2026-12-03 that align ts-env with the DeepStruggle engine.

Each class is one ruling. The user decided these points where the rulebook, the FAQ
and the printed Deluxe cards leave room for two readings; where the printed card text
settles it, the docstring quotes it ("PD" = printed Deluxe card).
"""

from __future__ import annotations

from _table import USA, USSR, Table
from twilight.decisions import DecisionType


# --------------------------------------------------------------------------- #
# U3: Nuclear Subs covers free coups too
# --------------------------------------------------------------------------- #


class TestNuclearSubsCoversFreeCoups:
    def test_tear_down_this_wall_free_coup_does_not_degrade(self):
        """PD #41: "US Coup attempts in Battleground Countries do not affect the DEFCON
        track for the remainder of the turn" -- every US coup attempt, the free coup
        Tear Down This Wall grants included (user ruling 2026-12-03). Poland (stab 3):
        6 + 3 = 9 > 6."""
        t = Table(turn=8, defcon=4)
        t.effect("Nuclear Subs", USA, expires="end_of_turn")
        t.inf(ussr={"Poland": 2})
        t.dice(6)
        t.play(USA, "Tear Down This Wall", "event")
        labels = {a.key: a.label for a in t.d.options}
        coup = next(k for k, label in labels.items() if "coup" in label)
        t.answer(coup, "country:Poland")
        assert t.s.inf(USSR, "Poland") == 0
        assert t.s.defcon == 4
        assert t.s.military_ops[USA] == 0, "still a free coup (R 8.2.5)"

    def test_without_nuclear_subs_the_free_coup_degrades(self):
        """R 6.3.5 / FAQ #96: a free coup in a battleground still degrades DEFCON."""
        t = Table(turn=8, defcon=4)
        t.inf(ussr={"Poland": 2})
        t.dice(6)
        t.play(USA, "Tear Down This Wall", "event")
        labels = {a.key: a.label for a in t.d.options}
        coup = next(k for k, label in labels.items() if "coup" in label)
        t.answer(coup, "country:Poland")
        assert t.s.defcon == 3


# --------------------------------------------------------------------------- #
# U4: Che's coups count toward military operations
# --------------------------------------------------------------------------- #


class TestCheCountsMilitaryOperations:
    def test_che_coup_earns_military_operations(self):
        """PD #107: "USSR may immediately make a Coup attempt using this card's
        Operations value" -- not worded as a free coup (contrast Junta's "free Coup
        attempt"), so R 8.2.5 does not apply and the coup counts toward military
        operations (user ruling 2026-12-03). Zimbabwe (stab 1): 6 + 3 > 2."""
        t = Table(turn=5)
        t.inf(usa={"Zimbabwe": 1})
        t.dice(6)
        t.play(USSR, "Che", "event", "country:Zimbabwe")
        t.finish_with()
        assert t.s.inf(USA, "Zimbabwe") == 0
        assert t.s.military_ops[USSR] == 3

    def test_both_coups_count_capped_at_five(self):
        """Both of Che's attempts count; the track stops at 5 (R 8.2.3)."""
        t = Table(turn=5)
        t.inf(usa={"Cameroon": 1, "Zimbabwe": 1})
        t.dice(6, 6)
        t.play(USSR, "Che", "event", "country:Cameroon", "country:Zimbabwe")
        assert t.done
        assert t.s.military_ops[USSR] == 5

    def test_che_triggered_by_the_us_counts_for_the_ussr(self):
        """The US plays Che for operations (influence first); the USSR's coup in the
        event still counts toward the USSR's military operations."""
        t = Table(turn=5)
        t.inf(usa={"Zimbabwe": 1, "Japan": 1})
        t.dice(6)
        t.play(USA, "Che", "influence", "country:Japan", "country:Japan", "country:Japan")
        assert t.d is not None and t.d.player is USSR
        t.answer("country:Zimbabwe")
        t.finish_with()
        assert t.s.military_ops[USSR] == 3
        assert t.s.military_ops[USA] == 0
