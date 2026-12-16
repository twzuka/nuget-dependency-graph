"""Текстовые представления графа и экспорт в файлы."""

from contextlib import ExitStack
from pathlib import Path
from tempfile import NamedTemporaryFile

from .diagram import render_png


class OutputError(Exception):
    """Не удалось подготовить или записать файлы графа."""


def ascii_tree(graph):
    """Выводит каждую ветвь один раз, различая цикл и повторную ссылку."""
    root = next(iter(graph))
    seen, active = set(), set()
    stack = [(root, "", True)]
    while stack:
        node, prefix, last = stack.pop()
        if prefix is None:
            active.remove(node)
            continue
        branch = "\\-- " if last else "|-- "
        line = str(node) if not seen else prefix + branch + str(node)
        if node in seen:
            yield line + (" [cycle]" if node in active else " [shared]")
            continue
        yield line
        if seen:
            prefix += "    " if last else "|   "
        active.add(node)
        seen.add(node)
        stack.append((node, None, False))
        children = graph[node]
        for i in reversed(range(len(children))):
            stack.append((children[i], prefix, i == len(children) - 1))


def mermaid(graph):
    """Создаёт блок flowchart с отдельными идентификаторами для версий."""
    ids = {node: f"n{i}" for i, node in enumerate(graph)}
    lines = ["flowchart TD"]
    for node, key in ids.items():
        lines.append(f'    {key}["{node}"]')
    for node, children in graph.items():
        for child in children:
            lines.append(f"    {ids[node]} --> {ids[child]}")
    lines.append("    style n0 fill:#12466b,stroke:#12466b,color:#fff")
    return "\n".join(lines) + "\n"


def temporary_path(stack, target):
    """Резервирует временный файл рядом с целевым до конца операции."""
    with NamedTemporaryFile(dir=target.parent, delete=False) as handle:
        path = Path(handle.name)
    stack.callback(path.unlink, missing_ok=True)
    return path


def export_graph(graph, output_image):
    """Готовит оба файла до замены предыдущего результата."""
    image = Path(output_image)
    source = image.with_suffix(".mmd")
    if source.is_dir():
        raise OutputError(f"{source} является каталогом")
    try:
        with ExitStack() as stack:
            png = temporary_path(stack, image)
            mmd = temporary_path(stack, source)
            mmd.write_text(mermaid(graph), encoding="utf-8")
            render_png(graph, png)
            png.replace(image)
            mmd.replace(source)
    except (OSError, ValueError, OverflowError, RecursionError) as error:
        raise OutputError(f"{image}: {error}") from error
    return image, source
