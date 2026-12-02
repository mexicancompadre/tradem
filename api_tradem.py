import os
import time
import asyncio
import logging
from datetime import datetime, timezone, timedelta
from typing import Any
import httpx

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(message)s",
)
logger = logging.getLogger(__name__)


class TrademAPIError(Exception):
    """Wyjątek zgłaszany przy błędach autoryzacji lub zapytań do API trade'm."""
    pass


class TrademClient:
    """
    Asynchroniczny klient obsługujący endpointy API platformy trade'm:
    - Autoryzacja Firebase (idToken + odświeżanie refreshToken)
    - Obsługa sesji przeglądarkowej UI (cryptobrawl.AuthUserTokens Cookie)
    - Historia i wycena portfela: GET /ui/api/wallet/{wallet_id}/valuation
    - Egzekucja transakcji: POST /api/transaction (lub /ui/api/transaction)
    """

    FIREBASE_LOGIN_URL = "https://identitytoolkit.googleapis.com/v1/accounts:signInWithPassword"
    FIREBASE_REFRESH_URL = "https://securetoken.googleapis.com/v1/token"

    def __init__(
        self,
        email: str | None = None,
        password: str | None = None,
        firebase_api_key: str | None = None,
        account_id: str | None = None,
        session_cookie: str | None = None,
        base_url: str = "https://platform.tradem.online",
        tx_base_url: str = "https://platform.tradem.online",
        verify_ssl: bool = False,
        timeout: float = 10.0,
        verbose_urls: bool = True,
    ):
        self.email = email or os.getenv("TRADEM_EMAIL", "")
        self.password = password or os.getenv("TRADEM_PASSWORD", "")
        self.firebase_api_key = firebase_api_key or os.getenv("TRADEM_FIREBASE_KEY", "")
        self.account_id = account_id or os.getenv("TRADEM_ACCOUNT_ID", "")
        self.session_cookie = session_cookie.strip() if session_cookie else os.getenv("TRADEM_SESSION_COOKIE")

        self.base_url = base_url.rstrip("/")
        self.tx_base_url = tx_base_url.rstrip("/")
        self.verbose_urls = verbose_urls

        self._id_token: str | None = None
        self._refresh_token: str | None = None
        self._token_expires_at: float = 0.0
        self._auth_lock = asyncio.Lock()

        self._client = httpx.AsyncClient(verify=verify_ssl, timeout=timeout)

    def _log_request_url(self, method: str, full_url: str) -> None:
        if self.verbose_urls:
            print(f"[HTTP {method}] Łączenie z: {full_url}")

    async def close(self) -> None:
        await self._client.aclose()

    async def __aenter__(self) -> "TrademClient":
        if self.email and self.password and self.firebase_api_key:
            await self.login()
        return self

    async def __aexit__(self, exc_type, exc_val, exc_tb) -> None:
        await self.close()

    # =========================================================================
    # 1. AUTORYZACJA (Firebase Identity Toolkit)
    # =========================================================================

    async def login(self) -> dict[str, Any]:
        """Loguje użytkownika w Firebase i zapisuje idToken oraz refreshToken."""
        if not self.email or not self.password or not self.firebase_api_key:
            raise TrademAPIError(
                "Brak poświadczeń (email, password lub firebase_api_key) przekazanych do TrademClient."
            )

        payload = {
            "email": self.email,
            "password": self.password,
            "returnSecureToken": True,
        }
        params = {"key": self.firebase_api_key}

        req = self._client.build_request("POST", self.FIREBASE_LOGIN_URL, params=params, json=payload)
        self._log_request_url("POST", str(req.url))

        resp = await self._client.send(req)
        if resp.status_code != 200:
            raise TrademAPIError(f"Błąd logowania Firebase ({resp.status_code}): {resp.text}")

        data = resp.json()
        self._id_token = data["idToken"]
        self._refresh_token = data.get("refreshToken")
        expires_in = int(data.get("expiresIn", 3600))
        self._token_expires_at = time.time() + expires_in - 120

        logger.info("Zalogowano pomyślnie do Firebase.")
        return data

    async def refresh_auth_token(self) -> None:
        """Odświeża wygasający idToken przy użyciu refreshToken (lub ponawia logowanie)."""
        if not self._refresh_token:
            await self.login()
            return

        payload = {
            "grant_type": "refresh_token",
            "refresh_token": self._refresh_token,
        }
        params = {"key": self.firebase_api_key}

        req = self._client.build_request("POST", self.FIREBASE_REFRESH_URL, params=params, data=payload)
        self._log_request_url("POST", str(req.url))

        resp = await self._client.send(req)
        if resp.status_code != 200:
            logger.warning("Odświeżanie tokena nie powiodło się, ponawiam pełne logowanie.")
            await self.login()
            return

        data = resp.json()
        self._id_token = data["id_token"]
        self._refresh_token = data.get("refresh_token", self._refresh_token)
        expires_in = int(data.get("expires_in", 3600))
        self._token_expires_at = time.time() + expires_in - 120

    async def _get_auth_headers(self, referer: str | None = None) -> dict[str, str]:
        """Buduje nagłówki zgodne z przeglądarką + Bearer token Firebase."""
        async with self._auth_lock:
            if self.email and self.password and self.firebase_api_key:
                if not self._id_token:
                    await self.login()
                elif time.time() >= self._token_expires_at:
                    await self.refresh_auth_token()

        headers: dict[str, str] = {
            "Accept": "application/json, text/plain, */*",
            "Content-Type": "application/json",
            "Origin": self.base_url,
            "Referer": referer or f"{self.base_url}/dashboard",
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:161.0) Gecko/20100101 Firefox/161.0",
        }
        if self._id_token:
            headers["Authorization"] = f"Bearer {self._id_token}"
        if self.session_cookie:
            headers["Cookie"] = self.session_cookie
        return headers

    # =========================================================================
    # 2. HISTORIA I WYCENA PORTFELA (GET /ui/api/wallet/{wallet_id}/valuation)
    # =========================================================================

    @staticmethod
    def _format_iso_utc(dt: datetime | str | None) -> str | None:
        if dt is None:
            return None
        if isinstance(dt, str):
            return dt
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"

    async def get_wallet_valuation(
        self,
        wallet_id: str,
        from_time: datetime | str | None = None,
        to_time: datetime | str | None = None,
        limit: int | None = None,
        offset: int | None = None,
    ) -> dict[str, Any] | list[dict[str, Any]]:
        """
        Pobiera historię wyceny dla wskazanego portfela:
        GET /ui/api/wallet/{wallet_id}/valuation?from=...&to=...
        """
        query_params: dict[str, Any] = {}
        from_iso = self._format_iso_utc(from_time)
        to_iso = self._format_iso_utc(to_time)

        if from_iso is not None:
            query_params["from"] = from_iso
        if to_iso is not None:
            query_params["to"] = to_iso
        if limit is not None:
            query_params["limit"] = limit
        if offset is not None:
            query_params["offset"] = offset

        referer = f"{self.base_url}/dashboard/wallets/{wallet_id}"
        headers = await self._get_auth_headers(referer=referer)
        url = f"{self.base_url}/ui/api/wallet/{wallet_id}/valuation"

        req = self._client.build_request("GET", url, headers=headers, params=query_params)
        self._log_request_url("GET", str(req.url))
        resp = await self._client.send(req)

        if resp.status_code != 200:
            raise TrademAPIError(
                f"Błąd pobierania wyceny portfela {wallet_id} ({resp.status_code}): {resp.text}"
            )

        return resp.json()

    async def get_latest_wallet_state(
        self,
        wallet_id: str,
        lookback_minutes: int = 1440,
    ) -> dict[str, Any] | None:
        """
        Metoda pomocnicza: pobiera najnowszą migawkę stanu/wyceny portfela.
        """
        now = datetime.now(timezone.utc)
        start = now - timedelta(minutes=lookback_minutes)

        data = await self.get_wallet_valuation(
            wallet_id=wallet_id,
            from_time=start,
            to_time=now,
        )
        if isinstance(data, list):
            return data[-1] if data else None
        if isinstance(data, dict):
            for key in ("data", "valuations", "items", "history"):
                if key in data and isinstance(data[key], list):
                    return data[key][-1] if data[key] else None
        return data

    # =========================================================================
    # 3. EGZEKUCJA TRANSAKCJI (POST /api/transaction)
    # =========================================================================

    async def execute_transaction(
        self,
        source_wallet_id: str,
        dest_wallet_id: str,
        amount_from_source: float | None = None,
        amount_to_dest: float | None = None,
        exchange_rate: float | None = None,
        use_ui_endpoint: bool = False,
    ) -> dict[str, Any]:
        """
        Wysyła zlecenie wymiany środków między dwoma portfelami na platformie trade'm.
        """
        if (amount_from_source is None) == (amount_to_dest is None):
            raise ValueError(
                "Musisz podać dokładnie jeden z parametrów: 'amount_from_source' albo 'amount_to_dest'."
            )

        payload: dict[str, Any] = {
            "sourceWalletId": source_wallet_id,
            "destWalletId": dest_wallet_id,
        }
        if amount_from_source is not None:
            payload["amountFromSourceWallet"] = float(amount_from_source)
        if amount_to_dest is not None:
            payload["amountToDestWallet"] = float(amount_to_dest)
        if exchange_rate is not None:
            payload["exchangeRate"] = float(exchange_rate)

        headers = await self._get_auth_headers()
        endpoint = "/ui/api/transaction" if use_ui_endpoint else "/api/transaction"
        url = f"{self.tx_base_url}{endpoint}"

        req = self._client.build_request("POST", url, headers=headers, json=payload)
        self._log_request_url("POST", str(req.url))
        resp = await self._client.send(req)

        if resp.status_code == 401:
            await self.login()
            headers = await self._get_auth_headers()
            req = self._client.build_request("POST", url, headers=headers, json=payload)
            self._log_request_url("POST", str(req.url))
            resp = await self._client.send(req)

        if resp.status_code not in (200, 201):
            raise TrademAPIError(
                f"Błąd egzekucji transakcji ({resp.status_code}): {resp.text} | Payload: {payload}"
            )

        return resp.json()
