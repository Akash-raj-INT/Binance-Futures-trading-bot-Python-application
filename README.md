# Binance Futures Testnet — Trading Bot

A clean, structured Python CLI application that places orders on the **Binance USDT-M Futures Testnet**.

---

## Features

| Feature | Detail |
|---|---|
| Order types | MARKET · LIMIT · STOP\_MARKET (bonus) |
| Sides | BUY · SELL |
| CLI | `argparse` with full validation feedback |
| Logging | Structured file + console logging (rotating daily) |
| Error handling | Validation errors, API errors, network failures |
| Code structure | Separate client / orders / validators / CLI layers |

---

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py
│   ├── client.py          # Binance REST client (signing, HTTP, error handling)
│   ├── orders.py          # Order placement logic → OrderResult
│   ├── validators.py      # Input validation (raises ValueError)
│   ├── logging_config.py  # File + console logging setup
│   └── cli.py             # CLI entry point (argparse)
├── logs/                  # Auto-created; daily log files written here
├── .env.example           # Copy to .env and fill in credentials
├── .gitignore
├── requirements.txt
└── README.md
```

---

## Setup

### 1 — Get Testnet credentials

1. Visit [testnet.binancefuture.com](https://testnet.binancefuture.com) and log in with GitHub.
2. Go to **API Key** → generate a key pair.
3. Note down your **API Key** and **Secret Key**.

### 2 — Clone & install

```bash
git clone https://github.com/your-username/trading_bot.git
cd trading_bot

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

pip install -r requirements.txt
```

### 3 — Configure credentials

```bash
cp .env.example .env
# Edit .env and paste your testnet API key and secret
```

Then load them in your shell:

```bash
# macOS / Linux
export BINANCE_API_KEY="your_key_here"
export BINANCE_API_SECRET="your_secret_here"

# Windows PowerShell
$Env:BINANCE_API_KEY = "your_key_here"
$Env:BINANCE_API_SECRET = "your_secret_here"
```

Or pass them directly via `--api-key` / `--api-secret` flags (not recommended in shared environments).

---

## How to Run

### General syntax

```
python -m bot.cli \
  --symbol   <SYMBOL>      \   # e.g. BTCUSDT
  --side     <BUY|SELL>    \
  --type     <MARKET|LIMIT|STOP_MARKET> \
  --quantity <QTY>         \
  [--price   <PRICE>]      \   # required for LIMIT
  [--stop-price <PRICE>]   \   # required for STOP_MARKET
  [--tif     GTC|IOC|FOK]  \   # default GTC (LIMIT only)
  [--log-level DEBUG|INFO|WARNING|ERROR]
```

### Examples

#### Market BUY

```bash
python -m bot.cli \
  --symbol BTCUSDT \
  --side BUY \
  --type MARKET \
  --quantity 0.01
```

**Sample output:**

```
━━━  Order Request  ━━━
  symbol:    BTCUSDT
  side:      BUY
  type:      MARKET
  quantity:  0.01

✔  Order Placed Successfully

━━━  Order Response  ━━━
  orderId:      4181950539
  symbol:       BTCUSDT
  side:         BUY
  type:         MARKET
  status:       FILLED
  avgPrice:     67234.50
  origQty:      0.01
  executedQty:  0.01
```

#### Limit SELL

```bash
python -m bot.cli \
  --symbol ETHUSDT \
  --side SELL \
  --type LIMIT \
  --quantity 0.1 \
  --price 3500
```

#### Stop-Market SELL (bonus order type)

```bash
python -m bot.cli \
  --symbol BTCUSDT \
  --side SELL \
  --type STOP_MARKET \
  --quantity 0.01 \
  --stop-price 65000
```

#### Enable verbose (DEBUG) logging

```bash
python -m bot.cli --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01 --log-level DEBUG
```

---

## Logging

Log files are written to `logs/trading_bot_YYYYMMDD.log`.

Each file contains:
- Timestamped entries at DEBUG / INFO / ERROR levels
- All outgoing requests (with signature redacted)
- All raw API responses (first 500 chars)
- Validation errors and API error codes

Console output shows INFO and above only; the file captures everything including DEBUG.

---

## Error Handling

| Scenario | Behaviour |
|---|---|
| Missing price for LIMIT | Validation error before any API call |
| Unknown symbol | BinanceAPIError -1121, logged and displayed |
| Network timeout | `requests.RequestException` caught and logged |
| Invalid quantity (≤0) | Validation error with clear message |
| Missing credentials | argparse error with instructions |

---

## Assumptions

- Only USDT-M Futures Testnet (`https://testnet.binancefuture.com`) is used; Spot or Coin-M are out of scope.
- Quantity precision must satisfy Binance's per-symbol `LOT_SIZE` filter; the app sends the value as-is and relies on the exchange to reject invalid precisions with a clear error.
- `STOP_MARKET` is the bonus third order type (simpler than OCO / TWAP, but genuinely useful for stop-losses and is natively supported by the Futures API).
- Credentials are expected via environment variables; inline flags are provided as a convenience override.

---

## Dependencies

```
requests>=2.31.0
python-dotenv>=1.0.0
```

Python 3.9+ required.
