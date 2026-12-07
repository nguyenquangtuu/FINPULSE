"""
FINPULSE Local Development Runner (Hot-Reload FE + BE)
Chạy trực tiếp các microservice Backend (uvicorn --reload) và Frontend (Vite HMR)
trên máy host, giữ nguyên các port chuẩn (3000, 8000..8007) kết nối tới hạ tầng
Docker (MySQL:8552, MinIO:9000, Mailpit:1025) để sửa code tự reload tức thì.

Cách dùng:
  python Backend/scripts/dev_runner.py                  # Chạy toàn bộ FE + BE
  python Backend/scripts/dev_runner.py --no-cron        # Bỏ qua cron-worker
  python Backend/scripts/dev_runner.py gateway auth fe  # Chỉ chạy một số service
"""

from __future__ import annotations

import argparse
import asyncio
import os
import shutil
import signal
import socket
import subprocess
import sys
from pathlib import Path
from typing import Dict, List, Tuple

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

ROOT_DIR = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT_DIR / "Backend"
FRONTEND_DIR = ROOT_DIR / "Frontend"
PYTHON_EXE = (
    str(Path(sys.executable).with_name("python.exe"))
    if sys.executable.lower().endswith("pythonw.exe")
    else sys.executable
)

ANSI_RESET = "\033[0m"
COLORS = [
    "\033[96m",  # Cyan
    "\033[92m",  # Green
    "\033[93m",  # Yellow
    "\033[95m",  # Magenta
    "\033[94m",  # Blue
    "\033[36m",  # Dark Cyan
    "\033[32m",  # Dark Green
    "\033[33m",  # Dark Yellow
    "\033[91m",  # Bright Red
]


def load_dotenv_file(filepath: Path) -> Dict[str, str]:
    values: Dict[str, str] = {}
    if not filepath.exists():
        return values
    for raw_line in filepath.read_text(encoding="utf-8", errors="ignore").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        values[k.strip()] = v.strip().strip('"').strip("'")
    return values


def build_local_env_val(key: str, default: str) -> str:
    dotenv = load_dotenv_file(BACKEND_DIR / ".env")
    return os.environ.get(key) or dotenv.get(key, default)


def build_local_env() -> Dict[str, str]:
    dotenv = load_dotenv_file(BACKEND_DIR / ".env")
    env = os.environ.copy()

    mysql_password = dotenv.get("MYSQL_ROOT_PASSWORD", "rootpassword")
    jwt_secret = dotenv.get("JWT_SECRET", "finpulse_jwt_super_secret_key_2026")
    internal_key = dotenv.get("INTERNAL_SERVICE_KEY", "finpulse_internal_service_secret_token_2026")
    minio_user = dotenv.get("MINIO_ROOT_USER", "minioadmin")
    minio_password = dotenv.get("MINIO_ROOT_PASSWORD", "miniopassword")

    env.update(
        {
            "PYTHONUTF8": "1",
            "PYTHONIOENCODING": "utf-8",
            "PYTHONUNBUFFERED": "1",
            # Secrets & CORS
            "JWT_SECRET": jwt_secret,
            "INTERNAL_SERVICE_KEY": internal_key,
            "CORS_ORIGINS": dotenv.get("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000"),
            # MySQL (Docker infra exposed on 8552)
            "MYSQL_HOST": "127.0.0.1",
            "MYSQL_PORT": "8552",
            "MYSQL_USER": "root",
            "MYSQL_PASSWORD": mysql_password,
            # Mailpit SMTP (Docker infra exposed on 1025)
            "SMTP_HOST": "127.0.0.1",
            "SMTP_PORT": "1025",
            "MAIL_FROM": "noreply@finpulse.local",
            # MinIO Object Storage (Docker infra exposed on 9000)
            "MINIO_ENDPOINT": "127.0.0.1:9000",
            "MINIO_PUBLIC_ENDPOINT": "localhost:9000",
            "MINIO_ACCESS_KEY": minio_user,
            "MINIO_SECRET_KEY": minio_password,
            "MINIO_BUCKET": "finance-attachments",
            "MINIO_SECURE": "false",
            # Localhost Inter-Service URLs
            "FRONTEND_URL": "http://localhost:3000",
            "AUTH_SERVICE_URL": "http://127.0.0.1:8001",
            "FINANCE_SERVICE_URL": "http://127.0.0.1:8002",
            "CATEGORY_SERVICE_URL": "http://127.0.0.1:8003",
            "ANALYTICS_SERVICE_URL": "http://127.0.0.1:8004",
            "ATTACHMENT_SERVICE_URL": "http://127.0.0.1:8005",
            "NOTIFICATION_SERVICE_URL": "http://127.0.0.1:8007",
        }
    )
    # Remove global PORT / MYSQL_DATABASE so each service uses its own DB & port
    env.pop("PORT", None)
    env.pop("MYSQL_DATABASE", None)
    return env


