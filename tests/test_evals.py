"""Tests for the eval grader only. The eval itself calls the real API, so it isn't run in CI."""
from evals.checks import contains_number, numbers_in


def test_reads_commas_and_scale_words():
    assert numbers_in("6,700,000 passengers, or 6.7 million, up 500k") == [6_700_000, 6_700_000, 500_000]


def test_matches_within_rounding():
    assert contains_number("Passengers grew by about 7.5% overall.", 7.47)
    assert contains_number("Average was 1,481,667 passengers", 1481666.67)


def test_rejects_wrong_number():
    assert not contains_number("Belfast International handled 6,200,000 in 2023", 6_700_000)