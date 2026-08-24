# Контекст проекта для ИИ

Дата составления: 2026-08-24  
Корень проекта: `C:\Users\Kets3ro\OneDrive\Desktop\scanner_arbitrage_new`

Этот файл предназначен для передачи другому ИИ перед составлением ТЗ или изменением проекта. Описывает состояние репозитория **as-is** на дату составления. Если фактический код противоречит старому `README.md` или `structure.md`, приоритет имеет фактический код.

## 1. Назначение проекта

Проект — синхронный многопоточный Python-сканер криптовалютных арбитражных возможностей между спотовыми и perpetual/futures-рынками разных бирж.

Сканер:

1. Загружает топ-уровень bid/ask и размеры заявок по активным биржам.
2. Приводит символы разных API к единому внутреннему формату, обычно `BTCUSDT`.
3. Сравнивает цены покупки (`ask`) и продажи (`bid`).
4. Ищет три вида возможностей:
   - Futures-Futures между разными биржами;
   - Spot-Perp внутри одной биржи;
   - Cross Spot-Perp между разными биржами.
5. Фильтрует результаты по порогу, максимальному спреду и видимости бирж.
6. Печатает лучшие возможности с торговыми ссылками и ссылкой TradingView.

Это исследовательский/мониторинговый сканер, а не торговый бот: в коде нет размещения ордеров, управления позициями, балансов, ключей API или исполнения сделок.

## 2. Технологический стек и запуск

- Python 3.x.
- HTTP: `requests>=2.31.0`.
- Параллельная загрузка: `concurrent.futures.ThreadPoolExecutor`.
- Синхронизация лимитов запросов: `threading.Lock` внутри `RateLimiter`.
- Запуск из корня:

```powershell
python -m pip install -r requirements.txt
python main.py
```

`main.py` только импортирует `main` из `scanner.py` и запускает его.

## 3. Структура проекта

```text
scanner_arbitrage_new/
├── main.py                 # Точка входа
├── scanner.py              # Оркестрация загрузки, поиска и печати
├── config.py               # Пороговые значения, активные биржи и флаги
├── rate_limiter.py         # Потокобезопасный межзапросный лимитер
├── requirements.txt        # requests>=2.31.0
├── structure.md            # Архитектурное описание; частично устарело
├── README.md               # Сейчас пустой
├── core/
│   ├── exchange.py         # Абстрактный контракт адаптера
│   ├── registry.py         # Импорт и создание всех адаптеров
│   ├── loader.py           # Многопоточная загрузка markets
│   ├── spreads.py          # Расчёт и генерация возможностей
│   └── __init__.py
├── exchanges/cex/          # Адаптеры централизованных бирж
└── exchanges/dex/          # Адаптеры децентрализованных бирж
```

## 4. Текущая конфигурация (`config.py`)

```python
MARKET_FUTURES = "F"
MARKET_SPOT = "S"
THRESHOLD = 0.1       # спред должен быть строго больше этого значения
MAX_SPREAD = 5        # спред должен быть меньше либо равен этому значению
TOP_N = 7
```

Формат `ENABLED_EXCHANGES` — **словарь** `{имя: 0/1}`. Это важный контракт: `loader.py` вызывает `ENABLED_EXCHANGES.get(exchange.name, True)`. Сейчас включены только:

- `Binance: 1`
- `Bybit: 1`

Остальные зарегистрированные биржи имеют значение `0`: `OKX`, `MEXC`, `Bitget`, `KuCoin`, `HTX`, `Bitfinex`, `WooX`, `CoinEx`, `Deepcoin`, `Hyperliquid`, `dYdX`, `Aster`, `Paradex`, `GMX`, `Aevo`, `ApeX`.

Флаги вывода сейчас все включены:

```python
SHOW_FUTURES_FUTURES = True
SHOW_INTERNAL_SPOT_PERP = True
SHOW_CROSS_SPOT_PERP = True
```

`VIEW_RESULTS` — отдельный словарь видимости результатов. Возможность показывается, если видима **хотя бы одна** из двух бирж в её плечах:

```python
return bool(VIEW_RESULTS.get(buy_name, 0)) or bool(VIEW_RESULTS.get(sell_name, 0))
```

