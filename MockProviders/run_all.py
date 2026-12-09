"""Concurrent multi-port launcher for all 4 External Mock Provider Services (:9101..:9104)."""
from __future__ import annotations

import asyncio
import sys
from pathlib import Path
import uvicorn

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))


async def _serve_app(app_import: str, port: int):
    config = uvicorn.Config(
        app_import,
        host="0.0.0.0",
        port=port,
        log_level="info",
        access_log=False,
    )
    server = uvicorn.Server(config)
    await server.serve()


async def main():
    print("==================================================================")
    print("  MOCK EXTERNAL PROVIDERS SUITE (4 Independent Protocols)")
    print("  - [9101] EVN Electric      (HMAC-SHA256)      -> http://localhost:9101")
    print("  - [9102] SAWACO Water      (API-Key + XML)    -> http://localhost:9102")
    print("  - [9103] FPT Telecom ISP   (OAuth2 Bearer)    -> http://localhost:9103")
    print("  - [9104] OpenBank/E-Wallet (Account Token)    -> http://localhost:9104")
    print("==================================================================", flush=True)
    await asyncio.gather(
        _serve_app("evn_service.app:app", 9101),
        _serve_app("sawaco_service.app:app", 9102),
        _serve_app("fpt_service.app:app", 9103),
        _serve_app("bank_ewallet_service.app:app", 9104),
    )


if __name__ == "__main__":
    asyncio.run(main())
