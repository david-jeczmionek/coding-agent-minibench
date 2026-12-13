_METRES_PER_UNIT = {"m": 1, "km": 1000, "cm": 0.01, "mi": 1609.344, "ft": 0.3048}


def register_unit(name: str, metres_per_unit: float) -> None:
    if name == "m":
        raise ValueError("the base unit 'm' cannot be redefined")
    if metres_per_unit <= 0:
        raise ValueError("metres_per_unit must be positive")
    _METRES_PER_UNIT[name] = metres_per_unit


def _factor(unit: str):
    try:
        return _METRES_PER_UNIT[unit]
    except KeyError:
        raise ValueError("unknown unit: " + str(unit)) from None


def to_metres(value, unit):
    return value * _factor(unit)


def convert(value, from_unit, to_unit):
    return value * _factor(from_unit) / _factor(to_unit)
