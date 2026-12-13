"""Static game data, loaded once from ``twilight/data/*.json``.

Everything here is immutable and shared by all games in the process: the board
topology, and the card definitions. The JSON is a structured record of public game
facts -- each country's stability, battleground status, regions and neighbours, and
each card's number, operations value, side, war period and the like -- together with
a short description of every event written for this project. How it was checked is
described in the README ("Game data").
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from functools import cached_property
from pathlib import Path

from .enums import CardType, Region, Side, Stage

DATA_DIR = Path(__file__).resolve().parent / "data"

#: The China Card is handled separately: it is never shuffled into the deck, it passes
#: between players, and it cannot be a headline.
CHINA_CARD = "The China Card"


@dataclass(frozen=True, slots=True)
class Country:
    """A space on the board that influence can occupy."""

    name: str
    stability: int
    battleground: bool
    regions: tuple[Region, ...]
    adjacent: tuple[str, ...]
    #: True for the USA / USSR spaces themselves, which hold no influence.
    superpower: bool = False
    #: Normalised ``(x1, y1, x2, y2)`` rectangle in this project's own schematic board
    #: layout (a grid cell per country), used by the visualiser. ``None`` for the
    #: superpower spaces.
    map_rect: tuple[float, float, float, float] | None = None

    @property
    def region(self) -> Region:
        """The most specific region this country scores in."""
        return self.regions[0]

    def in_region(self, region: Region) -> bool:
        return region in self.regions


@dataclass(frozen=True, slots=True)
class Card:
    """A card in the deck."""

    name: str
    number: int
    type: CardType
    stage: Stage
    ops: int
    #: Which player's event this is; ``None`` for neutral events playable by either.
    side: Side | None
    scoring_region: Region | None
    optional: bool
    #: Removed from the game after its event resolves, rather than discarded.
    remove_on_event: bool
    #: Scoring cards must be played the turn they are drawn.
    may_be_held: bool
    can_headline: bool
    #: Resolves before the other headline whatever the operations values (Defectors);
    #: the headline phase applies it only to a US headline (user ruling 2026-12-10).
    resolve_headline_first: bool
    #: A short description of the event, written for this project (not the card's own
    #: wording). Shown to language-model agents and in the tools.
    summary: str
    #: Fixed DEFCON change the event makes, in levels (+ improves, - degrades), or 0.
    #: Events where the change is conditional or chosen (Olympic Games, Summit, How I
    #: Learned to Stop Worrying) have 0 here.
    defcon_change: int = 0
    #: DEFCON level the event sets outright (Cuban Missile Crisis), else ``None``.
    defcon_set: int | None = None

    @property
    def event_text(self) -> str:
        """Deprecated alias of :attr:`summary`, kept for existing callers."""
        return self.summary

    @property
    def is_scoring(self) -> bool:
        return self.type is CardType.SCORING

    def event_belongs_to(self, side: Side) -> bool:
        """Whether *side* triggers this event when playing the card for its event."""
        return self.side is None or self.side is side

    def __str__(self) -> str:
        return self.name


def _load_json(name: str) -> dict:
    path = DATA_DIR / name
    if not path.is_file():
        raise FileNotFoundError(f"{path} is missing; it ships with the package.")
    return json.loads(path.read_text(encoding="utf-8"))


#: Grid of the schematic board layout: columns x rows, and the share of each cell a
#: country's box fills.
_BOARD_GRID = (18, 11)
_CELL_FILL = (0.86, 0.72)


def _cell_rect(cell: list[int] | None) -> tuple[float, float, float, float] | None:
    """Normalised rectangle of a ``[column, row]`` cell in the schematic layout."""
    if cell is None:
        return None
    col, row = cell
    cols, rows = _BOARD_GRID
    w, h = 1 / cols, 1 / rows
    pad_x, pad_y = w * (1 - _CELL_FILL[0]) / 2, h * (1 - _CELL_FILL[1]) / 2
    x1, y1 = col * w + pad_x, row * h + pad_y
    return (
        round(x1, 4),
        round(y1, 4),
        round(x1 + w * _CELL_FILL[0], 4),
        round(y1 + h * _CELL_FILL[1], 4),
    )


def _build_countries() -> tuple[dict[str, Country], tuple[str, ...]]:
    raw = _load_json("map.json")
    countries: dict[str, Country] = {}

    for name, entry in raw.items():
        countries[name] = Country(
            name=name,
            stability=entry["stability"] or 0,
            battleground=entry["battleground"],
            regions=tuple(Region(r) for r in entry["regions"]),
            adjacent=tuple(entry["adjacent"]),
            superpower=entry["superpower"],
            map_rect=_cell_rect(entry["board_cell"]),
        )

    # A stable, contiguous ordering for observation vectors: playable countries first
    # (grouped by region so nearby columns are related), superpowers excluded since
    # they never hold influence.
    playable = [c for c in countries.values() if not c.superpower]
    order = tuple(
        c.name
        for c in sorted(playable, key=lambda c: (c.region.value, -c.stability, c.name))
    )
    return countries, order


COUNTRIES, COUNTRY_ORDER = _build_countries()

#: Position of each placeable country in observation vectors.
COUNTRY_SLOT: dict[str, int] = {name: i for i, name in enumerate(COUNTRY_ORDER)}
NUM_COUNTRIES = len(COUNTRY_ORDER)

#: Countries in each region, in observation order.
REGION_COUNTRIES: dict[Region, tuple[str, ...]] = {
    region: tuple(n for n in COUNTRY_ORDER if COUNTRIES[n].in_region(region))
    for region in Region
}

#: Battlegrounds in each region.
REGION_BATTLEGROUNDS: dict[Region, tuple[str, ...]] = {
    region: tuple(n for n in names if COUNTRIES[n].battleground)
    for region, names in REGION_COUNTRIES.items()
}

SUPERPOWER_SPACE: dict[Side, str] = {Side.USSR: "USSR", Side.USA: "USA"}

#: Countries touching the enemy superpower, which score a bonus when controlled.
ADJACENT_TO_SUPERPOWER: dict[Side, frozenset[str]] = {
    side: frozenset(COUNTRIES[SUPERPOWER_SPACE[side]].adjacent) for side in Side
}


def _build_cards() -> dict[str, Card]:
    raw = _load_json("cards.json")
    cards: dict[str, Card] = {}

    for name, entry in raw.items():
        side = None if entry["side"] == "Neutral" else Side.from_label(entry["side"])
        cards[name] = Card(
            name=name,
            number=entry["number"],
            type=CardType(entry["type"]),
            stage=Stage(entry["stage"]),
            ops=entry["ops"],
            side=side,
            scoring_region=Region(entry["scoring_region"]) if entry["scoring_region"] else None,
            optional=entry["optional"],
            remove_on_event=entry["remove_on_event"],
            may_be_held=entry["may_be_held"],
            can_headline=entry["can_headline"],
            resolve_headline_first=entry["resolve_headline_first"],
            summary=entry["summary"],
            defcon_change=entry["defcon_change"] or 0,
            defcon_set=entry["defcon_set"],
        )
    return cards


CARDS: dict[str, Card] = _build_cards()

#: Cards in a stable order (by printed number) for observation vectors.
CARD_ORDER: tuple[str, ...] = tuple(
    c.name for c in sorted(CARDS.values(), key=lambda c: c.number)
)
CARD_SLOT: dict[str, int] = {name: i for i, name in enumerate(CARD_ORDER)}
NUM_CARDS = len(CARD_ORDER)


def deck_for_stage(stage: Stage, *, optional_cards: bool = False) -> list[str]:
    """The cards added to the draw pile when *stage* begins.

    The China Card is excluded: it starts in the USSR player's hands and is passed
    between players rather than drawn.
    """
    return sorted(
        (
            name
            for name, card in CARDS.items()
            if card.stage is stage
            and name != CHINA_CARD
            and (optional_cards or not card.optional)
        ),
        key=lambda n: CARDS[n].number,
    )


def card(name: str) -> Card:
    try:
        return CARDS[name]
    except KeyError:
        raise KeyError(f"no such card: {name!r}") from None


def country(name: str) -> Country:
    try:
        return COUNTRIES[name]
    except KeyError:
        raise KeyError(f"no such country: {name!r}") from None


__all__ = [
    "ADJACENT_TO_SUPERPOWER",
    "CARDS",
    "CARD_ORDER",
    "CARD_SLOT",
    "CHINA_CARD",
    "COUNTRIES",
    "COUNTRY_ORDER",
    "COUNTRY_SLOT",
    "Card",
    "Country",
    "NUM_CARDS",
    "NUM_COUNTRIES",
    "REGION_BATTLEGROUNDS",
    "REGION_COUNTRIES",
    "SUPERPOWER_SPACE",
    "card",
    "country",
    "deck_for_stage",
]
