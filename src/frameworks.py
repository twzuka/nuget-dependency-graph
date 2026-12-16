"""Отбор групп зависимостей .nuspec для выбранной платформы."""

import re

MODERN_NET = re.compile(r"net(\d+)\.(\d+)")
NET_STANDARD = re.compile(r"netstandard(\d+)\.(\d+)")
NET_CORE = re.compile(r"netcoreapp(\d+)\.(\d+)")
MAX_STANDARD = (2, 1)
MAX_CORE = (3, 1)
MIN_NET_MAJOR = 5


def framework_name(value):
    """Унифицирует короткие имена и полные имена групп из манифеста."""
    name = value.lower().lstrip(".")
    if name.startswith("netframework"):
        return "net" + name.removeprefix("netframework").replace(".", "")
    return name


def compatible_rank(name, target):
    """Предпочитает точное совпадение, затем ближайшую совместимую группу."""
    if name == target:
        return (4,)
    if not name:
        return (0,)
    match = MODERN_NET.fullmatch(target)
    if not match or int(match[1]) < MIN_NET_MAJOR:
        return None
    limits = (
        (MODERN_NET, tuple(map(int, match.groups())), 3),
        (NET_CORE, MAX_CORE, 2),
        (NET_STANDARD, MAX_STANDARD, 1),
    )
    for pattern, limit, priority in limits:
        candidate = pattern.fullmatch(name)
        if candidate and tuple(map(int, candidate.groups())) <= limit:
            return priority, *map(int, candidate.groups())
    return None


def select_groups(groups, target):
    """Учитывает и пустые группы, которые означают отсутствие зависимостей."""
    if not target:
        return groups
    ranked = []
    for group in groups:
        name = framework_name(group.get("targetFramework", "").strip())
        rank = compatible_rank(name, framework_name(target))
        if rank is not None:
            ranked.append((rank, group))
    if groups and not ranked:
        raise ValueError(f"нет совместимой группы для {target}")
    best = max((rank for rank, _ in ranked), default=None)
    return [group for rank, group in ranked if rank == best]
