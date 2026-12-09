import os


def main() -> None:
    import uvicorn

    uvicorn.run(
        "market_data_service.main:app",
        host=os.getenv("HOST", "127.0.0.1"),
        port=int(os.getenv("PORT", "8000")),
    )
