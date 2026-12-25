"""docs/REPORT.md: отчёт для презентации. Собирается скриптом после каждого выпуска."""
import collections

from . import base, correct, ru
from .base import PUBLISHED, REJECTED, RUNS, msk, rows
from .misfit import SAY, filled, overturned

STAGES = [
    ("1", "Сбор", "скрипт", "опрашивает источники, собирает факты-кандидаты с числом, местом, временем и ссылкой",
     "источник пропускается, сбой пишется в журнал"),
    ("2", "Производные факты", "скрипт", "считает время до рассвета, прирост дня, полярную ночь, дни без солнца; "
     "сверяет Солнце с `astral`, Луну с `ephem`", "факт не создаётся, причина пишется в журнал"),
    ("3", "Выбор и черновик", "ИИ-писатель", "приносит три пары «там + здесь», пишет слова вокруг подстановок",
     "до трёх заходов, затем пропуск выпуска"),
    ("4", "Проверка фактов и формата", "скрипт", "подставляет числа; проверяет цифры, имена, стоп-слова, длину, повторы",
     "пара бракуется, причина уходит писателю"),
    ("5", "Редактура", "ИИ-редактор", "отдельный вызов: повод, тон, утверждения вне данных; выбирает одну пару или ни одной",
     "новый заход или пропуск"),
    ("6", "Рисунок", "скрипт", "рисует углём, резинкой и мелом по числам выпуска, без генератора картинок", "выходит один текст"),
    ("7", "Публикация", "скрипт", "пересчитывает время на момент отправки, публикует в Telegram, сохраняет ссылку",
     "три повтора с паузой, затем пропуск"),
    ("8", "Пост-модерация", "человек", "читает канал, удаляет фальшивое", "удаление пишется в журнал как брак"),
]

SCHEME = """```mermaid
flowchart TD
    A["Open-Meteo · JPL Horizons · CNEOS · NOAA SWPC · USGS"] --> B["1. Сбор<br/>скрипт"]
    B --> C["2. Производные факты<br/>скрипт, сверка с astral и ephem"]
    C --> D["3. Три пары<br/>ИИ-писатель"]
    D --> E{"4. Цифры, имена, длина, повторы<br/>скрипт"}
    E -- "брак с причиной" --> D
    E --> F{"5. Повод, тон, правда<br/>ИИ-редактор"}
    F -- "брак с причиной" --> D
    F --> P["6. Рисунок по числам выпуска<br/>скрипт"]
    P --> G["7. Публикация<br/>скрипт"]
    G --> H["Telegram @temvremenemm"]
    H --> I["8. Читает, правит, удаляет<br/>человек"]
    D -. "три захода впустую" .-> X["Выпуск пропущен"]
    E -.-> L[("Журнал: data/")]
    F -.-> L
    G -.-> L
    I -.-> L
    X -.-> L
```"""


def table(head, body):
    out = ["| " + " | ".join(head) + " |", "| " + " | ".join("---" for _ in head) + " |"]
    return out + ["| " + " | ".join(str(c) for c in r) + " |" for r in body]


def msk_time(s):
    import datetime as dt

    return f"{msk(dt.datetime.fromisoformat(s)):%d.%m, %H:%M}"


def failures():
    """Настоящие сбои, как они записаны."""
    out = []
    for r in rows(RUNS):
        when = r["slot"].replace("T", " ")
        if r["outcome"] != "published":
            out.append(f"слот {when}: выпуск не вышел, {r.get('reason')}")
        for e in r.get("errors", []):
            out.append(f"слот {when}: {e}")
    lost = collections.Counter()
    for r in rows(RUNS):
        for name, why in ((r.get("sources") or {}).get("failed") or {}).items():
            lost[(name, why)] += 1
    out += [f"источник `{n}` не ответил: {why}, раз: {k}" for (n, why), k in lost.items()]
    for c in rows(correct.DONE):
        out.append(f"слот {c['slot'].replace('T', ' ')}, исправлено после выхода: «{c['was']}» → «{c['now']}». {c['why']}")
    return out


