"""Application settings.

Loaded from environment variables (see .env.example at repo root). Nothing
here has a real secret as a default — missing values fail loudly rather than
silently falling back to something that looks like it works.
"""
from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # App
    app_name: str = "FishEye"
    environment: str = "development"
    api_prefix: str = "/api"

    # Database
    database_url: str = "sqlite:///./fishpilot_dev.db"

    # External services (all optional — see app/services/*_adapter.py for the
    # mock fallback used when a key isn't configured, so the demo still runs
    # without any paid API access).
    # No personal email hardcoded here — this repo is public, and a
    # User-Agent string is purely a courtesy identifier for the target
    # server's admin, not something that needs a real contact baked into
    # git history forever. Override via .env (gitignored) with a real
    # address if you actually want one used for live requests.
    nws_user_agent: str = "fisheye (github.com/pwzerus/FishEye)"
    tpwd_user_agent: str = "fisheye (github.com/pwzerus/FishEye) student portfolio project"
    # Nominatim's usage policy requires an identifying User-Agent (same
    # courtesy-not-secret shape as the other two above) — see
    # docs/adr/0009-geocoding.md for why this app never calls Nominatim
    # from the browser.
    nominatim_user_agent: str = "fisheye (github.com/pwzerus/FishEye)"
    # Wikimedia's API policy asks for an identifying User-Agent too, and
    # enforces it: the bare GitHub one got 403 "Please respect our robot
    # policy" (2026-10-30), so 7 of the 19 guide fish had no photo. This is
    # the project's public contact, as the importers send
    # (data_import/provenance.py), which Wikimedia accepts.
    wikimedia_user_agent: str = "FishEye/1.0 (+https://fisheyefishing.com; feedback.fisheyefishing@gmail.com)"
    # Real fish photos on the guide pages (services/species_photos.py).
    # False = illustrations only, and no calls to Wikipedia.
    species_photos_enabled: bool = True
    google_places_api_key: str | None = None
    # Ask's retrieval (docs/adr/0025, 0029). "on" (the default): keyword +
    # semantic search, and the API refuses to start without the model, so a
    # deployment can't quietly fall back to the weaker search. "off":
    # keyword only, for the test suite and CI, which pin exact rankings and
    # don't carry the 118 MB model. "auto": semantic if installed.
    rag_semantic: str = "on"
    llm_provider: str = "mock"  # "mock" | "anthropic" ("openai" not implemented)
    llm_api_key: str | None = None
    # Empty means the provider's own default (anthropic: claude-haiku-5-5).
    llm_model: str | None = None

    # Admin-only endpoints (e.g. manual data-refresh triggers). None means
    # "not configured" — routes gated on this must refuse all requests
    # rather than fall back to an open/unauthenticated endpoint. Set via
    # .env (gitignored), never hardcode a real token here.
    admin_api_token: str | None = None

    # Accounts and community pins (docs/adr/0016-accounts-and-community-pins.md)
    # The browser origin of the frontend: CORS, the CSRF origin check, and
    # where OAuth sends people back to.
    frontend_origin: str = "http://localhost:3000"
    # This API as the browser reaches it; Google's redirect URI is built on it.
    api_public_url: str = "http://localhost:8000"
    session_cookie_name: str = "fm_session"
    session_ttl_days: int = 30
    # True whenever the site is served over HTTPS (any real deployment).
    cookie_secure: bool = False
    # Optional "Sign in with Google". Both unset = the button isn't shown.
    google_client_id: str | None = None
    google_client_secret: str | None = None
    # Uploaded photos. A local folder for the demo; media.py is the seam for
    # object storage later.
    media_root: str = "./media"
    max_photo_bytes: int = 10 * 1024 * 1024
    max_photos_per_pin: int = 4
    # Distinct open reports that hide a pin until an admin looks at it.
    report_auto_hide_threshold: int = 3
    # A new account shares at most this many catches a day for its first
    # days (services/pins.check_new_account): an account made to spam can't
    # post hundreds before a moderator looks. Admins are exempt.
    new_account_days: int = 3
    new_account_pins_per_day: int = 5
    # Confirming the email address (services/email_verification.py). "off"
    # until outgoing mail is set up; "on": an account confirms its address
    # before it can share or report catches. Google sign-ins come confirmed.
    email_verification: str = "off"
    email_token_hours: int = 24
    # Outgoing mail (services/mail.py). "console" only logs each message (for
    # development); "smtp" sends it, e.g. through Amazon SES's SMTP endpoint
    # or a mailbox's app password.
    mail_backend: str = "console"
    mail_from: str = "FishEye <no-reply@fisheyefishing.com>"
    smtp_host: str | None = None
    smtp_port: int = 587
    smtp_username: str | None = None
    smtp_password: str | None = None
    smtp_starttls: bool = True
    # The photo check on catches (services/fish_id.py, docs/adr/0037). "on":
    # a catch that names a species needs a photo the recognizer agrees with,
    # and waits (503) while the model isn't installed rather than go
    # unchecked. "off": no check, for the test suite and CI, which don't
    # carry the 300 MB model.
    fish_id: str = "on"
    fish_id_model_dir: str = "models/fish-id"
    # The gear camera on /gear (services/gear_id.py, docs/adr/0048): "on"
    # answers from models/gear-id, or says the camera isn't available while
    # it isn't installed; "off" for the test suite and CI.
    gear_id: str = "on"
    gear_id_model_dir: str = "models/gear-id"
    # Weather on catches (services/catch_weather.py): "on" looks a new
    # catch's weather up from the National Weather Service after it is
    # saved; "off" for the test suite and CI, which never touch the network.
    catch_weather: str = "on"

    # Per-client request limits on the endpoints anyone can call
    # (app/api/rate_limits.py). Only for turning them off in a pinch.
    rate_limits_enabled: bool = True

    # AI answers on Ask, per free account per UTC day (services/ai_quota.py,
    # docs/adr/0023): three. One from 2026-11-12, three again from 2026-11-13
    # ("一次太少了", the product owner). Searching the guides is free and needs
    # no account; only the model call is metered. Plus accounts and admins
    # have no limit.
    ai_summaries_per_day: int = 3
    # What the paid model may cost in a calendar month, in US dollars, for
    # everyone together (services/ai_budget.py). 0 turns the model off.
    ai_monthly_budget_usd: float = 10.0
    # Trip plans per free account per UTC day (services/trip_quota.py): one,
    # FishEye's own text only. Plus: no limit, and the AI's "why these picks"
    # paragraph; free accounts see no prompt to buy it (the product owner,
    # 2026-12-18). Admins: no limit. The month's AI
    # budget (ai_monthly_budget_usd) still bounds the paragraph's cost.
    trip_plans_per_day: int = 1

    # Feature flags
    use_seed_data_only: bool = True
    # GBIF species records carry their own licences; about 12% of Texas's are
    # CC BY-NC (non-commercial), mostly iNaturalist. Fine for a portfolio
    # project; set true before any commercial use and only CC0 / CC BY
    # records are shown. See docs/commercialization.md.
    gbif_exclude_noncommercial: bool = False

    @model_validator(mode="after")
    def _secure_cookies_over_https(self) -> "Settings":
        # A site served over HTTPS sends its cookies Secure whatever
        # COOKIE_SECURE says: left out of the server's .env, the session
        # cookie would also travel over plain HTTP, where anyone on the
        # network path can read it.
        if self.frontend_origin.startswith("https://"):
            self.cookie_secure = True
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
