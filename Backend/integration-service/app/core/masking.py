import re


def normalize_identifier(raw_value: str, mask_mode: str = "LAST4") -> str:
    """Normalizes an account number, phone number, or bill customer code before storing in 3NF DB."""
    val = (raw_value or "").strip()
    if mask_mode in ("LAST4", "MIDDLE"):
        digits = re.sub(r"\D+", "", val)
        return digits[:40] if digits else re.sub(r"\s+", "", val)[:60]
    # Utility bill / contract codes keep uppercase alphanumeric & dashes
    return re.sub(r"\s+", "", val).upper()[:60]


def format_masked_identifier(raw_value: str, mask_mode: str = "LAST4") -> str:
    """Dynamically derives display-safe masked identifier on read without storing a redundant column in DB."""
    val = (raw_value or "").strip()
    if not val:
        return ""
    mode = (mask_mode or "LAST4").upper()
    if mode == "NONE":
        return val
    if mode == "MIDDLE":
        if len(val) <= 6:
            return f"***{val[-3:]}"
        return f"{val[:3]}***{val[-4:]}"
    # Default: LAST4
    if len(val) <= 4:
        return f"****{val}"
    return f"****{val[-4:]}"
