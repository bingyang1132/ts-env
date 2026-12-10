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


# --------------------------------------------------------------------------- #
# U17: both sides' Latin American Death Squads apply
# --------------------------------------------------------------------------- #


class TestLatinAmericanDeathSquadsStack:
    def test_both_plays_apply_and_cancel_out(self):
        """PD #69: "All of the player's Coup attempts in Central and South America are +1
        for the remainder of the turn, while all opponent's Coup attempts are -1". The
        card has no clause replacing an earlier play, so when both players' events
        resolve in one turn both apply and every coup there nets 0 (user ruling
        2026-12-03)."""
        from twilight import rules

        t = Table(turn=4)
        t.event(USSR, "Latin American Death Squads")
        assert rules.coup_modifier(t.s, USSR, "Panama") == 1
        t.event(USA, "Latin American Death Squads")
        assert rules.coup_modifier(t.s, USSR, "Panama") == 0
        assert rules.coup_modifier(t.s, USA, "Brazil") == 0
        assert rules.coup_modifier(t.s, USA, "Iran") == 0

    def test_a_coup_under_both_has_no_modifier(self):
        """Panama (stab 2) after the USSR's play and then the US's: US roll 2 + 2 ops + 0
        = 4, not > 4, fails. Had the US's play replaced the USSR's, it would be 5."""
        t = Table(turn=4)
        t.event(USSR, "Latin American Death Squads")
        t.event(USA, "Latin American Death Squads")
        t.inf(ussr={"Panama": 1})
        t.dice(2)
        t.play(USA, "Colonial Rear Guards", "coup")  # Panama, the only target
        assert t.done
        assert t.s.inf(USSR, "Panama") == 1, "2 + 2 + 0 = 4 fails"

    def test_the_same_player_twice_does_not_stack(self):
        """A second play by the same player is the same effect again: still +1."""
        from twilight import rules

        t = Table(turn=4)
        t.event(USA, "Latin American Death Squads")
        t.event(USA, "Latin American Death Squads")
        assert rules.coup_modifier(t.s, USA, "Panama") == 1
        assert rules.coup_modifier(t.s, USSR, "Panama") == -1

    def test_both_end_with_the_turn(self):
        t = Table(turn=4)
        t.event(USSR, "Latin American Death Squads")
        t.event(USA, "Latin American Death Squads")
        t.turn_end()
        assert not t.s.in_play("Latin American Death Squads")


# --------------------------------------------------------------------------- #
# U14b: Defectors in a Soviet action round pays the US however it is set off
# --------------------------------------------------------------------------- #


