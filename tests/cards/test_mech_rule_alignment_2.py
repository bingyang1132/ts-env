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
        """Lone Gunman's "as if they played a 1 Op card" under the same two effects."""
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
