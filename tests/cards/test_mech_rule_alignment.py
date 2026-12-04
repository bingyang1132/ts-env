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
