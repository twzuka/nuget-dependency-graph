# NuGet Dependency Graph

Утилита для анализа зависимостей NuGet из командной строки.
Получает манифесты пакетов по HTTP и строит граф обходом в ширину.
Для локального графа сеть не нужна.

```sh
python -m pip install -r requirements.txt
python src/main.py examples/diamond.yaml
python src/main.py config.yaml
python src/main.py config.yaml --direct
python -m unittest discover
```

В `config.yaml` укажите `package`, `version` и URL индекса NuGet V3
в `repository`. По умолчанию в примере выбрана платформа `framework: net8.0`.
Если пропустить `framework`, в граф попадут зависимости всех групп.
Параметры `output_image` и `ascii_tree` задают имя PNG и режим печати дерева.

В режиме `test_mode: true` укажите в `repository` путь к текстовому файлу
относительно YAML. Запись `A: B C` означает, что A зависит от B и C.
Примеры с общей зависимостью и циклом лежат в [examples](examples).
