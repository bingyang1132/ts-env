"""An opponent's event resolved first: the operations use is chosen after it (R 5.2).

R 5.2: when a card carrying the opponent's event is played for operations, "the phasing
player always decides whether the event is to take place before or after the
Operations are conducted." When the event goes first, the operations are conducted
after it, so how they are conducted (influence, coup, realignment) is decided after it
too, against the position the event left (user ruling, 2026-12-03).

At the card-use decision, an operations use (``use:influence`` / ``use:coup`` /
``use:realign``) means operations first and the event after; ``use:event`` means the
event first, followed by a second card-use decision (``context["after_event"]``) that
offers only the operations uses legal at that point.
"""

from __future__ import annotations

from _table import USA, USSR, Table
from twilight.decisions import DecisionType
from twilight.enums import WinReason


def _is_after_event(d) -> bool:
    return d is not None and d.type is DecisionType.CARD_USE and bool(
        d.context.get("after_event")
    )


class TestChoiceComesAfterTheEvent:
    def test_duck_and_cover_to_defcon_2_then_influence(self):
        """The ruling's example: the USSR plays Duck and Cover (US event) at DEFCON 3,
        event first; DEFCON falls to 2 and only then does the USSR choose how to use
        the 3 ops, so it can place influence instead of being held to a coup."""
        t = Table(turn=2, defcon=3)
        t.inf(usa={"Panama": 1, "Iran": 1}, ussr={"Poland": 1})
        t.play(USSR, "Duck and Cover", None)
        assert t.d.type is DecisionType.CARD_USE and t.d.player is USSR
        assert {"use:event", "use:influence", "use:coup"} <= set(t.keys())
        assert "first" in t.d.find("use:event").label

        t.answer("use:event")
        assert t.s.defcon == 2
        assert _is_after_event(t.d) and t.d.player is USSR
        assert t.d.context["card"] == "Duck and Cover" and t.d.context["ops"] == 3
        assert "use:event" not in t.keys() and "use:space" not in t.keys()

        t.answer("use:influence", "country:Poland", "country:Poland", "country:Poland")
        assert t.done and not t.s.is_over
        assert t.s.inf(USSR, "Poland") == 4 and t.s.defcon == 2
        assert t.where("Duck and Cover") == "discard"

    def test_operations_first_is_unchanged(self):
        """R 5.2, operations first: the USSR coups Iran at DEFCON 3 (DEFCON 2), then
        Duck and Cover's event takes DEFCON to 1 and the phasing USSR loses (R 8.1.3).
        The use is chosen once, with no separate timing question."""
        t = Table(turn=2, defcon=3)
        t.inf(usa={"Iran": 1}, ussr={"Poland": 1})
        t.dice(6)
        t.play(USSR, "Duck and Cover", "coup")  # Iran, the only target
        assert t.s.military_ops[USSR] == 3
        assert t.s.is_over and t.s.winner is USA and t.s.win_reason is WinReason.DEFCON
        assert t.done

    def test_a_single_legal_use_left_is_not_asked(self):
        """At DEFCON 2 the Middle East is closed to coups and realignments (R 8.1.5), so
        after Duck and Cover only influence is left and it is not asked for."""
        t = Table(turn=2, defcon=3)
        t.inf(usa={"Iran": 1}, ussr={"Poland": 1})
        t.play(USSR, "Duck and Cover", None)
        assert "use:coup" in t.keys(), "the coup in Iran is legal before the event"
        t.answer("use:event")
        assert t.s.defcon == 2
        assert t.d.type is DecisionType.PLACE_INFLUENCE and t.d.player is USSR

    def test_event_can_open_new_uses(self):
        """No USSR influence on the map: the US can neither coup nor realign. Fidel
        (USSR event) first gives the USSR Cuba, and the uses offered after the event
        include a coup and realignment there."""
        t = Table(turn=2)
        t.inf(usa={"Mexico": 1})
        t.play(USA, "Fidel", None)
        # Realignment is offered with no target, forgoing the points (user ruling
        # 2026-12-09); a coup is not.
        assert "use:coup" not in t.keys() and "use:realign" in t.keys()
        t.answer("use:event")
        assert t.s.inf(USSR, "Cuba") == 3
        assert _is_after_event(t.d) and t.d.player is USA
        assert {"use:influence", "use:coup", "use:realign"} == set(t.keys())
        t.answer("use:coup")  # Cuba, the only target
        assert t.done and t.s.military_ops[USA] == 2

    def test_opponent_decisions_inside_the_event_come_first(self):
        """CIA Created (US event) played by the USSR at DEFCON 3, event first: the US
        conducts its 1 op as a coup in Iran (a battleground, so DEFCON 2, R 6.3.4), and
        only then is the USSR asked how to use its card."""
        t = Table(turn=2, defcon=3)
        t.inf(usa={"Panama": 1}, ussr={"Iran": 1, "Poland": 1})
        t.dice(6)
        t.play(USSR, "CIA Created", "event")
        assert t.d.player is USA and t.d.type is DecisionType.CARD_USE
        assert not t.d.context.get("after_event")
        t.answer("use:coup")  # Iran, the only target
        assert t.s.defcon == 2
        assert _is_after_event(t.d) and t.d.player is USSR
        assert t.d.context["card"] == "CIA Created"
        t.answer("use:influence", "country:Poland")
        assert t.done and not t.s.is_over

    def test_game_ending_event_asks_nothing_more(self):
        """Duck and Cover first at DEFCON 2: DEFCON 1, the phasing USSR loses (R 8.1.3)
        and no operations question follows."""
        t = Table(turn=2, defcon=2)
        t.inf(ussr={"Poland": 1})
        t.play(USSR, "Duck and Cover", "event")
        assert t.s.is_over and t.s.winner is USA and t.s.win_reason is WinReason.DEFCON
        assert t.done
        assert t.where("Duck and Cover") == "discard"

    def test_ops_value_after_the_event(self):
        """R 7.4: the value used after the event is the card's value for the player at
        that point. Containment played by the USSR, event first, only helps US cards;
        the Red Scare/Purge the US has in play still takes 1 off (3 - 1 = 2)."""
        t = Table(turn=2)
        t.effect("Red Scare/Purge", USA, expires="end_of_turn")
        t.inf(usa={"Mexico": 1}, ussr={"Poland": 1})
        t.play(USSR, "Containment", None)
        assert t.d.context["ops"] == 2
        t.answer("use:event")
        assert t.s.in_play("Containment", owner=USA)
        assert _is_after_event(t.d) and t.d.context["ops"] == 2
        t.answer("use:influence", "country:Poland", "country:Poland")
        assert t.done and t.s.inf(USSR, "Poland") == 3


