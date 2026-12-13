import re

_NUM = r"\d+(?:\.\d+)?"
_DECIMAL = re.compile(rf"\s*([+-]?{_NUM})\s*,\s*([+-]?{_NUM})\s*")
_HEMI_PART = rf"(?:([NSEW])\s*({_NUM})|({_NUM})\s*([NSEW]))"
_HEMI = re.compile(rf"\s*{_HEMI_PART}(?:\s*,\s*|\s+){_HEMI_PART}\s*", re.I)
_DMS_PART = rf"({_NUM})\s*°\s*(?:({_NUM})\s*'\s*)?(?:({_NUM})\s*\"\s*)?([NSEW])"
_DMS = re.compile(rf"\s*{_DMS_PART}(?:\s*,\s*|\s*){_DMS_PART}\s*", re.I)


def _signed(value: float, letter: str, allowed: str) -> float:
    letter = letter.upper()
    if letter not in allowed:
        raise ValueError(f"expected one of {allowed}, got {letter}")
    return -value if letter in "SW" else value


def _check(lat: float, lon: float) -> tuple[float, float]:
    if not -90 <= lat <= 90 or not -180 <= lon <= 180:
        raise ValueError("coordinate out of range")
    return round(lat, 6), round(lon, 6)


def parse_coordinate(text: str) -> tuple[float, float]:
    m = _DECIMAL.fullmatch(text)
    if m:
        return _check(float(m.group(1)), float(m.group(2)))
    m = _HEMI.fullmatch(text)
    if m:
        g = m.groups()
        lat_letter, lat_num = (g[0], g[1]) if g[0] else (g[3], g[2])
        lon_letter, lon_num = (g[4], g[5]) if g[4] else (g[7], g[6])
        return _check(_signed(float(lat_num), lat_letter, "NS"), _signed(float(lon_num), lon_letter, "EW"))
    m = _DMS.fullmatch(text)
    if m:
        values = []
        for (deg, minutes, seconds, letter), allowed in ((m.groups()[:4], "NS"), (m.groups()[4:], "EW")):
            mi, se = float(minutes or 0), float(seconds or 0)
            if mi >= 60 or se >= 60:
                raise ValueError("minutes and seconds must be below 60")
            values.append(_signed(float(deg) + mi / 60 + se / 3600, letter, allowed))
        return _check(*values)
    raise ValueError(f"not a coordinate: {text!r}")
