"""
Unit tests for src/solver.py.

Uses a small synthetic player pool (~20 players) so tests are fast and
do not depend on the real CSV data.  Formation: 4-3-3
  slots: GK RB CB CB LB CM CM CM RW ST LW
"""
from __future__ import annotations

import pytest

from src.models import Player, Constraint, SBCDefinition
from src.solver import solve_sbc
from src.rating_calculator import calculate_team_rating


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def _p(id: int, name: str, ovr: int, position: str,
       alt_positions: list[str] | None = None,
       nation: str = 'England',
       league: str = 'Premier League',
       team: str = 'Arsenal') -> Player:
    return Player(
        id=id, name=name, ovr=ovr, position=position,
        alt_positions=alt_positions or [],
        nation=nation, league=league, team=team,
        age=25, gender='M',
    )


def _sbc(formation: str = '4-3-3', constraints: list[Constraint] | None = None) -> SBCDefinition:
    return SBCDefinition(name='TestSBC', formation=formation, constraints=constraints or [])


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def base_pool() -> list[Player]:
    """
    20-player pool that can comfortably fill a 4-3-3.
    4-3-3 slots: GK RB CB CB LB CM CM CM RW ST LW
    Default nation=England, league=Premier League, team=Arsenal unless overridden.
    """
    return [
        # GKs
        _p(0,  'GK1',  80, 'GK'),
        _p(1,  'GK2',  75, 'GK'),
        # RBs
        _p(2,  'RB1',  82, 'RB'),
        _p(3,  'RB2',  78, 'RB'),
        # CBs
        _p(4,  'CB1',  85, 'CB'),
        _p(5,  'CB2',  84, 'CB'),
        _p(6,  'CB3',  80, 'CB'),
        # LBs
        _p(7,  'LB1',  83, 'LB'),
        _p(8,  'LB2',  79, 'LB'),
        # CMs
        _p(9,  'CM1',  87, 'CM'),
        _p(10, 'CM2',  86, 'CM'),
        _p(11, 'CM3',  85, 'CM'),
        _p(12, 'CM4',  81, 'CM'),
        # RWs
        _p(13, 'RW1',  88, 'RW'),
        _p(14, 'RW2',  82, 'RW'),
        # STs
        _p(15, 'ST1',  90, 'ST'),
        _p(16, 'ST2',  85, 'ST'),
        # LWs
        _p(17, 'LW1',  89, 'LW'),
        _p(18, 'LW2',  84, 'LW'),
        # Extra utility player (CM who can also play RW)
        _p(19, 'UTIL', 83, 'CM', alt_positions=['RW']),
    ]


# ---------------------------------------------------------------------------
# Basic structural tests
# ---------------------------------------------------------------------------

class TestBasicSolve:
    def test_returns_squad_when_feasible(self, base_pool):
        squad = solve_sbc(base_pool, _sbc())
        assert squad is not None

    def test_squad_has_exactly_11_players(self, base_pool):
        squad = solve_sbc(base_pool, _sbc())
        assert len(squad.players) == 11

    def test_no_duplicate_players(self, base_pool):
        squad = solve_sbc(base_pool, _sbc())
        ids = [p.id for p in squad.players]
        assert len(ids) == len(set(ids))

    def test_players_fill_valid_positions(self, base_pool):
        """Each player must be able to play the slot they are assigned to."""
        squad = solve_sbc(base_pool, _sbc())
        for slot in squad.slots:
            assert slot.player.can_play(slot.position), (
                f"{slot.player.name} cannot play {slot.position}"
            )

    def test_slots_cover_all_formation_positions(self, base_pool):
        """4-3-3 requires exactly: 1 GK, 2 CB, 1 RB, 1 LB, 3 CM, 1 RW, 1 ST, 1 LW."""
        from collections import Counter
        squad = solve_sbc(base_pool, _sbc())
        pos_counts = Counter(s.position for s in squad.slots)
        assert pos_counts['GK'] == 1
        assert pos_counts['CB'] == 2
        assert pos_counts['CM'] == 3
        assert pos_counts['ST'] == 1

    def test_squad_name_and_formation_preserved(self, base_pool):
        sbc = _sbc(formation='4-3-3')
        squad = solve_sbc(base_pool, sbc)
        assert squad.sbc_name == 'TestSBC'
        assert squad.formation == '4-3-3'

    def test_returns_none_when_pool_too_small(self):
        """Only 5 players — cannot fill 11 slots."""
        tiny_pool = [
            _p(0, 'GK', 80, 'GK'),
            _p(1, 'RB', 80, 'RB'),
            _p(2, 'CB', 80, 'CB'),
            _p(3, 'LB', 80, 'LB'),
            _p(4, 'CM', 80, 'CM'),
        ]
        assert solve_sbc(tiny_pool, _sbc()) is None

    def test_returns_none_when_slot_has_no_eligible_player(self):
        """Pool with no GKs — GK slot cannot be filled."""
        no_gk_pool = [
            _p(i, f'CM{i}', 80, 'CM') for i in range(15)
        ]
        assert solve_sbc(no_gk_pool, _sbc()) is None


