import pytest

from factorio_forge.categories import expected_amount


@pytest.mark.parametrize(
    "part, expected",
    [
        ({"amount": 3}, 3),
        ({"amount_min": 2, "amount_max": 4}, 3),
        ({"amount": 2, "probability": 0.5}, 1),
        ({"amount": 1, "independent_probability": 0.3}, 0.3),
        ({"amount": 1, "shared_probability": {"min": 0.2, "max": 0.27}}, 0.07),
        ({"amount": 2, "shared_probability": 0.25}, 0.5),
    ],
)
def test_expected_amount(part, expected):
    assert expected_amount(part) == pytest.approx(expected)