При добавлении новой биржи нужно согласованно обновлять `ENABLED_EXCHANGES` и `VIEW_RESULTS`. Не следует заменять словарь на список без изменения загрузчика.

## 5. Контракт адаптера (`core/exchange.py`)

Каждый адаптер наследуется от `Exchange`, задаёт строковое имя `name` и реализует:

```python
get_orderbooks() -> dict       # perpetual/futures
get_spot_orderbooks() -> dict  # spot или {}
get_instruments() -> dict      # метаданные инструментов
futures_link(symbol) -> str
spot_link(symbol) -> str
tradingview_symbol(symbol, is_spot=False) -> str
```

Фактический формат котировки:

```python
{
    "BTCUSDT": {
        "bid": float,
        "ask": float,
        "bid_size": float,
        "ask_size": float,
    }
}
```

Внутри `spreads.py` ожидаются положительные числовые `bid` и `ask`. Все адаптеры должны возвращать одинаковый нормализованный ключ символа, иначе пересечение рынков не найдёт пару.

Метод `get_instruments()` используется адаптерами по-разному: для фильтрации разрешённых символов, кеширования raw-символов и построения корректных web-ссылок. Не удалять его и не считать лишним.

## 6. Поток выполнения

### Загрузка (`core/loader.py`)

`load_markets()` проходит по объектам из `core.registry.EXCHANGES`. Для каждой включённой биржи создаёт три задачи:

- `get_orderbooks` → ключ `"futures"`;
- `get_spot_orderbooks` → ключ `"spot"`;
- `get_instruments` → ключ `"instruments"`.

Задачи выполняются через `ThreadPoolExecutor(max_workers=len(tasks))`. Обёртка `safe_fetch()` ловит любое исключение, печатает `OK` или `ERROR ...` и возвращает `{}` при ошибке. Поэтому частичный сбой одной биржи не останавливает весь сканер.

Результат имеет форму:

```python
{
    exchange_object: {
        "futures": {...},
        "spot": {...},
        "instruments": {...},
    }
}
```

Ключами верхнего уровня являются объекты адаптеров, а не имена строками. Это важно при работе с `exchange.name` и генерации ссылок.

### Поиск спредов (`core/spreads.py`)

Базовая формула:

```text
spread_percent = (sell_bid - buy_ask) / buy_ask * 100
```

Если `buy_ask <= 0`, возвращается `0.0`. Opportunity принимается только если:

```text
THRESHOLD < spread <= MAX_SPREAD
```

После генерации список фильтруется через `is_opportunity_visible()` и сортируется по убыванию спреда. Само ограничение `TOP_N` применяется в `scanner.py` только при печати.

Типы поиска:

1. `find_exchange_spreads(markets)` — перебирает направленные пары разных бирж, сравнивает `futures[buy][symbol].ask` с `futures[sell][symbol].bid`.
2. `find_internal_spot_perp_spreads(markets)` — для одной биржи проверяет оба направления: spot → perp и perp → spot.
3. `find_cross_spot_perp_spreads(markets)` — проверяет spot одной биржи против futures другой и обратное направление.

Каждый результат содержит как минимум:

```python
{
    "coin": symbol,
    "buy_exchange": exchange_object,
    "sell_exchange": exchange_object,
    "buy_market": "S" or "F",
    "sell_market": "S" or "F",
    "spread": float,
    "buy": float,
    "sell": float,
    "buy_link": str,
    "sell_link": str,
    "tradingview_link": str,
}
```

Ссылка TradingView строится как ratio `SELL_TV / BUY_TV`, затем `:` и `/` URL-кодируются.

### Вывод (`scanner.py`)

Для каждого включённого типа сканирования печатаются количество найденных возможностей и первые `TOP_N` строк с монетой, направлением, спредом, BUY/SELL-ссылками и TradingView-ссылкой. Направление в тексте форматируется как `SPOT BUY: ... -> PERP SELL: ...` или аналогично.

## 7. Реестр и адаптеры

`core/registry.py` сейчас импортирует и создаёт 18 адаптеров:

