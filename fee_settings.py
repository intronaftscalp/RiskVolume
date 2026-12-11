import math


DEFAULT_FEE_RATES = {
    "binance": {
        "spot": {"maker": 0.1, "taker": 0.1},
        "futures": {"maker": 0.02, "taker": 0.05},
    },
    "bybit": {
        "spot": {"maker": 0.1, "taker": 0.1},
        "futures": {"maker": 0.02, "taker": 0.055},
    },
    "okx": {
        "spot": {"maker": 0.08, "taker": 0.1},
        "futures": {"maker": 0.02, "taker": 0.05},
    },
    "gate": {
        "spot": {"maker": 0.1, "taker": 0.1},
        "futures": {"maker": 0.02, "taker": 0.05},
    },
    "bitget": {
        "spot": {"maker": 0.1, "taker": 0.1},
        "futures": {"maker": 0.02, "taker": 0.06},
    },
    "mexc": {
        "spot": {"maker": 0.0, "taker": 0.05},
        "futures": {"maker": 0.0, "taker": 0.02},
    },
    "kucoin": {
        "spot": {"maker": 0.1, "taker": 0.1},
        "futures": {"maker": 0.02, "taker": 0.06},
    },
}

EXCHANGE_NAMES = {
    "binance": "Binance",
    "bybit": "Bybit",
    "okx": "OKX",
    "gate": "Gate",
    "bitget": "Bitget",
    "mexc": "MEXC",
    "kucoin": "KuCoin",
}


def normalize_fee_rates(value):
    rates = {
        exchange: {
            market: dict(fees)
            for market, fees in markets.items()
        }
        for exchange, markets in DEFAULT_FEE_RATES.items()
    }
    if not isinstance(value, dict):
        return rates

    for exchange, markets in value.items():
        if exchange not in rates or not isinstance(markets, dict):
            continue
        for market, fees in markets.items():
            if market not in ("spot", "futures") or not isinstance(fees, dict):
                continue
            for fee_type in ("maker", "taker"):
                try:
                    rate = float(fees.get(fee_type))
                except (TypeError, ValueError):
                    continue
                if math.isfinite(rate) and rate >= 0:
                    rates[exchange][market][fee_type] = rate
    return rates


def get_fee_rates(settings, exchange, market):
    rates = normalize_fee_rates(settings.get("fee_rates"))
    exchange = exchange if exchange in rates else "binance"
    market = market if market in ("spot", "futures") else "futures"
    return dict(rates[exchange][market])
