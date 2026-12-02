"""Tests for Indian plate cleanup, OCR-confusion correction and validation."""
import pytest

from ai_module.plate_validator import (
    STATE_CODES,
    clean_plate,
    format_plate,
    is_valid_plate,
    normalize_plate,
    validate_plate,
)


@pytest.mark.parametrize("plate", ["MH12AB1234", "KA01MJ4567", "DL3CAB1234", "TN09Z0001", "GJ05AB0012", "UP32BC9999", "MH121234", "DL1C1234"])
def test_valid_standard(plate):
    assert is_valid_plate(plate)
    assert normalize_plate(plate) == plate


@pytest.mark.parametrize("plate", ["22BH1234AA", "21BH0001A"])
def test_valid_bh(plate):
    assert is_valid_plate(plate)
    r = validate_plate(plate)
    assert r["format"] == "BH" and r["is_valid"]


@pytest.mark.parametrize("raw", ["", None, "HELLO", "1234", "XX12AB1234", "MH12ABCD1234", "MH12AC123", "MH12AB12", "ABCDEFGHIJ", "OOOOOOOOOO"])
def test_invalid(raw):
    assert not validate_plate(raw)["is_valid"]


def test_unknown_state_rejected():
    assert not is_valid_plate("XX12AB1234")  # regex ok but XX is not a state


def test_cleanup_separators_and_case():
    assert clean_plate(" mh-12 ab.1234 ") == "MH12AB1234"
    assert normalize_plate("mh 12 ab 1234") == "MH12AB1234"


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("MH12AB12O4", "MH12AB1204"),   # O -> 0 in number
        ("MH12ABI234", "MH12AB1234"),   # I -> 1
        ("KA01MJ45S7", "KA01MJ4557"),   # S -> 5
        ("DL3CAB12B4", "DL3CAB1284"),   # B -> 8
        ("MH12AB1Z34", "MH12AB1234"),   # Z -> 2
        ("GJ05AB0G12", "GJ05AB0612"),   # G -> 6
        ("6J05AB0012", "GJ05AB0012"),   # 6 -> G in state code
        ("8R01AB1234", "BR01AB1234"),   # 8 -> B in state code
        ("0D02AB1234", "OD02AB1234"),   # 0 -> O in state code
        ("MHI2AB1234", "MH12AB1234"),   # I -> 1 in RTO code
        ("MH12A81234", "MH12AB1234"),   # 8 -> B in series
        ("M H 1 2 A B 1 2 3 4", "MH12AB1234"),
    ],
)
def test_confusion_fixes(raw, expected):
    r = validate_plate(raw)
    assert r["normalized"] == expected
    assert r["is_valid"]


def test_bh_confusion_fix():
    assert normalize_plate("22BHI234AA") == "22BH1234AA"
    assert normalize_plate("2Z BH 1234 A8") == "22BH1234AB"
    assert validate_plate("22 BH 1234 AA")["state_name"] == "Bharat Series"


def test_corrections_counted_and_state():
    r = validate_plate("MH12AB12O4")
    assert r["corrections"] == 1
    assert r["state_code"] == "MH" and r["state_name"] == "Maharashtra"


def test_state_list_has_core_codes():
    for code in ("MH", "KA", "DL", "TN", "UP", "WB", "GJ", "RJ", "KL", "TS", "LA", "JK"):
        assert code in STATE_CODES


def test_format_plate():
    assert format_plate("MH12AB1234") == "MH 12 AB 1234"
    assert format_plate("22BH1234AA") == "22 BH 1234 AA"