class TestDefectorsInASovietActionRound:
    """PD #103: "If Defectors played by USSR during Soviet action round, US gains 1 VP
    (unless played on the Space Race)." User ruling 2026-12-03: the US scores whenever
    the Defectors event occurs during a Soviet action round, whoever's card set it off
    -- a random discard from Five-Year Plan, or the US playing it through Grain Sales
    to Soviets. Not in the headline, not on the space race, not under UN Intervention,
    and not in the US's own action round."""

    def test_five_year_plan_discarding_defectors(self):
        """The USSR plays Five-Year Plan (a US event) for operations, event first; the
        random discard is Defectors, whose event occurs: US +1 VP."""
        t = Table(turn=4)
        t.inf(ussr={"Poland": 1})
        t.hand(USSR, "Defectors")
        t.play(USSR, "Five-Year Plan", "event", then="influence")
        assert t.s.vp == -1
        t.finish_with(lambda d: "country:Poland")
        assert t.s.vp == -1
        assert t.in_cycle("Defectors")

    def test_us_plays_it_through_grain_sales_in_a_soviet_round(self):
        """The USSR plays Grain Sales to Soviets for operations, US event first; it
        draws Defectors from the USSR hand and the US plays it for its event: still
        a Soviet action round, so the US gains 1 VP."""
        t = Table(turn=4)
        t.inf(ussr={"Poland": 1})
        t.hand(USSR, "Defectors")
        t.play(USSR, "Grain Sales to Soviets", "event", then="influence")
        assert t.d.type is DecisionType.CONFIRM and t.d.player is USA
        t.answer("yes")
        assert t.d.type is DecisionType.CARD_USE and t.d.player is USA
        t.answer("use:event")
        assert t.s.vp == -1
        t.finish_with(lambda d: "country:Poland" if "country:Poland" in d.legal_keys
                      else d.legal_keys[0])
        assert t.s.vp == -1

    def test_us_round_grain_sales_pays_nothing(self):
        """The US plays Grain Sales to Soviets itself in its own round and plays the
        Defectors it draws: a US action round, no VP."""
        t = Table(turn=4)
        t.hand(USSR, "Defectors")
        t.play(USA, "Grain Sales to Soviets", "event", "yes", "use:event")
        assert t.done
        assert t.s.vp == 0

    def test_us_playing_it_in_its_own_round_pays_nothing(self):
        """U14a stays: the US may play Defectors as an event in its own action round,
        with no effect and no VP."""
        t = Table(turn=4)
        t.play(USA, "Defectors", "event")
        assert t.done
        assert t.s.vp == 0

    def test_space_race_pays_nothing(self):
        t = Table(turn=4)
        t.dice(6)
        t.play(USSR, "Defectors", "space")
        assert t.done
        assert t.s.vp == 0


# --------------------------------------------------------------------------- #
# U2: Missile Envy with nothing to take still changes hands
# --------------------------------------------------------------------------- #


class TestMissileEnvyWithNothingToTake:
    """PD #49: "Exchange this card for your opponent's highest valued Operations card
    in his hand ... Opponent must use this card for Operations during his next action
    round." User ruling 2026-12-03: with no operations card to take (an empty hand, or
    only scoring cards), the player gets nothing, but the opponent still receives
    Missile Envy and must spend it for operations on their next action round."""

    def test_empty_hand(self):
        t = Table(turn=4)
        t.play(USSR, "Missile Envy", "event")
        assert t.done
        assert t.s.hands[USA] == ["Missile Envy"]
        assert t.s.must_play[int(USA)] == "Missile Envy"
        assert t.where("Missile Envy") == "usa_hand"

    def test_only_scoring_cards(self):
        t = Table(turn=4)
        t.hand(USA, "Asia Scoring")
        t.play(USSR, "Missile Envy", "event")
        assert t.done
        assert sorted(t.s.hands[USA]) == ["Asia Scoring", "Missile Envy"]
        assert t.s.hands[USSR] == []
        assert t.s.must_play[int(USA)] == "Missile Envy"

    def test_the_opponent_then_spends_it_for_operations(self):
        t = Table(turn=4)
        t.inf(usa={"Japan": 1})
        t.play(USSR, "Missile Envy", "event")
        t.action_round(USA)
        if t.d is not None and t.d.type is DecisionType.CARD_USE:
            assert "use:event" not in t.keys() and "use:space" not in t.keys()
        t.finish_with(lambda d: "use:influence" if "use:influence" in d.legal_keys
                      else ("country:Japan" if "country:Japan" in d.legal_keys
                            else d.legal_keys[0]))
        assert t.s.inf(USA, "Japan") == 3
        assert t.in_cycle("Missile Envy")
        assert t.s.must_play[int(USA)] is None



# --------------------------------------------------------------------------- #
# N1: Missile Envy taking a card whose own event cannot occur now
# --------------------------------------------------------------------------- #