def get_npm_cmd() -> str:
    if sys.platform == "win32":
        return shutil.which("npm.cmd") or shutil.which("npm") or "npm.cmd"
    return shutil.which("npm") or "npm"


def get_service_specs() -> List[Dict]:
    uvicorn_base = [PYTHON_EXE, "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0"]
    return [
        {
            "key": "auth",
            "aliases": {"auth", "auth-service"},
            "label": "auth:8001",
            "port": 8001,
            "cwd": BACKEND_DIR / "auth-service",
            "cmd": [*uvicorn_base, "--port", "8001", "--reload", "--reload-dir", "app"],
            "env": {
                "PORT": "8001",
                "MYSQL_DATABASE": "auth_db",
                "MYSQL_USER": build_local_env_val("AUTH_DB_USER", "auth_svc"),
                "MYSQL_PASSWORD": build_local_env_val("AUTH_DB_PASSWORD", "finpulse_auth_db_pass_2026"),
            },
        },
        {
            "key": "finance",
            "aliases": {"finance", "finance-core", "finance-core-service"},
            "label": "finance:8002",
            "port": 8002,
            "cwd": BACKEND_DIR / "finance-core-service",
            "cmd": [*uvicorn_base, "--port", "8002", "--reload", "--reload-dir", "app"],
            "env": {
                "PORT": "8002",
                "MYSQL_DATABASE": "finance_db",
                "MYSQL_USER": build_local_env_val("FINANCE_DB_USER", "finance_svc"),
                "MYSQL_PASSWORD": build_local_env_val("FINANCE_DB_PASSWORD", "finpulse_finance_db_pass_2026"),
            },
        },
        {
            "key": "category",
            "aliases": {"category", "category-service"},
            "label": "category:8003",
            "port": 8003,
            "cwd": BACKEND_DIR / "category-service",
            "cmd": [*uvicorn_base, "--port", "8003", "--reload", "--reload-dir", "app"],
            "env": {
                "PORT": "8003",
                "MYSQL_DATABASE": "category_db",
                "MYSQL_USER": build_local_env_val("CATEGORY_DB_USER", "category_svc"),
                "MYSQL_PASSWORD": build_local_env_val("CATEGORY_DB_PASSWORD", "finpulse_category_db_pass_2026"),
            },
        },
        {
            "key": "analytics",
            "aliases": {"analytics", "analytics-service"},
            "label": "analytics:8004",
            "port": 8004,
            "cwd": BACKEND_DIR / "analytics-service",
            "cmd": [*uvicorn_base, "--port", "8004", "--reload", "--reload-dir", "app"],
            "env": {"PORT": "8004"},
        },
        {
            "key": "attachment",
            "aliases": {"attachment", "attachment-service"},
            "label": "attach:8005",
            "port": 8005,
            "cwd": BACKEND_DIR / "attachment-service",
            "cmd": [*uvicorn_base, "--port", "8005", "--reload", "--reload-dir", "app"],
            "env": {
                "PORT": "8005",
                "MYSQL_DATABASE": "attachment_db",
                "MYSQL_USER": build_local_env_val("ATTACHMENT_DB_USER", "attachment_svc"),
                "MYSQL_PASSWORD": build_local_env_val("ATTACHMENT_DB_PASSWORD", "finpulse_attachment_db_pass_2026"),
            },
        },
        {
            "key": "notification",
            "aliases": {"notification", "notification-service", "notify"},
            "label": "notify:8007",
            "port": 8007,
            "cwd": BACKEND_DIR / "notification-service",
            "cmd": [*uvicorn_base, "--port", "8007", "--reload", "--reload-dir", "app"],
            "env": {
                "PORT": "8007",
                "MYSQL_DATABASE": "notification_db",
                "MYSQL_USER": build_local_env_val("NOTIFICATION_DB_USER", "notification_svc"),
                "MYSQL_PASSWORD": build_local_env_val("NOTIFICATION_DB_PASSWORD", "finpulse_notification_db_pass_2026"),
            },
        },
        {
            "key": "gateway",
            "aliases": {"gateway", "api-gateway", "gw"},
            "label": "gateway:8000",
            "port": 8000,
            "cwd": BACKEND_DIR / "api-gateway",
            "cmd": [*uvicorn_base, "--port", "8000", "--reload", "--reload-dir", "app"],
            "env": {"PORT": "8000"},
        },
        {
            "key": "cron",
            "aliases": {"cron", "cron-worker"},
            "label": "cron-worker",
            "port": None,
            "cwd": BACKEND_DIR / "cron-worker",
            "cmd": [PYTHON_EXE, "-m", "app.main"],
            "env": {},
        },
        {
            "key": "frontend",
            "aliases": {"frontend", "fe", "web"},
            "label": "frontend:3000",
            "port": 3000,
            "cwd": FRONTEND_DIR,
            "cmd": [get_npm_cmd(), "run", "dev"],
            "env": {},
        },
    ]