def write(s):
    pub = [r for r in rows(PUBLISHED) if r["rubric"] != "не вышло"]
    rej = [r for r in rows(REJECTED) if r["code"] != "не выбрана"]
    f, m, a, i = s["funnel"], s["model"], s["audience"], s["issues"]
    o = ["# Отчёт «Тем временем»", "",
         f"Собран скриптом {s['updated_msk']} по Москве. Канал: [@temvremenemm](https://t.me/temvremenemm).", "",
         "## Коротко", ""]
    o += table(["Показатель", "Значение"], [
        ["Выпусков вышло", i["published"]],
        ["Из них опубликовал GitHub Actions", i["from_github_actions"]],
        ["Слотов пропущено", i["skipped"]],
        ["Сбоев публикации и запуска", i["failed"]],
        ["Удалено человеком", i["deleted_by_human"]],
        ["Подписчиков", a["members"]],
        ["Просмотров всего, по видимым постам", a["views_total"]],
        ["Просмотров на выпуск", ru.trim(a["views_per_post"], 1) if a["views_per_post"] is not None else "нет данных"],
        ["Расход модели", f"{ru.num(m['usd'], 2)} $, на выпуск {ru.num(m['usd_per_issue'] or 0, 2)} $"],
    ])
    o += ["", "## Схема пайплайна", "", SCHEME, "", "## Этапы и исполнители", ""]
    o += table(["№", "Этап", "Исполнитель", "Что делает", "При сбое"], STAGES)
    o += ["", "## Воронка: от факта до поста", ""]
    o += table(["Шаг", "Сколько"], [
        ["Фактов собрано за все запуски", f"{ru.num(f['facts'])}, в среднем {ru.trim(f['facts_per_issue'], 1)} на выпуск"],
        ["Пар написал ИИ-писатель", f["pairs_written"]],
        ["Забраковал скрипт", f["refused_by_script"]],
        ["Из них по ошибке правила, правило исправлено", f["refused_by_mistake"]],
        ["Забраковал ИИ-редактор", f["refused_by_editor"]],
        ["Годные, но не выбраны", f["passed_but_not_chosen"]],
        ["Удалил человек", f["deleted_by_human"]],
        ["Вышло", f["published"]],
    ])
    o += ["", "Причины отказов:", ""]
    causes = [[SAY.get(k, k), "скрипт", v] for k, v in s["refusals"]["script"].items()]
    causes += [[SAY.get(k, k), "ИИ-редактор", v] for k, v in s["refusals"]["editor"].items()]
    o += table(["Причина", "Кто отказал", "Раз"], sorted(causes, key=lambda x: -x[2])) if causes else ["Отказов пока нет."]
    o += ["", "Рубрики: " + (", ".join(f"{k} — {v}" for k, v in s["rubrics"].items()) or "пока нет") + ". "
          "Типы стыка: " + (", ".join(f"{k} — {v}" for k, v in s["junctions"].items()) or "пока нет") + ".",
          "", "## Источники", ""]
    groups = {}
    for name, v in s["sources"].items():
        g = ("JPL Horizons" if name.startswith("horizons") else "Open-Meteo Marine" if "_sea_" in name
             else "Open-Meteo Forecast" if name.startswith("open_meteo") else "NOAA SWPC" if name.startswith("swpc")
             else "USGS" if name.startswith("usgs") else "JPL CNEOS")
        x = groups.setdefault(g, [0, 0, None])
        x[0] += v["asked"]
        x[1] += v["failed"]
        x[2] = v["last_error"] or x[2]
    what = {
        "Open-Meteo Forecast": ("погода и свет, модель", "https://open-meteo.com/en/docs"),
        "Open-Meteo Marine": ("волна и течение, модель", "https://open-meteo.com/en/docs/marine-weather-api"),
        "JPL Horizons": ("расстояния и ход света, расчёт", "https://ssd-api.jpl.nasa.gov/doc/horizons.html"),
        "JPL CNEOS": ("пролёты астероидов, расчёт", "https://ssd-api.jpl.nasa.gov/doc/cad.html"),
        "NOAA SWPC": ("магнитное поле и солнечный ветер, наблюдения", "https://services.swpc.noaa.gov/json/"),
        "USGS": ("землетрясения, наблюдения", "https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php"),
    }
    o += table(["Источник", "Что берём", "Запросов", "Без ответа", "Последняя ошибка"],
               [[f"[{g}]({what[g][1]})", what[g][0], x[0], x[1], x[2] or "нет"] for g, x in groups.items()])
    o += ["", "Локальный расчёт без сети: `astral` (восход и закат в Москве, допуск 3 минуты), "
          "`ephem` (расстояние до Луны, допуск 0,5 %; границы полярной ночи).", "", "## Вышло", ""]
    for r in pub:
        src = ", ".join(f"[{x['side']}: {x['name']}]({x['link']})" for x in r["sources"])
        there, here = correct.text_of(r)
        o += [f"**{r['n']}.** [{msk_time(r['at'])}]({r['link']}), {r['rubric']}, {r['junction']}  ",
              f"Там. {there}  ", f"Здесь. {here}  ", f"Источники: {src}", ""]
    o += ["## Не вышло", ""]
    shown, kinds = [], set()
    for r in reversed(rej):
        there, here = filled(r)
        if r["code"] in kinds or not there or not here:
            continue
        kinds.add(r["code"])
        shown.append((r, there, here))
    for r, there, here in shown[:6]:
        o += [f"**{SAY.get(r['code'], r['code'])}** ({r['stage']}, слот {r['slot'].replace('T', ' ')})  ",
              f"~~Там. {there}~~  ", f"~~Здесь. {here}~~  ", f"Причина: {r['reason']}"
              + (". Это ошибка самого правила, оно исправлено" if overturned(r) else ""), ""]
    if not shown:
        o += ["Пока пусто.", ""]
    o += [f"Весь брак, {len(rej)} {ru.plural(len(rej), 'запись', 'записи', 'записей')}: "
          "[`data/rejected.jsonl`](../data/rejected.jsonl).", "", "## Сбои", ""]
    o += [f"- {x}" for x in failures()] or ["Сбоев не было."]
    o += ["", "## Ограничения", "", base.read_text("editorial", "limits.md").strip(), "", "## Расход", "",
          f"Вызовов модели: {m['calls']} (писатель {m['writer']}, редактор {m['editor']}). "
          f"Токенов: {ru.num(m['tokens_in'])} на вход, {ru.num(m['tokens_out'])} на выход. "
          f"Эфир: {ru.num(m['usd'], 2)} $, прогоны без публикации: {ru.num(m['usd_dry_runs'], 2)} $. Дневной предел 3 $, "
          "после него выпуски останавливаются.", "", "## Почему эфир идёт одним длинным запуском", "",
          "На новых репозиториях триггер `schedule` опаздывает на часы, поэтому в день запуска на него не полагались. "
          "Один job ждёт слоты и выпускает их по очереди, после каждого слота берёт свежий код и сохраняет журнал. "
          "В начале он ставит в очередь GitHub дублёра: тот же workflow, который стартует сам, "
          "как только первый закончит работу или упадёт. Слот, в котором ничего не вышло, открывается ещё раз "
          "через полчаса на новых данных. Со следующего дня эфир идёт по расписанию, один выпуск в 23:00.", "",
          "Все числа этого отчёта лежат в [`docs/stats.json`](stats.json), снимок на 13:30 — в `docs/stats-frozen.json`."]
    p = base.path("docs", "REPORT.md")
    with open(p, "w", encoding="utf-8") as fh:
        fh.write("\n".join(o) + "\n")
