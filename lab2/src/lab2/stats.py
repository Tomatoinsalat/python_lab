class StationStats:
    __slots__ = ("_min", "_max", "_sum", "_count")

    def __init__(self, value: float | None = None) -> None:
        if value is None:
            self._min = float("inf")
            self._max = float("-inf")
            self._sum = 0.0
            self._count = 0
        else:
            self._min = value
            self._max = value
            self._sum = value
            self._count = 1

    @classmethod
    def from_values(cls, values: list[float]) -> "StationStats":
        obj = cls()
        if values:
            obj._min = min(values)
            obj._max = max(values)
            obj._sum = sum(values)
            obj._count = len(values)
        return obj

    def update(self, value: float) -> None:
        if value < self._min:
            self._min = value
        if value > self._max:
            self._max = value
        self._sum += value
        self._count += 1

    def merge(self, other: "StationStats") -> None:
        if other._count == 0:
            return
        if other._min < self._min:
            self._min = other._min
        if other._max > self._max:
            self._max = other._max
        self._sum += other._sum
        self._count += other._count

    @property
    def min(self) -> float:
        return self._min

    @property
    def max(self) -> float:
        return self._max

    @property
    def count(self) -> int:
        return self._count

    @property
    def mean(self) -> float:
        if self._count == 0:
            return 0.0
        raw = self._sum / self._count
        res = ((raw * 10 + 0.5) // 1) / 10
        return 0.0 if res == 0 else res

    def __repr__(self) -> str:
        return f"{self._min:.1f};{self.mean:.1f};{self._max:.1f}"