| Тип | Адаптеры | Spot | Особенности нормализации/API |
|---|---|---:|---|
| CEX | Bybit | да | Bybit V5 linear/spot; внутренние ключи обычно `BTCUSDT`, отдельные raw-формы для instrument info |
| CEX | MEXC | да | contract API использует `BTC_USDT`, spot API — `BTCUSDT`; `_norm` убирает `_` |
| CEX | Binance | да | spot `api.binance.com`, futures `fapi.binance.com`; исключаются leveraged-токены с `UPUSDT`/`DOWNUSDT` |
| CEX | OKX | да | `BTC-USDT` и `BTC-USDT-SWAP` нормализуются в `BTCUSDT`; кеши spot/futures нужны для ссылок |
| CEX | Bitget | да | V2 spot и USDT-FUTURES; фильтруются online/normal perpetual markets |
| CEX | KuCoin | да | spot `BTC-USDT`, futures `XBTUSDTM`; `XBT` переводится в `BTC`, суффикс `M` убирается |
| CEX | HTX | да | spot Huobi API и futures HBDM; удаляются разделители и leveraged-пары |
| CEX | Bitfinex | да | raw spot `tBTCUST`, futures `tBTCF0:UST0`; `UST`/`F0` переводятся в общий `USDT`-ключ |
| CEX | WooX | частично | futures `PERP_BTC_USDT`; spot реализован отдельным запросом trade history и ограничен топ-15 парами |
| CEX | CoinEx | да | spot/futures API, нормализуются raw USDT-символы; используются raw maps для ссылок |
| CEX | Deepcoin | да | поддерживает SPOT и SWAP, формат raw может быть с дефисом и нормализуется |
| DEX | Hyperliquid | да | POST `metaAndAssetCtxs` и `spotMetaAndAssetCtxs`; USDC spot приводится к внутреннему USDT |
| DEX | dYdX | нет | perpetual markets; в качестве bid/ask используется oracle price, размеры условно `1.0` |
| DEX | Aster | да | futures/spot bookTicker; USDC нормализуется в USDT, сохраняются raw maps |
| DEX | Paradex | нет | получает список PERP-рынков и параллельно запрашивает orderbook каждого рынка |
| DEX | GMX | нет | perpetual-only; `prices` и token address map, bid/ask выставляются одинаковыми |
| DEX | Aevo | нет | perpetual-only endpoint `api.aevo.xyz/markets?instrument_type=PERPETUAL` |
| DEX | ApeX | нет | perpetual ticker endpoints; перебирает два возможных API URL, нормализует USDC в USDT |

### Важные различия между адаптерами

- У большинства CEX есть `RateLimiter(3.0)`, у WooX — `0.2`; некоторые DEX-адаптеры имеют свой limiter, а Hyperliquid и GMX выполняют запросы без общего `RateLimiter`.
- Для DEX без настоящего order book часть адаптеров использует одну цену как bid и ask и условные размеры `1.0`. Такие данные нельзя безоговорочно трактовать как исполнимый арбитраж.
- Для DEX-only адаптеров `get_spot_orderbooks()` возвращает `{}` и `spot_link()` возвращает пустую строку. Они пригодны для Futures-Futures, но не для spot-плеча.
- Для ссылок нельзя всегда просто удалить `USDT`: Bitfinex, KuCoin, OKX, WooX, Hyperliquid и другие имеют собственные raw-форматы.

## 8. Нормализация символов

Внутренний стандарт проекта — uppercase без разделителей, обычно `BASEUSDT`.

Примеры:

| Биржа | Raw пример | Internal key |
|---|---|---|
| Bybit | `BTCUSDT` | `BTCUSDT` |
| MEXC | `BTC_USDT` | `BTCUSDT` |
| OKX | `BTC-USDT-SWAP` | `BTCUSDT` |
| KuCoin | `XBTUSDTM` | `BTCUSDT` |
| HTX | `BTC-USDT` или `btcusdt` | `BTCUSDT` |
| Bitfinex | `tBTCUST` / `tBTCF0:UST0` | `BTCUSDT` |
| WooX | `PERP_BTC_USDT` | `BTCUSDT` |
| Hyperliquid | `BTC` или `BTC/USDC` | `BTCUSDT` |
| Aster/ApeX | варианты с `USDC` | `...USDT` |

При разработке нового адаптера необходимо отдельно хранить raw-to-normalized mapping, если он требуется для web-ссылок или повторных API-запросов. Нельзя терять исходный идентификатор после нормализации.

