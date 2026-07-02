"""
Input validation for order parameters.
All validation errors raise ValueError with a clear human-readable message.
"""

from __future__ import annotations

from decimal import Decimal, InvalidOperation
from typing import Optional

VALID_SIDES = {"BUY", "SELL"}
VALID_ORDER_TYPES = {"MARKET", "LIMIT", "STOP_MARKET"}

# Reasonable guard-rails; actual limits are enforced server-side.
MIN_QUANTITY = Decimal("0.001")
MIN_PRICE = Decimal("0.01")


def validate_symbol(symbol: str) -> str:
    """Return the normalised symbol or raise ValueError."""
    symbol = symbol.strip().upper()
    if not symbol:
        raise ValueError("Symbol must not be empty.")
    if not symbol.isalnum():
        raise ValueError(f"Symbol '{symbol}' contains invalid characters.")
    return symbol


def validate_side(side: str) -> str:
    """Return the normalised side or raise ValueError."""
    side = side.strip().upper()
    if side not in VALID_SIDES:
        raise ValueError(f"Side must be one of {sorted(VALID_SIDES)}, got '{side}'.")
    return side


def validate_order_type(order_type: str) -> str:
    """Return the normalised order type or raise ValueError."""
    order_type = order_type.strip().upper()
    if order_type not in VALID_ORDER_TYPES:
        raise ValueError(
            f"Order type must be one of {sorted(VALID_ORDER_TYPES)}, got '{order_type}'."
        )
    return order_type


def validate_quantity(quantity: str | float) -> Decimal:
    """Return a validated Decimal quantity or raise ValueError."""
    try:
        qty = Decimal(str(quantity))
    except InvalidOperation:
        raise ValueError(f"Quantity '{quantity}' is not a valid number.")
    if qty <= 0:
        raise ValueError("Quantity must be greater than zero.")
    if qty < MIN_QUANTITY:
        raise ValueError(f"Quantity must be at least {MIN_QUANTITY}.")
    return qty


def validate_price(price: str | float | None) -> Optional[Decimal]:
    """Return a validated Decimal price, or None if not provided."""
    if price is None:
        return None
    try:
        p = Decimal(str(price))
    except InvalidOperation:
        raise ValueError(f"Price '{price}' is not a valid number.")
    if p <= 0:
        raise ValueError("Price must be greater than zero.")
    if p < MIN_PRICE:
        raise ValueError(f"Price must be at least {MIN_PRICE}.")
    return p


def validate_stop_price(stop_price: str | float | None) -> Optional[Decimal]:
    """Return a validated Decimal stop price, or None if not provided."""
    return validate_price(stop_price)  # same rules


def validate_order_params(
    symbol: str,
    side: str,
    order_type: str,
    quantity: str | float,
    price: str | float | None = None,
    stop_price: str | float | None = None,
) -> dict:
    """
    Validate and normalise all order parameters as a single call.

    Returns a dict of cleaned values ready to pass to the order client.
    """
    cleaned = {
        "symbol": validate_symbol(symbol),
        "side": validate_side(side),
        "order_type": validate_order_type(order_type),
        "quantity": validate_quantity(quantity),
    }

    order_type_clean = cleaned["order_type"]

    if order_type_clean == "LIMIT":
        if price is None:
            raise ValueError("Price is required for LIMIT orders.")
        cleaned["price"] = validate_price(price)
        cleaned["stop_price"] = None

    elif order_type_clean == "STOP_MARKET":
        if stop_price is None:
            raise ValueError("Stop price is required for STOP_MARKET orders.")
        cleaned["stop_price"] = validate_stop_price(stop_price)
        cleaned["price"] = None

    else:  # MARKET
        if price is not None:
            raise ValueError("Price must not be specified for MARKET orders.")
        cleaned["price"] = None
        cleaned["stop_price"] = None

    return cleaned
