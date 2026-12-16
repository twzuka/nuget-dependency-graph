"""Проверки интервалов NuGet и выбора группы платформы."""

import unittest

from src.nuget import NuGetError, parse_dependencies
from src.versions import select_version
from tests.test_nuget import make_manifest


class RangeTest(unittest.TestCase):
    """Сравнение по числам, границам и предварительным версиям."""

    def test_ranges(self):
        """Выбор минимальной разрешённой версии без лексической сортировки."""
        versions = ["1.10", "1.2", "1.0-rc.10", "1.0-rc.2", "1.0"]
        cases = {
            "": "1.0.0",
            "(,1.2)": "1.0.0",
            "[1.10]": "1.10.0",
            "1.1": "1.2.0",
            "(1.0, 1.2]": "1.2.0",
            "[1.0-rc.1,1.0)": "1.0.0-rc.2",
            "(1.0-rc.2,)": "1.0.0-rc.10",
        }
        for constraint, version in cases.items():
            with self.subTest(constraint=constraint):
                self.assertEqual(select_version(versions, constraint), version)

    def test_bad_constraints(self):
        """Ошибочные или невыполнимые ограничения дают сообщение об ошибке."""
        for constraint in ("[1.0", "abc", "(1.0)", "[2.0,)", "(,1.0)"):
            with self.subTest(value=constraint), self.assertRaises(ValueError):
                select_version(["1.0"], constraint)


class FrameworkTest(unittest.TestCase):
    """Отбор зависимости для выбранной платформы."""

    data = make_manifest(
        '<dependencies><group targetFramework=".NETStandard2.0">'
        '<dependency id="Common" /></group><group targetFramework="net6.0">'
        '<dependency id="Modern" /></group><group targetFramework="net8.0" />'
        '</dependencies>'
    )

    def test_exact_empty_group(self):
        """Пустая точная группа важнее непустых запасных."""
        self.assertEqual(parse_dependencies(self.data, "A", "1.0", "net8.0"),
                         [])

    def test_fallback(self):
        """Для современной .NET выбирается ближайшая подходящая группа."""
        for target, package in [("net7.0", "Modern"), ("net5.0", "Common")]:
            deps = parse_dependencies(self.data, "A", "1.0", target)
            self.assertEqual([d.package for d in deps], [package])

    def test_incompatible(self):
        """Несовместимость групп видна вызывающей стороне."""
        with self.assertRaises(NuGetError):
            parse_dependencies(self.data, "A", "1.0", "net40")
