# Crypto Price Alert CLI

A small terminal utility for checking cryptocurrency prices and triggering simple above/below price alerts using CoinGecko's public API.

## Features

- Fetches spot prices by CoinGecko coin ID
- Supports any quote currency available from the API
- Above/below thresholds
- One-shot checks or continuous watch mode
- Configurable polling interval
- JSON output for scripts
- No exchange account or API key required
- Standard-library only

## Requirements

- Python 3.10+

## Quick start

```bash
git clone https://github.com/SamAlpha1/CryptoPriceAlertCLI.git
cd CryptoPriceAlertCLI
python price_alert.py --coin bitcoin
```

Alert when Bitcoin reaches or exceeds a target:

```bash
python price_alert.py --coin bitcoin --above 100000 --watch
```

Alert when Ethereum falls to or below a target:

```bash
python price_alert.py --coin ethereum --below 2500 --watch --interval 30
```


Monitor several assets in a single pass or watch loop:

```bash
python price_alert.py --coins bitcoin,ethereum,solana --currency usd --json
python price_alert.py --coins bitcoin,ethereum,solana --above 100000 --watch --interval 30
```

The `--coins` option accepts comma-separated CoinGecko IDs, trims whitespace, removes duplicates while preserving order, and rejects empty entries. Each asset produces its own JSON line. In watch mode, the loop continues until at least one monitored asset reaches a configured threshold; each cycle checks every asset before deciding whether to stop.

Use another quote currency:

```bash
python price_alert.py --coin solana --currency eur
```

JSON output:

```bash
python price_alert.py --coin bitcoin --json
```

You can also set defaults through environment variables shown in `.env.example`.

JSON output serializes `price` as a decimal string to preserve small-token precision rather than rounding through binary floating point.

## Notes

Use CoinGecko coin IDs such as `bitcoin`, `ethereum`, `solana`, and `ripple`, not ticker symbols. Public APIs can rate-limit heavy polling, so use a reasonable interval.

---

## More from SamAlpha1

Before running unfamiliar GitHub or Web3 code, scan the account and its public repositories with **[GitHub Trust Auditor](https://samalpha1.github.io/GitHubTrustAuditor/)**.

Maintained by **[SamAlpha1](https://github.com/SamAlpha1)** · Follow **[@samalpha_ on X](https://x.com/samalpha_)**
