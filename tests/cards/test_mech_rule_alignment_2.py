"""Rulings of 2026-12-09 that align ts-env with the DeepStruggle engine (second round).

Each class is one ruling, found by playing both engines through the same positions
decision by decision. Where the rulebook, the FAQ or the card's event settles the
point, the docstring cites it ("R" = rule, quoted; ``Card #n`` = card number n, restated
in our own words, the cards' own wording not reproduced); the rest are user rulings. Classes marked *pinned* hold behaviour that stays as it was.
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
        """Card #43: the player takes back one non-scoring card from the discard pile."""
        t = Table(turn=4)
        t.play(USSR, "Red Scare/Purge", "event")
        t.play(USA, "Salt Negotiations", "event")
        assert "card:Red Scare/Purge" in t.keys()
        t.answer("card:Red Scare/Purge")
        assert t.where("Red Scare/Purge") == "usa_hand+in_play"

    def test_played_by_both_players_both_apply(self):
        """Reclaimed and played back by the other player in the same turn: each play's
        -1 applies to its own opponent (card #31 targets the player's opponent)."""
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


# --------------------------------------------------------------------------- #
# N5 + N8: operations modifiers in aggregate (R 7.4)
# --------------------------------------------------------------------------- #


def _placements(t: Table, country: str) -> int:
    if t.d is not None and t.d.type is DecisionType.CARD_USE:
        t.answer("use:influence")
    n = 0
    while t.d is not None and t.d.type is DecisionType.PLACE_INFLUENCE:
        t.answer(f"country:{country}")
        n += 1
    return n


