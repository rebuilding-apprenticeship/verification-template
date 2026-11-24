import pytest

from tally.errors import ApiError
from tally.money import format_amount, parse_amount, split_refund


@pytest.mark.parametrize("value", [0, -1, 1.5, "100", None, True, 10**12 + 1])
def test_parse_amount_rejects(value):
    with pytest.raises(ApiError) as e:
        parse_amount(value)
    assert e.value.code == "invalid_amount"


@pytest.mark.parametrize("value", [1, 250, 10**12])
def test_parse_amount_accepts(value):
    assert parse_amount(value) == value


@pytest.mark.parametrize("amount, currency, expected", [
    (1234, "USD", "12.34"),
    (5, "EUR", "0.05"),
    (-1234, "GBP", "-12.34"),
    (1234, "JPY", "1234"),
    (1234, "KWD", "1.234"),
    (7, "KWD", "0.007"),
])
def test_format_amount(amount, currency, expected):
    assert format_amount(amount, currency) == expected


def test_format_amount_unknown_currency():
    with pytest.raises(ApiError):
        format_amount(100, "XYZ")


def test_split_refund_even():
    assert split_refund(100, 4, "USD") == [25, 25, 25, 25]
