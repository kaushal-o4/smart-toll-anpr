"""Indian number-plate normalisation and validation.

OCR engines often confuse look-alike characters (O/0, I/1, S/5, B/8). Indian
plates have a fixed structure, so we know which positions must be letters
and which must be digits, and can correct the confusion *by position*:

    Standard:  SS DD L{0,3} NNNN   e.g. MH12AB1234  (state, district, series, number)
    BH-series: YY BH NNNN L{1,2}   e.g. 22BH1234AA  (Bharat series, year of registration)
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

STANDARD_RE = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$")
BH_RE = re.compile(r"^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$")

# position must be a letter -> map digit look-alikes to letters
TO_LETTER = {"0": "O", "1": "I", "5": "S", "8": "B", "2": "Z", "6": "G"}
# position must be a digit -> map letter look-alikes to digits
TO_DIGIT = {"O": "0", "Q": "0", "D": "0", "I": "1", "L": "1", "S": "5", "B": "8", "Z": "2", "G": "6"}


@dataclass
class PlateResult:
    """Outcome of normalising a raw OCR string."""

    raw: str
    normalized: str
    valid: bool
    format: str | None = None          # "STANDARD" | "BH" | None
    corrections: int = 0               # how many characters were OCR-corrected
    notes: list[str] = field(default_factory=list)


def clean(raw: str) -> str:
    """Uppercase and drop everything that is not A-Z / 0-9 (spaces, hyphens, dots...)."""
    s = re.sub(r"[^A-Za-z0-9]", "", raw or "").upper()
    # Plates sometimes carry the "IND" hologram text, which OCR reads as a prefix.
    if s.startswith("IND") and len(s) > 10:
        s = s[3:]
    return s


def _fix(chars: str, mapping: dict[str, str], want_digit: bool) -> tuple[str, int]:
    """Convert look-alikes for a run of positions; return (fixed, number_of_changes)."""
    out, changes = [], 0
    for ch in chars:
        ok = ch.isdigit() if want_digit else ch.isalpha()
        if not ok and ch in mapping:
            out.append(mapping[ch])
            changes += 1
        else:
            out.append(ch)
    return "".join(out), changes


def _try_standard(s: str) -> tuple[str, int] | None:
    """Attempt to read `s` as a standard plate; returns (plate, corrections) or None."""
    if not 6 <= len(s) <= 11:
        return None
    state, c1 = _fix(s[:2], TO_LETTER, want_digit=False)
    number, c2 = _fix(s[-4:], TO_DIGIT, want_digit=True)
    middle = s[2:-4]
    best: tuple[str, int] | None = None
    for k in (2, 1):  # district code is 1 or 2 digits
        if len(middle) < k or len(middle) - k > 3:
            continue
        district, c3 = _fix(middle[:k], TO_DIGIT, want_digit=True)
        series, c4 = _fix(middle[k:], TO_LETTER, want_digit=False)
        cand = state + district + series + number
        if STANDARD_RE.match(cand):
            total = c1 + c2 + c3 + c4
            if best is None or total < best[1]:
                best = (cand, total)
    return best


def _try_bh(s: str) -> tuple[str, int] | None:
    """Attempt to read `s` as a Bharat-series plate (YYBHNNNNL[L])."""
    if len(s) not in (9, 10):
        return None
    year, c1 = _fix(s[:2], TO_DIGIT, want_digit=True)
    bh, c2 = _fix(s[2:4], TO_LETTER, want_digit=False)
    num, c3 = _fix(s[4:8], TO_DIGIT, want_digit=True)
    suffix, c4 = _fix(s[8:], TO_LETTER, want_digit=False)
    cand = year + bh + num + suffix
    return (cand, c1 + c2 + c3 + c4) if BH_RE.match(cand) else None


def normalize_plate(raw: str) -> PlateResult:
    """Clean + OCR-correct + validate a plate string. Never raises."""
    s = clean(raw)
    if not s:
        return PlateResult(raw=raw, normalized="", valid=False, notes=["empty plate"])
    if STANDARD_RE.match(s):
        return PlateResult(raw, s, True, "STANDARD")
    if BH_RE.match(s):
        return PlateResult(raw, s, True, "BH")
    # Try BH first when characters 3-4 look like "BH" (e.g. "22 8H 1234 AA").
    candidates = []
    if len(s) >= 4 and _fix(s[2:4], TO_LETTER, False)[0] == "BH":
        candidates.append(("BH", _try_bh(s)))
    candidates.append(("STANDARD", _try_standard(s)))
    candidates.append(("BH", _try_bh(s)))
    for fmt, res in candidates:
        if res:
            return PlateResult(raw, res[0], True, fmt, res[1], [f"{res[1]} OCR correction(s)"])
    return PlateResult(raw, s, False, None, 0, ["does not match Indian plate format"])


def is_valid_plate(plate: str) -> bool:
    """True if `plate` is already a valid normalised Indian plate."""
    return bool(STANDARD_RE.match(plate) or BH_RE.match(plate))
