"""
Order placement logic — sits between the CLI and the raw API client.

Each function:
  1. Builds the correct parameter dict for the Binance endpoint.
  2. Delegates to BinanceFuturesClient.place_order().
  3. Returns a structured OrderResult for the CLI to display.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any, Optional

from bot.client import BinanceFuturesClient

logger = logging.getLogger("trading_bot.orders")


@dataclass
class OrderResult:
    """Normalised representation of a Binance order response."""

    success: bool
    order_id: Optional[int] = None
    client_order_id: Optional[str] = None
    symbol: Optional[str] = None
    side: Optional[str] = None
    order_type: Optional[str] = None
    status: Optional[str] = None
    price: Optional[str] = None
    avg_price: Optional[str] = None
    orig_qty: Optional[str] = None
    executed_qty: Optional[str] = None
    time_in_force: Optional[str] = None
    error_message: Optional[str] = None
    raw: dict = field(default_factory=dict)

    @classmethod
    def from_api_response(cls, data: dict) -> "OrderResult":
        return cls(
            success=True,
            order_id=data.get("orderId"),
            client_order_id=data.get("clientOrderId"),
            symbol=data.get("symbol"),
            side=data.get("side"),
            order_type=data.get("type"),
            status=data.get("status"),
            price=data.get("price"),
            avg_price=data.get("avgPrice"),
            orig_qty=data.get("origQty"),
            executed_qty=data.get("executedQty"),
            time_in_force=data.get("timeInForce"),
            raw=data,
        )

    @classmethod
    def from_error(cls, message: str) -> "OrderResult":
        return cls(success=False, error_message=message)


class OrderManager:
    """
    High-level order operations.  Accepts validated (Decimal) inputs
    and returns OrderResult objects.
    """

    def __init__(self, client: BinanceFuturesClient) -> None:
        self._client = client

    # ------------------------------------------------------------------
    # Public order methods
    # ------------------------------------------------------------------

    def place_market_order(
        self, symbol: str, side: str, quantity: Decimal
    ) -> OrderResult:
        """Place a MARKET order and return an OrderResult."""
        params = self._base_params(symbol, side, "MARKET", quantity)
        logger.info(
            "Placing MARKET order — symbol=%s side=%s qty=%s", symbol, side, quantity
        )
        return self._submit(params)

    def place_limit_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        price: Decimal,
        time_in_force: str = "GTC",
    ) -> OrderResult:
        """Place a LIMIT order and return an OrderResult."""
        params = self._base_params(symbol, side, "LIMIT", quantity)
        params["price"] = self._fmt(price)
        params["timeInForce"] = time_in_force
        logger.info(
            "Placing LIMIT order — symbol=%s side=%s qty=%s price=%s tif=%s",
            symbol,
            side,
            quantity,
            price,
            time_in_force,
        )
        return self._submit(params)

    def place_stop_market_order(
        self,
        symbol: str,
        side: str,
        quantity: Decimal,
        stop_price: Decimal,
    ) -> OrderResult:
        """
        Bonus: Place a STOP_MARKET order (stop-loss / take-profit trigger).
        When the market price hits stop_price, a MARKET order is fired.
        """
        params = self._base_params(symbol, side, "STOP_MARKET", quantity)
        params["stopPrice"] = self._fmt(stop_price)
        logger.info(
            "Placing STOP_MARKET order — symbol=%s side=%s qty=%s stopPrice=%s",
            symbol,
            side,
            quantity,
            stop_price,
        )
        return self._submit(params)

    # ------------------------------------------------------------------
    # Private helpers
    # ------------------------------------------------------------------

    def _submit(self, params: dict[str, Any]) -> OrderResult:
        """Send params to the API and wrap the result."""
        try:
            response = self._client.place_order(params)
            logger.info(
                "Order accepted — orderId=%s status=%s",
                response.get("orderId"),
                response.get("status"),
            )
            return OrderResult.from_api_response(response)
        except Exception as exc:
            logger.error("Order placement failed: %s", exc)
            return OrderResult.from_error(str(exc))

    @staticmethod
    def _base_params(
        symbol: str, side: str, order_type: str, quantity: Decimal
    ) -> dict:
        return {
            "symbol": symbol,
            "side": side,
            "type": order_type,
            "quantity": str(quantity),
        }

    @staticmethod
    def _fmt(value: Decimal) -> str:
        """Format a Decimal to a plain string without trailing zeros."""
        return f"{value:f}"