class TestOperationsModifiersInAggregate:
    """R 7.4: "These modifiers should be applied in aggregate, and can modify 'The China
    Card'." The value is the printed one plus every modifier summed -- Containment /
    Brezhnev Doctrine +1 (to a maximum of 4, or 5 for the China Card in Asia), Red
    Scare/Purge -1, the China Card's +1 in Asia, Vietnam Revolts' +1 in Southeast Asia
    -- and only then held to Red Scare/Purge's minimum of 1 (user ruling 2026-12-09, as
    in the DeepStruggle engine). "As if N Ops" operations are those of an N-Ops card
    (2015 Deluxe R 7.4.3)."""

    def test_one_op_card_in_southeast_asia_under_red_scare_and_vietnam_is_one(self):
        """N5: 1 - 1 + 1 = 1, not max(1, 1 - 1) + 1 = 2."""
        t = Table(turn=2)
        t.effect("Vietnam Revolts", USSR, expires="end_of_turn")
        t.effect("Red Scare/Purge", USA, expires="end_of_turn")
        t.inf(ussr={"Vietnam": 1})
        t.play(USSR, "Romanian Abdication", "influence")
        assert _placements(t, "Vietnam") == 1
        assert t.done

    def test_the_same_coup_in_southeast_asia_is_one_op(self):
        """Thailand (stab 2, US 4): roll 6 + 1 - 4 = 3 removes 3 of the 4."""
        t = Table(turn=2)
        t.effect("Vietnam Revolts", USSR, expires="end_of_turn")
        t.effect("Red Scare/Purge", USA, expires="end_of_turn")
        t.inf(usa={"Thailand": 4})
        t.dice(6)
        t.play(USSR, "Romanian Abdication", "coup")  # Thailand, the only target
        assert t.done
        assert t.s.inf(USA, "Thailand") == 1

    def test_the_same_realignment_budget_is_one_roll(self):
        t = Table(turn=2)
        t.effect("Vietnam Revolts", USSR, expires="end_of_turn")
        t.effect("Red Scare/Purge", USA, expires="end_of_turn")
        t.inf(ussr={"Laos/Cambodia": 1}, usa={"Thailand": 8})
        t.dice(6, 1)
        t.play(USSR, "Romanian Abdication", "realign", "country:Thailand")
        assert t.s.inf(USA, "Thailand") > 0, "a second roll would have a target"
        assert t.done

    def test_as_if_one_op_in_southeast_asia_under_both_is_one(self):
        """Lone Gunman's operations as if with a 1-op card, under the same two effects."""
        t = Table(turn=4)
        t.effect("Vietnam Revolts", USSR, expires="end_of_turn")
        t.effect("Red Scare/Purge", USA, expires="end_of_turn")
        t.inf(ussr={"Vietnam": 1})
        t.play(USSR, "Lone Gunman", "event")
        assert _placements(t, "Vietnam") == 1
        assert t.done

    def test_as_if_four_ops_under_containment_and_red_scare_is_four(self):
        """N8: ABM Treaty for the US under its Containment and the USSR's Red Scare:
        4 + 1 - 1 = 4, as for a printed 4-Ops card (it was 3)."""
        t = Table(turn=4)
        t.effect("Containment", USA, expires="end_of_turn")
        t.effect("Red Scare/Purge", USSR, expires="end_of_turn")
        t.inf(usa={"Japan": 1})
        t.play(USA, "ABM Treaty", "event")
        assert _placements(t, "Japan") == 4

    def test_as_if_four_ops_under_brezhnev_alone_stays_four(self):
        t = Table(turn=4)
        t.effect("Brezhnev Doctrine", USSR, expires="end_of_turn")
        t.inf(ussr={"Poland": 1})
        t.play(USSR, "ABM Treaty", "event")
        assert _placements(t, "Poland") == 4

    def test_rule_7_4_examples_and_china_card_combinations(self):
        """Every combination, against the aggregate model. (printed, side, china card,
        bonus regions active) -> budget."""
        from twilight.enums import Side

        cases = [
            # R 7.4 example: China Card in Southeast Asia, Vietnam +1, Red Scare -1.
            (dict(vietnam=True, purge=True), "china", ("asia", "sea"), 5),
            (dict(raise_=True), "china", ("asia",), 5),
            (dict(raise_=True), "china", (), 4),
            (dict(purge=True), "china", ("asia",), 4),
            (dict(raise_=True, purge=True), "china", ("asia",), 5),
            (dict(raise_=True, vietnam=True), "china", ("asia", "sea"), 6),
            (dict(raise_=True, vietnam=True), 3, ("sea",), 5),
            (dict(raise_=True), 4, (), 4),
            (dict(raise_=True, purge=True), 4, (), 4),
            (dict(purge=True), 1, (), 1),
            (dict(purge=True, vietnam=True), 1, ("sea",), 1),
            (dict(purge=True, vietnam=True), 2, ("sea",), 2),
            (dict(raise_=True, purge=True, vietnam=True), 1, ("sea",), 2),
        ]
        for mods, printed, regions, want in cases:
            t = Table(turn=2)
            if mods.get("raise_"):
                t.effect("Brezhnev Doctrine", USSR, expires="end_of_turn")
            if mods.get("purge"):
                t.effect("Red Scare/Purge", USA, expires="end_of_turn")
            if mods.get("vietnam"):
                t.effect("Vietnam Revolts", USSR, expires="end_of_turn")
            if printed == "china":
                plain = t.g.effective_ops("The China Card", Side.USSR)
                raw = t.g.card_raw_ops("The China Card", Side.USSR)
            else:
                plain = t.g.event_ops(printed, Side.USSR)
                raw = t.g.raw_ops(printed, Side.USSR)
            got = t.g.ops_with_bonus(plain, raw, len(regions))
            assert got == want, (mods, printed, regions, got)


# --------------------------------------------------------------------------- #
# N16 (pinned): an event resolved first that changes the player's own modifiers
# --------------------------------------------------------------------------- #


class TestEventFirstChangesTheOperationsValue:
    """Strictly in order (user ruling 2026-12-09): with the opponent's event first, the
    operations are conducted after it, at the value the modifiers give then; with the
    operations first, the event's modifiers come too late. The USSR plays Grain Sales to
    Soviets (2 Ops); the US draws Brezhnev Doctrine from the USSR hand and plays it for
    operations, so the USSR's Brezhnev Doctrine occurs."""

    def _grain_sales(self, use: str) -> Table:
        t = Table(turn=4)
        t.inf(ussr={"Poland": 1}, usa={"Japan": 1})
        t.hand(USSR, "Brezhnev Doctrine")
        t.picks("Brezhnev Doctrine")
        return t

    def test_event_first_operations_take_the_new_modifier(self):
        t = self._grain_sales("event")
        t.play(USSR, "Grain Sales to Soviets", "event", "yes", "use:influence")
        while t.d.type is DecisionType.PLACE_INFLUENCE and t.d.player is USA:
            t.answer("country:Japan")
        assert t.s.in_play("Brezhnev Doctrine", owner=USSR)
        assert t.d.context.get("after_event") and t.d.context["ops"] == 3
        assert _placements(t, "Poland") == 3

    def test_operations_first_do_not(self):
        t = self._grain_sales("influence")
        t.play(USSR, "Grain Sales to Soviets", "influence", "country:Poland", "country:Poland")
        assert t.d.player is USA, "two points placed, then the US event"
        t.answer("yes", "use:influence")
        while t.d is not None and t.d.type is DecisionType.PLACE_INFLUENCE:
            t.answer("country:Japan")
        assert t.s.inf(USSR, "Poland") == 3