def is_port_open(host: str, port: int) -> bool:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.5)
        return s.connect_ex((host, port)) == 0


def kill_tree(pid: int) -> None:
    if sys.platform == "win32":
        subprocess.run(
            ["taskkill", "/F", "/T", "/PID", str(pid)],
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        try:
            os.killpg(os.getpgid(pid), signal.SIGTERM)
        except Exception:
            try:
                os.kill(pid, signal.SIGTERM)
            except Exception:
                pass


_LOG_FILE_HANDLE = None
_USE_COLOR = True


def emit_log(msg: str) -> None:
    if sys.stdout is not None:
        try:
            print(msg, flush=True)
        except Exception:
            pass
    if _LOG_FILE_HANDLE is not None:
        try:
            _LOG_FILE_HANDLE.write(msg + "\n")
            _LOG_FILE_HANDLE.flush()
        except Exception:
            pass


async def stream_output(stream: asyncio.StreamReader, prefix: str) -> None:
    while True:
        line = await stream.readline()
        if not line:
            break
        text = line.decode("utf-8", errors="replace").rstrip()
        if text:
            emit_log(f"{prefix} {text}")


async def wait_for_mysql(env: Dict[str, str], timeout_sec: int = 45) -> None:
    try:
        import aiomysql
    except ImportError:
        return

    host = env.get("MYSQL_HOST", "127.0.0.1")
    port = int(env.get("MYSQL_PORT", "8552"))
    user = env.get("MYSQL_USER", "root")
    password = env.get("MYSQL_PASSWORD", "rootpassword")

    for attempt in range(timeout_sec):
        try:
            conn = await aiomysql.connect(
                host=host, port=port, user=user, password=password, connect_timeout=2
            )
            conn.close()
            if attempt > 0:
                emit_log(f"  [Infra] MySQL da san sang ket noi sau {attempt}s!")
            return
        except Exception:
            if attempt == 0:
                emit_log(f"  [Infra] Dang cho MySQL ({host}:{port}) khoi dong...")
            await asyncio.sleep(1)
    emit_log(f"  [CANH BAO] MySQL chua phan hoi sau {timeout_sec}s, tiep tuc khoi chay...")


async def run_services(selected_specs: List[Dict]) -> None:
    base_env = build_local_env()

    # Check infra ports first
    infra_checks: List[Tuple[str, int]] = [
        ("MySQL (finpulse-mysql)", 8552),
        ("Mailpit SMTP (finpulse-mailpit)", 1025),
        ("MinIO S3 (finpulse-minio)", 9000),
    ]
    emit_log("=" * 74)
    emit_log("  FINPULSE LOCAL DEV RUNNER (HOT-RELOAD FE + BE — NO DOCKER REBUILD)")
    emit_log("=" * 74)
    for name, port in infra_checks:
        status = "OK" if is_port_open("127.0.0.1", port) else "CHUA CHAY (hay bat container ha tang)"
        emit_log(f"  [Infra] {name:<34} port {port}: {status}")

    if any("MYSQL_DATABASE" in sp["env"] for sp in selected_specs):
        await wait_for_mysql(base_env)

    occupied = [
        f"{spec['key']} (port {spec['port']})"
        for spec in selected_specs
        if spec["port"] and is_port_open("127.0.0.1", spec["port"])
    ]
    if occupied:
        emit_log(
            f"\n  [CANH BAO] Cac port sau dang co tien trinh chiem giu: {', '.join(occupied)}\n"
            f"  Hay tat Docker app containers hoac chay stop-dev.bat truoc neu bi xung dot port!\n"
        )

    procs: List[Tuple[Dict, asyncio.subprocess.Process]] = []
    log_tasks: List[asyncio.Task] = []

    emit_log("-" * 74)
    for idx, spec in enumerate(selected_specs):
        if _USE_COLOR:
            color = COLORS[idx % len(COLORS)]
            prefix = f"{color}[{spec['label']:<13}]{ANSI_RESET}"
        else:
            prefix = f"[{spec['label']:<13}]"
        svc_env = base_env.copy()
        svc_env.update(spec["env"])

        kwargs = {}
        if sys.platform == "win32":
            kwargs["creationflags"] = subprocess.CREATE_NO_WINDOW
        else:
            kwargs["start_new_session"] = True

        proc = await asyncio.create_subprocess_exec(
            *spec["cmd"],
            cwd=str(spec["cwd"]),
            env=svc_env,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.STDOUT,
            **kwargs,
        )
        procs.append((spec, proc))
        assert proc.stdout is not None
        log_tasks.append(asyncio.create_task(stream_output(proc.stdout, prefix)))
        emit_log(f"  -> Started {spec['label']:<14} (PID {proc.pid}) cwd={spec['cwd'].name}")

    emit_log("-" * 74)
    emit_log("  * Frontend (Vite HMR) : http://localhost:3000")
    emit_log("  * API Gateway         : http://localhost:8000")
    emit_log("  * Mailpit Web UI      : http://localhost:8025")
    emit_log("  * MinIO Console       : http://localhost:9001")
    emit_log("  Nhan Ctrl+C de dung toan bo cac service dev.")
    emit_log("=" * 74)

    stop_event = asyncio.Event()

    def request_stop(*_args) -> None:
        stop_event.set()

    loop = asyncio.get_running_loop()
    for sig in (signal.SIGINT, signal.SIGTERM):
        try:
            loop.add_signal_handler(sig, request_stop)
        except NotImplementedError:
            signal.signal(sig, lambda *_a: loop.call_soon_threadsafe(stop_event.set))

    try:
        await stop_event.wait()
    except (KeyboardInterrupt, asyncio.CancelledError):
        pass
    finally:
        emit_log("\n[dev_runner] Dang dung toan bo cac service FE & BE...")
        for spec, proc in procs:
            if proc.returncode is None:
                kill_tree(proc.pid)
        for task in log_tasks:
            task.cancel()
        emit_log("[dev_runner] Da giai phong toan bo port.")


def main() -> None:
    global _LOG_FILE_HANDLE, _USE_COLOR
    parser = argparse.ArgumentParser(description="FINPULSE Local Hot-Reload Dev Runner")
    parser.add_argument(
        "services",
        nargs="*",
        help="Danh sach service muon chay (mac dinh: tat ca). VD: gateway auth finance fe",
    )
    parser.add_argument("--no-cron", action="store_true", help="Khong chay cron-worker")
    parser.add_argument("--no-fe", action="store_true", help="Khong chay Frontend Vite")
    parser.add_argument("--no-color", action="store_true", help="Tat ma mau ANSI")
    parser.add_argument("--log-file", type=str, default="", help="Ghi log ra file")
    args = parser.parse_args()

    if args.no_color:
        _USE_COLOR = False
    if args.log_file:
        _LOG_FILE_HANDLE = open(args.log_file, "w", encoding="utf-8", errors="replace")

    all_specs = get_service_specs()
    if args.services:
        wanted = {s.lower() for s in args.services}
        selected = [sp for sp in all_specs if sp["aliases"] & wanted]
        if not selected:
            valid = ", ".join(sp["key"] for sp in all_specs)
            print(f"Khong tim thay service nao khop. Cac ten hop le: {valid}")
            sys.exit(1)
    else:
        selected = all_specs

    if args.no_cron:
        selected = [sp for sp in selected if sp["key"] != "cron"]
    if args.no_fe:
        selected = [sp for sp in selected if sp["key"] != "frontend"]

    try:
        asyncio.run(run_services(selected))
    except KeyboardInterrupt:
        pass


if __name__ == "__main__":
    main()
