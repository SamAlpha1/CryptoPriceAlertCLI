#!/usr/bin/env python3
"""Simple cryptocurrency price checker and threshold alert CLI."""

from __future__ import annotations

import argparse
import json
from decimal import Decimal, InvalidOperation
import os
import time
from urllib import parse, request

def decimal_argument(value: str) -> Decimal:
    try:
        return Decimal(value)
    except (InvalidOperation, ValueError) as exc:
        raise argparse.ArgumentTypeError("must be a valid decimal number") from exc


def decimal_environment(name: str, default: str = "NaN") -> Decimal:
    try:
        return Decimal(os.getenv(name, default))
    except (InvalidOperation, ValueError) as exc:
        raise SystemExit(f"{name} must contain a valid decimal value.") from exc


API_URL = "https://api.coingecko.com/api/v3/simple/price"
MAX_RESPONSE_BYTES = 1_048_576


def fetch_price(coin: str, currency: str, timeout: float) -> Decimal:
    if not isinstance(coin, str) or not coin.strip() or not isinstance(currency, str) or not currency.strip():
        raise ValueError("coin and currency must be non-empty strings")
    if isinstance(timeout, bool) or not isinstance(timeout, (int, float)) or not __import__("math").isfinite(timeout) or timeout <= 0:
        raise ValueError("timeout must be a finite positive number")
    coin = coin.strip()
    currency = currency.strip()
    query = parse.urlencode({"ids": coin, "vs_currencies": currency})
    req = request.Request(f"{API_URL}?{query}", headers={"User-Agent": "CryptoPriceAlertCLI/1.0"})
    try:
        with request.urlopen(req, timeout=timeout) as resp:
            raw = resp.read(MAX_RESPONSE_BYTES + 1)
    except OSError as exc:
        raise RuntimeError("Price API request failed; check connectivity, rate limits, and timeout.") from exc
    if len(raw) > MAX_RESPONSE_BYTES:
        raise RuntimeError("Price API response exceeds the 1 MiB safety limit.")
    try:
        body = json.loads(raw.decode("utf-8"), parse_float=Decimal, parse_int=Decimal)
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise RuntimeError("Price API returned an invalid JSON response.") from exc
    try:
        price = Decimal(str(body[coin][currency]))
        if not price.is_finite() or price <= 0:
            raise ValueError("price must be a finite positive number")
        return price
    except (KeyError, TypeError, ValueError, InvalidOperation) as exc:
        raise RuntimeError(f"Price unavailable for coin={coin!r}, currency={currency!r}") from exc


def parse_coin_ids(primary_coin: str, coins: str | None = None) -> list[str]:
    raw_ids = [primary_coin] if coins is None else coins.split(",")
    coin_ids = [item.strip() for item in raw_ids]
    if not coin_ids or any(not item for item in coin_ids):
        raise ValueError("--coins must contain comma-separated, non-empty CoinGecko IDs.")
    return list(dict.fromkeys(coin_ids))


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Check crypto prices and trigger simple threshold alerts.")
    parser.add_argument("--coin", default=os.getenv("COIN_ID", "bitcoin"), help="Single CoinGecko coin ID (default: bitcoin).")
    parser.add_argument("--coins", help="Comma-separated CoinGecko IDs to monitor in one watch loop.")
    parser.add_argument("--currency", default=os.getenv("QUOTE_CURRENCY", "usd"), help="Quote currency.")
    parser.add_argument("--above", type=decimal_argument, default=decimal_environment("ALERT_ABOVE"))
    parser.add_argument("--below", type=decimal_argument, default=decimal_environment("ALERT_BELOW"))
    parser.add_argument("--interval", type=float, default=float(os.getenv("POLL_INTERVAL", "60")))
    parser.add_argument("--timeout", type=float, default=10.0)
    parser.add_argument("--watch", action="store_true", help="Keep polling until a configured threshold is reached.")
    parser.add_argument("--json", action="store_true")
    return parser.parse_args()


def is_number(value: Decimal) -> bool:
    return value.is_finite()


def evaluate(price: Decimal, above: Decimal, below: Decimal) -> tuple[bool, str]:
    reasons: list[str] = []
    if is_number(above) and price >= above:
        reasons.append(f"price >= {above}")
    if is_number(below) and price <= below:
        reasons.append(f"price <= {below}")
    return bool(reasons), ", ".join(reasons)


def main() -> int:
    args = parse_args()
    import math
    if isinstance(args.interval, bool) or not math.isfinite(args.interval) or args.interval < 1:
        raise SystemExit("--interval must be at least 1 second.")
    if isinstance(args.timeout, bool) or not math.isfinite(args.timeout) or args.timeout <= 0:
        raise SystemExit("--timeout must be a finite number greater than zero.")
    for name, threshold in (("--above", args.above), ("--below", args.below)):
        if not threshold.is_finite() and not threshold.is_nan():
            raise SystemExit(f"{name} must be a finite decimal value.")
        if threshold.is_finite() and threshold <= 0:
            raise SystemExit(f"{name} must be greater than zero.")
    if args.above.is_finite() and args.below.is_finite() and args.below >= args.above:
        raise SystemExit("--below must be lower than --above when both thresholds are set.")
    if args.watch and not (args.above.is_finite() or args.below.is_finite()):
        raise SystemExit("--watch requires at least one finite --above or --below threshold.")
    if not args.currency.strip():
        raise SystemExit("--currency must be non-empty.")
    try:
        coin_ids = parse_coin_ids(args.coin, getattr(args, "coins", None))
    except ValueError as exc:
        raise SystemExit(str(exc)) from exc

    while True:
        triggered_any = False
        for coin_id in coin_ids:
            price = fetch_price(coin_id, args.currency, args.timeout)
            triggered, reason = evaluate(price, args.above, args.below)
            triggered_any = triggered_any or triggered
            payload = {
                "coin": coin_id,
                "currency": args.currency,
                "price": str(price),
                "triggered": triggered,
                "reason": reason or None,
            }
            if args.json:
                print(json.dumps(payload))
            else:
                marker = "ALERT" if triggered else "PRICE"
                print(f"[{marker}] {coin_id} = {price:g} {args.currency.upper()}" + (f" ({reason})" if reason else ""))

        if triggered_any or not args.watch:
            return 0
        time.sleep(args.interval)


if __name__ == "__main__":
    raise SystemExit(main())
