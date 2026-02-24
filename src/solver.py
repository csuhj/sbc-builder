from __future__ import annotations

import pulp

from src.models import Player, SBCDefinition, Squad, SquadSlot
from src.formations import get_formation
from src.rating_calculator import min_sum_for_rating, calculate_team_rating


def solve_sbc(players: list[Player], sbc: SBCDefinition) -> Squad | None:
    formation_slots = get_formation(sbc.formation)

    prob = pulp.LpProblem(sbc.name, pulp.LpMinimize)

    # x[i] = 1 if player i is selected
    x = [pulp.LpVariable(f'x_{i}', cat='Binary') for i in range(len(players))]

    # y[i][j] = 1 if player i fills slot j (only created if player can play that position)
    y: list[dict[int, pulp.LpVariable]] = [{} for _ in range(len(players))]
    for i, player in enumerate(players):
        for j, slot_pos in enumerate(formation_slots):
            if player.can_play(slot_pos):
                y[i][j] = pulp.LpVariable(f'y_{i}_{j}', cat='Binary')

    # 1. Exactly 11 players selected
    prob += pulp.lpSum(x) == 11

    # 2. Each slot filled by exactly one player
    for j in range(len(formation_slots)):
        eligible = [y[i][j] for i in range(len(players)) if j in y[i]]
        if not eligible:
            return None  # impossible: no player can fill this slot
        prob += pulp.lpSum(eligible) == 1

    # 3. Player can only fill a slot if selected, and at most one slot
    for i in range(len(players)):
        slot_vars = list(y[i].values())
        if slot_vars:
            prob += pulp.lpSum(slot_vars) <= x[i]

    # 4. Apply SBC constraints
    for constraint in sbc.constraints:
        if constraint.type == 'min_team_ovr':
            target_sum = min_sum_for_rating(constraint.min_team_ovr)
            prob += pulp.lpSum(players[i].ovr * x[i] for i in range(len(players))) >= target_sum

        elif constraint.type == 'min_nation':
            eligible = [x[i] for i, p in enumerate(players) if p.nation == constraint.nation]
            prob += pulp.lpSum(eligible) >= constraint.min_nation_count

        elif constraint.type == 'min_league':
            eligible = [x[i] for i, p in enumerate(players) if p.league == constraint.league]
            prob += pulp.lpSum(eligible) >= constraint.min_league_count

        elif constraint.type == 'min_club':
            eligible = [x[i] for i, p in enumerate(players) if p.team == constraint.club]
            prob += pulp.lpSum(eligible) >= constraint.min_club_count

        elif constraint.type == 'min_ovr_count':
            eligible = [x[i] for i, p in enumerate(players) if p.ovr >= constraint.ovr_threshold]
            prob += pulp.lpSum(eligible) >= constraint.min_ovr_count

    prob.solve(pulp.PULP_CBC_CMD(msg=0))

    if pulp.LpStatus[prob.status] != 'Optimal':
        return None

    # Build squad from solution
    slots = []
    for j, slot_pos in enumerate(formation_slots):
        for i, player in enumerate(players):
            if j in y[i] and pulp.value(y[i][j]) > 0.5:
                slots.append(SquadSlot(slot_index=j, position=slot_pos, player=player))
                break

    if len(slots) != 11:
        return None

    squad = Squad(sbc_name=sbc.name, formation=sbc.formation, slots=slots)

    # Post-hoc verification for min_team_ovr constraints
    for constraint in sbc.constraints:
        if constraint.type == 'min_team_ovr':
            actual = calculate_team_rating([p.ovr for p in squad.players])
            if actual < constraint.min_team_ovr:
                return None

    return squad
