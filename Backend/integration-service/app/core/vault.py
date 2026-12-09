import base64
import hashlib
import json
import logging
from typing import Any, Dict, Optional
from cryptography.fernet import Fernet, InvalidToken
from app.core.config import settings

logger = logging.getLogger("integration-service.vault")


def _derive_fernet_key(master_secret: str) -> bytes:
    digest = hashlib.sha256((master_secret or "finpulse_default_vault_key").encode("utf-8")).digest()
    return base64.urlsafe_b64encode(digest)


class SecretVault:
    """Encrypts and decrypts integration app secrets & connection credentials at rest (AES-128-CBC + HMAC-SHA256)."""

    def __init__(self, master_key: str):
        self._fernet = Fernet(_derive_fernet_key(master_key))

    def encrypt_dict(self, secrets_map: Dict[str, Any]) -> Optional[str]:
        cleaned = {
            str(k): str(v)
            for k, v in (secrets_map or {}).items()
            if v is not None and str(v).strip() != ""
        }
        if not cleaned:
            return None
        raw_bytes = json.dumps(cleaned, ensure_ascii=False, sort_keys=True).encode("utf-8")
        return self._fernet.encrypt(raw_bytes).decode("ascii")

    def decrypt_dict(self, ciphertext: Optional[str]) -> Dict[str, str]:
        if not ciphertext:
            return {}
        try:
            raw_bytes = self._fernet.decrypt(ciphertext.encode("ascii"))
            parsed = json.loads(raw_bytes.decode("utf-8"))
            if isinstance(parsed, dict):
                return {str(k): str(v) for k, v in parsed.items()}
        except (InvalidToken, ValueError, TypeError) as exc:
            logger.warning("Vault decryption failed for ciphertext entry: %s", exc)
        return {}

    @staticmethod
    def mask_secret_preview(value: str, is_secret: bool = True) -> str:
        val = (value or "").strip()
        if not val:
            return ""
        if not is_secret:
            return val
        if len(val) <= 4:
            return "•" * 8
        return f"{'•' * 8}{val[-4:]}"


vault = SecretVault(settings.APP_SECRET_ENCRYPTION_KEY)