## 9. Ограничения и потенциальные проблемы

1. `README.md` пустой, а `structure.md` описывает более старую конфигурацию: там указан список `ENABLED_EXCHANGES`, 12 бирж и другие значения порогов. Не использовать его как источник текущей истины.
2. В текущем `config.py` задействованы только Binance и Bybit. Остальные адаптеры зарегистрированы, но не участвуют в обычном запуске.
3. `loader.py` обращается к `markets[exchange]["spot"]` и `markets[exchange]["futures"]`; при корректном `load_markets()` ключи присутствуют даже если запрос вернул `{}`. При ручной передаче тестовых данных нужно сохранять эту форму.
4. `safe_fetch()` подавляет исключение до уровня пустого словаря. Для диагностики нужно смотреть напечатанную строку `Exchange.method: ERROR ...` и отдельно проверять live endpoint.
5. Расчёт не учитывает комиссии, funding, проскальзывание, latency, глубину стакана, минимальный размер ордера, доступный баланс и риски перевода средств.
6. Поля `bid_size`/`ask_size` загружаются, но в расчёте спреда не используются.
7. Направление с отрицательным или нулевым `ask` отбрасывается через `calc_spread()`, но явной проверки `bid >= ask` есть не у всех адаптеров.
8. `ThreadPoolExecutor` запускает одновременно несколько API-вызовов; limiter защищает только те запросы, где он реально вызван внутри адаптера.
9. Ссылка TradingView — вспомогательная визуализация, её тикер может отсутствовать или отличаться от конкретного raw-инструмента биржи.
10. В `core/registry.py` и `exchanges/dex/__init__.py` присутствуют новые адаптеры DEX; при редактировании не возвращать старый список из документации.

## 10. Границы изменений для будущего ТЗ

Перед реализацией любого изменения ИИ должен явно определить:

- затрагивается ли только адаптер, конфигурация или core-логика;
- требуется ли изменить `core/registry.py`;
- требуется ли добавить имя в оба словаря конфигурации;
- сохраняется ли формат `{normalized_symbol: quote}`;
- нужны ли raw maps для ссылок;
- должна ли биржа участвовать в spot, futures или обоих рынках;
- нужна ли локальная проверка, live API-проверка или обе;
- не меняется ли без необходимости контракт `ENABLED_EXCHANGES` и `Exchange`.

Рекомендуемая граница при добавлении адаптера: новый файл в `exchanges/cex` или `exchanges/dex`, импорт/экземпляр в `core/registry.py`, затем минимальные записи в `config.py`. Не менять core-файлы без явного требования ТЗ.

## 11. Проверки перед передачей результата

Минимальная проверка:

```powershell
python -m compileall -q .
python main.py
```

`compileall` проверяет синтаксис, но не доступность API и не корректность live-ответов. Live-проверку нужно отчётливо отделять от локальной проверки. Для нового адаптера полезно проверить отдельно:

- импорт класса и создание экземпляра;
- все обязательные методы контракта;
- формат нескольких возвращённых котировок;
- пересечение normalized symbols;
- корректность futures/spot ссылок;
- поведение при timeout, HTTP-ошибке и пустом ответе.

## 12. Состояние рабочего дерева на момент составления

На момент создания этой сводки `git status` показывал существующие изменения пользователя:

- изменён `config.py`;
- изменён `core/registry.py`;
- изменён `exchanges/dex/__init__.py`;
- добавлен `exchanges/dex/apex.py`;
- удалены несколько `_debug_*.py` и `_verify_perp_spot.py`.

Эти изменения принадлежат пользователю. При дальнейшей работе нельзя делать reset/checkout или восстанавливать удалённые файлы без отдельного указания.

## 13. Короткая инструкция для следующего ИИ

Считай этот проект текущим Python-сканером арбитража с адаптерной архитектурой. Сначала сверяйся с фактическим кодом и этой сводкой, затем анализируй только затронутые файлы. Сохраняй общий формат котировок и normalized symbols, не ломай словарный контракт `ENABLED_EXCHANGES`, учитывай объектные ключи `markets`, не смешивай локальную и live-проверку и не обещай реальную исполнимость возможности только по рассчитанному проценту.
