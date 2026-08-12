import os
import time
import pickle
import json
from config import CACHE_DIR, CACHE_EXPIRY_HOURS

class LocalCache:
    def __init__(self):
        if not os.path.exists(CACHE_DIR):
            os.makedirs(CACHE_DIR)

    def _get_path(self, ticker, ext):
        # Sanitize filename (remove characters that are invalid on Windows)
        safe_ticker = ticker.replace(".", "_").replace("/", "_").replace("\\", "_")
        return os.path.join(CACHE_DIR, f"{safe_ticker}.{ext}")

    def is_expired(self, filepath):
        if not os.path.exists(filepath):
            return True
        file_age_hours = (time.time() - os.path.getmtime(filepath)) / 3600.0
        return file_age_hours > CACHE_EXPIRY_HOURS

    def get_dataframe(self, ticker):
        path = this_path = self._get_path(ticker, "pkl")
        if not os.path.exists(path) or self.is_expired(path):
            return None
        try:
            with open(path, "rb") as f:
                return pickle.load(f)
        except Exception:
            return None

    def set_dataframe(self, ticker, df):
        path = self._get_path(ticker, "pkl")
        try:
            with open(path, "wb") as f:
                pickle.dump(df, f)
            return True
        except Exception:
            return False

    def get_dict(self, ticker):
        path = self._get_path(ticker, "json")
        if not os.path.exists(path) or self.is_expired(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return None

    def set_dict(self, ticker, data):
        path = self._get_path(ticker, "json")
        try:
            with open(path, "w", encoding="utf-8") as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            return True
        except Exception:
            return False

    def clear(self):
        if os.path.exists(CACHE_DIR):
            for file in os.listdir(CACHE_DIR):
                file_path = os.path.join(CACHE_DIR, file)
                try:
                    if os.path.isfile(file_path):
                        os.unlink(file_path)
                except Exception:
                    pass
