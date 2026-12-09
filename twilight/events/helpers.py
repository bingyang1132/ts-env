"""Shared building blocks for card events.

These wrap patterns that recur across dozens of cards, so each event implementation
stays close to the wording on the physical card.
"""

from __future__ import annotations

from typing import TYPE_CHECKING, Iterable, Iterator

from .. import rules
from ..data import COUNTRIES, COUNTRY_ORDER, REGION_COUNTRIES
from ..enums import Region, Side

if TYPE_CHECKING:  # pragma: no cover
    from ..decisions import Decision
    from ..engine import Game
    from ..state import GameState


def nothing() -> Iterator["Decision"]:
    """A handler body for events that ask nothing and are resolved immediately."""
    return
    yield  # pragma: no cover - makes this a generator


def add_player_effect_for_turn(state: "GameState", card: str, player: Side) -> None:
    """Put *card*'s turn-long effect in force for *player*, alongside any earlier play.

    For Red Scare/Purge and Latin American Death Squads, which act for the player who
    played them. Neither card has a clause replacing an earlier play, so when both
    players' events resolve in one turn both apply (user rulings 2026-12-03, 2026-12-09):
    the effect then has no single owner and lists both in ``data["owners"]``, which
    :meth:`GameState.in_play` and :func:`twilight.rules.coup_modifier` read. A second
    play by the same player changes nothing.
    """
    existing = state.effects.get(card)
    owners = [] if existing is None else list(existing.data.get("owners", [existing.owner]))
    if player not in owners:
        owners.append(player)
    effect = state.add_effect(
        card, owner=owners[0] if len(owners) == 1 else None, expires="end_of_turn"
    )
    if len(owners) > 1:
        effect.data["owners"] = owners
        state.note(f"{card}: both players' plays apply this turn", player)


def ensure_control(state: "GameState", side: Side, name: str) -> int:
    """Add just enough influence for *side* to control *name*. Returns points added."""
    needed = (
        COUNTRIES[name].stability
        + state.inf(side.opponent, name)
        - state.inf(side, name)
    )
    if needed > 0:
        state.add_inf(side, name, needed)
        return needed
    return 0


def in_region(region: Region) -> tuple[str, ...]:
    return REGION_COUNTRIES[region]


def controlled_by(state: "GameState", side: Side, names: Iterable[str] | None = None) -> list[str]:
    pool = COUNTRY_ORDER if names is None else names
    return [n for n in pool if rules.controls(state, side, n)]


def uncontrolled(state: "GameState", names: Iterable[str]) -> list[str]:
    """Countries nobody controls."""
    return [n for n in names if rules.controller(state, n) is None]


def with_influence(state: "GameState", side: Side, names: Iterable[str] | None = None) -> list[str]:
    pool = COUNTRY_ORDER if names is None else names
    return [n for n in pool if state.inf(side, n) > 0]


def empty_countries(state: "GameState", names: Iterable[str] | None = None) -> list[str]:
    """Countries with no influence from either side."""
    pool = COUNTRY_ORDER if names is None else names
    return [
        n for n in pool if state.inf(Side.USSR, n) == 0 and state.inf(Side.USA, n) == 0
    ]


def adjacent_to(name: str) -> list[str]:
    """Neighbours of *name*, excluding the superpower spaces."""
    return [n for n in COUNTRIES[name].adjacent if not COUNTRIES[n].superpower]


def war(
    game: "Game",
    ctx_player: Side,
    *,
    target: str,
    penalty_regions: Iterable[str] | None = None,
    victory_from: int,
    vp: int,
    military_ops: int,
) -> Iterator["Decision"]:
    """Resolve one of the "war" cards.

    Roll a die, subtract one for every opponent-controlled country adjacent to
    *target*, and on *victory_from* or higher the attacker scores *vp* victory points
    and replaces all of the defender's influence in *target* with its own. Military
    operations are credited either way.

    *penalty_regions* is unused for now but kept so the signature matches the handful
    of war cards that count adjacency differently.
    """
    del penalty_regions
    state = game.state
    opponent = ctx_player.opponent

    # Only countries adjacent to the target count; the target itself never does. An
    # adjacent enemy superpower counts as an enemy-controlled country (rule 2.1.5,
    # FAQ #36).
    penalty = war_penalty(state, opponent, target)
    roll = game.roll()
    modified = roll - penalty
    state.military_ops[ctx_player] = min(5, state.military_ops[ctx_player] + military_ops)

    if modified >= victory_from:
        award_war_vp(state, ctx_player, vp)
        removed = state.clear_inf(opponent, target)
        state.add_inf(ctx_player, target, removed)
        state.note(
            f"war in {target}: rolled {roll} -{penalty} = {modified}, victory; "
            f"+{vp} VP and {removed} influence flipped",
            ctx_player,
        )
    else:
        state.note(
            f"war in {target}: rolled {roll} -{penalty} = {modified}, no victory",
            ctx_player,
        )
    return
    yield  # pragma: no cover


def award_war_vp(state: "GameState", side: Side, vp: int) -> None:
    """A war's *vp* for *side*, settled with any Flower Power VP held for it.

    When one card play gives VP to both players, only the net change is applied before
    the 20 VP check (designer ruling reported for the FAQ; user ruling 2026-12-09):
    Flower Power's 2 VP for a US war card whose event occurs are held in
    ``state.flower_power_due`` and land here, together with the war's own VP.
    """
    due, state.flower_power_due = state.flower_power_due, 0
    net = due + (vp if side is Side.USSR else -vp)
    if due:
        state.note(f"Flower Power's {due} VP settled with the war: net {net:+d} (USSR)")
    if net > 0:
        state.award_vp(Side.USSR, net)
    elif net < 0:
        state.award_vp(Side.USA, -net)


def war_penalty(state: "GameState", defender: Side, target: str) -> int:
    """Die-roll penalty for a war on *target*: one per adjacent *defender*-controlled
    country, the defender's superpower space included (rule 2.1.5, FAQ #36)."""
    return sum(
        1
        for n in COUNTRIES[target].adjacent
        if rules.is_controlled_by_superpower(state, defender, n)
    )


def free_coup(
    game: "Game",
    side: Side,
    ops: int,
    *,
    allowed: Iterable[str],
    prompt: str = "Choose a country to coup",
    ignore_defcon: bool = True,
) -> Iterator["Decision"]:
    """Let *side* make a free coup attempt granted by an event in a named region.

    Such a coup ignores the DEFCON geographic restrictions (rule 6.3.5, FAQ #96) but
    still degrades DEFCON in a battleground, and does not count toward the required
    military operations (rule 8.2.5).
    """
    yield from game._offer_cuban_missile_crisis_cancel(side)
    if game.state.is_over:
        return
    pool = [
        n for n in allowed
        if rules.can_coup(game.state, side, n, ignore_defcon=ignore_defcon)
    ]
    name = yield from game.choose_country(
        side, pool, prompt, allow_pass=True,
        labels={n: game.coup_label(n, ops) for n in pool},
    )
    if name is not None:
        game.coup(side, name, ops, free=True)


__all__ = [
    "adjacent_to",
    "controlled_by",
    "empty_countries",
    "ensure_control",
    "free_coup",
    "war_penalty",
    "in_region",
    "nothing",
    "uncontrolled",
    "war",
    "with_influence",
]