# --------------------------------------------------------------------------- #
# N2 + N13: an opponent's event -- order always chosen, condition judged when it resolves
# --------------------------------------------------------------------------- #


class TestOpponentEventConditionWhenItResolves:
    """R 5.2: "The phasing player always decides whether the event is to take place
    before or after the Operations are conducted." and "If a card play triggers an
    opponent's Event, but that Event cannot occur because a prerequisite card has not
    been played, or a condition expressed in the Event has not been met, the Event does
    not occur. In this instance, cards with an asterisk Event (marked *) are returned to
    the discard pile". The order is offered even when the condition is not met now, and
    the condition is judged when the event resolves (user ruling 2026-12-09, as in the
    DeepStruggle engine). A prerequisite card that has not been played cannot change
    during the play, so no order is offered then (as there)."""

    def test_order_offered_though_the_condition_is_not_met_now(self):
        """Special Relationship without US control of the UK."""
        t = Table(turn=2)
        t.inf(ussr={"Poland": 1})
        t.play(USSR, "Special Relationship", None)
        assert "use:event" in t.keys()
        t.answer("use:event")
        assert t.s.inf(USA, "Canada") == 0, "the event did nothing; now the ops"
        assert _placements(t, "Poland") == 2
        assert t.done
        assert t.in_cycle("Special Relationship")
        assert t.s.inf(USA, "Canada") == 0 and t.s.vp == 0

    def test_starred_card_whose_event_cannot_occur_is_discarded(self):
        """Kitchen Debates* with the US not ahead on battlegrounds, event first."""
        t = Table(turn=4)
        t.inf(ussr={"Poland": 1})
        t.play(USSR, "Kitchen Debates", None, then="influence")
        assert "use:event" in t.keys()
        t.answer("use:event", "country:Poland")
        assert t.done
        assert t.s.vp == 0
        assert t.in_cycle("Kitchen Debates"), "R 5.2: returned to the discard pile"

    def test_operations_first_that_break_the_condition_stop_the_event(self):
        """N13: the USSR spends Kitchen Debates' 1 Op first and wins Iran by a coup; the
        US no longer leads on battlegrounds, so the event does not occur."""
        t = Table(turn=4, defcon=4)
        t.inf(usa={"Iran": 1, "Pakistan": 2}, ussr={"Iraq": 1})
        t.dice(6)
        t.play(USSR, "Kitchen Debates", "coup", "country:Iran")
        assert t.done
        assert t.s.vp == 0
        assert t.in_cycle("Kitchen Debates")

    def test_operations_first_that_meet_the_condition_let_the_event_occur(self):
        """The other way: the USSR realigns in the UK and loses the roll; its influence
        there goes, the US now controls the UK, and Special Relationship occurs."""
        t = Table(turn=2)
        t.inf(usa={"UK": 5, "Canada": 2}, ussr={"UK": 3})
        t.dice(1, 6)
        t.play(USSR, "Special Relationship", "realign", "country:UK")
        if t.d is not None and t.d.type is DecisionType.REALIGN_TARGET:
            t.answer("pass")
        assert t.s.inf(USSR, "UK") == 0
        assert t.d is not None and t.d.player is USA
        assert t.d.type is DecisionType.PLACE_INFLUENCE, "1 US influence next to the UK"

    def test_condition_met_at_play_but_not_after_the_ops(self):
        """And with the event first it would still have occurred."""
        t = Table(turn=4, defcon=4)
        t.inf(usa={"Iran": 1, "Pakistan": 2}, ussr={"Iraq": 1})
        t.play(USSR, "Kitchen Debates", "event", then="coup")
        assert t.s.vp == -2

    def test_no_order_without_a_prerequisite_card(self):
        """NATO without the Marshall Plan or the Warsaw Pact: no event first."""
        t = Table(turn=2)
        t.play(USSR, "NATO", None)
        assert "use:event" not in t.keys()