class TestOutsideTheRule:
    def test_own_event_has_no_operations_after_it(self):
        """A player's own card played for its event: R 5.2 concerns only an opponent's
        event, so no operations follow."""
        t = Table(turn=2)
        t.play(USSR, "Fidel", "event")
        assert t.done and t.s.inf(USSR, "Cuba") == 3

    def test_neutral_event_has_no_operations_after_it(self):
        """A neutral card played for its event: no operations follow."""
        t = Table(turn=2)
        t.play(USSR, "Arms Race", "event")
        assert t.done and t.where("Arms Race") == "discard"

    def test_space_race_does_not_trigger_the_event(self):
        """R 6.4.5: "Regardless of text on the card, an Event discarded to make a die
        roll to advance on the Space Race track is not implemented." """
        t = Table(turn=2, defcon=3)
        t.dice(6)
        t.play(USSR, "Duck and Cover", "space")
        assert t.done and t.s.defcon == 3 and t.s.space_race[USSR] == 0

    def test_opponent_card_in_the_headline_is_event_only(self):
        """R 4.5C: headline cards' "Events take place in this phase"; the opponent's card
        in the headline gives no operations."""
        t = Table(turn=2)
        t.hand(USSR, "Nasser")
        t.hand(USA, "Fidel")
        t.headline_phase()
        t.answer("card:Nasser", "card:Fidel")
        assert t.done and t.s.inf(USSR, "Cuba") == 3


class TestIndirectPlays:
    def test_grain_sales_nests(self):
        """Card #67 played by the USSR, event first: the US takes Fidel from the USSR hand
        and plays it, also event first (R 5.2 applies to the US's play of a USSR card);
        then the US chooses Fidel's use, and last the USSR chooses Grain Sales' use."""
        t = Table(turn=4)
        t.inf(usa={"Mexico": 1}, ussr={"Poland": 1})
        t.hand(USSR, "Fidel")
        t.play(USSR, "Grain Sales to Soviets", "event")
        assert t.d.type is DecisionType.CONFIRM and t.d.player is USA
        t.answer("yes")
        assert t.d.type is DecisionType.CARD_USE and t.d.player is USA
        assert "use:event" in t.keys()
        t.answer("use:event")
        assert t.s.inf(USSR, "Cuba") == 3
        assert _is_after_event(t.d) and t.d.player is USA
        assert t.d.context["card"] == "Fidel"
        t.answer("use:influence", "country:Mexico", "country:Mexico")
        assert _is_after_event(t.d) and t.d.player is USSR
        assert t.d.context["card"] == "Grain Sales to Soviets"
        assert t.s.playing_card == "Grain Sales to Soviets"
        t.answer("use:influence", "country:Poland", "country:Poland")
        assert t.done
        assert t.s.inf(USA, "Mexico") == 3 and t.s.inf(USSR, "Poland") == 3

    def test_cuban_missile_crisis_can_be_cancelled_before_the_choice(self):
        """Card #40 can be cancelled "at any time" (FAQ #40): the threatened USSR declined
        at the start of its round; after the event it may still buy the crisis off
        before choosing how to use the ops."""
        t = Table(turn=4)
        t.effect("Cuban Missile Crisis", USA, expires="end_of_turn")
        t.inf(usa={"Panama": 1}, ussr={"Cuba": 2, "Poland": 1})
        t.hand(USSR, "Duck and Cover")
        t.action_round(USSR)
        assert t.d.type is DecisionType.CONFIRM
        t.answer("no", "card:Duck and Cover", "use:event")
        assert t.s.defcon == 4
        assert t.d.type is DecisionType.CONFIRM and t.d.player is USSR
        assert t.d.context.get("card") == "Cuban Missile Crisis"
        t.answer("yes")
        assert not t.s.in_play("Cuban Missile Crisis") and t.s.inf(USSR, "Cuba") == 0
        assert _is_after_event(t.d)
