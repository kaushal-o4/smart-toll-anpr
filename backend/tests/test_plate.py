"""Unit tests for plate normalisation/validation and the fine formula (no HTTP)."""
import pytest

from app.services.fine_service import overspeed_fine
from app.services.plate_service import normalize_plate
from app.services.settings_service import TollRules


@pytest.mark.parametrize("raw,expected", [
    ("MH12AB1234", "MH12AB1234"),
    ("mh 12 ab 1234", "MH12AB1234"),
    ("MH-12-AB-1234", "MH12AB1234"),
    ("MH12ABI234", "MH12AB1234"),     # I -> 1 in the number part
    ("MH12AB123O", "MH12AB1230"),     # O -> 0
    ("M8 12 AB 1234", "MB12AB1234"),  # 8 -> B in the state code
    ("5H12AB1234", "SH12AB1234"),     # 5 -> S
    ("DL3CAF9090", "DL3CAF9090"),     # 1-digit district + 3-letter series
    ("KA05M4321", "KA05M4321"),
    ("MH12 1234", "MH121234"),        # series letters are optional
    ("22BH1234AA", "22BH1234AA"),     # Bharat series
    ("22 8H 1234 AA", "22BH1234AA"),  # 8 -> B inside BH
])
def test_valid_plates(raw, expected):
    res = normalize_plate(raw)
    assert res.valid, raw
    assert res.normalized == expected


@pytest.mark.parametrize("raw", ["", "HELLO", "1234", "MH12ABCD1234", "ABCDEFGHIJ", "MH12AB12"])
def test_invalid_plates(raw):
    assert normalize_plate(raw).valid is False


def test_corrections_counted():
    assert normalize_plate("MH12AB1234").corrections == 0
    assert normalize_plate("MH12ABI23O").corrections == 2


RULES = TollRules(speed_limit=30, gst_percent=18, plaza_name="X", base_fine=500, per_kmph_fine=100,
                  fine_cap=5000, low_balance=200)


@pytest.mark.parametrize("speed,fine,sev", [
    (30, 0, "LOW"), (31, 600, "LOW"), (30.4, 600, "LOW"), (42, 1700, "MEDIUM"), (55, 3000, "HIGH"),
    (200, 5000, "HIGH"),
])
def test_overspeed_fine(speed, fine, sev):
    f, s = overspeed_fine(speed, RULES)
    assert float(f) == fine and s.value == sev
