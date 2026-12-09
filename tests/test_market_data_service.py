import importlib

import httpx
import pytest
from fastapi.testclient import TestClient

from market_data_service.main import _crypto_quote_cache, app

client = TestClient(app)
service_module = importlib.import_module("market_data_service.main")


@pytest.fixture(autouse=True)
def clear_crypto_quote_cache():
    _crypto_quote_cache.clear()
    yield
    _crypto_quote_cache.clear()


def test_crypto_quote_returns_normalized_contract(respx_mock) -> None:
    provider_request = respx_mock.get(
        "https://api.kraken.com/0/public/Ticker",
        params={"pair": "BTC/USD", "assetVersion": "1"},
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "error": [],
                "result": {
                    "BTC/USD": {
                        "c": ["67123.450000000000000001", "0.001"],
                    }
                },
            },
        )
    )

    response = client.get("/api/quotes/crypto/BTC-USD")

    assert response.status_code == 200
    assert provider_request.called
    assert response.json()["asset_type"] == "crypto"
    assert response.json()["symbol"] == "BTC-USD"
    assert response.json()["price"] == "67123.450000000000000001"
    assert response.json()["currency"] == "USD"
    assert response.json()["source"] == "kraken"
    assert response.json()["as_of"].endswith("+00:00")


def test_stock_quote_route_is_not_available() -> None:
    response = client.get("/api/quotes/stocks/AAPL")

    assert response.status_code == 404


def test_crypto_quote_is_cached_for_30_seconds(respx_mock) -> None:
    provider_request = respx_mock.get(
        "https://api.kraken.com/0/public/Ticker",
        params={"pair": "BTC/USD", "assetVersion": "1"},
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "error": [],
                "result": {"BTC/USD": {"c": ["67123.45", "0.001"]}},
            },
        )
    )

    first_response = client.get("/api/quotes/crypto/BTC-USD")
    second_response = client.get("/api/quotes/crypto/BTC-USD")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json() == first_response.json()
    assert provider_request.call_count == 1


def test_crypto_quote_refreshes_after_cache_expires(
    monkeypatch, respx_mock
) -> None:
    current_time = [100.0]
    monkeypatch.setattr(
        service_module,
        "monotonic",
        lambda: current_time[0],
    )
    provider_request = respx_mock.get(
        "https://api.kraken.com/0/public/Ticker",
        params={"pair": "BTC/USD", "assetVersion": "1"},
    ).mock(
        return_value=httpx.Response(
            200,
            json={
                "error": [],
                "result": {"BTC/USD": {"c": ["67123.45", "0.001"]}},
            },
        )
    )

    first_response = client.get("/api/quotes/crypto/BTC-USD")
    current_time[0] += 31
    second_response = client.get("/api/quotes/crypto/BTC-USD")

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert provider_request.call_count == 2


def test_crypto_quote_returns_not_found_for_unknown_pair(respx_mock) -> None:
    respx_mock.get("https://api.kraken.com/0/public/Ticker").mock(
        return_value=httpx.Response(
            200,
            json={"error": ["EQuery:Unknown asset pair"], "result": {}},
        )
    )

    response = client.get("/api/quotes/crypto/NOTREAL-USD")

    assert response.status_code == 404
    assert response.json()["detail"] == "Crypto pair not found"


def test_crypto_quote_rejects_malformed_provider_data(respx_mock) -> None:
    respx_mock.get("https://api.kraken.com/0/public/Ticker").mock(
        return_value=httpx.Response(
            200,
            json={
                "error": [],
                "result": {"BTC/USD": {"c": ["not-a-price", "0.001"]}},
            },
        )
    )

    response = client.get("/api/quotes/crypto/BTC-USD")

    assert response.status_code == 502
    assert response.json()["detail"] == (
        "Crypto market data provider returned an invalid quote"
    )