# --------------------------------------------------------------------------- #
# Own and neutral events that cannot occur now may still be played as events
# --------------------------------------------------------------------------- #


class TestOwnEventThatCannotOccurMayBePlayed:
    """R 7.1: "A player may play a card as an Event instead of Operations." FAQ #100:
    "Can Wargames be played as an event for no effect at DEFCON 3-5 to remove it from
    the deck? A. Wargames is only considered used when DEFCON is at 2. The 'IF' makes
    the impact of the card conditional. Therefore, it would not be removed if DEFCON was
    at 3-5." So an own or neutral card whose "If ..." is not met may be played as its
    event, to no effect, and a starred card is then discarded, not removed (user ruling
    2026-12-09, as in the DeepStruggle engine under the rules its network was trained
    with; consistent with Defectors in the US's own round). A prerequisite card that has
    not been played still bars the event."""

    def test_one_small_step_not_behind(self):
        t = Table(turn=4)
        t.s.space_race = [1, 1]
        t.play(USA, "One Small Step...", None)
        assert "use:event" in t.keys()
        t.answer("use:event")
        assert t.done
        assert t.s.space_race == [1, 1]
        assert t.in_cycle("One Small Step...")

    def test_kitchen_debates_without_the_lead_is_discarded_not_removed(self):
        t = Table(turn=4)
        t.play(USA, "Kitchen Debates", None)
        assert "use:event" in t.keys()
        t.answer("use:event")
        assert t.done and t.s.vp == 0
        assert t.in_cycle("Kitchen Debates")

    def test_wargames_above_defcon_2(self):
        t = Table(turn=8, defcon=4)
        t.play(USSR, "Wargames", None)
        assert "use:event" in t.keys()
        t.answer("use:event")
        assert t.done and not t.s.is_over
        assert t.in_cycle("Wargames")

    def test_our_man_in_tehran_without_a_middle_east_country(self):
        t = Table(turn=4)
        t.deck("Duck and Cover", "Arms Race")
        t.play(USA, "Our Man In Tehran", None)
        assert "use:event" in t.keys()
        t.answer("use:event")
        assert t.done
        assert len(t.s.deck) == 2
        assert t.in_cycle("Our Man In Tehran")

    def test_special_relationship_without_the_uk(self):
        t = Table(turn=4)
        t.play(USA, "Special Relationship", None)
        assert "use:event" in t.keys()
        t.answer("use:event")
        assert t.done and t.s.vp == 0
        assert t.in_cycle("Special Relationship")

    def test_ask_not_with_nothing_else_in_hand(self):
        """No "If" on the card: the event occurs, discarding nothing, and leaves."""
        t = Table(turn=4)
        t.play(USA, "Ask Not What Your Country Can Do For You...", None)
        assert "use:event" in t.keys()
        t.answer("use:event")
        assert t.done
        assert t.gone_for_good("Ask Not What Your Country Can Do For You...")

    def test_greedy_baseline_does_not_waste_the_card(self):
        from twilight.baselines import GreedyAgent

        t = Table(turn=4)
        t.s.space_race = [1, 1]
        t.inf(usa={"Japan": 1})
        t.play(USA, "One Small Step...", None)
        action, _ = GreedyAgent(seed=0).act(t.g, t.d)
        assert action.key != "use:event"

    def test_a_missing_prerequisite_still_bars_the_event(self):
        """Card #101 Solidarity: its event needs the John Paul II Elected Pope event
        to be in effect."""
        t = Table(turn=8)
        t.play(USA, "Solidarity", None)
        assert "use:event" not in t.keys()


# --------------------------------------------------------------------------- #
# N7: realignment offered as a card's use even with no target
# --------------------------------------------------------------------------- #


