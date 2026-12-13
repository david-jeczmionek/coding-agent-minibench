import re

_LOCALES = {"en": (",", "."), "de": (".", ","), "ch": ("'", "."), "fr": ("   ", ",")}


def parse_number(text: str, locale: str) -> float:
    if locale not in _LOCALES:
        raise ValueError(f"unknown locale {locale!r}")
    groups, point = _LOCALES[locale]
    s = text.strip()
    negative = False
    if s.startswith("(") and s.endswith(")"):
        s, negative = s[1:-1], True
    elif s[:1] in ("+", "-"):
        s, negative = s[1:], s[0] == "-"
    percent = s.endswith("%")
    if percent:
        s = s[:-1]
    sep = "[" + re.escape(groups) + "]"
    m = re.fullmatch(rf"(\d{{1,3}}(?:{sep}\d{{3}})+|\d+)(?:{re.escape(point)}(\d+))?", s)
    if not m:
        raise ValueError(f"cannot parse {text!r} for locale {locale!r}")
    integer = re.sub(sep, "", m.group(1))
    value = float(f"{integer}.{m.group(2) or '0'}")
    if percent:
        value /= 100
    return -value if negative else value
