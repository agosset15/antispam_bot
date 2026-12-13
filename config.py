"""Settings from the environment."""
from __future__ import annotations

import os
from dataclasses import dataclass


def _req(name: str) -> str:
    val = os.getenv(name)
    if not val:
        raise RuntimeError(f"Missing required env var: {name}")
    return val


def _flag(name: str, default: bool) -> bool:
    val = os.getenv(name)
    if val is None:
        return default
    return val.strip().lower() in {"1", "true", "yes", "on"}


def _list(name: str) -> tuple[str, ...]:
    """`|`-separated: a phrase may well have commas in it."""
    return tuple(p.strip() for p in os.getenv(name, "").split("|") if p.strip())


@dataclass(frozen=True)
class Settings:
    bot_token: str
    db_path: str = "data/antispam.sqlite3"   # trust and strike counters
    admin_cache_ttl: int = 300                # seconds
    trust_after: int = 10                     # clean messages after which a member is not checked
    ban_after: int = 2                        # strikes before ban + wipe; 0 = never ban
    use_model: bool = True                    # ask the decisions API about newcomers' texts
    spam_threshold: float = 0.8               # P(spam) at or above which the message goes
    allowed_domains: tuple[str, ...] = ()     # links newcomers may post
    stop_words: tuple[str, ...] = ()          # extra substrings that are spam outright
    log_chat_id: int | None = None            # where deletions and bans are reported
    dslab_api_key: str = ""                   # empty = no model check, rules only
    dslab_decisions_url: str = "https://api.dslab.tech/v1/decisions"
    dslab_decisions_model: str = "gemini-decision-1"
    dslab_timeout: float = 15.0
    bot_api_url: str = ""                     # own Bot API server; empty = api.telegram.org
    webhook_url: str = ""                     # public base URL; empty = long polling
    webhook_path: str = "/webhook"
    webhook_secret: str = ""                  # empty = a random one on every start
    webhook_host: str = "0.0.0.0"             # where the webhook server listens
    webhook_port: int = 8080

    @property
    def webhook_full_url(self) -> str:
        return self.webhook_url.rstrip("/") + self.webhook_path


def load_settings() -> Settings:
    return Settings(
        bot_token=_req("BOT_TOKEN"),
        db_path=os.getenv("ANTISPAM_DB", "data/antispam.sqlite3"),
        admin_cache_ttl=int(os.getenv("ADMIN_CACHE_TTL", "300")),
        trust_after=int(os.getenv("ANTISPAM_TRUST_AFTER", "10")),
        ban_after=int(os.getenv("ANTISPAM_BAN_AFTER", "2")),
        use_model=_flag("ANTISPAM_MODEL", True),
        spam_threshold=float(os.getenv("ANTISPAM_SPAM_THRESHOLD", "0.8")),
        allowed_domains=_list("ANTISPAM_ALLOWED_DOMAINS"),
        stop_words=_list("ANTISPAM_STOP_WORDS"),
        log_chat_id=int(os.getenv("ANTISPAM_LOG_CHAT_ID") or 0) or None,
        dslab_api_key=os.getenv("DSLAB_API_KEY", ""),
        dslab_decisions_url=os.getenv("DSLAB_DECISIONS_URL", "https://api.dslab.tech/v1/decisions"),
        dslab_decisions_model=os.getenv("DSLAB_DECISIONS_MODEL", "gemini-decision-1"),
        dslab_timeout=float(os.getenv("DSLAB_TIMEOUT", "15")),
        bot_api_url=os.getenv("BOT_API_URL", "").rstrip("/"),
        webhook_url=os.getenv("WEBHOOK_URL", ""),
        webhook_path="/" + os.getenv("WEBHOOK_PATH", "/webhook").strip("/"),
        webhook_secret=os.getenv("WEBHOOK_SECRET", ""),
        webhook_host=os.getenv("WEBHOOK_HOST", "0.0.0.0"),
        webhook_port=int(os.getenv("WEBHOOK_PORT", "8080")),
    )
