"""Проверки файлов, терминального вывода и диагностики экспорта."""

import io
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import yaml
from PIL import Image

from src.graph import Package
from src.main import EXIT_CONFIG_ERROR, EXIT_OUTPUT_ERROR, main
from src.output import ascii_tree, mermaid
from tests.test_graph import local_graph


class FormatTest(unittest.TestCase):
    """Разные представления одного набора зависимостей."""

    def test_shared_and_cycle(self):
        """Повторная ссылка и ссылка на предка получают разные пометки."""
        graph = local_graph("A: B C\nB: D\nC: D\nD: B")
        self.assertEqual(list(ascii_tree(graph)), [
            "A",
            "|-- B",
            "|   \\-- D",
            "|       \\-- B [cycle]",
            "\\-- C",
            "    \\-- D [shared]",
        ])

    def test_leaf(self):
        """Одиночный пакет виден и в дереве, и в Mermaid."""
        graph = local_graph("A:")
        self.assertEqual(list(ascii_tree(graph)), ["A"])
        self.assertIn('n0["A"]', mermaid(graph))
        self.assertNotIn("-->", mermaid(graph))

    def test_distinct_versions(self):
        """Одинаковые имена с разными версиями имеют разные идентификаторы."""
        first = Package("Some.Package", "1.2.0")
        second = Package("Some.Package", "2.0.0-beta")
        text = mermaid({first: (second,), second: ()})
        self.assertIn('n0["Some.Package 1.2.0"]', text)
        self.assertIn('n1["Some.Package 2.0.0-beta"]', text)
        self.assertIn("n0 --> n1", text)

    def test_deep_tree(self):
        """Вывод глубокой цепочки не зависит от стека интерпретатора."""
        nodes = [Package(str(i)) for i in range(1500)]
        graph = {n: (m,) for n, m in zip(nodes, nodes[1:])}
        graph[nodes[-1]] = ()
        self.assertEqual(sum(1 for _ in ascii_tree(graph)), len(nodes))


class ExportTest(unittest.TestCase):
    """Запуск через CLI во временном каталоге без сети."""

    def setUp(self):
        """Готовит пути с пробелом и неанглийскими символами."""
        temp = TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)
        self.repo = self.folder / "local.txt"
        self.repo.write_text("A: B C\nB: D\nC: D\nD: B", encoding="utf-8")
        self.config = self.folder / "config.yaml"
        self.png = self.folder / "мой граф.png"
        self.mmd = self.png.with_suffix(".mmd")

    def invoke(self, *args, tree=True):
        """Собирает вывод и код завершения без запуска подпроцесса."""
        data = dict(package="A", version="1.0", test_mode=True,
                    repository=self.repo.name, output_image=str(self.png),
                    ascii_tree=tree)
        self.config.write_text(yaml.safe_dump(data), encoding="utf-8")
        out, err = io.StringIO(), io.StringIO()
        with redirect_stdout(out), redirect_stderr(err):
            code = main([str(self.config), *args])
        return code, out.getvalue(), err.getvalue()

    def test_png_and_mermaid(self):
        """Цикл остаётся в тексте, изображение читается декодером PNG."""
        code, out, err = self.invoke()
        self.assertEqual((code, err), (0, ""))
        self.assertIn("[cycle]", out)
        source = self.mmd.read_text(encoding="utf-8")
        self.assertEqual(source.count("-->"), 5)
        self.assertIn("n3 --> n1", source)
        with Image.open(self.png) as image:
            self.assertEqual(image.format, "PNG")
            image.load()
            self.assertTrue(any(a != b for a, b in image.getextrema()))

    def test_tree_disabled_and_self_loop(self):
        """Флаг ascii_tree выключает только дерево, оба файла остаются."""
        self.repo.write_text("A: A", encoding="utf-8")
        code, out, err = self.invoke(tree=False)
        self.assertEqual((code, err), (0, ""))
        self.assertNotIn("[cycle]", out)
        self.assertIn("n0 --> n0", self.mmd.read_text(encoding="utf-8"))
        self.assertTrue(self.png.is_file())

    def test_query_modes_do_not_write_files(self):
        """Просмотр порядка и прямых связей не меняет файл графа."""
        self.repo.write_text("A: B", encoding="utf-8")
        for flag in ("--direct", "--order"):
            with self.subTest(flag=flag):
                self.assertEqual(self.invoke(flag)[0], 0)
                self.assertFalse(self.png.exists())
                self.assertFalse(self.mmd.exists())

    def test_prevent_overwriting_source(self):
        """Файл с локальным графом не может быть результатом экспорта."""
        self.repo = self.mmd
        self.repo.write_text("A:", encoding="utf-8")
        self.assertEqual(self.invoke()[0], EXIT_CONFIG_ERROR)
        self.assertEqual(self.repo.read_text(encoding="utf-8"), "A:")

    def test_failed_render_keeps_previous_files(self):
        """Сбой рендера не оставляет частичный PNG или новый исходник."""
        self.png.write_bytes(b"old")
        self.mmd.write_text("old", encoding="utf-8")
        with patch("src.output.render_png", side_effect=OSError("disk")):
            code, out, err = self.invoke()
        self.assertEqual(code, EXIT_OUTPUT_ERROR)
        self.assertEqual(out, "")
        self.assertIn("disk", err)
        self.assertEqual(self.png.read_bytes(), b"old")
        self.assertEqual(self.mmd.read_text(encoding="utf-8"), "old")
        self.assertCountEqual(self.folder.iterdir(), [
            self.png, self.mmd, self.repo, self.config,
        ])
