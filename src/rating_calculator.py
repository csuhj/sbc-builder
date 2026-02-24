from __future__ import annotations


def calculate_team_rating(ovr_values: list[int]) -> int:
    base = sum(ovr_values)
    floor_avg = base // 11
    excess = sum(ovr - floor_avg for ovr in ovr_values if ovr > floor_avg)
    return (base + excess) // 11


def min_sum_for_rating(target: int) -> int:
    """Conservative linear lower bound: if sum >= 11*T, team_rating >= T."""
    return 11 * target
