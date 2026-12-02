import asyncio
from datetime import datetime, timezone, timedelta
from api_tradem import TrademClient, TrademAPIError
import os

EMAIL = "EMAIL"
PASSWORD = "HASŁO"
FIREBASE_API_KEY = "API KEY"

# Pełny, nieucięty nagłówek Cookie z Twojego zapytania HTTP/2 200:
SESSION_COOKIE = (
      SESION COOKIE
)

WALLETS = {
    "USD": os.getenv("WALLET_USD_ID", "ddd2d449-4aba-4bd3-871a-0ea007a307c4"),
    "BTC": os.getenv("WALLET_BTC_ID", "b28208ed-02c9-4942-bf1e-2730eb5a28cc"),
    "ETH": os.getenv("WALLET_ETH_ID", "c895d562-4c3d-4eaa-a75c-10099ed4b98b"),
    "ETF": os.getenv("WALLET_ETF_ID", "f3502570-e29c-4904-944d-cc1a57015906"),
}


def calculate_min_exchange_rate(
    source_price_usd: float,
    dest_price_usd: float,
    max_slippage_pct: float = 0.002,
) -> float:
    raw_rate = source_price_usd / dest_price_usd
    return round(raw_rate * (1.0 - max_slippage_pct), 10)


async def main():
    client = TrademClient(
        email=EMAIL,
        password=PASSWORD,
        firebase_api_key=FIREBASE_API_KEY,
        session_cookie=SESSION_COOKIE,
        verbose_urls=True,
    )

    async with client:
        print("\n=== 1. POBRANIE HISTORII WYCENY PORTFELA USD (OSTATNIE 7 DNI) ===")
        now = datetime.now(timezone.utc)
        week_ago = now - timedelta(days=7)

        try:
            usd_valuation = await client.get_wallet_valuation(
                wallet_id=WALLETS["USD"],
                from_time=week_ago,
                to_time=now,
            )
            print("Odpowiedź wyceny USD (200 OK):", usd_valuation)
        except TrademAPIError as e:
            print(f"Błąd pobierania wyceny USD: {e}")

        print("\n=== 2. POBRANIE AKTUALNEGO STANU PORTFELI ===")
        for asset_name, wallet_id in WALLETS.items():
            if wallet_id.startswith("wpisz_"):
                continue
            try:
                latest_state = await client.get_latest_wallet_state(
                    wallet_id=wallet_id,
                    lookback_minutes=1440,
                )
                print(f"[{asset_name}] Najnowszy stan: {latest_state}")
            except TrademAPIError as e:
                print(f"[{asset_name}] Błąd pobierania stanu: {e}")


if __name__ == "__main__":
    asyncio.run(main())