class TestMissileEnvyEventThatCannotOccur:
    """PD #49: "If the exchanged card contains your event, or an event applicable to
    both players, it occurs immediately. If it contains opponent's event, use Operations
    value without triggering event." There is no operations fallback for the player's
    own or a neutral event: if that event cannot occur now, nothing happens and the card
    is discarded (user ruling 2026-12-03, replacing "verdict O4")."""

    def test_wargames_above_defcon_2_does_nothing(self):
        """Wargames (neutral, 4 ops) at DEFCON 3: no event, no operations, discarded."""
        t = Table(turn=8, defcon=3)
        t.inf(ussr={"Poland": 1})
        t.hand(USA, "Wargames")
        t.play(USSR, "Missile Envy", "event", "card:Wargames")
        assert t.done, "no operations are offered"
        assert t.s.inf(USSR, "Poland") == 1
        assert t.s.vp == 0 and not t.s.is_over
        assert t.in_cycle("Wargames"), "discarded, not removed"
        assert "Missile Envy" in t.s.hands[USA]

    def test_own_event_banned_by_another_card_does_nothing(self):
        """Socialist Governments (USSR event) after The Iron Lady cannot occur: the USSR
        taking it with Missile Envy gets nothing."""
        t = Table(turn=4)
        t.resolved("The Iron Lady")
        t.inf(ussr={"Poland": 1}, usa={"Italy": 2})
        t.hand(USA, "Socialist Governments")
        t.play(USSR, "Missile Envy", "event", "card:Socialist Governments")
        assert t.done
        assert t.s.inf(USSR, "Poland") == 1 and t.s.inf(USA, "Italy") == 2
        assert t.in_cycle("Socialist Governments")

    def test_opponent_event_still_used_for_operations(self):
        """Unchanged: an opponent's event is used for its operations value."""
        t = Table(turn=4)
        t.inf(ussr={"Poland": 1})
        t.hand(USA, "Duck and Cover")
        t.play(USSR, "Missile Envy", "event", "card:Duck and Cover")
        # Influence is the only legal use here, so the placement is asked directly.
        assert t.d is not None and t.d.type is DecisionType.PLACE_INFLUENCE
        assert t.d.context["remaining"] == 3

    def test_un_intervention_taken_in_the_headline_is_used_for_operations(self):
        """UN Intervention can never be its event in the headline phase (FAQ #32), so
        when Missile Envy takes it there it is spent for its operations, as in the
        DeepStruggle engine."""
        t = Table(turn=4)
        t.inf(ussr={"Poland": 1})
        t.hand(USSR, "Missile Envy")
        t.hand(USA, "UN Intervention", "Panama Canal Returned")
        t.headline_phase()
        t.answer("card:Missile Envy", "card:Panama Canal Returned", "card:UN Intervention")
        assert t.d is not None and t.d.player is USSR
        assert t.d.type is DecisionType.PLACE_INFLUENCE
        t.answer("country:Poland")
        t.finish_with()
        assert t.s.inf(USSR, "Poland") == 2
        assert t.in_cycle("UN Intervention")


# --------------------------------------------------------------------------- #
# U11: region bonus operations are part of the budget from the start
# --------------------------------------------------------------------------- #


