import copy
import math


def calculate_auto_deposit_base(balance, mode="current", limit=None):
    balance = float(balance)
    if not math.isfinite(balance) or balance < 0:
        raise ValueError("Exchange balance must be a finite non-negative number.")

    mode = str(mode or "current").strip().lower()
    if mode == "current":
        return balance
    if mode == "capped":
        cap = float(limit)
        if not math.isfinite(cap) or cap <= 0:
            raise ValueError("Deposit limit must be a finite positive number.")
        return min(balance, cap)
    raise ValueError(f"Unknown auto-deposit mode: {mode}")


def extract_bybit_available_balance(response_data, asset, market_type):
    if not isinstance(response_data, dict) or int(response_data.get("retCode", -1)) != 0:
        raise ValueError("Invalid Bybit wallet-balance response.")

    result = response_data.get("result")
    rows = result.get("list", []) if isinstance(result, dict) else []
    if not rows:
        raise ValueError("Bybit: Unified wallet balance is empty.")

    account = rows[0]
    market_type = str(market_type or "").strip().lower()
    if market_type not in ("spot", "futures"):
        raise ValueError(f"Unknown market type: {market_type}")

    available_balance = account.get("totalAvailableBalance")
    if available_balance not in (None, ""):
        available_balance = float(available_balance)
        if not math.isfinite(available_balance):
            raise ValueError("Bybit: totalAvailableBalance is invalid.")
        available_balance = max(0.0, available_balance)
    else:
        available_balance = None

    coin_rows = account.get("coin", [])
    if not isinstance(coin_rows, list):
        coin_rows = []
    asset = str(asset or "USDT").strip().upper()
    coin = next(
        (
            row
            for row in coin_rows
            if isinstance(row, dict)
            and str(row.get("coin", "")).strip().upper() == asset
        ),
        None,
    )
    coin_available = None
    if coin is not None:
        wallet_balance = coin.get("walletBalance")
        if wallet_balance in (None, ""):
            raise ValueError(f"Bybit: {asset} walletBalance is missing.")

        wallet_balance = float(wallet_balance)
        locked = float(coin.get("locked") or 0)
        borrowed = max(
            float(coin.get("borrowAmount") or 0),
            float(coin.get("spotBorrow") or 0),
        )
        position_margin = float(coin.get("totalPositionIM") or 0)
        order_margin = float(coin.get("totalOrderIM") or 0)
        coin_available = (
            wallet_balance - locked - borrowed - position_margin - order_margin
        )
        if not all(
            math.isfinite(value)
            for value in (
                wallet_balance,
                locked,
                borrowed,
                position_margin,
                order_margin,
                coin_available,
            )
        ) or any(
            value < 0
            for value in (
                wallet_balance,
                locked,
                borrowed,
                position_margin,
                order_margin,
            )
        ):
            raise ValueError(f"Bybit: {asset} balance fields are invalid.")
        coin_available = max(0.0, coin_available)

    if market_type == "futures":
        if available_balance is not None:
            return available_balance
        if coin_available is not None:
            return coin_available
        raise ValueError("Bybit: neither available account nor coin balance is present.")

    if coin_available is None:
        return 0.0
    if available_balance is None:
        return coin_available
    return min(coin_available, available_balance)


def build_ccxt_balance_request_variants(
    exchange_id,
    market_type,
    api_key,
    api_secret,
    asset,
    passphrase="",
):
    exchange_id = str(exchange_id or "").strip().lower()
    market_type = str(market_type or "spot").strip().lower()
    asset = str(asset or "USDT").strip().upper()

    # Timeout in ccxt is in milliseconds; use shorter timeout for faster feedback
    auth_template = {
        "apiKey": str(api_key or ""),
        "secret": str(api_secret or ""),
        "enableRateLimit": True,
        "timeout": 3000,  # 3 seconds per attempt
        "options": {"adjustForTimeDifference": True},
    }
    if passphrase:
        auth_template["password"] = str(passphrase or "")

    if exchange_id == "bybit":
        if market_type == "futures":
            return [
                {
                    "label": "bybit-unified-swap",
                    "auth": {
                        **copy.deepcopy(auth_template),
                        "options": {
                            **copy.deepcopy(auth_template["options"]),
                            "defaultType": "swap",
                        },
                    },
                    "params": {"accountType": "UNIFIED"},
                },
                {
                    "label": "bybit-unified-linear",
                    "auth": {
                        **copy.deepcopy(auth_template),
                        "options": {
                            **copy.deepcopy(auth_template["options"]),
                            "defaultType": "linear",
                        },
                    },
                    "params": {"accountType": "UNIFIED"},
                },
                {
                    "label": "bybit-unified-spot",
                    "auth": {
                        **copy.deepcopy(auth_template),
                        "options": {
                            **copy.deepcopy(auth_template["options"]),
                            "defaultType": "spot",
                        },
                    },
                    "params": {"accountType": "UNIFIED"},
                },
                {
                    "label": "bybit-futures-swap",
                    "auth": {
                        **copy.deepcopy(auth_template),
                        "options": {
                            **copy.deepcopy(auth_template["options"]),
                            "defaultType": "swap",
                        },
                    },
                    "params": {},
                },
            ]

        return [
            {
                "label": "bybit-spot",
                "auth": {
                    **copy.deepcopy(auth_template),
                    "options": {
                        **copy.deepcopy(auth_template["options"]),
                        "defaultType": "spot",
                    },
                },
                "params": {"accountType": "UNIFIED"},
            },
            {
                "label": "bybit-spot-legacy",
                "auth": {
                    **copy.deepcopy(auth_template),
                    "options": {
                        **copy.deepcopy(auth_template["options"]),
                        "defaultType": "spot",
                    },
                },
                "params": {},
            },
        ]

    options = copy.deepcopy(auth_template["options"])
    if market_type == "futures":
        default_map = {
            "bybit": "swap",
            "okx": "swap",
            "gate": "swap",
            "bitget": "swap",
            "mexc": "swap",
            "kucoin": "swap",
        }
        options["defaultType"] = default_map.get(exchange_id, "swap")

    auth = copy.deepcopy(auth_template)
    if options:
        auth["options"] = options

    return [
        {
            "label": f"{exchange_id}-{market_type}",
            "auth": auth,
            "params": {},
        }
    ]
