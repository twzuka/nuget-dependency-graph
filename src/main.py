"""Точка входа: инструмент визуализации графа зависимостей NuGet."""

import argparse
import sys

if not __package__:
    from pathlib import Path

    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from src.config import ConfigError, load_config
from src.graph import GraphError, build_graph, load_order
from src.nuget import NuGetError, get_dependencies, print_dependencies

DEFAULT_CONFIG = "config.yaml"
EXIT_SUCCESS = 0
EXIT_CONFIG_ERROR = 1
EXIT_DATA_ERROR = 2


def parse_args(argv):
    """Разбирает аргументы командной строки."""
    parser = argparse.ArgumentParser(
        description="Граф зависимостей пакетов NuGet."
    )
    parser.add_argument(
        "config",
        nargs="?",
        default=DEFAULT_CONFIG,
        help=f"путь к YAML-конфигурации (по умолчанию {DEFAULT_CONFIG})",
    )
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument(
        "--order", action="store_true",
        help="показать порядок загрузки от зависимостей к корню",
    )
    modes.add_argument(
        "--direct", action="store_true",
        help="только прямые зависимости NuGet по всем платформам",
    )
    return parser.parse_args(argv)


def report_errors(error):
    """Печатает все ошибки конфигурации в stderr."""
    print("Ошибка конфигурации:", file=sys.stderr)
    for problem in error.problems:
        print(f"  - {problem}", file=sys.stderr)


def run(config, args):
    """Выводит прямые зависимости или список смежности всего графа."""
    if args.direct and not config.test_mode:
        dependencies = get_dependencies(
            config.repository, config.package, config.version
        )
        print_dependencies(config.package, config.version, dependencies)
        return
    graph = build_graph(config)
    if args.order:
        order = load_order(graph)
        print("Порядок загрузки:")
        for index, node in enumerate(order, 1):
            print(f"{index}. {node}")
        return
    for node, children in graph.items():
        print(f"{node}: {', '.join(map(str, children)) or '-'}")
        if args.direct:
            break


def main(argv=None):
    """Запускает приложение и возвращает код завершения."""
    args = parse_args(argv)
    try:
        run(load_config(args.config), args)
    except ConfigError as error:
        report_errors(error)
        return EXIT_CONFIG_ERROR
    except (NuGetError, GraphError) as error:
        print(f"Ошибка получения зависимостей: {error}", file=sys.stderr)
        return EXIT_DATA_ERROR
    return EXIT_SUCCESS


if __name__ == "__main__":
    sys.exit(main())