class TestRegionBonusBudget:
    """PD #6 The China Card: "+1 Operations value when all points are used in Asia";
    FAQ #6 and the rule 7.4 example treat the bonus as the card's operations value (5,
    or 6 under Vietnam Revolts). User ruling 2026-12-03: the bonus is in the budget
    from the start, so the last printed point and the bonus may pay together for a
    2-point placement into an enemy-controlled country; spending a point outside the
    region withdraws the bonus, and such a point is offered only if what has been
    spent still fits the budget without it."""

    @staticmethod
    def _china(t):
        t.inf(ussr={"North Korea": 1, "Afghanistan": 1, "Poland": 1},
              usa={"South Korea": 3})

    def test_budget_includes_the_bonus(self):
        t = Table(turn=2)
        self._china(t)
        t.play(USSR, "The China Card", "influence")
        assert t.d.type is DecisionType.PLACE_INFLUENCE
        assert t.d.context["remaining"] == 5
        assert "country:South Korea" in t.keys()

    def test_last_point_and_bonus_pay_for_a_controlled_country(self):
        """Three points in Afghanistan, then the fourth printed point and the bonus
        go together into US-controlled South Korea (cost 2)."""
        t = Table(turn=2)
        self._china(t)
        t.play(USSR, "The China Card", "influence", *["country:Afghanistan"] * 3)
        assert t.d.context["remaining"] == 2
        assert "country:South Korea" in t.keys()
        t.answer("country:South Korea")
        assert t.done
        assert t.s.inf(USSR, "Afghanistan") == 4 and t.s.inf(USSR, "South Korea") == 1

    def test_a_point_outside_asia_withdraws_the_bonus(self):
        t = Table(turn=2)
        self._china(t)
        t.play(USSR, "The China Card", "influence", "country:Poland")
        assert t.d.context["remaining"] == 3
        t.answer(*["country:Afghanistan"] * 3)
        assert t.done
        assert t.s.inf(USSR, "Poland") == 2 and t.s.inf(USSR, "Afghanistan") == 4

    def test_outside_asia_only_while_it_fits_the_printed_value(self):
        """After four points in Asia, a fifth may only go to Asia: one more outside
        would need 5 points from a 4-point budget."""
        t = Table(turn=2)
        self._china(t)
        t.play(USSR, "The China Card", "influence", *["country:Afghanistan"] * 4)
        assert t.d.context["remaining"] == 1
        assert "country:Poland" not in t.keys()
        assert "country:Afghanistan" in t.keys()

    def test_a_cost_two_outside_asia_needs_the_printed_points(self):
        """After three points in Asia, a 2-point placement outside Asia would bring the
        total to 5 > 4: not offered. A 1-point one is (3 + 1 = 4)."""
        t = Table(turn=2)
        self._china(t)
        t.inf(usa={"Turkey": 2}, ussr={"Bulgaria": 1})
        t.play(USSR, "The China Card", "influence", *["country:Afghanistan"] * 3)
        assert "country:Turkey" not in t.keys()
        assert "country:Poland" in t.keys()
        t.answer("country:Poland")
        assert t.done, "the bonus is gone and 4 points are spent"

    def test_vietnam_revolts_last_point_and_bonus_together(self):
        """Vietnam Revolts: "the USSR receives +1 Operations to the Operations value of
        a card that uses all its Operations in Southeast Asia". A 2-ops card: one point
        in Burma, then the second point and the bonus into US-controlled Thailand."""
        t = Table(turn=2)
        t.effect("Vietnam Revolts", USSR, expires="end_of_turn")
        t.inf(ussr={"Burma": 1, "Laos/Cambodia": 1}, usa={"Thailand": 2})
        t.play(USSR, "Decolonization", "influence", "country:Burma")
        assert t.d.context["remaining"] == 2
        assert "country:Thailand" in t.keys()
        t.answer("country:Thailand")
        assert t.done
        assert t.s.inf(USSR, "Thailand") == 1

    def test_realignment_budget_shows_the_bonus(self):
        """Realignments cost one point each, so only the count shown changes: 5 rolls
        are budgeted for the China Card, a roll outside Asia leaves 3."""
        t = Table(turn=2)
        t.inf(usa={"South Korea": 2, "Turkey": 2})
        t.dice(1, 1)
        t.play(USSR, "The China Card", "realign")
        assert t.d.type is DecisionType.REALIGN_TARGET
        assert t.d.context["remaining"] == 5
        t.answer("country:Turkey")
        assert t.d.context["remaining"] == 3


# --------------------------------------------------------------------------- #
# U16: Grain Sales to Soviets with UN Intervention from the US hand
# --------------------------------------------------------------------------- #


def _grain_sales_question(t):
    assert t.d is not None and t.d.type is DecisionType.CONFIRM and t.d.player is USA
    return t.d.prompt


