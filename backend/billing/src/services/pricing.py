from decimal import Decimal

RATE_SCALE = Decimal("0.000001")
AMOUNT_SCALE = Decimal("0.000000000001")
TOKENS_PER_MILLION = Decimal("1000000")


def calculate_charge(
    input_tokens: int, output_tokens: int, input_rate: Decimal, output_rate: Decimal
) -> Decimal:
    return (
        (Decimal(input_tokens) * input_rate + Decimal(output_tokens) * output_rate)
        / TOKENS_PER_MILLION
    ).quantize(AMOUNT_SCALE)
