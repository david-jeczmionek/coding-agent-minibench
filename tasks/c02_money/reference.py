import re
from decimal import Decimal, ROUND_HALF_EVEN

_CENT = Decimal("0.01")


class Money:
    __slots__ = ("_amount", "_currency")

    def __init__(self, amount, currency: str):
        if isinstance(amount, float) or isinstance(amount, bool) or not isinstance(amount, (int, str, Decimal)):
            raise TypeError("amount must be int, str or Decimal")
        if not isinstance(currency, str) or not re.fullmatch(r"[A-Z]{3}", currency):
            raise ValueError("currency must be a 3-letter uppercase code")
        value = Decimal(amount).quantize(_CENT, rounding=ROUND_HALF_EVEN)
        if value == 0:
            value = abs(value)
        object.__setattr__(self, "_amount", value)
        object.__setattr__(self, "_currency", currency)

    @property
    def amount(self) -> Decimal:
        return self._amount

    @property
    def currency(self) -> str:
        return self._currency

    def __setattr__(self, name, value):
        raise AttributeError("Money is immutable")

    def __delattr__(self, name):
        raise AttributeError("Money is immutable")

    def __eq__(self, other) -> bool:
        if not isinstance(other, Money):
            return NotImplemented
        return self._amount == other._amount and self._currency == other._currency

    def __hash__(self) -> int:
        return hash((self._amount, self._currency))

    def _same(self, other) -> None:
        if not isinstance(other, Money):
            raise TypeError("can only combine Money with Money")
        if other._currency != self._currency:
            raise ValueError("currencies differ")

    def __add__(self, other):
        self._same(other)
        return Money(self._amount + other._amount, self._currency)

    def __sub__(self, other):
        self._same(other)
        return Money(self._amount - other._amount, self._currency)

    def __neg__(self):
        return Money(-self._amount, self._currency)

    def __mul__(self, n):
        if isinstance(n, bool) or not isinstance(n, (int, Decimal)):
            raise TypeError("Money can only be multiplied by int or Decimal")
        return Money(self._amount * n, self._currency)

    __rmul__ = __mul__

    def allocate(self, ratios: list[int]) -> list["Money"]:
        if not ratios or any(r < 0 for r in ratios) or sum(ratios) == 0:
            raise ValueError("ratios must be non-negative and not all zero")
        sign = -1 if self._amount < 0 else 1
        cents = int(abs(self._amount) * 100)
        total = sum(ratios)
        floors = [cents * r // total for r in ratios]
        remainders = [cents * r % total for r in ratios]
        left = cents - sum(floors)
        for i in sorted(range(len(ratios)), key=lambda i: (-remainders[i], i))[:left]:
            floors[i] += 1
        return [Money(Decimal(sign * c) / 100, self._currency) for c in floors]

    def __str__(self) -> str:
        return f"{self._currency} {self._amount}"

    def __repr__(self) -> str:
        return f"Money('{self._amount}', '{self._currency}')"
