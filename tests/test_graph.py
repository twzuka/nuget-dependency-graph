"""Проверки обхода в ширину для двух источников пакетов."""

import json
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

from src.config import Config
from src.graph import GraphError, Package, breadth_first, build_graph
from src.nuget import NuGetError, available_versions

BASE = "https://example.org/packages/"


def local_graph(text, name="A"):
    """Создаёт локальный источник на время одного обхода."""
    with TemporaryDirectory() as directory:
        file = Path(directory) / "graph.txt"
        file.write_text(text, encoding="utf-8")
        config = Config(name, str(file), True, "1.0", "graph.png", True)
        return build_graph(config)


class LocalGraphTest(unittest.TestCase):
    """Локальные графы и обход без рекурсии."""

    def test_bfs_reuses_shared_dependencies(self):
        """Порядок уровней, повторяющиеся рёбра и недостижимые пакеты."""
        graph = local_graph("A: B C B\nB: D\nC: D E\n# leaf\nX: Y")
        self.assertEqual(list(map(str, graph)), list("ABCDE"))
        self.assertEqual(graph[Package("A")], (Package("B"), Package("C")))
        self.assertEqual(graph[Package("C")], (Package("D"), Package("E")))
        self.assertEqual(graph[Package("D")], ())

    def test_cycle_and_self_loop(self):
        """Цикл и петля сохраняются в списке смежности."""
        with patch("src.nuget.urlopen") as request:
            graph = local_graph("A: A B\nB: C\nC: A")
        request.assert_not_called()
        self.assertEqual(len(graph), 3)
        self.assertEqual(graph[Package("C")], (Package("A"),))
        self.assertIn(Package("A"), graph[Package("A")])

    def test_invalid_graph(self):
        """Ошибки формата, дубликат строки и отсутствующий корень."""
        cases = ("", "B:", "a: B", "A: BB", "A B", "A: B\nA: C", "A: 1")
        for text in cases:
            with self.subTest(text=text), self.assertRaises(GraphError):
                local_graph(text)

    def test_chain_exceeds_recursion_limit(self):
        """Глубокая цепочка обрабатывается итеративно."""
        size = 2000
        graph = breadth_first(
            Package("0"),
            lambda name, _: [(str(int(name) + 1), "")]
            if int(name) < size else [],
        )
        self.assertEqual(len(graph), size + 1)

    def test_leaf_as_root(self):
        """Любой упомянутый пакет может быть корневым."""
        self.assertEqual(local_graph("A: B", "B"), {Package("B"): ()})


class NuGetGraphTest(unittest.TestCase):
    """Обход имитированного NuGet V3 без сетевого доступа."""

    def test_shared_dependency_and_cycle(self):
        """Один запрос на индекс, список версий и каждый манифест."""
        index = {"resources": [{
            "@id": BASE, "@type": "PackageBaseAddress/3.0.0",
        }]}
        responses = {
            "index.json": json.dumps(index),
            "a/1.0.0/a.nuspec": manifest("A", "B", "C"),
            "b/1.0.0/b.nuspec": manifest("B", "C"),
            "c/1.0.0/c.nuspec": manifest("C", "a"),
        }
        for name in "abc":
            responses[f"{name}/index.json"] = '{"versions":["1.0.0"]}'
        config = Config("A", BASE + "index.json", False, "1.0", "x.png", True)
        with patch("src.nuget.fetch_bytes", side_effect=lambda url:
                   responses[url.removeprefix(BASE)].encode()) as fetch:
            graph = build_graph(config)
        self.assertEqual(fetch.call_count, len(responses))
        a, b, c = graph
        self.assertEqual(graph, {a: (b, c), b: (c,), c: (a,)})

    def test_one_id_multiple_versions(self):
        """Две версии одного пакета остаются разными вершинами."""
        graph = breadth_first(
            Package("A"), lambda name, _: (
                [("B", "1.0.0"), ("b", "2.0.0")] if name == "A" else []
            ),
        )
        self.assertEqual(len(graph), 3)

    def test_bad_version_index(self):
        """Некорректный список версий не маскируется под пустой."""
        for raw in (b"[]", b"?", b'{"versions":[42]}'):
            with patch("src.nuget.fetch_bytes", return_value=raw):
                with self.assertRaises(NuGetError):
                    available_versions(BASE, "A")


def manifest(name, *dependencies):
    """Создаёт минимальный манифест с указанными соседями."""
    refs = "".join(
        f'<dependency id="{dep}" version="[1.0]" />' for dep in dependencies
    )
    return (
        f"<package><metadata><id>{name}</id><version>1.0</version>"
        f"<dependencies>{refs}</dependencies></metadata></package>"
    )
