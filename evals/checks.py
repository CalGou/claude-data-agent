"""Grading helpers for the eval. Kept separate from run_evals.py so they can be unit-tested without the API."""
import re

# A number like 6,700,000 or 6.7 or 7.47, optionally followed by a scale word ("6.7 million").
_NUMBER = re.compile(r"(-?\d[\d,]*(?:\.\d+)?)\s*(million|thousand|m\b|k\b)?", re.IGNORECASE)
_SCALE = {"million": 1_000_000, "m": 1_000_000, "thousand": 1_000, "k": 1_000}

def numbers_in(text: str) -> list[float]:
    """Every number in the text, with '6.7 million' read as 6700000"""
    found = []
    for digits, scale in _NUMBER.findall(text):
        value = float(digits.replace(",", ""))
        if scale:
            value *= _SCALE[scale.lower()]
        found.append(value)
    return found

def contains_number(text: str, expected: float, rel_tol: float = 0.01) -> bool:
    """True if any number in the text is within rel_tol (default 1%) of expected.

    The tolerance lets '7.5%' match 7.47 and '1,481,667' match 1481666.67, since models round.
    """
    return any(abs(n - expected) <= abs(expected) * rel_tol for n in numbers_in(text))