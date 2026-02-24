from __future__ import annotations
from dataclasses import dataclass, field
from typing import Optional


@dataclass
class Player:
    id: int
    name: str
    ovr: int
    position: str
    alt_positions: list[str]
    nation: str
    league: str
    team: str
    age: int
    gender: str

    @property
    def all_positions(self) -> set[str]:
        return {self.position} | set(self.alt_positions)

    def can_play(self, position: str) -> bool:
        return position in self.all_positions


@dataclass
class Constraint:
    type: str  # 'min_team_ovr' | 'min_nation' | 'min_league' | 'min_club' | 'min_ovr_count'
    min_team_ovr: Optional[int] = None
    nation: Optional[str] = None
    min_nation_count: Optional[int] = None
    league: Optional[str] = None
    min_league_count: Optional[int] = None
    club: Optional[str] = None
    min_club_count: Optional[int] = None
    ovr_threshold: Optional[int] = None
    min_ovr_count: Optional[int] = None

    def describe(self) -> str:
        if self.type == 'min_team_ovr':
            return f"Min team OVR: {self.min_team_ovr}"
        if self.type == 'min_nation':
            return f"Min {self.min_nation_count} players from {self.nation}"
        if self.type == 'min_league':
            return f"Min {self.min_league_count} players from {self.league}"
        if self.type == 'min_club':
            return f"Min {self.min_club_count} players from {self.club}"
        if self.type == 'min_ovr_count':
            return f"Min {self.min_ovr_count} players with OVR >= {self.ovr_threshold}"
        return f"Unknown constraint: {self.type}"

    def to_dict(self) -> dict:
        return {k: v for k, v in self.__dict__.items() if v is not None}

    @classmethod
    def from_dict(cls, data: dict) -> Constraint:
        return cls(**data)


@dataclass
class SBCDefinition:
    name: str
    formation: str
    constraints: list[Constraint] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            'name': self.name,
            'formation': self.formation,
            'constraints': [c.to_dict() for c in self.constraints],
        }

    @classmethod
    def from_dict(cls, data: dict) -> SBCDefinition:
        constraints = [Constraint.from_dict(c) for c in data.get('constraints', [])]
        return cls(name=data['name'], formation=data['formation'], constraints=constraints)


@dataclass
class SquadSlot:
    slot_index: int
    position: str
    player: Player


@dataclass
class Squad:
    sbc_name: str
    formation: str
    slots: list[SquadSlot]

    @property
    def players(self) -> list[Player]:
        return [s.player for s in sorted(self.slots, key=lambda s: s.slot_index)]

    @property
    def team_rating(self) -> int:
        from src.rating_calculator import calculate_team_rating
        return calculate_team_rating([p.ovr for p in self.players])
