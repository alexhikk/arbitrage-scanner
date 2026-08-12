from core.loader import load_markets
from core.spreads import (
    calc_spread,
    find_exchange_spreads,
    find_internal_spot_perp_spreads,
    find_cross_spot_perp_spreads,
)
from config import MARKET_FUTURES, MARKET_SPOT

markets = load_markets()

ff = find_exchange_spreads(markets)
internal = find_internal_spot_perp_spreads(markets)
cross = find_cross_spot_perp_spreads(markets)

internal_spot_perp = [x for x in internal if x["buy_market"] == MARKET_SPOT]
internal_perp_spot = [x for x in internal if x["buy_market"] == MARKET_FUTURES]
cross_spot_perp = [x for x in cross if x["buy_market"] == MARKET_SPOT]
cross_perp_spot = [x for x in cross if x["buy_market"] == MARKET_FUTURES]

print("=== COUNTS ===")
print(f"Futures-Futures: {len(ff)}")
print(f"Internal Spot->Perp: {len(internal_spot_perp)}")
print(f"Internal Perp->Spot: {len(internal_perp_spot)}")
print(f"Cross Spot->Perp: {len(cross_spot_perp)}")
print(f"Cross Perp->Spot: {len(cross_perp_spot)}")

print("\n=== EXISTING BEHAVIOR SPOT->PERP CHECK ===")
if internal_spot_perp:
    item = internal_spot_perp[0]
    sym = item["coin"]
    ex = item["buy_exchange"]
    spot_ask = markets[ex]["spot"][sym]["ask"]
    fut_bid = markets[ex]["futures"][sym]["bid"]
    manual = calc_spread(spot_ask, fut_bid)
    print(f"Internal Spot->Perp top: {sym} {ex.name}")
    print(f"  spot ASK={spot_ask}, perp BID={fut_bid}")
    print(f"  manual={manual:.6f}%, scanner={item['spread']:.6f}%, match={abs(manual-item['spread'])<1e-9}")

if cross_spot_perp:
    item = cross_spot_perp[0]
    sym = item["coin"]
    buy_ex = item["buy_exchange"]
    sell_ex = item["sell_exchange"]
    spot_ask = markets[buy_ex]["spot"][sym]["ask"]
    fut_bid = markets[sell_ex]["futures"][sym]["bid"]
    manual = calc_spread(spot_ask, fut_bid)
    print(f"Cross Spot->Perp top: {sym} SPOT BUY {buy_ex.name} -> PERP SELL {sell_ex.name}")
    print(f"  spot ASK={spot_ask}, perp BID={fut_bid}")
    print(f"  manual={manual:.6f}%, scanner={item['spread']:.6f}%, match={abs(manual-item['spread'])<1e-9}")

if ff:
    item = ff[0]
    sym = item["coin"]
    buy_ask = markets[item["buy_exchange"]]["futures"][sym]["ask"]
    sell_bid = markets[item["sell_exchange"]]["futures"][sym]["bid"]
    manual = calc_spread(buy_ask, sell_bid)
    print(f"Futures-Futures top: {sym}")
    print(f"  buy ASK={buy_ask}, sell BID={sell_bid}")
    print(f"  manual={manual:.6f}%, scanner={item['spread']:.6f}%, match={abs(manual-item['spread'])<1e-9}")

print("\n=== PERP->SPOT NUMERICAL CHECKS ===")
checks = []
for label, items in [
    ("Internal", internal_perp_spot[:2]),
    ("Cross", cross_perp_spot[:3]),
]:
    for item in items:
        sym = item["coin"]
        buy_ex = item["buy_exchange"]
        sell_ex = item["sell_exchange"]
        fut_ask = markets[buy_ex]["futures"][sym]["ask"]
        spot_bid = markets[sell_ex]["spot"][sym]["bid"]
        manual = calc_spread(fut_ask, spot_bid)
        checks.append((label, item, fut_ask, spot_bid, manual))

for i, (label, item, fut_ask, spot_bid, manual) in enumerate(checks[:5], 1):
    buy_ex = item["buy_exchange"].name
    sell_ex = item["sell_exchange"].name
    print(f"\nCheck {i} ({label}): {item['coin']}")
    print(f"  Direction: PERP BUY {buy_ex} -> SPOT SELL {sell_ex}")
    print(f"  futures ASK (BUY): {fut_ask}")
    print(f"  spot BID (SELL): {spot_bid}")
    print(f"  manual spread: {manual:.6f}%")
    print(f"  scanner spread: {item['spread']:.6f}%")
    print(f"  match: {abs(manual - item['spread']) < 1e-9}")
    print(f"  item buy/sell fields: buy={item['buy']}, sell={item['sell']}")
    print(f"  buy_market={item['buy_market']}, sell_market={item['sell_market']}")
    print(f"  BUY link: {item['buy_link']}")
    print(f"  SELL link: {item['sell_link']}")
    print(f"  TV: {item['tradingview_link']}")
    assert "futures" in item["buy_link"] or "trade/usdt" in item["buy_link"]
    assert "exchange" in item["sell_link"] or "trade/spot" in item["sell_link"] or "trade/" in item["sell_link"]
    assert item["buy"] == fut_ask
    assert item["sell"] == spot_bid
    tv = item["tradingview_link"]
    assert ".P" in tv
    assert tv.count(".P") >= 1

cross_pairs = set((x["buy_exchange"].name, x["sell_exchange"].name) for x in cross_perp_spot[:20])
print("\n=== CROSS PERP->SPOT EXCHANGE ORDERINGS (top 20) ===")
print(sorted(cross_pairs))
print(f"Both orderings present: {('MEXC','Bybit') in cross_pairs and ('Bybit','MEXC') in cross_pairs}")
