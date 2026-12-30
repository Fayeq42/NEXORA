"""Refuses to start in production with unsafe configuration. stdlib only."""
def problems(c: dict) -> list[str]:
    if str(c.get("environment", "development")).lower() != "production": return []
    p = []
    if len(str(c.get("jwt_secret", ""))) < 32 or "change" in str(c.get("jwt_secret", "")).lower() or "dev" in str(c.get("jwt_secret", "")).lower(): p.append("JWT_SECRET must be a random value of at least 32 characters")
    if not str(c.get("public_base_url", "")).startswith("https://"): p.append("PUBLIC_BASE_URL must be an https:// URL")
    if str(c.get("database_url", "")).startswith("sqlite"): p.append("DATABASE_URL must be PostgreSQL in production")
    if c.get("email_backend") != "smtp" or not c.get("smtp_host"): p.append("EMAIL_BACKEND=smtp with SMTP_HOST is required (console/memory backends print or keep secrets)")
    if c.get("smtp_tls") == "none": p.append("SMTP_TLS must be starttls or ssl")
    if not c.get("google_client_id"): p.append("GOOGLE_CLIENT_ID is required")
    if not c.get("turn_secret") or len(str(c.get("turn_secret"))) < 24: p.append("TURN_SECRET must be set (>= 24 characters)")
    if c.get("allow_ws_query_token"): p.append("ALLOW_WS_QUERY_TOKEN must be false (tokens in URLs are logged by proxies)")
    if not c.get("rate_limit_enabled", True): p.append("RATE_LIMIT_ENABLED must be true")
    if str(c.get("metrics_token", "")) in ("dev", "test", "admin", "password"): p.append("METRICS_TOKEN is a well-known value")
    return p
