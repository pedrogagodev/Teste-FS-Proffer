from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

MARKET_DISCOUNT = Decimal("0.90")
MINIMUM_MARGIN = Decimal("1.05")


@dataclass(frozen=True)
class PricingResult:
    suggested_price: Decimal
    market_average: Decimal
    safety_guard_applied: bool


def calculate_suggested_price(
    market_average: Decimal,
    cost_price: Decimal,
) -> PricingResult:
    suggested = (market_average * MARKET_DISCOUNT).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )
    safety_floor = (cost_price * MINIMUM_MARGIN).quantize(
        Decimal("0.01"), rounding=ROUND_HALF_UP
    )

    guard_applied = suggested < safety_floor
    final_price = max(suggested, safety_floor)

    return PricingResult(
        suggested_price=final_price,
        market_average=market_average,
        safety_guard_applied=guard_applied,
    )
