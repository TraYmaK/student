from datetime import datetime, timezone


def utcnow() -> datetime:
    """Timezone-aware UTC now (single source of truth for all timestamps)."""
    return datetime.now(timezone.utc)
