from decimal import Decimal, InvalidOperation, ROUND_HALF_EVEN


def _parse(text: str) -> Decimal:
    try:
        d = Decimal(text.strip())
    except (InvalidOperation, AttributeError) as e:
        raise ValueError(f"not a number: {text!r}") from e
    if not d.is_finite():
        raise ValueError(f"not finite: {text!r}")
    return d


def round_to_step(value, step: str) -> str:
    v = _parse(value if isinstance(value, str) else str(value))
    s = _parse(step)
    if s <= 0:
        raise ValueError("step must be positive")
    k = (v / s).to_integral_value(rounding=ROUND_HALF_EVEN)
    places = max(0, -s.as_tuple().exponent)
    result = (k * s).quantize(Decimal(1).scaleb(-places))
    if result == 0:
        result = abs(result)
    return f"{result:f}"