class TestRealignmentWithoutATarget:
    """R 6.0: "the player must choose to use all of the Operations points on one of the
    following options" -- "all" only keeps one card's operations from being divided,
    and a player may make fewer realignment rolls than the card allows (and none: the
    first target already offers to pass). So realignment is offered as a card's use
    even when there is nothing to realign, and choosing it forgoes the points (user
    ruling 2026-12-09, as in the DeepStruggle engine). A coup, which has no way to
    stop, still needs a target; operations chosen after an opponent's event resolved
    first, or granted by an event, keep offering only what can be done."""

    def test_offered_and_forgoes_the_points(self):
        t = Table(turn=2)
        t.inf(usa={"Japan": 1})
        t.play(USA, "Duck and Cover", None)
        assert "use:realign" in t.keys()
        assert "use:coup" not in t.keys()
        t.answer("use:realign")
        assert t.done
        assert t.s.inf(USA, "Japan") == 1 and t.in_cycle("Duck and Cover")

    def test_operations_first_then_the_opponent_event(self):
        t = Table(turn=2)
        t.inf(usa={"Japan": 1})
        t.play(USA, "Fidel", "realign")
        assert t.done
        assert t.s.inf(USSR, "Cuba") == 3, "Fidel's event after the empty realignment"

    def test_not_offered_after_an_event_resolved_first(self):
        """Suez Crisis first (nothing of the US's to remove); with no USSR influence
        anywhere the only operations left are influence, so nothing is asked."""
        t = Table(turn=2)
        t.inf(usa={"Japan": 1})
        t.play(USA, "Suez Crisis", "event")
        assert t.d.type is DecisionType.PLACE_INFLUENCE

    def test_coup_still_needs_a_target(self):
        t = Table(turn=2)
        t.inf(usa={"Japan": 1})
        t.play(USA, "Duck and Cover", None)
        assert "use:coup" not in t.keys()


# --------------------------------------------------------------------------- #
# N6: Puppet Governments may stop early
# --------------------------------------------------------------------------- #


class TestPuppetGovernmentsMayStopEarly:
    """Card #66: the US may place 1 influence in each of three countries empty of
    both sides' influence. FAQ #100: "The word 'may' is meant to communicate
    options not requirements." The US may stop after any point, none included (user
    ruling 2026-12-09, as in the DeepStruggle engine)."""

    def test_pass_at_once(self):
        t = Table(turn=4)
        t.play(USA, "Puppet Governments", "event")
        assert "pass" in t.keys()
        t.answer("pass")
        assert t.done
        assert sum(t.s.influence[USA]) == 0
        assert t.gone_for_good("Puppet Governments")

    def test_stop_after_one(self):
        t = Table(turn=4)
        t.play(USA, "Puppet Governments", "event", "country:Burma")
        assert "pass" in t.keys() and "country:Burma" not in t.keys()
        t.answer("pass")
        assert t.done and sum(t.s.influence[USA]) == 1

    def test_three_as_before(self):
        t = Table(turn=4)
        t.play(USA, "Puppet Governments", "event", "country:Burma", "country:Kenya")
        t.answer("country:Haiti")
        assert t.done and sum(t.s.influence[USA]) == 3


# --------------------------------------------------------------------------- #
# N14: Star Wars may take an event that cannot occur now
# --------------------------------------------------------------------------- #


class TestStarWarsMayTakeAnEventThatCannotOccur:
    """Card #85: when the US leads the space race, it picks a non-scoring card from the
    discard pile and that card's event takes effect at once. Any non-scoring card whose prerequisite is met may be chosen, its
    event's own condition unmet included; that event then does not occur and a starred
    card is discarded, not removed (user ruling 2026-12-09, as in the DeepStruggle
    engine). Star Wars itself is still not playable as an event when no card in the
    pile has an event that can occur (unchanged)."""

    def _table(self, *discard: str) -> Table:
        t = Table(turn=8)
        t.s.space_race = [1, 3]
        t.discard(*discard)
        return t

    def test_an_event_that_cannot_occur_may_be_chosen(self):
        t = self._table("Duck and Cover", "Kitchen Debates", "One Small Step...")
        t.play(USA, "Star Wars", "event")
        assert {"card:Duck and Cover", "card:Kitchen Debates", "card:One Small Step..."} <= set(t.keys())
        t.answer("card:Kitchen Debates")
        assert t.done and t.s.vp == 0
        assert t.in_cycle("Kitchen Debates"), "discarded, not removed"
        assert t.gone_for_good("Star Wars")

    def test_a_missing_prerequisite_still_bars_the_card(self):
        t = self._table("Duck and Cover", "NATO")
        t.play(USA, "Star Wars", "event")
        assert "card:NATO" not in t.keys()

    def test_star_wars_needs_an_event_that_can_occur(self):
        t = self._table("Kitchen Debates", "One Small Step...")
        t.play(USA, "Star Wars", None)
        assert "use:event" not in t.keys()


