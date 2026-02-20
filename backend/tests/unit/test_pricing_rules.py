from decimal import Decimal

from app.domain.pricing_rules import calculate_suggested_price


def test_calculate_suggested_price_applies_market_discount_without_guard() -> None:
    result = calculate_suggested_price(
        market_average=Decimal("20.00"),
        cost_price=Decimal("10.00"),
    )

    assert result.suggested_price == Decimal("18.00")
    assert result.market_average == Decimal("20.00")
    assert result.safety_guard_applied is False


def test_calculate_suggested_price_applies_safety_guard_floor() -> None:
    result = calculate_suggested_price(
        market_average=Decimal("10.00"),
        cost_price=Decimal("10.00"),
    )

    assert result.suggested_price == Decimal("10.50")
    assert result.market_average == Decimal("10.00")
    assert result.safety_guard_applied is True
