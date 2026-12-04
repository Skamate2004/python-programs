import pytest

from app import calculate_discount


def test_ten_percent_discount():
    assert calculate_discount(1000, 10) == 9000


def test_zero_discount():
    assert calculate_discount(1000, 0) == 1000


def test_invalid_price():
    with pytest.raises(ValueError):
        calculate_discount(-100, 10)


def test_invalid_discount():
    with pytest.raises(ValueError):
        calculate_discount(1000, 150)
