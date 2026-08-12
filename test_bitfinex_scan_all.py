import requests

headers = {
    "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
}

print("==================================================")
print("     ПОЛНЫЙ СКАНЕР ВСЕХ USDT ПАР BITFINEX         ")
print("==================================================")

# 1. Сканируем Спот пары
spot_url = "https://api-pub.bitfinex.com/v2/tickers"
spot_pairs = []

try:
    res_spot = requests.get(spot_url, params={"symbols": "ALL"}, headers=headers, timeout=10).json()
    if isinstance(res_spot, list):
        for item in res_spot:
            if isinstance(item, list) and isinstance(item[0], str) and item[0].startswith("t"):
                raw = item[0][1:]
                # Фильтруем спотовый USDT (содержит UST, но без фьючерсного суффикса F0)
                if "UST" in raw and "F0" not in raw:
                    base = raw.split("UST")[0].replace(":", "").replace("TEST", "")
                    if base:
                        spot_pairs.append(f"{base}USDT")

    print(f"\n Спот USDT пар на Bitfinex: {len(spot_pairs)}")
    print("Полный список Спот монет:")
    print(sorted(list(set(spot_pairs))))

except Exception as e:
    print(f"Ошибка при сканировании Спота: {e}")

# 2. Сканируем Бессрочные Фьючерсные пары (Perpetual Futures)
try:
    conf_url = "https://api-pub.bitfinex.com/v2/conf/pub:list:pair:futures"
    res_futures_list = requests.get(conf_url, headers=headers, timeout=10).json()
    
    futures_pairs = []
    if isinstance(res_futures_list, list) and len(res_futures_list) > 0 and isinstance(res_futures_list[0], list):
        all_fut_raw = res_futures_list[0]
        # Отбираем только USDT фьючерсы (содержат F0 или UST)
        usdt_fut_raw = [f"t{s}" for s in all_fut_raw if "F0" in s or "UST" in s]
        
        if usdt_fut_raw:
            # Запрашиваем актуальные тикеры с ценами
            tickers_fut_url = "https://api-pub.bitfinex.com/v2/tickers"
            res_fut_tickers = requests.get(
                tickers_fut_url, 
                params={"symbols": ",".join(usdt_fut_raw)}, 
                headers=headers, 
                timeout=10
            ).json()
            
            if isinstance(res_fut_tickers, list):
                for item in res_fut_tickers:
                    if isinstance(item, list) and isinstance(item[0], str) and len(item) > 3:
                        raw = item[0][1:]
                        bid, ask = item[1], item[3]
                        # Проверяем активную цену
                        if bid and ask and float(bid) > 0 and float(ask) > 0:
                            base = raw.split("F0")[0].split("UST")[0].replace(":", "").replace("TEST", "")
                            if base:
                                futures_pairs.append(f"{base}USDT")

    print(f"\n Фьючерсов (Perpetuals) USDT на Bitfinex: {len(futures_pairs)}")
    print("Полный список Фьючерсных монет:")
    print(sorted(list(set(futures_pairs))))

except Exception as e:
    print(f"Ошибка при сканировании Фьючерсов: {e}")

print("\n==================================================")