class TestGrainSalesWithUNIntervention:
    """FAQ #32 (UN Intervention): "If it is UN Intervention play it with an opponent's
    associated Event, or if it is an opponent's associated Event play it with UN
    Intervention" -- the card Grain Sales draws may be played with UN Intervention
    from the US hand (user ruling 2026-12-03). Not in the headline phase (UN
    Intervention "may not be played during the Headline Phase")."""

    def test_un_intervention_cancels_the_drawn_event_and_uses_its_ops(self):
        """Grain Sales draws Fidel (USSR, 2 ops, starred); the US plays UN Intervention
        with it: Fidel's event does not occur, Fidel and UN Intervention are
        discarded, and the US spends 2 ops. Grain Sales' own ops are not used."""
        t = Table(turn=4)
        t.inf(usa={"Cuba": 1, "Japan": 1})
        t.hand(USSR, "Fidel")
        t.hand(USA, "UN Intervention")
        t.play(USA, "Grain Sales to Soviets", "event")
        assert "Fidel" in _grain_sales_question(t)
        t.answer("yes")
        assert "UN Intervention" in _grain_sales_question(t)
        t.answer("yes")
        t.finish_with(lambda d: "use:influence" if "use:influence" in d.legal_keys
                      else ("country:Japan" if "country:Japan" in d.legal_keys
                            else d.legal_keys[0]))
        assert t.s.inf(USA, "Cuba") == 1 and t.s.inf(USSR, "Cuba") == 0, "no Fidel event"
        assert t.s.inf(USA, "Japan") == 3, "Fidel's 2 ops, not Grain Sales' 2 more"
        assert t.in_cycle("Fidel"), "discarded, not removed"
        assert t.in_cycle("UN Intervention")
        assert t.in_cycle("Grain Sales to Soviets")
        assert t.s.hands[USA] == [] and t.s.hands[USSR] == []

    def test_declining_un_intervention_plays_the_card_as_before(self):
        t = Table(turn=4)
        t.inf(usa={"Cuba": 1})
        t.hand(USSR, "Fidel")
        t.hand(USA, "UN Intervention")
        t.play(USA, "Grain Sales to Soviets", "event", "yes", "no")
        assert t.d.type is DecisionType.CARD_USE and t.d.player is USA
        assert "UN Intervention" in t.s.hands[USA]

    def test_cancels_we_will_bury_you(self):
        """FAQ #49/#50: the US "could pull UN Intervention with ... Grain Sales" and
        cancel the VP; here the drawn card is the USSR event UN Intervention is played
        with."""
        t = Table(turn=4, defcon=4)
        t.play(USSR, "We Will Bury You", "event")
        t.inf(usa={"Japan": 1})
        t.hand(USSR, "Fidel")
        t.hand(USA, "UN Intervention")
        t.play(USA, "Grain Sales to Soviets", "event", "yes", "yes")
        t.finish_with(lambda d: "country:Japan" if "country:Japan" in d.legal_keys
                      else d.legal_keys[0])
        assert t.s.vp == 0
        assert not t.s.has_deferred(card="We Will Bury You")

    def test_not_asked_for_a_us_event(self):
        """UN Intervention cancels only an opponent's event: a drawn US card is not
        offered with it."""
        t = Table(turn=4)
        t.hand(USSR, "Duck and Cover")
        t.hand(USA, "UN Intervention")
        t.play(USA, "Grain Sales to Soviets", "event", "yes")
        assert t.d is None or t.d.type is not DecisionType.CONFIRM

    def test_not_asked_without_un_intervention(self):
        t = Table(turn=4)
        t.hand(USSR, "Fidel")
        t.play(USA, "Grain Sales to Soviets", "event", "yes")
        assert t.d.type is DecisionType.CARD_USE

    def test_not_in_the_headline(self):
        t = Table(turn=4)
        t.hand(USSR, "Fidel", "Duck and Cover")
        t.hand(USA, "Grain Sales to Soviets", "UN Intervention")
        t.picks("Fidel")
        t.headline_phase()
        t.answer("card:Duck and Cover", "card:Grain Sales to Soviets")
        assert "Fidel" in _grain_sales_question(t)
        t.answer("yes")
        assert t.d is None or t.d.type is not DecisionType.CONFIRM


