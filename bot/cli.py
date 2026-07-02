"""
CLI entry point for the Binance Futures Testnet trading bot.

Usage examples
--------------
  # Market BUY
  python -m bot.cli --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

  # Limit SELL
  python -m bot.cli --symbol ETHUSDT --side SELL --type LIMIT --quantity 0.1 --price 3500

  # Stop-Market BUY (bonus order type)
  python -m bot.cli --symbol BTCUSDT --side BUY --type STOP_MARKET --quantity 0.01 --stop-price 58000

  # Override API key / secret inline (not recommended for production)
  python -m bot.cli --api-key KEY --api-secret SECRET --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01
"""

from __future__ import annotations

import argparse
import os
import sys
import textwrap

from bot.client import BinanceFuturesClient, BinanceAPIError
from bot.logging_config import setup_logging
from bot.orders import OrderManager, OrderResult
from bot.validators import validate_order_params

# ── ANSI colours (gracefully disabled on Windows / non-tty) ───────────────────
_USE_COLOUR = sys.stdout.isatty() and os.name != "nt"
GREEN = "\033[92m" if _USE_COLOUR else ""
RED = "\033[91m" if _USE_COLOUR else ""
CYAN = "\033[96m" if _USE_COLOUR else ""
BOLD = "\033[1m" if _USE_COLOUR else ""
RESET = "\033[0m" if _USE_COLOUR else ""


# ── Argument parser ────────────────────────────────────────────────────────────

def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="trading-bot",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        description=textwrap.dedent(
            """
            Binance Futures Testnet — Order Placer
            ──────────────────────────────────────
            Place MARKET, LIMIT, or STOP_MARKET orders on the USDT-M Futures Testnet.

            API credentials are read from environment variables by default:
              BINANCE_API_KEY      — your testnet API key
              BINANCE_API_SECRET   — your testnet API secret
            """
        ),
    )

    # Credentials (env vars take priority; flags are a convenience override)
    creds = parser.add_argument_group("credentials")
    creds.add_argument(
        "--api-key",
        default=os.getenv("BINANCE_API_KEY", ""),
        metavar="KEY",
        help="Binance Testnet API key (default: $BINANCE_API_KEY)",
    )
    creds.add_argument(
        "--api-secret",
        default=os.getenv("BINANCE_API_SECRET", ""),
        metavar="SECRET",
        help="Binance Testnet API secret (default: $BINANCE_API_SECRET)",
    )

    # Order parameters
    order = parser.add_argument_group("order parameters")
    order.add_argument("--symbol", required=True, help="Trading pair, e.g. BTCUSDT")
    order.add_argument(
        "--side",
        required=True,
        choices=["BUY", "SELL"],
        type=str.upper,
        help="Order side",
    )
    order.add_argument(
        "--type",
        dest="order_type",
        required=True,
        choices=["MARKET", "LIMIT", "STOP_MARKET"],
        type=str.upper,
        help="Order type",
    )
    order.add_argument(
        "--quantity",
        required=True,
        help="Quantity to trade (e.g. 0.01 for BTC)",
    )
    order.add_argument(
        "--price",
        default=None,
        help="Limit price — required for LIMIT orders",
    )
    order.add_argument(
        "--stop-price",
        dest="stop_price",
        default=None,
        help="Stop trigger price — required for STOP_MARKET orders",
    )
    order.add_argument(
        "--tif",
        default="GTC",
        choices=["GTC", "IOC", "FOK"],
        help="Time-in-force for LIMIT orders (default: GTC)",
    )

    # Misc
    parser.add_argument(
        "--log-level",
        default="INFO",
        choices=["DEBUG", "INFO", "WARNING", "ERROR"],
        help="Logging verbosity (default: INFO)",
    )

    return parser


# ── Display helpers ────────────────────────────────────────────────────────────

def _print_request_summary(params: dict) -> None:
    print(f"\n{BOLD}{CYAN}━━━  Order Request  ━━━{RESET}")
    width = max(len(k) for k in params) + 2
    for key, val in params.items():
        if val is not None:
            label = f"{key}:".ljust(width)
            print(f"  {BOLD}{label}{RESET} {val}")


