import re
from datetime import UTC, datetime
from decimal import Decimal, InvalidOperation
from time import monotonic
from typing import Literal

import httpx
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel

app = FastAPI(title="Market Data Service", version="0.1.0")


class Quote(BaseModel):
    asset_type: Literal["crypto"]
    symbol: str
    price: Decimal
    currency: str
    source: str
    as_of: str


CRYPTO_QUOTE_CACHE_TTL_SECONDS = 30
_crypto_quote_cache: dict[str, tuple[float, Quote]] = {}


@app.get("/health", tags=["health"])
def health_check() -> dict[str, str]:
    return {"status": "ok"}


async def get_crypto_quote(symbol: str) -> Quote:
    parts = symbol.upper().split("-")
    if len(parts) != 2 or not all(parts):
        raise HTTPException(
            status_code=422,
            detail="Crypto symbols must use BASE-QUOTE format",
        )

    pair = f"{parts[0]}/{parts[1]}"
    try:
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.get(
                "https://api.kraken.com/0/public/Ticker",
                params={"pair": pair, "assetVersion": 1},
            )
            response.raise_for_status()
            payload = response.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise HTTPException(
            status_code=502,
            detail="Crypto market data provider returned an invalid response",
        ) from exc

    if not isinstance(payload, dict) or not isinstance(payload.get("error"), list):
        raise HTTPException(
            status_code=502,
            detail="Crypto market data provider returned an invalid response",
        )

    errors = payload["error"]
    if errors:
        if any("Unknown asset pair" in str(error) for error in errors):
            raise HTTPException(status_code=404, detail="Crypto pair not found")
        raise HTTPException(
            status_code=502,
            detail="Crypto market data provider rejected the request",
        )

    result = payload.get("result")
    quote_data = result.get(pair) if isinstance(result, dict) else None
    if not isinstance(quote_data, dict):
        raise HTTPException(status_code=404, detail="Crypto pair not found")

    try:
        price_value = quote_data["c"][0]
        if not isinstance(price_value, str):
            raise TypeError("Provider price must be a decimal string")
        price = Decimal(price_value)
        if not price.is_finite() or price <= 0:
            raise ValueError("Provider price must be positive and finite")

        return Quote(
            asset_type="crypto",
            symbol=f"{parts[0]}-{parts[1]}",
            price=price,
            currency=parts[1],
            source="kraken",
            as_of=datetime.now(UTC).isoformat(),
        )
    except (IndexError, InvalidOperation, KeyError, TypeError, ValueError) as exc:
        raise HTTPException(
            status_code=502,
            detail="Crypto market data provider returned an invalid quote",
        ) from exc


async def get_cached_crypto_quote(symbol: str) -> Quote:
    normalized_symbol = symbol.upper()
    now = monotonic()
    cached = _crypto_quote_cache.get(normalized_symbol)
    if cached is not None:
        expires_at, quote = cached
        if expires_at > now:
            return quote
        del _crypto_quote_cache[normalized_symbol]

    quote = await get_crypto_quote(normalized_symbol)
    _crypto_quote_cache[normalized_symbol] = (
        monotonic() + CRYPTO_QUOTE_CACHE_TTL_SECONDS,
        quote,
    )
    return quote


@app.get("/api/quotes/crypto/{symbol}", response_model=Quote, tags=["quotes"])
async def get_quote(symbol: str) -> Quote:
    if not re.fullmatch(r"[A-Za-z0-9.^=-]{1,15}", symbol):
        raise HTTPException(status_code=422, detail="Invalid crypto pair")

    return await get_cached_crypto_quote(symbol)