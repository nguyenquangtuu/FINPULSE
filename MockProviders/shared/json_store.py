from __future__ import annotations

import asyncio
import copy
import json
import os
from pathlib import Path
from typing import Any, Callable, Dict


class AtomicJsonStore:
    """Lightweight, crash-safe JSON file datastore for Mock External Providers.

    Features:
    - In-memory RAM cache with automatic `st_mtime` check (hot-reloads instantly if edited manually in VS Code).
    - `asyncio.Lock` serialization for concurrent mutations.
    - Atomic temp-file write + `os.replace()` so the JSON file is never corrupted or truncated.
    """

    def __init__(self, file_path: Path | str, default_factory: Callable[[], Dict[str, Any]]):
        self.file_path = Path(file_path)
        self._default_factory = default_factory
        self._lock = asyncio.Lock()
        self._cache: Dict[str, Any] | None = None
        self._mtime: float = -1.0
        self._ensure_initialized_sync()

    def _ensure_initialized_sync(self) -> None:
        self.file_path.parent.mkdir(parents=True, exist_ok=True)
        if not self.file_path.exists():
            seed = self._default_factory()
            self._write_atomic_sync(seed)
            self._cache = copy.deepcopy(seed)
            self._mtime = self.file_path.stat().st_mtime

    def _write_atomic_sync(self, payload: Dict[str, Any]) -> None:
        tmp_path = self.file_path.with_suffix(self.file_path.suffix + ".tmp")
        encoded = json.dumps(payload, ensure_ascii=False, indent=2)
        tmp_path.write_text(encoded, encoding="utf-8")
        os.replace(tmp_path, self.file_path)

    def _read_fresh_if_needed_sync(self) -> Dict[str, Any]:
        if not self.file_path.exists():
            self._ensure_initialized_sync()
        stat = self.file_path.stat()
        if self._cache is None or stat.st_mtime != self._mtime:
            try:
                raw = self.file_path.read_text(encoding="utf-8")
                self._cache = json.loads(raw)
                self._mtime = stat.st_mtime
            except Exception:
                seed = self._default_factory()
                self._write_atomic_sync(seed)
                self._cache = seed
                self._mtime = self.file_path.stat().st_mtime
        return copy.deepcopy(self._cache)

    async def read(self) -> Dict[str, Any]:
        async with self._lock:
            return await asyncio.to_thread(self._read_fresh_if_needed_sync)

    async def mutate(self, mutator: Callable[[Dict[str, Any]], Any]) -> Any:
        async with self._lock:
            data = await asyncio.to_thread(self._read_fresh_if_needed_sync)
            result = mutator(data)
            await asyncio.to_thread(self._write_atomic_sync, data)
            self._cache = copy.deepcopy(data)
            self._mtime = self.file_path.stat().st_mtime
            return result
