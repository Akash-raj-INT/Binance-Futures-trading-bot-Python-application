"""
Low-level Binance Futures Testnet REST client.

Responsibilities:
  - HMAC-SHA256 request signing
  - Timestamping & nonce handling
  - HTTP transport (requests) with timeouts
  - Logging of every outbound request and inbound response
  - Converting API error responses into BinanceAPIError exceptions
"""

from __future__ import annotations

import hashlib
import hmac
import logging
import time
from typing import Any
from urllib.parse import urlencode

import requests

logger = logging.getLogger("trading_bot.client")

TESTNET_BASE_URL = "https://testnet.binancefuture.com"
DEFAULT_TIMEOUT = 10  # seconds


class BinanceAPIError(Exception):
    """Raised when the Binance API returns a non-2xx status or error payload."""

    def __init__(self, status_code: int, code: int, message: str) -> None:
        self.status_code = status_code
        self.code = code
        self.message = message
        super().__init__(f"[HTTP {status_code}] Binance error {code}: {message}")


class BinanceFuturesClient:
    """
    Thin wrapper around the Binance USDT-M Futures Testnet REST API.

    Parameters
    ----------
    api_key:    Your Testnet API key.
    api_secret: Your Testnet API secret.
    base_url:   Override the base URL (useful in tests).
    timeout:    HTTP request timeout in seconds.
    """

    def __init__(
        self,
        api_key: str,
        api_secret: str,
        base_url: str = TESTNET_BASE_URL,
        timeout: int = DEFAULT_TIMEOUT,
    ) -> None:
        if not api_key or not api_secret:
            raise ValueError("API key and secret must not be empty.")
        self._api_key = api_key
        self._api_secret = api_secret
        self._base_url = base_url.rstrip("/")
        self._timeout = timeout
        self._session = requests.Session()
        self._session.headers.update({"X-MBX-APIKEY": self._api_key})
        logger.info("BinanceFuturesClient initialised — base_url=%s", self._base_url)

    # ------------------------------------------------------------------
    # Public helpers
    # ------------------------------------------------------------------

    def get_server_time(self) -> int:
        """Return the Binance server time in milliseconds (useful for clock sync)."""
        data = self._get("/fapi/v1/time", signed=False)
        return data["serverTime"]

    def get_exchange_info(self) -> dict:
        """Return exchange metadata (symbols, filters, etc.)."""
        return self._get("/fapi/v1/exchangeInfo", signed=False)

    def get_account(self) -> dict:
        """Return account details including balances."""
        return self._get("/fapi/v2/account", signed=True)

    # ------------------------------------------------------------------
    # Order endpoints
    # ------------------------------------------------------------------

    def place_order(self, params: dict[str, Any]) -> dict:
        """
        POST /fapi/v1/order

        ``params`` should already be validated & serialised (strings/numbers).
        Returns the raw API response dict on success.
        """
        return self._post("/fapi/v1/order", params, signed=True)

    def get_order(self, symbol: str, order_id: int) -> dict:
        """Fetch a single order by symbol + orderId."""
        return self._get(
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    def cancel_order(self, symbol: str, order_id: int) -> dict:
        """Cancel an open order."""
        return self._delete(
            "/fapi/v1/order",
            params={"symbol": symbol, "orderId": order_id},
            signed=True,
        )

    # ------------------------------------------------------------------
    # Private HTTP helpers
    # ------------------------------------------------------------------

    def _sign(self, params: dict) -> dict:
        """Add timestamp and HMAC-SHA256 signature to params dict."""
        params["timestamp"] = int(time.time() * 1000)
        query_string = urlencode(params)
        signature = hmac.new(
            self._api_secret.encode("utf-8"),
            query_string.encode("utf-8"),
            hashlib.sha256,
        ).hexdigest()
        params["signature"] = signature
        return params

    def _get(self, path: str, params: dict | None = None, signed: bool = False) -> dict:
        params = dict(params or {})
        if signed:
            params = self._sign(params)
        url = self._base_url + path
        logger.debug("GET %s params=%s", url, self._redact(params))
        try:
            resp = self._session.get(url, params=params, timeout=self._timeout)
        except requests.RequestException as exc:
            logger.error("Network error on GET %s: %s", url, exc)
            raise
        return self._handle_response(resp)

    def _post(self, path: str, params: dict | None = None, signed: bool = False) -> dict:
        params = dict(params or {})
        if signed:
            params = self._sign(params)
        url = self._base_url + path
        logger.debug("POST %s params=%s", url, self._redact(params))
        try:
            resp = self._session.post(url, params=params, timeout=self._timeout)
        except requests.RequestException as exc:
            logger.error("Network error on POST %s: %s", url, exc)
            raise
        return self._handle_response(resp)

    def _delete(self, path: str, params: dict | None = None, signed: bool = False) -> dict:
        params = dict(params or {})
        if signed:
            params = self._sign(params)
        url = self._base_url + path
        logger.debug("DELETE %s params=%s", url, self._redact(params))
        try:
            resp = self._session.delete(url, params=params, timeout=self._timeout)
        except requests.RequestException as exc:
            logger.error("Network error on DELETE %s: %s", url, exc)
            raise
        return self._handle_response(resp)

    def _handle_response(self, resp: requests.Response) -> dict:
        """Parse response; raise BinanceAPIError on API-level failures."""
        logger.debug("Response HTTP %s: %s", resp.status_code, resp.text[:500])
        try:
            data = resp.json()
        except ValueError:
            resp.raise_for_status()
            raise

        # Binance signals errors with a 'code' field (negative integers)
        if isinstance(data, dict) and "code" in data and data["code"] != 200:
            logger.error(
                "API error — code=%s msg=%s", data.get("code"), data.get("msg")
            )
            raise BinanceAPIError(
                status_code=resp.status_code,
                code=data["code"],
                message=data.get("msg", "Unknown error"),
            )

        if not resp.ok:
            resp.raise_for_status()

        return data

    @staticmethod
    def _redact(params: dict) -> dict:
        """Return a copy of params with the signature hidden (for safe logging)."""
        p = dict(params)
        if "signature" in p:
            p["signature"] = "***"
        return p
