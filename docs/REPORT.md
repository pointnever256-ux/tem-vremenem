# Отчёт «Тем временем»

Собран скриптом 25.12.2026 14:00 по Москве. Канал: [@temvremenemm](https://t.me/temvremenemm).

## Коротко

| Показатель | Значение |
| --- | --- |
| Выпусков вышло | 12 |
| Из них опубликовал GitHub Actions | 12 |
| Слотов пропущено | 0 |
| Сбоев публикации и запуска | 0 |
| Удалено человеком | 0 |
| Подписчиков | 2 |
| Просмотров всего, по видимым постам | 22 |
| Просмотров на выпуск | 2 |
| Расход модели | 0,70 $, на выпуск 0,06 $ |

## Схема пайплайна

```mermaid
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
```

## Этапы и исполнители

| № | Этап | Исполнитель | Что делает | При сбое |
| --- | --- | --- | --- | --- |
| 1 | Сбор | скрипт | опрашивает источники, собирает факты-кандидаты с числом, местом, временем и ссылкой | источник пропускается, сбой пишется в журнал |
| 2 | Производные факты | скрипт | считает время до рассвета, прирост дня, полярную ночь, дни без солнца; сверяет Солнце с `astral`, Луну с `ephem` | факт не создаётся, причина пишется в журнал |
| 3 | Выбор и черновик | ИИ-писатель | приносит три пары «там + здесь», пишет слова вокруг подстановок | до трёх заходов, затем пропуск выпуска |
| 4 | Проверка фактов и формата | скрипт | подставляет числа; проверяет цифры, имена, стоп-слова, длину, повторы | пара бракуется, причина уходит писателю |
| 5 | Редактура | ИИ-редактор | отдельный вызов: повод, тон, утверждения вне данных; выбирает одну пару или ни одной | новый заход или пропуск |
| 6 | Рисунок | скрипт | рисует углём, резинкой и мелом по числам выпуска, без генератора картинок | выходит один текст |
| 7 | Публикация | скрипт | пересчитывает время на момент отправки, публикует в Telegram, сохраняет ссылку | три повтора с паузой, затем пропуск |
| 8 | Пост-модерация | человек | читает канал, удаляет фальшивое | удаление пишется в журнал как брак |

## Воронка: от факта до поста

| Шаг | Сколько |
| --- | --- |
| Фактов собрано за все запуски | 586, в среднем 53,3 на выпуск |
| Пар написал ИИ-писатель | 33 |
| Забраковал скрипт | 4 |
| Из них по ошибке правила, правило исправлено | 3 |
| Забраковал ИИ-редактор | 13 |
| Годные, но не выбраны | 5 |
| Удалил человек | 0 |
| Вышло | 12 |

Причины отказов:

| Причина | Кто отказал | Раз |
| --- | --- | --- |
| случайная пара | ИИ-редактор | 11 |
| лишнее предложение | скрипт | 4 |
| похоже на недавнее | ИИ-редактор | 2 |

Рубрики: небо — 3, далеко — 3, свет — 3, земля — 1, не вышло — 1, вода — 1. Типы стыка: эхо — 5, контраст — 4, масштаб — 2.

## Источники

| Источник | Что берём | Запросов | Без ответа | Последняя ошибка |
| --- | --- | --- | --- | --- |
| [Open-Meteo Forecast](https://open-meteo.com/en/docs) | погода и свет, модель | 88 | 0 | нет |
| [Open-Meteo Marine](https://open-meteo.com/en/docs/marine-weather-api) | волна и течение, модель | 44 | 0 | нет |
| [JPL Horizons](https://ssd-api.jpl.nasa.gov/doc/horizons.html) | расстояния и ход света, расчёт | 142 | 0 | нет |
| [NOAA SWPC](https://services.swpc.noaa.gov/json/) | магнитное поле и солнечный ветер, наблюдения | 22 | 0 | нет |
| [USGS](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php) | землетрясения, наблюдения | 11 | 0 | нет |
| [JPL CNEOS](https://ssd-api.jpl.nasa.gov/doc/cad.html) | пролёты астероидов, расчёт | 11 | 0 | нет |

Локальный расчёт без сети: `astral` (восход и закат в Москве, допуск 3 минуты), `ephem` (расстояние до Луны, допуск 0,5 %; границы полярной ночи).

## Вышло

**1.** [25.12, 03:00](https://t.me/temvremenemm/4), небо, эхо  
Там. Вчера Луна была в 356 648 км от Земли. Ближе она подойдёт 26 ноября 2034 года.  
Здесь. Луна над горизонтом, облачность 100 %, её не видно.  
Источники: [там: JPL Horizons, расчёт ephem](https://ssd.jpl.nasa.gov/api/horizons.api?format=text&COMMAND=%27301%27&OBJ_DATA=%27NO%27&MAKE_EPHEM=%27YES%27&EPHEM_TYPE=%27OBSERVER%27&CENTER=%27500%40399%27&START_TIME=%272026-12-24%2008:00%27&STOP_TIME=%272026-12-24%2009:00%27&STEP_SIZE=%2710%20m%27&QUANTITIES=%2720%27&RANGE_UNITS=%27KM%27), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall&daily=sunrise,sunset,daylight_duration&timezone=Europe/Moscow&past_days=1&forecast_days=2&wind_speed_unit=ms)

**2.** [25.12, 04:00](https://t.me/temvremenemm/5), далеко, эхо  
Там. Последний сигнал от «Пионера-10» пришёл 23 января 2003 года. Сейчас до него 21,17 млрд км.  
Здесь. Солнца не видно 8 дней.  
Источники: [там: JPL Horizons, NASA](https://ssd.jpl.nasa.gov/api/horizons.api?format=text&COMMAND=%27-23%27&OBJ_DATA=%27NO%27&MAKE_EPHEM=%27YES%27&EPHEM_TYPE=%27OBSERVER%27&CENTER=%27500%40399%27&START_TIME=%272026-12-24%2000:56%27&STOP_TIME=%272026-12-25%2000:56%27&STEP_SIZE=%274%20h%27&QUANTITIES=%2720,21%27&RANGE_UNITS=%27KM%27), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall,precipitation,weather_code&hourly=temperature_2m,snowfall,snow_depth,cloud_cover,visibility&daily=sunrise,sunset,daylight_duration,sunshine_duration&timezone=Europe/Moscow&past_days=31&forecast_days=2&wind_speed_unit=ms)

**3.** [25.12, 05:00](https://t.me/temvremenemm/6), свет, эхо  
Там. Северный полюс. Солнце село 25 сентября. До рассвета 83 дня.  
Здесь. До рассвета 3 часа 59 минут.  
Источники: [там: JPL Horizons, расчёт ephem](https://ssd.jpl.nasa.gov/api/horizons.api?format=text&COMMAND=%2710%27&OBJ_DATA=%27NO%27&MAKE_EPHEM=%27YES%27&EPHEM_TYPE=%27OBSERVER%27&CENTER=%27coord%40399%27&COORD_TYPE=%27GEODETIC%27&SITE_COORD=%270,90,0%27&START_TIME=%272027-03-16%27&STOP_TIME=%272027-03-20%27&QUANTITIES=%274%27&STEP_SIZE=%273%20h%27&APPARENT=%27REFRACTED%27), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall&daily=sunrise,sunset,daylight_duration&timezone=Europe/Moscow&past_days=1&forecast_days=2&wind_speed_unit=ms)

**4.** [25.12, 06:00](https://t.me/temvremenemm/7), далеко, масштаб  
Там. Комета Галлея в 5,12 млрд км от Земли. Она летит обратно и будет у Солнца 28 июля 2061 года.  
Здесь. День длиннее вчерашнего на 23 секунды.  
Источники: [там: JPL Horizons](https://ssd.jpl.nasa.gov/api/horizons.api?format=text&COMMAND=%27DES%3D1P%3BCAP%3BNOFRAG%27&OBJ_DATA=%27NO%27&MAKE_EPHEM=%27YES%27&EPHEM_TYPE=%27OBSERVER%27&CENTER=%27500%40399%27&START_TIME=%272026-12-24%2002:56%27&STOP_TIME=%272026-12-25%2002:56%27&STEP_SIZE=%274%20h%27&QUANTITIES=%2720,21%27&RANGE_UNITS=%27KM%27), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall&daily=sunrise,sunset,daylight_duration&timezone=Europe/Moscow&past_days=1&forecast_days=2&wind_speed_unit=ms)

**5.** [25.12, 07:00](https://t.me/temvremenemm/8), свет, контраст  
Там. Лонгйир. Солнца нет 60 дней. Взойдёт 16 февраля.  
Здесь. В полдень солнце поднимется над горизонтом на 11 градусов.  
Источники: [там: JPL Horizons, Open-Meteo, расчёт ephem](https://ssd.jpl.nasa.gov/api/horizons.api?format=text&COMMAND=%2710%27&OBJ_DATA=%27NO%27&MAKE_EPHEM=%27YES%27&EPHEM_TYPE=%27OBSERVER%27&CENTER=%27coord%40399%27&COORD_TYPE=%27GEODETIC%27&SITE_COORD=%2715.65,78.22,0%27&START_TIME=%272027-02-14%27&STOP_TIME=%272027-02-18%27&QUANTITIES=%274%27&STEP_SIZE=%271%20m%20GEO%27&R_T_S_ONLY=%27YES%27), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall&daily=sunrise,sunset,daylight_duration&timezone=Europe/Moscow&past_days=1&forecast_days=2&wind_speed_unit=ms)

**6.** [25.12, 08:00](https://t.me/temvremenemm/9), земля, контраст  
Там. Пустыня Атакама, Чили. Дождя нет 55 дней.  
Здесь. Снег идёт 5 часов.  
Источники: [там: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=-24.5&longitude=-69.25&daily=precipitation_sum&timezone=auto&past_days=92&forecast_days=1), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall,precipitation,weather_code&hourly=temperature_2m,snowfall,snow_depth,cloud_cover,visibility&daily=sunrise,sunset,daylight_duration,sunshine_duration&timezone=Europe/Moscow&past_days=31&forecast_days=2&wind_speed_unit=ms)

**7.** [25.12, 09:00](https://t.me/temvremenemm/10), небо, эхо  
Там. Вчера с 15:00 до 00:00 над Землёй шла магнитная буря. Индекс доходил до 5,7 из 9.  
Здесь. Сплошные облака, без просвета 52 часа.  
Источники: [там: NOAA SWPC](https://services.swpc.noaa.gov/products/noaa-planetary-k-index.json), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall,precipitation,weather_code&hourly=temperature_2m,snowfall,snow_depth,cloud_cover,visibility&daily=sunrise,sunset,daylight_duration,sunshine_duration&timezone=Europe/Moscow&past_days=31&forecast_days=2&wind_speed_unit=ms)

**8.** [25.12, 10:00](https://t.me/temvremenemm/11), свет, контраст  
Там. Станция Восток, Антарктида. Солнце не заходит 66 дней. Сядет 21 февраля.  
Здесь. С начала декабря солнце светило 3 часа.  
Источники: [там: JPL Horizons, Open-Meteo, расчёт ephem](https://ssd.jpl.nasa.gov/api/horizons.api?format=text&COMMAND=%2710%27&OBJ_DATA=%27NO%27&MAKE_EPHEM=%27YES%27&EPHEM_TYPE=%27OBSERVER%27&CENTER=%27coord%40399%27&COORD_TYPE=%27GEODETIC%27&SITE_COORD=%27106.84,-78.46,0%27&START_TIME=%272027-02-19%27&STOP_TIME=%272027-02-23%27&QUANTITIES=%274%27&STEP_SIZE=%271%20m%20GEO%27&R_T_S_ONLY=%27YES%27), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall,precipitation,weather_code&hourly=temperature_2m,snowfall,snow_depth,cloud_cover,visibility&daily=sunrise,sunset,daylight_duration,sunshine_duration&timezone=Europe/Moscow&past_days=31&forecast_days=2&wind_speed_unit=ms)

**9.** [25.12, 11:00](https://t.me/temvremenemm/12), далеко, эхо  
Там. Свет от Плутона идёт сюда 5 часов 4 минуты.  
Здесь. До заката 5 часов.  
Источники: [там: JPL Horizons](https://ssd.jpl.nasa.gov/api/horizons.api?format=text&COMMAND=%27999%27&OBJ_DATA=%27NO%27&MAKE_EPHEM=%27YES%27&EPHEM_TYPE=%27OBSERVER%27&CENTER=%27500%40399%27&START_TIME=%272026-12-24%2007:56%27&STOP_TIME=%272026-12-25%2007:56%27&STEP_SIZE=%274%20h%27&QUANTITIES=%2720,21%27&RANGE_UNITS=%27KM%27), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall&daily=sunrise,sunset,daylight_duration&timezone=Europe/Moscow&past_days=1&forecast_days=2&wind_speed_unit=ms)

**10.** [25.12, 12:00](https://t.me/temvremenemm/13), небо, масштаб  
Там. Вчера Луна была в 356 648 км от Земли. Ближе она подойдёт 26 ноября 2034 года.  
Здесь. Снега на земле 6 см.  
Источники: [там: JPL Horizons, расчёт ephem](https://ssd.jpl.nasa.gov/api/horizons.api?format=text&COMMAND=%27301%27&OBJ_DATA=%27NO%27&MAKE_EPHEM=%27YES%27&EPHEM_TYPE=%27OBSERVER%27&CENTER=%27500%40399%27&START_TIME=%272026-12-24%2008:03%27&STOP_TIME=%272026-12-24%2009:03%27&STEP_SIZE=%272%20m%27&QUANTITIES=%2720,21%27&RANGE_UNITS=%27KM%27), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall,precipitation,weather_code&hourly=temperature_2m,snowfall,snow_depth,cloud_cover,visibility&daily=sunrise,sunset,daylight_duration,sunshine_duration&timezone=Europe/Moscow&past_days=31&forecast_days=2&wind_speed_unit=ms)

**12.** [25.12, 14:00](https://t.me/temvremenemm/15), вода, контраст  
Там. Точка Немо, Тихий океан. Волна 4,1 м. До ближайшей суши ей идти 5 дней.  
Здесь. Ветер 2 м/с.  
Источники: [там: Open-Meteo Marine](https://marine-api.open-meteo.com/v1/marine?latitude=-48.88&longitude=-123.39&current=wave_height,wave_period,sea_surface_temperature,ocean_current_velocity), [здесь: Open-Meteo](https://api.open-meteo.com/v1/forecast?latitude=55.7558&longitude=37.6173&current=temperature_2m,wind_speed_10m,cloud_cover,snowfall&daily=sunrise,sunset,daylight_duration&timezone=Europe/Moscow&past_days=1&forecast_days=2&wind_speed_unit=ms)

## Не вышло

**похоже на недавнее** (редактор, слот 2026-12-25 14:00)  
~~Там. Южный полюс. Солнце взошло 20 сентября и сядет 23 марта.~~  
~~Здесь. День стал длиннее вчерашнего на 23 секунды.~~  
Причина: Недавно уже было: Антарктида, незаходящее солнце и дата заката на станции Восток.

**случайная пара** (редактор, слот 2026-12-25 14:00)  
~~Там. К югу от островов Фиджи вчера в 15:47 было землетрясение на глубине 531 км. Сообщений от очевидцев нет.~~  
~~Здесь. Температура опустилась ниже нуля вчера в 18:00.~~  
Причина: Землетрясение у Фиджи и мороз в Москве ничем не связаны, между строками ничего не происходит.

**лишнее предложение** (скрипт, слот 2026-12-25 09:00)  
~~Там. Сигнал к «Вояджеру-1», если отправить его сейчас, придёт 26 декабря в 08:59.~~  
~~Здесь. Сейчас восход, 08:59. Солнца не видно.~~  
Причина: в строке «здесь» больше одного предложения

Весь брак, 17 записей: [`data/rejected.jsonl`](../data/rejected.jsonl).

## Сбои

- слот 2026-12-25 03:00, исправлено после выхода: «356 650 км» → «356 648 км». Перигей посчитала локальная библиотека ephem, а в источнике по ссылке, JPL Horizons, на два километра меньше. Число в посте должно совпадать с источником. Теперь перигей берётся из Horizons, а ephem только сверяет.
- слот 2026-12-25 09:00, исправлено после выхода: «с 21:00 до 00:00 над Землёй шла магнитная буря. Индекс 5,7 из 9.» → «с 15:00 до 00:00 над Землёй шла магнитная буря. Индекс доходил до 5,7 из 9.». Скрипт назвал часы самого сильного отрезка, а буря началась раньше: по шкале NOAA она шла с 15:00 до 00:00 по Москве. Теперь скрипт считает бурю целиком, от первого отрезка до последнего.

## Ограничения

- **Один день не доказывает устойчивость.** Пайплайн проверен днём запуска. Как он ведёт себя неделями, пока неизвестно; журнал каждого запуска открыт, проверить можно будет по нему.
- **Погода здесь и там — это модель, а не прибор.** Open-Meteo отдаёт расчёт погодных моделей для точки. «Солнца не видно 8 дней» значит, что модель не нашла прямого солнца, а не что кто-то смотрел в окно.
- **Расчёт — не наблюдение.** Расстояния до аппаратов, планет и астероидов посчитаны по орбитам JPL. Дата последнего сигнала «Пионера-10», расстояние от точки Немо до суши и дата возвращения кометы Галлея — постоянные факты из источников NASA и NOAA, они вписаны в код вручную со ссылкой.
- **Путь волны посчитан для тихой воды.** «Волне идти туда 5 дней» — это расстояние до суши, делённое на скорость, с которой волна такого периода уносит энергию на глубине (g·T/4π). Ветер и течения не учтены.
- **Вкус у ИИ-редактора свой.** Скрипт ловит цифры, имена и длину надёжно. Случайную пару или холодную строку ловит вторая модель, и она может ошибиться в обе стороны. Последнее слово у человека, но уже после публикации.
- **Человек читает после, а не до.** Ошибка смысла может провисеть в канале, пока её не удалят. Для этого формата риск принят: в выпусках нет людей, политики и событий с жертвами.
- **Аудитории пока почти нет.** Просмотры и подписчики показаны как есть, выводов о спросе из них сделать нельзя. Портрет читателя — гипотеза, исследования не было.
- **В день запуска частота выше штатной.** Выпуски выходят раз в час, чтобы обкатать пайплайн. Штатный ритм — один выпуск в сутки.
- **Зависимость от бесплатных API и одного ключа.** Источник, который не ответил, выпадает из выпуска. Если перестанет работать ключ Claude, выпуски остановятся целиком. Первый ключ создан на два дня: без замены эфир прекратится около 27.12.2026.
- **Триггер `schedule` на новых репозиториях срабатывает редко:** за первые восемь часов один раз вместо шестнадцати. Поэтому запуск, пришедший после 17:40, ждёт слот 23:00, а опоздать можно до 02:00. Если за это время GitHub не разбудит канал ни разу, выпуска не будет. Выпуск «в 23:00» может выйти и позже. Время в посте всегда настоящее.
- **«Здесь» — только Москва.** У канала одно окно. Для другого города меняется файл `config/here.yaml`.

## Расход

Вызовов модели: 22 (писатель 11, редактор 11). Токенов: 145 582 на вход, 41 355 на выход. Эфир: 0,70 $, прогоны без публикации: 0,24 $. Дневной предел 3 $, после него выпуски останавливаются.

## Почему эфир идёт одним длинным запуском

На новых репозиториях триггер `schedule` опаздывает на часы, поэтому в день запуска на него не полагались. Один job ждёт слоты и выпускает их по очереди, после каждого слота берёт свежий код и сохраняет журнал. В начале он ставит в очередь GitHub дублёра: тот же workflow, который стартует сам, как только первый закончит работу или упадёт. Слот, в котором ничего не вышло, открывается ещё раз через полчаса на новых данных. Со следующего дня эфир идёт по расписанию, один выпуск в 23:00.

Все числа этого отчёта лежат в [`docs/stats.json`](stats.json), снимок на 13:30 — в `docs/stats-frozen.json`.
