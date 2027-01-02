"""Phone / email normalisation for UK, Singapore, Australia."""

from __future__ import annotations

from engine.normalise import (
    detect_region_from_phone,
    infer_region,
    is_valid_email,
    normalise_email,
    normalise_phone,
)


def test_uk_local_and_international() -> None:
    assert normalise_phone("07700 900123", region_hint="uk") == "+447700900123"
    assert normalise_phone("+44 7700 900123") == "+447700900123"
    assert normalise_phone("447700900123") == "+447700900123"


def test_sg_local_and_international() -> None:
    assert normalise_phone("91234567", region_hint="sg") == "+6591234567"
    assert normalise_phone("+65 9123 4567") == "+6591234567"
    assert normalise_phone("6591234567") == "+6591234567"


def test_au_local_and_international() -> None:
    assert normalise_phone("0412 345 678", region_hint="au") == "+61412345678"
    assert normalise_phone("+61 412 345 678") == "+61412345678"
    assert normalise_phone("61412345678") == "+61412345678"


def test_00_prefix_and_empty() -> None:
    assert normalise_phone("0044 7700 900123") == "+447700900123"
    assert normalise_phone("") == ""
    assert normalise_phone(None) == ""


def test_email_normalisation() -> None:
    assert normalise_email("  Helen.Cartwright@Example.COM ") == "helen.cartwright@example.com"
    assert is_valid_email("helen.cartwright@example.com")
    assert not is_valid_email("not-an-email")


def test_region_detection() -> None:
    assert detect_region_from_phone("+447700900123") == "uk"
    assert detect_region_from_phone("+6591234567") == "sg"
    assert detect_region_from_phone("+61412345678") == "au"
    assert infer_region("+447700900123") == "uk"
    assert infer_region("", explicit="sg") == "sg"