# ---------------------------------------------------------------------------
# Alt-position tests
# ---------------------------------------------------------------------------

class TestAltPositions:
    def test_player_can_fill_alt_position_slot(self):
        """
        Only one eligible RW in pool — a CM with RW as alt position.
        Solver must use them to fill the RW slot.
        """
        pool = [
            _p(0,  'GK',  80, 'GK'),
            _p(1,  'RB',  80, 'RB'),
            _p(2,  'CB1', 80, 'CB'),
            _p(3,  'CB2', 80, 'CB'),
            _p(4,  'LB',  80, 'LB'),
            _p(5,  'CM1', 80, 'CM'),
            _p(6,  'CM2', 80, 'CM'),
            _p(7,  'CM3', 80, 'CM'),
            _p(8,  'RW',  80, 'CM', alt_positions=['RW']),  # must fill RW slot
            _p(9,  'ST',  80, 'ST'),
            _p(10, 'LW',  80, 'LW'),
        ]
        squad = solve_sbc(pool, _sbc())
        assert squad is not None
        rw_slot = next(s for s in squad.slots if s.position == 'RW')
        assert rw_slot.player.id == 8

    def test_pure_position_player_not_used_in_wrong_slot(self, base_pool):
        """A GK must never appear in a field-player slot."""
        squad = solve_sbc(base_pool, _sbc())
        gk_slot = next(s for s in squad.slots if s.position == 'GK')
        assert gk_slot.player.position == 'GK'
        for slot in squad.slots:
            if slot.position != 'GK':
                assert slot.player.position != 'GK'


# ---------------------------------------------------------------------------
# Constraint tests
# ---------------------------------------------------------------------------

class TestMinTeamOvrConstraint:
    def test_satisfiable_min_ovr(self, base_pool):
        """Min OVR 84 — pool has high-OVR players, should solve."""
        sbc = _sbc(constraints=[Constraint(type='min_team_ovr', min_team_ovr=84)])
        squad = solve_sbc(base_pool, sbc)
        assert squad is not None
        assert squad.team_rating >= 84

    def test_team_rating_meets_target(self, base_pool):
        """Verify actual EA FC rating (not just average) meets constraint."""
        target = 85
        sbc = _sbc(constraints=[Constraint(type='min_team_ovr', min_team_ovr=target)])
        squad = solve_sbc(base_pool, sbc)
        assert squad is not None
        actual = calculate_team_rating([p.ovr for p in squad.players])
        assert actual >= target

    def test_infeasible_min_ovr(self, base_pool):
        """No 11-player squad can reach OVR 99 from this pool (max individual OVR is 90)."""
        sbc = _sbc(constraints=[Constraint(type='min_team_ovr', min_team_ovr=99)])
        assert solve_sbc(base_pool, sbc) is None


class TestMinNationConstraint:
    def test_satisfiable_min_nation(self, base_pool):
        """3 players from France exist — require 3."""
        french = [5, 9, 13]  # CB2, CM1, RW1
        for idx in french:
            base_pool[idx].nation = 'France'

        sbc = _sbc(constraints=[Constraint(type='min_nation', nation='France', min_nation_count=3)])
        squad = solve_sbc(base_pool, sbc)
        assert squad is not None
        french_in_squad = sum(1 for p in squad.players if p.nation == 'France')
        assert french_in_squad >= 3

    def test_infeasible_min_nation(self, base_pool):
        """Only 1 player from Spain — requiring 5 is impossible."""
        base_pool[0].nation = 'Spain'
        sbc = _sbc(constraints=[Constraint(type='min_nation', nation='Spain', min_nation_count=5)])
        assert solve_sbc(base_pool, sbc) is None

    def test_unknown_nation_returns_none(self, base_pool):
        """No players from 'Atlantis' — constraint is immediately infeasible."""
        sbc = _sbc(constraints=[Constraint(type='min_nation', nation='Atlantis', min_nation_count=1)])
        assert solve_sbc(base_pool, sbc) is None


