import time
from typing import Any


class TTLCache:
    def __init__(self, ttl: int = 86400):
        self._store: dict[str, tuple[Any, float]] = {}
        self.ttl = ttl

    def get(self, key: str) -> Any | None:
        entry = self._store.get(key)
        if entry is None:
            return None
        value, expires_at = entry
        if time.time() > expires_at:
            del self._store[key]
            return None
        return value

    def set(self, key: str, value: Any) -> None:
        self._store[key] = (value, time.time() + self.ttl)

    def delete(self, key: str) -> bool:
        if key in self._store:
            del self._store[key]
            return True
        return False

    def clear(self) -> int:
        count = len(self._store)
        self._store.clear()
        return count

    def keys(self) -> list[str]:
        now = time.time()
        return [k for k, (_, exp) in self._store.items() if exp > now]


# Module-level singleton — import this everywhere
cache = TTLCache()