# --------------------------------------------------------------------------- #
# U18a: the discard pile is reshuffled the moment the draw pile runs out
# --------------------------------------------------------------------------- #


class TestReshuffleWhenTheDeckRunsOut:
    """R 4.3: "When there are no cards remaining in the draw deck, reshuffle all
    discards to form a new draw deck." User ruling 2026-12-03: the reshuffle happens
    the moment the last card is drawn, not when a card is next needed, so cards
    discarded afterwards wait for the following reshuffle."""

    @staticmethod
    def _deal_position(t, deck, discard, hand_size=8):
        """Both hands one card short of nine per draw pile card shared out."""
        from twilight.data import CARDS
        from twilight.enums import Stage

        used = set(deck) | set(discard) | {"Indo-Pakistani War"}
        pool = [n for n, c in CARDS.items() if c.ops > 0 and n not in used
                and n != "The China Card"]
        t.s.hands[USSR] = pool[:hand_size]
        t.s.hands[USA] = pool[hand_size:2 * hand_size]
        t.deck(*deck)
        t.discard(*discard)
        return Stage.MID_WAR

    def test_the_deal_that_empties_the_deck_reshuffles_at_once(self):
        t = Table(turn=4)
        stage = self._deal_position(t, ["Fidel", "Blockade"], ["Truman Doctrine", "NORAD"])
        t.g._deal_cards(stage)
        assert len(t.s.hands[USSR]) == 9 and len(t.s.hands[USA]) == 9
        assert sorted(t.s.deck) == ["NORAD", "Truman Doctrine"]
        assert t.s.discard == []

    def test_later_discards_wait_for_the_next_reshuffle(self):
        t = Table(turn=4)
        stage = self._deal_position(t, ["Fidel", "Blockade"], ["Truman Doctrine"])
        t.g._deal_cards(stage)
        t.s.discard_card("Indo-Pakistani War")
        assert t.s.deck == ["Truman Doctrine"]
        assert t.s.discard == ["Indo-Pakistani War"]

    def test_ask_not_redraw_that_empties_the_deck_reshuffles_its_discards(self):
        """Ask Not: the US discards two and draws two from a two-card deck; the deck
        runs out on the second draw and the discards, the two just thrown away
        included, become the new deck."""
        t = Table(turn=4)
        t.hand(USA, "Duck and Cover", "Arms Race")
        t.deck("Fidel", "Blockade")
        t.discard("NORAD")
        t.play(USA, "Ask Not What Your Country Can Do For You...", "event",
               "card:Duck and Cover", "card:Arms Race")
        assert t.done
        assert sorted(t.s.hands[USA]) == ["Blockade", "Fidel"]
        assert sorted(t.s.deck) == ["Arms Race", "Duck and Cover", "NORAD"]

    def test_our_man_in_tehran_taking_the_last_five(self):
        t = Table(turn=5, defcon=4)
        t.inf(usa={"Iran": 2})
        t.deck("Fidel", "Blockade", "Arms Race", "NORAD", "Duck and Cover")
        t.discard("Truman Doctrine")
        t.play(USA, "Our Man In Tehran", "event", "card:Fidel", "pass")
        assert t.done
        assert sorted(t.s.deck) == ["Arms Race", "Blockade", "Duck and Cover", "NORAD",
                                    "Truman Doctrine"]
        assert t.s.discard == ["Fidel"]


# --------------------------------------------------------------------------- #
# U18b: the hands become known when the draw pile runs out
# --------------------------------------------------------------------------- #


