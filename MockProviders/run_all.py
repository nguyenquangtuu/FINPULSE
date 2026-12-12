"""Concurrent multi-port launcher for all 4 External Mock Provider Services (:9101..:9104)."""
from __future__ import annotations

import asyncio
import os
import subprocess
import sys
from pathlib import Path

ROOT_DIR = Path(__file__).resolve().parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

try:
    import uvicorn
except ModuleNotFoundError:
    # Auto-delegate or bootstrap local MockProviders/.venv if user ran `python run_all.py` with global Python
    local_venv_py = (
        ROOT_DIR / ".venv" / "Scripts" / "python.exe"
        if os.name == "nt"
        else ROOT_DIR / ".venv" / "bin" / "python"
    )
    if Path(sys.executable).resolve() != local_venv_py.resolve():
        if not local_venv_py.exists():
            print("[INFO] Đang tự động khởi tạo môi trường ảo MockProviders/.venv và cài đặt fastapi, uvicorn...")
            subprocess.check_call([sys.executable, "-m", "venv", str(ROOT_DIR / ".venv")])
            subprocess.check_call(
                [str(local_venv_py), "-m", "pip", "install", "-q", "-r", str(ROOT_DIR / "requirements.txt")]
            )
        os.execv(str(local_venv_py), [str(local_venv_py), str(Path(__file__).resolve()), *sys.argv[1:]]) if os.name != "nt" else sys.exit(
            subprocess.call([str(local_venv_py), str(Path(__file__).resolve()), *sys.argv[1:]])
        )
    raise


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
    print("  MOCK EXTERNAL PROVIDERS SUITE (5 Independent Protocols)")
    print("  - [9101] EVN Electric      (HMAC-SHA256)      -> http://localhost:9101")
    print("  - [9102] SAWACO Water      (API-Key + XML)    -> http://localhost:9102")
    print("  - [9103] FPT Telecom ISP   (OAuth2 Bearer)    -> http://localhost:9103")
    print("  - [9104] OpenBank/E-Wallet (Account Token)    -> http://localhost:9104")
    print("  - [9105] TDTU Tuition      (Partner Secret)   -> http://localhost:9105")
    print("==================================================================", flush=True)
    await asyncio.gather(
        _serve_app("evn_service.app:app", 9101),
        _serve_app("sawaco_service.app:app", 9102),
        _serve_app("fpt_service.app:app", 9103),
        _serve_app("bank_ewallet_service.app:app", 9104),
        _serve_app("tdtu_service.app:app", 9105),
    )


if __name__ == "__main__":
    asyncio.run(main())