# --------------------------------------------------------------------------- #
# N11: Flower Power scores war cards whose event Missile Envy or Star Wars sets off
# --------------------------------------------------------------------------- #


class TestFlowerPowerOnWarsTakenByMissileEnvyOrStarWars:
    """Card #59: each later US play of a war card, for its event or its ops but not on
    the space race, gives the USSR 2 VP. FAQ #59: "all war cards
    played for OPS or the EVENT will be subject to the 2 VP penalty". A war card whose
    event occurs for the US through Missile Envy or Star Wars is a US play of it (user
    ruling 2026-12-09, as in the DeepStruggle engine). A failed war scores nothing of
    its own, so the 2 VP stand alone."""

    def test_missile_envy_taking_a_neutral_war(self):
        t = Table(turn=5)
        t.effect("Flower Power", USSR)
        t.inf(ussr={"Panama": 1})
        t.hand(USSR, "Brush War")
        t.dice(1)
        t.play(USA, "Missile Envy", "event", "card:Brush War", "country:Panama")
        assert t.done
        assert t.s.vp == 2

    def test_star_wars_taking_a_soviet_war(self):
        t = Table(turn=8)
        t.effect("Flower Power", USSR)
        t.s.space_race = [1, 3]
        t.discard("Korean War")
        t.dice(1)
        t.play(USA, "Star Wars", "event", "card:Korean War")
        assert t.done
        assert t.s.vp == 2

    def test_star_wars_taking_a_non_war_pays_nothing(self):
        t = Table(turn=8)
        t.effect("Flower Power", USSR)
        t.s.space_race = [1, 3]
        t.discard("Duck and Cover")
        t.play(USA, "Star Wars", "event", "card:Duck and Cover")
        assert t.s.vp == -1, "Duck and Cover's 1 VP (DEFCON 4) and nothing more"


# --------------------------------------------------------------------------- #
# N11t: Flower Power's 2 VP and the war's own VP are one award
# --------------------------------------------------------------------------- #


class TestFlowerPowerNetsWithTheWar:
    """A designer ruling reported for the FAQ: when one card play gives VP to both
    players, only the net change is applied before checking for 20 VP, Flower Power
    with a US war card included (user ruling 2026-12-09; both engines). When a war card's
    event occurs as a US play, Flower Power's 2 VP are settled together with the war's
    own VP; a war that fails scores the 2 VP alone when it has resolved. Played for
    operations, the war card scores Flower Power when it is played, as before."""

    def test_won_war_nets_out_before_20(self):
        """USSR at 19: Indo-Pakistani War won by the US: +2 - 2 = 0, the game goes on.
        (In sequence the 2 VP would have ended it at 21.)"""
        t = Table(turn=5, vp=19)
        t.effect("Flower Power", USSR)
        t.inf(usa={"Pakistan": 1})
        t.dice(6)
        t.play(USA, "Indo-Pakistani War", "event", "country:India")
        assert not t.s.is_over
        assert t.s.vp == 19
        assert t.s.military_ops[USA] == 2, "the war happened"

    def test_lost_war_then_20(self):
        t = Table(turn=5, vp=18)
        t.effect("Flower Power", USSR)
        t.dice(1)
        t.play(USA, "Indo-Pakistani War", "event", "country:India")
        assert t.s.is_over and t.s.winner is USSR and t.s.vp == 20

    def test_us_reaching_minus_20_by_the_war_is_netted_too(self):
        """US at -19 (US +19): Brush War won, +1 for the US and +2 for the USSR: net +1
        for the USSR, -18, no US win."""
        t = Table(turn=5, vp=-19)
        t.effect("Flower Power", USSR)
        t.inf(ussr={"Panama": 1})
        t.dice(6)
        t.play(USA, "Brush War", "event", "country:Panama")
        assert not t.s.is_over and t.s.vp == -18

    def test_headline_war_nets(self):
        t = Table(turn=5, vp=19)
        t.effect("Flower Power", USSR)
        t.hand(USA, "Indo-Pakistani War")
        t.hand(USSR, "Duck and Cover")
        t.inf(usa={"Pakistan": 1})
        t.dice(6)
        t.headline_phase()
        t.answer("card:Duck and Cover", "card:Indo-Pakistani War", "country:India")
        # Duck and Cover first (3 Ops): DEFCON 4, US +1 -> 18; then the war nets 0.
        assert t.s.vp == 18 and not t.s.is_over

    def test_operations_play_scores_at_once(self):
        t = Table(turn=5, vp=18)
        t.effect("Flower Power", USSR)
        t.inf(usa={"Japan": 1})
        t.play(USA, "Indo-Pakistani War", "influence")
        assert t.s.is_over and t.s.winner is USSR


