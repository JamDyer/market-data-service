# Market Data Service

Market Data Service is a small FastAPI application that provides a consistent quote
API for the portfolio service. It retrieves crypto quotes from Kraken.

## Features

- Health check endpoint
- Crypto quotes through the Kraken public API
- Normalized crypto quote response
- In-memory crypto quote cache with a 30-second TTL
- Interactive Swagger and ReDoc API documentation

## Requirements

- Python 3.12 or newer
- [uv](https://docs.astral.sh/uv/)
Crypto quote requests do not require an API key.

## Setup

From the `market-data-service` directory:

```powershell
uv sync
```

## Running the Service

Start the service through the project entry point:

```powershell
uv run market-data-service
```

The service listens on `127.0.0.1:8000` by default.

To customize the host or port:

```powershell
$env:HOST="0.0.0.0"
$env:PORT="8080"
uv run market-data-service
```

You can also use Uvicorn directly:

```powershell
uv run uvicorn market_data_service.main:app --reload
```

## API

### Health check

```http
GET /health
```

Example:

```powershell
curl http://127.0.0.1:8000/health
```

Response:

```json
{
  "status": "ok"
}
```

### Get a quote

```http
GET /api/quotes/crypto/{symbol}
```

Use a base and quote symbol separated by a hyphen:

```powershell
curl http://127.0.0.1:8000/api/quotes/crypto/BTC-USD
```

Example response:

```json
{
  "asset_type": "crypto",
  "symbol": "BTC-USD",
  "price": "67123.45",
  "currency": "USD",
  "source": "kraken",
  "as_of": "2026-12-01T17:05:01.613000+00:00"
}
```

Crypto quotes are cached in memory for 30 seconds. A cache is local to each
running service instance.

### Response model

| Field | Type | Description |
| --- | --- | --- |
| `asset_type` | `crypto` | Type of requested asset |
| `symbol` | string | Normalized crypto pair |
| `price` | decimal string | Latest returned price without binary floating-point rounding |
| `currency` | string | Quote currency |
| `source` | string | Market data provider |
| `as_of` | string | UTC timestamp when the quote was retrieved |

### Common errors

| Status | Meaning |
| --- | --- |
| `404` | The requested quote or crypto pair was not found |
| `422` | The crypto pair format is invalid |
| `502` | The provider rejected the request or returned invalid data |

## API Documentation

While the service is running, open:

- Swagger UI: <http://127.0.0.1:8000/docs>
- ReDoc: <http://127.0.0.1:8000/redoc>
- OpenAPI schema: <http://127.0.0.1:8000/openapi.json>

## Testing

Install development dependencies and run the test suite:

```powershell
uv sync --dev
uv run pytest
```

To run the linter:

```powershell
uv run ruff check .
```

## Project Structure

```text
market-data-service/
├── src/
│   └── market_data_service/
│       ├── __init__.py
│       └── main.py
├── tests/
│   └── test_market_data_service.py
├── pyproject.toml
└── uv.lock
```
