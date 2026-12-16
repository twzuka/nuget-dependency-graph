# NuGet Dependency Graph

Программа строит граф зависимостей пакета NuGet и сохраняет его в PNG и Mermaid.

## Запуск

Нужен Python 3.10 или новее. Команды для Windows запускайте в PowerShell из папки проекта.

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\run.bat
```

При следующих запусках достаточно `.\run.bat`.
В Linux и macOS используйте `./run.sh` после [установки зависимостей](docs/reference.md#linux-и-macos).

## Настройки

По умолчанию программа строит граф для `Microsoft.Extensions.Logging` версии `8.0.0`.
Чтобы выбрать другой пакет, поменяйте `package` и `version` в [config.yaml](config.yaml).
Результат появится в файлах `graph.png` и `graph.mmd`.

- `.\run.bat --direct` покажет прямые зависимости.
- `.\run.bat --order` покажет порядок загрузки.
- `.\run.bat examples/diamond.yaml` запустит пример без интернета.

Для запуска тестов выполните `.\.venv\Scripts\python.exe -m unittest discover`.

[Примеры графов](examples/README.md) · [Настройки и функции](docs/reference.md)
