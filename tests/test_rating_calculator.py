"""
Unit tests for src/rating_calculator.py.

The EA FC team rating formula:
  base      = sum(ovr_values)
  floor_avg = base // 11
  excess    = sum(ovr - floor_avg for ovr in ovr_values if ovr > floor_avg)
  rating    = (base + excess) // 11

Key property: identical OVRs -> rating == that OVR.
Higher-rated players pull the rating up beyond a simple average.
"""
from __future__ import annotations

import pytest

from src.rating_calculator import calculate_team_rating, min_sum_for_rating


class TestCalculateTeamRating:
    # ------------------------------------------------------------------
    # Uniform squads
    # ------------------------------------------------------------------

    def test_all_same_ovr_returns_that_ovr(self):
        """11 players all rated 80 -> team rating 80."""
        assert calculate_team_rating([80] * 11) == 80

    def test_all_same_ovr_various_values(self):
        for ovr in [60, 75, 85, 90, 99]:
            assert calculate_team_rating([ovr] * 11) == ovr

    # ------------------------------------------------------------------
    # Known EA FC examples
    # ------------------------------------------------------------------

    def test_known_example_mixed_squad(self):
        """
        OVRs: 75 85 69 89 84 87 91 88 89 91 91
        base=939, floor_avg=85,
        excess=(89-85)+(87-85)+(91-85)+(88-85)+(89-85)+(91-85)+(91-85)=4+2+6+3+4+6+6=31
        rating=(939+31)//11=970//11=88
        """
        ovrs = [75, 85, 69, 89, 84, 87, 91, 88, 89, 91, 91]
        assert calculate_team_rating(ovrs) == 88

    def test_high_rated_players_boost_rating_above_average(self):
        """A squad with stars rates higher than its simple average."""
        ovrs = [70, 70, 70, 70, 70, 70, 70, 70, 70, 70, 99]
        simple_avg = sum(ovrs) / 11  # ≈ 72.6
        rating = calculate_team_rating(ovrs)
        assert rating > simple_avg

    def test_one_low_player_does_not_drag_rating_below_average(self):
        """
        10 players at 90, 1 at 50.
        base=950, floor_avg=86,
        excess=10*(90-86)=40, rating=(950+40)//11=990//11=90
        The low-rated player contributes to base but not excess.
        """
        ovrs = [90] * 10 + [50]
        assert calculate_team_rating(ovrs) == 90

    # ------------------------------------------------------------------
    # Rating increases with OVR
    # ------------------------------------------------------------------

    def test_rating_increases_as_ovrs_increase(self):
        """Replacing the weakest player with a stronger one never lowers the rating."""
        base_ovrs = [80] * 11
        prev = calculate_team_rating(base_ovrs)
        for boost in range(1, 20):
            improved = base_ovrs[:10] + [80 + boost]
            current = calculate_team_rating(improved)
            assert current >= prev
            prev = current

    # ------------------------------------------------------------------
    # Boundary / edge cases
    # ------------------------------------------------------------------

    def test_minimum_possible_rating(self):
        """11 players all OVR 1."""
        assert calculate_team_rating([1] * 11) == 1

    def test_maximum_possible_rating(self):
        """11 players all OVR 99."""
        assert calculate_team_rating([99] * 11) == 99

    def test_returns_integer(self):
        assert isinstance(calculate_team_rating([85] * 11), int)

    def test_result_is_non_negative(self):
        assert calculate_team_rating([1] * 11) >= 0

    # ------------------------------------------------------------------
    # The conservative bound: if sum >= 11*T then rating >= T
    # ------------------------------------------------------------------

    def test_sum_bound_guarantees_target_rating(self):
        """
        The ILP uses sum >= 11*T as a proxy for team_rating >= T.
        Verify the guarantee holds across a range of realistic targets.
        """
        import itertools, random
        random.seed(42)
        for target in range(70, 96):
            required_sum = min_sum_for_rating(target)
            # Build an 11-player squad whose sum exactly meets the bound
            # and confirm the actual rating meets the target.
            per_player = required_sum // 11
            remainder = required_sum % 11
            ovrs = [per_player + 1] * remainder + [per_player] * (11 - remainder)
            assert sum(ovrs) >= required_sum
            assert calculate_team_rating(ovrs) >= target, (
                f"target={target}, ovrs={ovrs}, "
                f"rating={calculate_team_rating(ovrs)}"
            )


class TestMinSumForRating:
    def test_returns_11_times_target(self):
        for target in [70, 80, 85, 90, 99]:
            assert min_sum_for_rating(target) == 11 * target

    def test_returns_integer(self):
        assert isinstance(min_sum_for_rating(85), int)

    def test_monotonically_increasing(self):
        results = [min_sum_for_rating(t) for t in range(60, 100)]
        assert results == sorted(results)
        assert len(set(results)) == len(results)  # strictly increasing
