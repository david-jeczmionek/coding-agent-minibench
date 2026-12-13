def to_metres(value, unit):
    if unit == "m":
        return value
    elif unit == "km":
        return value * 1000
    elif unit == "cm":
        return value / 100
    elif unit == "mi":
        return value * 1609.344
    elif unit == "ft":
        return value * 0.3048
    else:
        raise ValueError("unknown unit: " + unit)
