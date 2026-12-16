"""Порядок загрузки и диагностика циклов."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path

from src.graph import GraphError, load_order
from src.main import EXIT_DATA_ERROR, main
from tests.test_graph import local_graph

EXAMPLES = Path(__file__).resolve().parents[1] / "examples"


class LoadOrderTest(unittest.TestCase):
    """Проверка топологической сортировки на разных формах графа."""

    def test_dependencies_before_consumers(self):
        """Проверяет каждое ребро, допускает любой порядок равных вершин."""
        for text in ("A:", "A: B C\nB: D\nC: D", "A: B C D\nD: C\nC: B"):
            with self.subTest(graph=text):
                graph = local_graph(text)
                order = load_order(graph)
                self.assertCountEqual(order, graph.keys())
                for parent, children in graph.items():
                    for child in children:
                        self.assertLess(order.index(child), order.index(parent))

    def test_reports_actual_cycle(self):
        """Путь показан по направлению от пакета к его зависимости."""
        with self.assertRaisesRegex(GraphError, "A -> B -> C -> A"):
            load_order(local_graph("A: B\nB: C\nC: A"))
        with self.assertRaisesRegex(GraphError, "A -> A"):
            load_order(local_graph("A: A"))

    def test_order_cli(self):
        """CLI печатает каждую вершину один раз."""
        out = io.StringIO()
        with redirect_stdout(out):
            code = main([str(EXAMPLES / "diamond.yaml"), "--order"])
        self.assertEqual(code, 0)
        self.assertEqual(out.getvalue().splitlines()[1:],
                         ["1. D", "2. B", "3. C", "4. A"])

    def test_cycle_in_order_mode(self):
        """При цикле программа не выдаёт частичный порядок за полный."""
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main(["--order", str(EXAMPLES / "cycle.yaml")])
        self.assertEqual(code, EXIT_DATA_ERROR)
        self.assertEqual(out.getvalue(), "")
        self.assertIn("B -> D -> B", err.getvalue())