def _print_order_result(result: OrderResult) -> None:
    if result.success:
        print(f"\n{BOLD}{GREEN}✔  Order Placed Successfully{RESET}")
        print(f"\n{BOLD}{CYAN}━━━  Order Response  ━━━{RESET}")
        fields = {
            "orderId": result.order_id,
            "clientOrderId": result.client_order_id,
            "symbol": result.symbol,
            "side": result.side,
            "type": result.order_type,
            "status": result.status,
            "price": result.price,
            "avgPrice": result.avg_price,
            "origQty": result.orig_qty,
            "executedQty": result.executed_qty,
            "timeInForce": result.time_in_force,
        }
        width = max(len(k) for k in fields) + 2
        for key, val in fields.items():
            if val is not None and val != "":
                label = f"{key}:".ljust(width)
                print(f"  {BOLD}{label}{RESET} {val}")
        print()
    else:
        print(f"\n{BOLD}{RED}✘  Order Failed{RESET}")
        print(f"  {RED}Reason: {result.error_message}{RESET}\n")


# ── Main ───────────────────────────────────────────────────────────────────────

def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)

    logger = setup_logging(args.log_level)

    # ── Validate credentials ──────────────────────────────────────────────────
    if not args.api_key or not args.api_secret:
        parser.error(
            "API credentials are missing.\n"
            "Set BINANCE_API_KEY and BINANCE_API_SECRET environment variables, "
            "or pass --api-key / --api-secret flags."
        )

    # ── Validate order parameters ─────────────────────────────────────────────
    try:
        validated = validate_order_params(
            symbol=args.symbol,
            side=args.side,
            order_type=args.order_type,
            quantity=args.quantity,
            price=args.price,
            stop_price=args.stop_price,
        )
    except ValueError as exc:
        print(f"\n{RED}Validation error: {exc}{RESET}\n", file=sys.stderr)
        logger.error("Validation error: %s", exc)
        return 1

    # ── Print request summary ─────────────────────────────────────────────────
    summary = {
        "symbol": validated["symbol"],
        "side": validated["side"],
        "type": validated["order_type"],
        "quantity": str(validated["quantity"]),
        "price": str(validated["price"]) if validated.get("price") else None,
        "stop_price": str(validated["stop_price"]) if validated.get("stop_price") else None,
        "timeInForce": args.tif if validated["order_type"] == "LIMIT" else None,
    }
    _print_request_summary({k: v for k, v in summary.items() if v is not None})

    # ── Create client & order manager ─────────────────────────────────────────
    try:
        client = BinanceFuturesClient(
            api_key=args.api_key,
            api_secret=args.api_secret,
        )
    except ValueError as exc:
        print(f"\n{RED}Client error: {exc}{RESET}\n", file=sys.stderr)
        return 1

    manager = OrderManager(client)

    # ── Place order ───────────────────────────────────────────────────────────
    order_type = validated["order_type"]
    symbol = validated["symbol"]
    side = validated["side"]
    quantity = validated["quantity"]

    try:
        if order_type == "MARKET":
            result = manager.place_market_order(symbol, side, quantity)

        elif order_type == "LIMIT":
            result = manager.place_limit_order(
                symbol, side, quantity, validated["price"], time_in_force=args.tif
            )

        elif order_type == "STOP_MARKET":
            result = manager.place_stop_market_order(
                symbol, side, quantity, validated["stop_price"]
            )
        else:
            # Should never reach here due to argparse choices
            print(f"{RED}Unsupported order type: {order_type}{RESET}", file=sys.stderr)
            return 1

    except BinanceAPIError as exc:
        result = OrderResult.from_error(str(exc))
        logger.error("BinanceAPIError: %s", exc)
    except Exception as exc:
        result = OrderResult.from_error(f"Unexpected error: {exc}")
        logger.exception("Unexpected exception during order placement")

    _print_order_result(result)
    return 0 if result.success else 1


if __name__ == "__main__":
    sys.exit(main())
