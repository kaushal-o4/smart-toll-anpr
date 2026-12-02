"""Indian number-plate cleanup, OCR-error correction and validation.

Pure Python (only ``re``), so it is cheap to unit test and is also safe for
the backend to import.

Indian plate formats handled
----------------------------
* **Standard**:  ``SS DD LLL NNNN`` e.g. ``MH 12 AB 1234``
    - ``SS``  : 2-letter state / UT code (MH, KA, DL ...)
    - ``DD``  : 1-2 digit RTO (district) number
    - ``LLL`` : 0-3 series letters
    - ``NNNN``: 4-digit registration number
  Regex: ``^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$``
* **Bharat (BH) series**: ``YY BH NNNN XX`` e.g. ``22 BH 1234 AA``
  Regex: ``^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$``

Why positional correction?
--------------------------
OCR engines often confuse look-alike glyphs (O/0, I/1, S/5, B/8, Z/2, G/6).
Because the Indian format tells us *which positions must be letters and which
must be digits*, we can repair those mistakes deterministically: a ``0`` in
the state-code position must really be an ``O``, an ``O`` in the last four
positions must really be a ``0``, and so on.
"""

from __future__ import annotations

import re
from typing import Dict, List, Optional, Tuple

STANDARD_PLATE_RE = re.compile(r"^[A-Z]{2}[0-9]{1,2}[A-Z]{0,3}[0-9]{4}$")
BH_PLATE_RE = re.compile(r"^[0-9]{2}BH[0-9]{4}[A-Z]{1,2}$")

#: letter -> digit replacements used where a digit is expected
LETTER_TO_DIGIT: Dict[str, str] = {
    "O": "0", "D": "0", "Q": "0",
    "I": "1",
    "Z": "2",
    "S": "5",
    "G": "6",
    "B": "8",
}
#: digit -> letter replacements used where a letter is expected
DIGIT_TO_LETTER: Dict[str, str] = {
    "0": "O",
    "1": "I",
    "2": "Z",
    "5": "S",
    "6": "G",
    "8": "B",
}
#: never "repair" a reading that needs more substitutions than this - it is
#: more likely garbage than a mis-read plate
MAX_CORRECTIONS = 3

#: Valid Indian state / union-territory registration codes (incl. legacy codes
#: still seen on older vehicles, e.g. OR -> OD, UA -> UK, DN/DD -> DD).
STATE_CODES: Dict[str, str] = {
    "AN": "Andaman and Nicobar Islands",
    "AP": "Andhra Pradesh",
    "AR": "Arunachal Pradesh",
    "AS": "Assam",
    "BR": "Bihar",
    "CG": "Chhattisgarh",
    "CH": "Chandigarh",
    "DD": "Dadra and Nagar Haveli and Daman and Diu",
    "DN": "Dadra and Nagar Haveli (legacy)",
    "DL": "Delhi",
    "GA": "Goa",
    "GJ": "Gujarat",
    "HP": "Himachal Pradesh",
    "HR": "Haryana",
    "JH": "Jharkhand",
    "JK": "Jammu and Kashmir",
    "KA": "Karnataka",
    "KL": "Kerala",
    "LA": "Ladakh",
    "LD": "Lakshadweep",
    "MH": "Maharashtra",
    "ML": "Meghalaya",
    "MN": "Manipur",
    "MP": "Madhya Pradesh",
    "MZ": "Mizoram",
    "NL": "Nagaland",
    "OD": "Odisha",
    "OR": "Odisha (legacy)",
    "PB": "Punjab",
    "PY": "Puducherry",
    "RJ": "Rajasthan",
    "SK": "Sikkim",
    "TN": "Tamil Nadu",
    "TR": "Tripura",
    "TS": "Telangana",
    "TG": "Telangana",
    "UK": "Uttarakhand",
    "UA": "Uttarakhand (legacy)",
    "UP": "Uttar Pradesh",
    "WB": "West Bengal",
}


def clean_plate(raw: Optional[str]) -> str:
    """Uppercase and strip everything that is not A-Z or 0-9.

    Removes spaces, hyphens, dots and OCR junk such as ``|`` or ``"``.
    ``" mh-12 ab 1234 "`` -> ``"MH12AB1234"``.
    """
    if not raw:
        return ""
    return re.sub(r"[^A-Z0-9]", "", str(raw).upper())


def _to_digits(segment: str) -> Optional[Tuple[str, int]]:
    """Force every char of ``segment`` to a digit.

    Returns ``(fixed, n_changes)`` or ``None`` if a char cannot be mapped.
    """
    out, changes = [], 0
    for ch in segment:
        if ch.isdigit():
            out.append(ch)
        elif ch in LETTER_TO_DIGIT:
            out.append(LETTER_TO_DIGIT[ch])
            changes += 1
        else:
            return None
    return "".join(out), changes


def _to_letters(segment: str) -> Optional[Tuple[str, int]]:
    """Force every char of ``segment`` to a letter (see :func:`_to_digits`)."""
    out, changes = [], 0
    for ch in segment:
        if ch.isalpha():
            out.append(ch)
        elif ch in DIGIT_TO_LETTER:
            out.append(DIGIT_TO_LETTER[ch])
            changes += 1
        else:
            return None
    return "".join(out), changes