# --------------------------------------------------------------------------- #
# N15: Grain Sales to Soviets drawing UN Intervention in the headline returns it
# --------------------------------------------------------------------------- #


class TestHeadlineGrainSalesReturnsUNIntervention:
    """FAQ #32 Note: "If Grain Sales draws UN Intervention in the Headline Phase it must
    be returned, nor could it be played with an opponent's Event." It goes back to the
    USSR hand without a question and the US uses Grain Sales' own operations (user
    ruling 2026-12-09, as in the DeepStruggle engine). Any other card drawn in the
    headline may still be played (FAQ #67)."""

    def _headline(self, drawn: str) -> Table:
        t = Table(turn=4)
        t.hand(USSR, drawn, "Duck and Cover")
        t.hand(USA, "Grain Sales to Soviets")
        t.inf(usa={"Japan": 1})
        t.picks(drawn)
        t.headline_phase()
        t.answer("card:Duck and Cover", "card:Grain Sales to Soviets")
        return t

    def test_un_intervention_is_returned(self):
        t = self._headline("UN Intervention")
        assert t.d.type is not DecisionType.CONFIRM
        assert "UN Intervention" in t.s.hands[USSR]
        assert _placements(t, "Japan") == 2, "Grain Sales' own 2 ops"

    def test_another_card_may_still_be_played(self):
        t = self._headline("Fidel")
        assert t.d.type is DecisionType.CONFIRM


# --------------------------------------------------------------------------- #
# N6b: Latin American Debt Crisis doubles up to two countries
# --------------------------------------------------------------------------- #


class TestLatinAmericanDebtCrisisDoublesUpToTwo:
    """N6b. Card #95: unless the US discards a card worth 3+ ops at once, the USSR
    doubles its influence in two South American countries. User
    ruling 2026-12-09 (revising the earlier "must double two"), as in the DeepStruggle
    engine: the USSR may stop before the first country or after it; one country cannot be
    doubled twice."""

    def _table(self):
        t = Table(turn=8)
        t.inf(ussr={"Argentina": 2, "Chile": 3, "Peru": 1})
        t.hand(USA, "CIA Created")
        t.play(USSR, "Latin American Debt Crisis", "event")
        assert t.d.player is USSR
        return t

    def test_two_countries(self):
        t = self._table()
        assert "pass" in t.keys()
        t.answer("country:Argentina")
        assert "pass" in t.keys()
        t.answer("country:Chile")
        assert t.done
        assert t.s.inf(USSR, "Argentina") == 4 and t.s.inf(USSR, "Chile") == 6
        assert t.s.inf(USSR, "Peru") == 1

    def test_only_one_country(self):
        t = self._table()
        t.answer("country:Chile", "pass")
        assert t.done
        assert t.s.inf(USSR, "Chile") == 6
        assert t.s.inf(USSR, "Argentina") == 2 and t.s.inf(USSR, "Peru") == 1

    def test_no_country(self):
        t = self._table()
        t.answer("pass")
        assert t.done
        assert t.s.inf(USSR, "Argentina") == 2 and t.s.inf(USSR, "Chile") == 3
        assert t.s.inf(USSR, "Peru") == 1
        assert t.in_cycle("Latin American Debt Crisis"), "not starred"

    def test_same_country_not_twice(self):
        t = self._table()
        t.answer("country:Argentina")
        assert "country:Argentina" not in t.keys()
        assert set(t.keys()) == {"country:Chile", "country:Peru", "pass"}

    def test_one_holder_may_still_be_declined(self):
        """Only Argentina holds USSR influence: one country at most, and still optional."""
        t = Table(turn=8)
        t.inf(ussr={"Argentina": 2})
        t.hand(USA, "CIA Created")
        t.play(USSR, "Latin American Debt Crisis", "event")
        assert set(t.keys()) == {"country:Argentina", "pass"}
        t.answer("country:Argentina")
        assert t.done and t.s.inf(USSR, "Argentina") == 4

    def test_no_holder_asks_nothing(self):
        t = Table(turn=8)
        t.inf(ussr={"Mexico": 2})
        t.hand(USA, "CIA Created")
        t.play(USSR, "Latin American Debt Crisis", "event")
        assert t.done and t.s.inf(USSR, "Mexico") == 2


