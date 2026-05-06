import time
from nsepython import *
from config import NSE_HEADERS
import requests

class NSESession:
    """
    Primary: nsepython (handles NSE session natively)
    Fallback: curl_cffi with Chrome impersonation
    """
    BASE_URL = "https://www.nseindia.com"

    def __init__(self):
        try:
            from curl_cffi import requests as curl_requests
            self.session = curl_requests.Session(impersonate="chrome124")
        except Exception:
            self.session = requests.Session()
        self.session.headers.update(NSE_HEADERS)
        self._initialised = False

    def _init_session(self):
        try:
            # nsepython's built-in session initializer
            self.session.get("https://www.nseindia.com", timeout=10)
            time.sleep(0.5)
            self.session.get("https://www.nseindia.com/market-data/live-equity-market", timeout=10)
            time.sleep(0.5)
            self._initialised = True
        except Exception as e:
            print(f"[NSESession] Warning: {e}")

    def get(self, endpoint: str, params: dict = None, retries: int = 2) -> dict | None:
        if not self._initialised:
            self._init_session()

        url = f"{self.BASE_URL}{endpoint}"
        for attempt in range(retries + 1):
            try:
                resp = self.session.get(url, params=params, timeout=15)
                if resp.status_code in (401, 403):
                    self._initialised = False
                    self._init_session()
                    continue
                resp.raise_for_status()
                return resp.json()
            except Exception as e:
                if attempt < retries:
                    time.sleep((attempt + 1) * 2)
                else:
                    print(f"[NSESession] Failed {endpoint}: {e}")
                    return None
        return None

nse = NSESession()