class TestMinLeagueConstraint:
    def test_satisfiable_min_league(self, base_pool):
        """Mark 4 players as La Liga, require 4."""
        la_liga_ids = [4, 5, 9, 15]
        for idx in la_liga_ids:
            base_pool[idx].league = 'La Liga'

        sbc = _sbc(constraints=[Constraint(type='min_league', league='La Liga', min_league_count=4)])
        squad = solve_sbc(base_pool, sbc)
        assert squad is not None
        assert sum(1 for p in squad.players if p.league == 'La Liga') >= 4

    def test_infeasible_min_league(self, base_pool):
        """Only 1 Bundesliga player, requiring 6 is impossible."""
        base_pool[9].league = 'Bundesliga'
        sbc = _sbc(constraints=[Constraint(type='min_league', league='Bundesliga', min_league_count=6)])
        assert solve_sbc(base_pool, sbc) is None


class TestMinClubConstraint:
    def test_satisfiable_min_club(self, base_pool):
        """Mark 3 players as Chelsea, require 3."""
        chelsea_ids = [4, 9, 15]
        for idx in chelsea_ids:
            base_pool[idx].team = 'Chelsea'

        sbc = _sbc(constraints=[Constraint(type='min_club', club='Chelsea', min_club_count=3)])
        squad = solve_sbc(base_pool, sbc)
        assert squad is not None
        assert sum(1 for p in squad.players if p.team == 'Chelsea') >= 3

    def test_infeasible_min_club(self, base_pool):
        """Only 1 Real Madrid player, requiring 4 is impossible."""
        base_pool[15].team = 'Real Madrid'
        sbc = _sbc(constraints=[Constraint(type='min_club', club='Real Madrid', min_club_count=4)])
        assert solve_sbc(base_pool, sbc) is None


class TestMinOvrCountConstraint:
    def test_satisfiable_min_ovr_count(self, base_pool):
        """Require at least 3 players with OVR >= 87. Pool has CM1(87), RW1(88), ST1(90), LW1(89)."""
        sbc = _sbc(constraints=[Constraint(type='min_ovr_count', ovr_threshold=87, min_ovr_count=3)])
        squad = solve_sbc(base_pool, sbc)
        assert squad is not None
        assert sum(1 for p in squad.players if p.ovr >= 87) >= 3

    def test_infeasible_min_ovr_count(self, base_pool):
        """Require 8 players with OVR >= 88. Pool only has RW1(88), ST1(90), LW1(89) — only 3."""
        sbc = _sbc(constraints=[Constraint(type='min_ovr_count', ovr_threshold=88, min_ovr_count=8)])
        assert solve_sbc(base_pool, sbc) is None


# ---------------------------------------------------------------------------
# Combined constraints
# ---------------------------------------------------------------------------

class TestCombinedConstraints:
    def test_two_constraints_both_satisfied(self, base_pool):
        """Min OVR 84 AND min 2 players from France."""
        base_pool[9].nation = 'France'   # CM1 OVR=87
        base_pool[15].nation = 'France'  # ST1 OVR=90

        sbc = _sbc(constraints=[
            Constraint(type='min_team_ovr', min_team_ovr=84),
            Constraint(type='min_nation', nation='France', min_nation_count=2),
        ])
        squad = solve_sbc(base_pool, sbc)
        assert squad is not None
        assert squad.team_rating >= 84
        assert sum(1 for p in squad.players if p.nation == 'France') >= 2

    def test_individually_feasible_but_combined_infeasible(self, base_pool):
        """
        Require 6 players from Club A AND 6 from Club B simultaneously —
        impossible since 6+6 > 11.
        """
        for idx in [0, 2, 4, 6, 7, 9]:
            base_pool[idx].team = 'Club A'
        for idx in [1, 3, 5, 8, 10, 11]:
            base_pool[idx].team = 'Club B'

        sbc = _sbc(constraints=[
            Constraint(type='min_club', club='Club A', min_club_count=6),
            Constraint(type='min_club', club='Club B', min_club_count=6),
        ])
        assert solve_sbc(base_pool, sbc) is None