class TestHandsKnownWhenTheDeckRunsOut:
    """User ruling 2026-12-03, as in the DeepStruggle engine: when the draw pile runs
    out, every card outside the two hands is public, so each player could name the
    other's hand; the engine hands that deduction over. The cards held at that moment
    are known to the opponent until they leave the hand; cards drawn afterwards are
    not. Our Man in Tehran running out reveals only the USSR hand (the USSR cannot
    tell the US hand from the cards being looked at)."""

    _deal_position = staticmethod(TestReshuffleWhenTheDeckRunsOut._deal_position)

    def test_the_deal_that_empties_the_deck_reveals_both_hands(self):
        from twilight.encode import encode
        from twilight.observe import observe

        t = Table(turn=4)
        stage = self._deal_position(t, ["Fidel", "Blockade"], ["Truman Doctrine"])
        t.g._deal_cards(stage)
        for side in (USSR, USA):
            obs = observe(t.s, side)
            theirs = sorted(t.s.hands[side.opponent])
            assert sorted(obs.opponent_known_cards) == theirs
            assert obs.opponent_hand_revealed is None, "not a whole-hand reveal effect"
            assert encode(obs)["opponent_hand"].sum() == len(theirs)

    def test_no_reveal_while_cards_remain(self):
        from twilight.observe import observe

        t = Table(turn=4)
        stage = self._deal_position(t, ["Fidel", "Blockade", "NORAD"], [])
        t.g._deal_cards(stage)
        assert t.s.deck == ["NORAD"]
        assert observe(t.s, USSR).opponent_known_cards == ()

    def test_cards_that_leave_the_hand_and_later_draws_are_not_known(self):
        from twilight.observe import observe

        t = Table(turn=4)
        stage = self._deal_position(t, ["Fidel", "Blockade"], ["Truman Doctrine"])
        t.g._deal_cards(stage)
        played = t.s.hands[USA][0]
        t.s.hands[USA].remove(played)
        t.s.discard_card(played)
        drawn = t.s.draw_card(into=USA)
        assert drawn == "Truman Doctrine"
        known = observe(t.s, USSR).opponent_known_cards
        assert played not in known
        # The draw emptied the deck again: the new card is revealed with the rest.
        assert "Truman Doctrine" in known

    def test_a_later_draw_from_a_fuller_deck_stays_hidden(self):
        from twilight.observe import observe

        t = Table(turn=4)
        stage = self._deal_position(t, ["Fidel", "Blockade"], ["Truman Doctrine", "NORAD"])
        t.g._deal_cards(stage)
        drawn = t.s.draw_card(into=USA)
        assert t.s.deck, "one card left"
        known = observe(t.s, USSR).opponent_known_cards
        assert drawn not in known and len(known) == 9

    def test_our_man_in_tehran_reveals_only_the_ussr_hand(self):
        from twilight.observe import observe

        t = Table(turn=5, defcon=4)
        t.inf(usa={"Iran": 2})
        t.hand(USSR, "Arms Race")
        t.hand(USA, "Duck and Cover")
        t.deck("Fidel", "Blockade")
        t.discard("Truman Doctrine")
        t.play(USA, "Our Man In Tehran", "event", "pass")
        assert t.done
        assert observe(t.s, USA).opponent_known_cards == ("Arms Race",)
        assert observe(t.s, USSR).opponent_known_cards == ()

    def test_text_view_lists_the_known_cards(self):
        from twilight.observe import observe
        from twilight.render import render

        t = Table(turn=4)
        stage = self._deal_position(t, ["Fidel", "Blockade"], ["Truman Doctrine"])
        t.g._deal_cards(stage)
        text = render(observe(t.s, USSR))
        assert "KNOWN OPPONENT CARDS" in text and "OPPONENT HAND" not in text

    def test_clone_keeps_what_is_known(self):
        t = Table(turn=4)
        stage = self._deal_position(t, ["Fidel", "Blockade"], ["Truman Doctrine"])
        t.g._deal_cards(stage)
        copy = t.s.copy()
        assert copy.known_hand(USA) == t.s.known_hand(USA)
        assert copy.hand_known is not t.s.hand_known
