"""Построение графа зависимостей из локального файла или NuGet."""

import re
from collections import deque
from dataclasses import dataclass
from graphlib import CycleError, TopologicalSorter
from pathlib import Path

from .nuget import NuGetRepository
from .versions import normalize_version


class GraphError(Exception):
    """Ошибка описания графа или выбора корневой вершины."""


@dataclass(frozen=True)
class Package:
    """Пакет с конкретной версией или метка в локальном графе."""

    name: str
    version: str = ""

    def __str__(self):
        """Возвращает подпись вершины для всех форматов вывода."""
        return f"{self.name} {self.version}".rstrip()


def parse_line(line, number):
    """Разбирает строку вида A: B C с проверкой имён."""
    left, colon, right = line.partition(":")
    name = left.strip()
    children = right.split()
    if not colon or not all(
        re.fullmatch("[A-Z]", item) for item in [name, *children]
    ):
        raise GraphError(f"строка {number}: ожидается запись вида A: B C")
    return name, children


def read_graph(path):
    """Читает список смежности и добавляет неявные листья."""
    try:
        lines = Path(path).read_text(encoding="utf-8-sig").splitlines()
    except (OSError, UnicodeError) as error:
        raise GraphError(f"не удалось прочитать {path}: {error}") from error
    graph = {}
    leaves = set()
    for number, raw in enumerate(lines, 1):
        line = raw.partition("#")[0].strip()
        if not line:
            continue
        name, children = parse_line(line, number)
        if name in graph:
            raise GraphError(f"строка {number}: повторное описание {name}")
        graph[name] = children
        leaves.update(children)
    for name in leaves:
        graph.setdefault(name, [])
    return graph


def breadth_first(root, children):
    """Посещает вершины по уровням, сохраняя общие и обратные рёбра."""
    queue = deque([root])
    seen = {(root.name.lower(), root.version): root}
    graph = {}
    while queue:
        current = queue.popleft()
        edges = {}
        for name, version in children(current.name, current.version):
            key = name.lower(), version
            if key not in seen:
                seen[key] = Package(name, version)
                queue.append(seen[key])
            edges[seen[key]] = None
        graph[current] = tuple(edges)
    return graph


def build_graph(config):
    """Строит только достижимую из заданного пакета часть графа."""
    if config.test_mode:
        graph = read_graph(config.repository)
        if config.package not in graph:
            raise GraphError(f"пакет {config.package} отсутствует в графе")
        return breadth_first(
            Package(config.package),
            lambda name, version: ((child, "") for child in graph[name]),
        )
    repository = NuGetRepository(config.repository, config.framework)
    root = Package(config.package, normalize_version(config.version))
    return breadth_first(root, repository.children)


def load_order(graph):
    """Ставит зависимости перед потребителями или сообщает путь цикла."""
    try:
        return tuple(TopologicalSorter(graph).static_order())
    except CycleError as error:
        path = " -> ".join(map(str, reversed(error.args[1])))
        raise GraphError(f"циклическая зависимость: {path}") from error
