import asyncio
from datetime import datetime, timezone, timedelta
from api_tradem import TrademClient, TrademAPIError
import os

EMAIL = "EMAIL"
PASSWORD = "HASŁO"
FIREBASE_API_KEY = "API KEY"

# Pełny, nieucięty nagłówek Cookie z Twojego zapytania HTTP/2 200:
SESSION_COOKIE = (
    "cryptobrawl.AuthUserTokens=IntcImlkVG9rZW5cIjpcImV5SmhiR2NpT2lKU1V6STFOaUlzSW10cFpDSTZJamd4T0RBMVpUYzJabVExWm1FeVptUTVNV015WW1Jek9XVTBZamRsWmpBMU5EWTVZbVJrWTJVaUxDSjBlWEFpT2lKS1YxUWlmUS5leUp1WVcxbElqb2lTbUZyZFdJZ3hacDNhV0ZqYTJraUxDSnBjM01pT2lKb2RIUndjem92TDNObFkzVnlaWFJ2YTJWdUxtZHZiMmRzWlM1amIyMHZZM0o1Y0hSdk1qTXROV0ZsTVRFaUxDSmhkV1FpT2lKamNubHdkRzh5TXkwMVlXVXhNU0lzSW1GMWRHaGZkR2x0WlNJNk1UYzVOakUxTmpnd01pd2lkWE5sY2w5cFpDSTZJakJoUW10MWRFUkNNRTlaY1dOWFpFOXpjbEpGWTNKT2RGcHJZaklpTENKemRXSWlPaUl3WVVKcmRYUkVRakJQV1hGalYyUlBjM0pTUldOeVRuUmFhMkl5SWl3aWFXRjBJam94TnprMk1UVTJPREF5TENKbGVIQWlPakUzT1RZeE5qQTBNRElzSW1WdFlXbHNJam9pYWk1emQybGhZMnRwUUhOMGRXUmxiblF1ZFhjdVpXUjFMbkJzSWl3aVpXMWhhV3hmZG1WeWFXWnBaV1FpT25SeWRXVXNJbVpwY21WaVlYTmxJanA3SW1sa1pXNTBhWFJwWlhNaU9uc2laVzFoYVd3aU9sc2lhaTV6ZDJsaFkydHBRSE4wZFdSbGJuUXVkWGN1WldSMUxuQnNJbDE5TENKemFXZHVYMmx1WDNCeWIzWnBaR1Z5SWpvaVkzVnpkRzl0SW4xOS5jT3EzeklyUkNTU0NERklMNVpLRHR1V0VvUkZreHJrX2E3NDFXSDRpeDRvZGpVa3JqRGtYc3JqRDhQbnZIY2d4VE9qYmRtM0J4SjZWeG5faXhja0tRVmFHRFpxRHBWMkZTd2ZQZ0YxaEpLTmtsWWVILU9QZllBcTAtTVk2Vmtjai1OMlk2NWoyUE1ONW5IRW1kRDAyOEp6NjlCUDU5dXJQU3FQRTNFaVcxWTRaclZxUnhhNlNnRmQ5blo1Y0FMUjNxZThwUjRHUzd3SEhYblhqbDJYNE5OLTduQjQzb2Nidk9Xb1J3c2FCakExMWRZOC1mSzAyMEZZVXVtZUJSeXgxTXd0bkVDRk5VX3dNbEhib1B0OTVxQ1laWkRtbzlXRVZkM2NxWEJoSTlvYXVpd1JiRC1uSEtUenQ0ckU2VG1vZVU4RlRuMm1acW16RVFseEJkaWFNMEFcIixcInJlZnJlc2hUb2tlblwiOlwiQU1mLXZCeC03NmVUbkFQSGhEdXI2SnF0endyOTkwSl9kTTdJdml5VDVxVlBsMHRPb0xCN181M19CUlp3WnpTeGVDTF9nMXZEWU1tLUs1Mmw4WXVMOHVtUXAwaGFOaDlmblY2dVlBdlJtcW1VSVNTMFZUWUljVmlRemtLM0Jyd0xGYXRyM1hWaVhTaE9FcmRnd1puWnVlQXRzZFA5VlN2NnUyd2d3N0dIUmVTUFotWUZPd081aERjXCJ9Ig==; "
    "cryptobrawl.AuthUserTokens.sig=_Hy5KV8e03fqDWlUnTWFMOtLe0s; "
    "cryptobrawl.AuthUser=IntcImlkXCI6XCIwYUJrdXREQjBPWXFjV2RPc3JSRWNyTnRaa2IyXCIsXCJjbGFpbXNcIjp7fSxcImVtYWlsXCI6XCJqLnN3aWFja2lAc3R1ZGVudC51dy5lZHUucGxcIixcImVtYWlsVmVyaWZpZWRcIjp0cnVlLFwidGVuYW50SWRcIjpudWxsLFwicGhvbmVOdW1iZXJcIjpudWxsLFwiZGlzcGxheU5hbWVcIjpcIkpha3ViIMWad2lhY2tpXCIsXCJwaG90b1VSTFwiOm51bGwsXCJjbGllbnRJbml0aWFsaXplZFwiOmZhbHNlfSI=; "
    "cryptobrawl.AuthUser.sig=z_481Xk212KDgt7GTQ_X7s5D-Y4"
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
