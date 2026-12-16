# Примеры графов NuGet

Запускайте команды из корня репозитория. В Windows вместо `./run.sh` используйте `.\run.bat`.

| Конфигурация | Корневой пакет | Узлов | Связей | Результат |
|---|---|---:|---:|---|
| [config.yaml](../config.yaml) | Microsoft.Extensions.Logging 8.0.0 | 6 | 7 | `graph.png` и `graph.mmd` |
| [serilog.yaml](serilog.yaml) | Serilog.Sinks.Console 6.0.0 | 2 | 1 | `serilog.png` и `serilog.mmd` |
| [json.yaml](json.yaml) | Microsoft.Extensions.Configuration.Json 8.0.0 | 10 | 18 | `json.png` и `json.mmd` |

Все три конфигурации используют `net8.0`. Число узлов включает корневой пакет.

## Microsoft.Extensions.Logging

Команда `./run.sh` читает `config.yaml`. Здесь три пакета зависят от
`Microsoft.Extensions.DependencyInjection.Abstractions`.

```mermaid
flowchart TD
    n0["Microsoft.Extensions.Logging 8.0.0"]
    n1["Microsoft.Extensions.DependencyInjection 8.0.0"]
    n2["Microsoft.Extensions.Logging.Abstractions 8.0.0"]
    n3["Microsoft.Extensions.Options 8.0.0"]
    n4["Microsoft.Extensions.DependencyInjection.Abstractions 8.0.0"]
    n5["Microsoft.Extensions.Primitives 8.0.0"]
    n0 --> n1
    n0 --> n2
    n0 --> n3
    n1 --> n4
    n2 --> n4
    n3 --> n4
    n3 --> n5
    style n0 fill:#12466b,stroke:#12466b,color:#fff
```

## Одна прямая зависимость

```sh
./run.sh examples/serilog.yaml
./run.sh examples/serilog.yaml --order
```

У `Serilog.Sinks.Console 6.0.0` одна зависимость. У самого `Serilog 4.0.0`
для выбранной платформы нет дочерних пакетов.

```mermaid
flowchart TD
    n0["Serilog.Sinks.Console 6.0.0"]
    n1["Serilog 4.0.0"]
    n0 --> n1
    style n0 fill:#12466b,stroke:#12466b,color:#fff
```

При запросе порядка загрузки стрелка читается в обратном направлении.

```text
Порядок загрузки:
1. Serilog 4.0.0
2. Serilog.Sinks.Console 6.0.0
```

## Несколько путей к одному пакету

```sh
./run.sh examples/json.yaml
```

К `Microsoft.Extensions.Primitives` ведут пять стрелок. В терминале первая встреча пакета
раскрывает его ветвь, а повторные ссылки отмечены `[shared]`.

```mermaid
flowchart TD
    n0["Microsoft.Extensions.Configuration.Json 8.0.0"]
    n1["Microsoft.Extensions.Configuration.Abstractions 8.0.0"]
    n2["Microsoft.Extensions.Configuration.FileExtensions 8.0.0"]
    n3["Microsoft.Extensions.Configuration 8.0.0"]
    n4["Microsoft.Extensions.FileProviders.Abstractions 8.0.0"]
    n5["System.Text.Json 8.0.0"]
    n6["Microsoft.Extensions.Primitives 8.0.0"]
    n7["Microsoft.Extensions.FileProviders.Physical 8.0.0"]
    n8["System.Text.Encodings.Web 8.0.0"]
    n9["Microsoft.Extensions.FileSystemGlobbing 8.0.0"]
    n0 --> n1
    n0 --> n2
    n0 --> n3
    n0 --> n4
    n0 --> n5
    n1 --> n6
    n2 --> n1
    n2 --> n3
    n2 --> n4
    n2 --> n7
    n2 --> n6
    n3 --> n1
    n3 --> n6
    n4 --> n6
    n5 --> n8
    n7 --> n4
    n7 --> n9
    n7 --> n6
    style n0 fill:#12466b,stroke:#12466b,color:#fff
```

## Сравнение с .NET CLI

Для проверки использовался .NET SDK 8.0.428. Каждый пример восстанавливался в отдельном проекте
с одной ссылкой на корневой пакет. Версии и связи из раздела `targets.net8.0` файла
`obj/project.assets.json` совпали с графами во всех трёх примерах.

Чтобы повторить проверку, создайте временный проект вне репозитория.

```sh
dotnet new classlib -n Probe -f net8.0 --no-restore
cd Probe
dotnet add package Microsoft.Extensions.Logging --version 8.0.0 --no-restore
dotnet restore --verbosity normal
dotnet list package --include-transitive
dotnet nuget why Probe.csproj Microsoft.Extensions.DependencyInjection.Abstractions
```

`dotnet list package --include-transitive` перечисляет один прямой пакет проекта и пять
транзитивных. Корень графа — сам `Microsoft.Extensions.Logging`, поэтому его три непосредственные
зависимости уже считаются транзитивными относительно проекта `Probe`.

`dotnet nuget why` показывает только пути к выбранной библиотеке. Для
`Microsoft.Extensions.DependencyInjection.Abstractions` они проходят через
`Microsoft.Extensions.DependencyInjection`, `Microsoft.Extensions.Logging.Abstractions`
и `Microsoft.Extensions.Options`. На [полной диаграмме](#microsoftextensionslogging) также видна ветвь
`Microsoft.Extensions.Primitives`, которая не ведёт к запрошенной библиотеке.

Для оставшихся примеров замените пакет и версию в `dotnet add package`.
В `dotnet nuget why` укажите `Serilog` для `Serilog.Sinks.Console` или
`Microsoft.Extensions.Primitives` для `Microsoft.Extensions.Configuration.Json`.

### Почему журнал установки отличается от порядка загрузки

При проверке с пустым кэшем для пакетов Serilog в журнале `dotnet restore` сначала появилась
строка `Installed Serilog.Sinks.Console 6.0.0`, затем `Installed Serilog 4.0.0`.
Порядок этих сообщений зависит от загрузки и содержимого кэша. При повторном запуске они могут
вообще отсутствовать. Команда `--order` вычисляет порядок по рёбрам графа. Она всегда ставит
`Serilog` перед использующим его пакетом `Serilog.Sinks.Console`.

Справка по [правилам выбора версий NuGet](https://learn.microsoft.com/nuget/concepts/dependency-resolution)
и [команде dotnet nuget why](https://learn.microsoft.com/dotnet/core/tools/dotnet-nuget-why).
