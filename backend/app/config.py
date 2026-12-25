from pydantic_settings import BaseSettings

class Settings(BaseSettings):
    database_url: str = "sqlite+aiosqlite:///./dev.db"
    jwt_secret: str = "dev-only-change-me"
    google_client_id: str = ""
    turn_secret: str = ""
    turn_urls: str = ""
    stun_urls: str = ""
    firebase_credentials_file: str = ""
    access_minutes: int = 15
    refresh_days: int = 30
    turn_ttl_seconds: int = 3600
    redis_url: str = ""
    public_base_url: str = ""
    media_dir: str = "./media"
    ring_timeout: float = 45
    reconnect_grace: float = 15
    ws_max_bytes: int = 65536
    ws_msgs_per_sec: int = 40
    rate_limit_enabled: bool = True
    max_invites_per_min: int = 10
    api_endpoints: str = ""         # comma list of alternative API base URLs handed to clients
    signaling_endpoints: str = ""   # comma list of alternative wss:// base URLs
    metrics_token: str = ""         # empty disables /metrics
    log_level: str = "INFO"
    environment: str = "development"       # production enables startup safety checks (app/prodcheck.py)
    email_backend: str = "console"         # smtp | console (dev only) | memory (tests)
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_tls: str = "starttls"             # starttls | ssl | none (loopback only)
    mail_from: str = "NEXORA <no-reply@localhost>"
    verify_ttl_hours: int = 24
    reset_ttl_minutes: int = 30
    unverified_account_days: int = 7
    require_sid: bool = True               # access tokens must be bound to a live session (so logout/revocation is immediate)
    allow_ws_query_token: bool = False     # legacy ?token= WebSocket auth; tickets (POST /auth/ws-ticket) are the default
    ws_ticket_ttl: int = 30
    max_devices_per_user: int = 10
    hms_app_id: str = ""            # Huawei Push Kit (optional)
    hms_client_id: str = ""
    hms_client_secret: str = ""
    unifiedpush_allowed_hosts: str = ""   # optional comma list; empty = any PUBLIC https host

settings = Settings()
