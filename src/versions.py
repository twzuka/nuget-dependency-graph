"""Сравнение версий NuGet и выбор релиза для одного ребра графа."""

from dataclasses import dataclass

from .config import VERSION_PATTERN

MIN_VERSION_PARTS = 3
MAX_VERSION_PARTS = 4


def normalize_version(version):
    """Приводит версию к форме, принятой в URL NuGet V3."""
    core, separator, suffix = version.split("+", 1)[0].partition("-")
    numbers = [part.lstrip("0") or "0" for part in core.split(".")]
    while len(numbers) < MIN_VERSION_PARTS:
        numbers.append("0")
    if len(numbers) == MAX_VERSION_PARTS and numbers[-1] == "0":
        numbers.pop()
    normalized = ".".join(numbers)
    if separator:
        normalized += "-" + suffix
    return normalized.lower()


def version_key(version):
    """Сравнивает числовые компоненты и ставит релиз после prerelease."""
    if not VERSION_PATTERN.fullmatch(version):
        raise ValueError(f"неверная версия {version!r}")
    core, _, suffix = normalize_version(version).partition("-")
    numbers = tuple(map(int, core.split(".")))
    numbers += (0,) * (MAX_VERSION_PARTS - len(numbers))
    labels = tuple(
        (0, int(part)) if part.isdigit() else (1, part)
        for part in suffix.split(".")
    )
    return numbers, not suffix, labels


@dataclass(frozen=True)
class VersionRange:
    """Границы интервала, включая точное совпадение и открытые концы."""

    lower: str = ""
    upper: str = ""
    include_lower: bool = True
    include_upper: bool = False

    def accepts(self, version):
        """Проверяет границы и допустимость предварительного выпуска."""
        key = version_key(version)
        if self.lower:
            low = version_key(self.lower)
            if not (key >= low if self.include_lower else key > low):
                return False
        if self.upper:
            high = version_key(self.upper)
            if not (key <= high if self.include_upper else key < high):
                return False
        return key[1] or "-" in self.lower + self.upper


def parse_range(constraint):
    """Разбирает минимум, [точную версию] или интервал NuGet."""
    text = constraint.strip()
    if not text:
        return VersionRange()
    if text[0] not in "[(":
        version_key(text)
        return VersionRange(text)
    if text[-1] not in ")]":
        raise ValueError(f"неверный диапазон {text!r}")
    left, comma, right = text[1:-1].partition(",")
    left, right = left.strip(), right.strip()
    if not comma:
        if text[0] != "[" or text[-1] != "]" or not left:
            raise ValueError(f"неверный диапазон {text!r}")
        right = left
    for bound in (left, right):
        if bound:
            version_key(bound)
    return VersionRange(left, right, text[0] == "[", text[-1] == "]")


def select_version(versions, constraint):
    """Находит минимальный доступный релиз, удовлетворяющий ограничению."""
    interval = parse_range(constraint)
    matches = (v for v in versions if interval.accepts(v))
    result = min(matches, key=version_key, default=None)
    if result is None:
        raise ValueError(f"нет версии для диапазона {constraint or '(,)'}")
    return normalize_version(result)