def _join(parts: List[Optional[Tuple[str, int]]]) -> Optional[Tuple[str, int]]:
    """Concatenate fixed segments, summing their change counts (None if any failed)."""
    if any(p is None for p in parts):
        return None
    return "".join(p[0] for p in parts), sum(p[1] for p in parts)  # type: ignore[index]


def _fix_bh(c: str) -> Optional[Tuple[str, int]]:
    """Try to interpret ``c`` as a BH-series plate ``YYBHNNNNXX``."""
    if len(c) not in (9, 10):
        return None
    fixed = _join([_to_digits(c[0:2]), _to_letters(c[2:4]), _to_digits(c[4:8]), _to_letters(c[8:])])
    if fixed and BH_PLATE_RE.match(fixed[0]):
        return fixed
    return None


def _fix_standard(c: str) -> Optional[Tuple[str, int]]:
    """Try to interpret ``c`` as a standard plate, choosing the split with fewest corrections.

    The first 2 chars are letters, the last 4 digits. The middle holds 1-2
    digits (RTO code) followed by 0-3 letters (series). Because the RTO code
    can be 1 or 2 digits, both splits are tried and the one needing the
    fewest character substitutions wins (ties prefer the 2-digit RTO code,
    which is by far the most common).
    """
    n = len(c)
    if n < 7 or n > 11:
        return None
    middle = c[2 : n - 4]
    best: Optional[Tuple[str, int]] = None
    for rto_len in (2, 1):
        series_len = len(middle) - rto_len
        if not 0 <= series_len <= 3:
            continue
        cand = _join([_to_letters(c[:2]), _to_digits(middle[:rto_len]), _to_letters(middle[rto_len:]), _to_digits(c[n - 4 :])])
        if cand and STANDARD_PLATE_RE.match(cand[0]) and (best is None or cand[1] < best[1]):
            best = cand
    return best


def normalize_plate(raw: Optional[str]) -> str:
    """Return the best-effort corrected plate string.

    Steps: :func:`clean_plate` -> if already valid return it -> try BH-series
    positional fix -> try standard positional fix -> otherwise return the
    cleaned text unchanged (it will then fail validation).
    """
    c = clean_plate(raw)
    if not c:
        return ""
    if STANDARD_PLATE_RE.match(c) or BH_PLATE_RE.match(c):
        return c
    # HSRP plates carry a small "IND" mark that OCR sometimes reads as a prefix.
    candidates = [c]
    if c.startswith("IND") and len(c) > 9:
        candidates.append(c[3:])
    for cand in candidates:
        bh = _fix_bh(cand)
        std = _fix_standard(cand)
        options = [o for o in (bh, std) if o]
        if options:
            best = min(options, key=lambda o: o[1])
            if best[1] <= MAX_CORRECTIONS:
                return best[0]
    return c


def is_valid_plate(plate: Optional[str]) -> bool:
    """True if ``plate`` (already normalised) matches the standard or BH regex.

    For standard plates the state code must also be a real Indian code.
    """
    if not plate:
        return False
    if BH_PLATE_RE.match(plate):
        return True
    return bool(STANDARD_PLATE_RE.match(plate)) and plate[:2] in STATE_CODES


def validate_plate(raw: Optional[str]) -> Dict[str, object]:
    """Full validation report for a raw OCR string.

    Returns a dict::

        {"raw", "cleaned", "normalized", "is_valid", "format" ("STANDARD"|"BH"|None),
         "state_code", "state_name", "corrections" (int)}
    """
    cleaned = clean_plate(raw)
    normalized = normalize_plate(raw)
    corrections = sum(1 for a, b in zip(cleaned, normalized) if a != b) if len(cleaned) == len(normalized) else abs(len(cleaned) - len(normalized))
    fmt: Optional[str] = None
    state_code: Optional[str] = None
    if BH_PLATE_RE.match(normalized):
        fmt = "BH"
    elif STANDARD_PLATE_RE.match(normalized):
        fmt = "STANDARD"
        state_code = normalized[:2]
    return {
        "raw": raw,
        "cleaned": cleaned,
        "normalized": normalized,
        "is_valid": is_valid_plate(normalized),
        "format": fmt,
        "state_code": state_code,
        "state_name": STATE_CODES.get(state_code) if state_code else ("Bharat Series" if fmt == "BH" else None),
        "corrections": corrections,
    }


def format_plate(plate: str) -> str:
    """Pretty-print a normalised plate with spaces, e.g. ``MH12AB1234`` -> ``MH 12 AB 1234``."""
    if BH_PLATE_RE.match(plate):
        return f"{plate[:2]} BH {plate[4:8]} {plate[8:]}"
    m = re.match(r"^([A-Z]{2})([0-9]{1,2})([A-Z]{0,3})([0-9]{4})$", plate)
    if not m:
        return plate
    return " ".join(p for p in m.groups() if p)