# --------------------------------------------------------------------------- #
# Pinned: rulings that keep ts-env as it is
# --------------------------------------------------------------------------- #


class TestPinnedCubanMissileCrisisAsksFirst:
    """N3b, pinned. Card #40: the US can end the crisis at any time by taking 2 of its
    influence out of West Germany or Turkey -- an option, not a duty. Before a
    coup an event gives, the threatened player is asked whether to cancel; declining and
    couping loses (FAQ #40: "the second he chose to initiate a coup, whether or not
    brought about by an opponent's card play, he loses")."""

    def test_asked_before_the_event_coup_and_declining_loses(self):
        from twilight.enums import WinReason

        t = Table(turn=4, defcon=5)
        t.effect("Cuban Missile Crisis", USSR, expires="end_of_turn")
        t.inf(usa={"Turkey": 2}, ussr={"Guatemala": 1})
        t.hand(USA, "Junta")
        t.action_round(USA)
        t.answer("no", "card:Junta", "use:event", "country:Mexico", "option:0")
        assert t.d.type is DecisionType.CONFIRM and t.d.player is USA
        t.dice(6)
        t.answer("no", "country:Guatemala")
        assert t.s.is_over and t.s.winner is USSR
        assert t.s.win_reason is WinReason.CUBAN_MISSILE_CRISIS


class TestPinnedMissileEnvyReturnedByGrainSalesStillCompels:
    """N12, pinned. Card #49: the opponent must spend Missile Envy for operations in its
    next action round. Grain Sales to Soviets drawing Missile Envy and returning it
    leaves the card in the same hand, still owed."""

    def test_still_compelled_after_the_return(self):
        t = Table(turn=4)
        t.hand(USSR, "Missile Envy", "Duck and Cover")
        t.s.must_play[int(USSR)] = "Missile Envy"
        t.inf(ussr={"Poland": 1})
        t.picks("Missile Envy")
        t.event(USA, "Grain Sales to Soviets")
        t.answer("no")
        t.finish_with()
        assert "Missile Envy" in t.s.hands[USSR]
        assert t.s.must_play[int(USSR)] == "Missile Envy"
        t.action_round(USSR)
        assert t.d.type is DecisionType.CARD_USE, "no card choice: Missile Envy is owed"
        assert t.s.playing_card == "Missile Envy"
        assert "use:event" not in t.keys() and "use:space" not in t.keys()


class TestPinnedSaltThroughGrainSalesCannotTakeGrainSales:
    """N19, pinned. Grain Sales to Soviets is still resolving while the card it drew
    is played, so it is not yet in the discard pile: Salt Negotiations played through it
    cannot reclaim it."""

    def test_grain_sales_not_on_offer(self):
        t = Table(turn=4)
        t.hand(USSR, "Salt Negotiations")
        t.discard("Duck and Cover")
        t.picks("Salt Negotiations")
        t.play(USA, "Grain Sales to Soviets", "event", "yes", "use:event")
        assert t.d.type is DecisionType.CHOOSE_CARD
        assert "card:Duck and Cover" in t.keys()
        assert "card:Grain Sales to Soviets" not in t.keys()


class TestPinnedOperationsInfluenceIsPlacedInFull:
    """Pinned: operations influence is placed in full while a legal target is left;
    there is no stop (as in the DeepStruggle engine)."""

    def test_no_pass_while_placing(self):
        t = Table(turn=2)
        t.inf(usa={"Japan": 1})
        t.play(USA, "Duck and Cover", "influence")
        for _ in range(3):
            assert t.d.type is DecisionType.PLACE_INFLUENCE and "pass" not in t.keys()
            t.answer("country:Japan")
        assert t.done
