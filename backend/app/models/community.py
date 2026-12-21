"""Accounts and community catch pins (docs/adr/0016-accounts-and-community-pins.md).

Kept apart from the waterbody models on purpose: everything in this file is
user-generated, and nothing in it may flow into the official tiers. A pin
can *link* to a lake (`waterbody_id`) so a lake page can show "anglers
report catching fish here", but it never becomes a WaterbodySpecies row,
never feeds the scoring engine, and never reaches the AI advisor — the same
line ADR 0012 drew for GBIF records, for the same reason.
"""
from __future__ import annotations

from datetime import date, datetime, time

from sqlalchemy import Boolean, Date, Float, ForeignKey, Index, Integer, String, Text, Time, UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base
from app.db.types import UTCDateTime, utcnow

ROLE_USER = "user"
ROLE_ADMIN = "admin"
USER_ACTIVE = "active"
USER_SUSPENDED = "suspended"

VISIBILITY_PUBLIC = "public"
VISIBILITY_PRIVATE = "private"

# Published immediately (the chosen policy), then possibly hidden — by
# enough reports, or by an admin — or removed by an admin.
PIN_PUBLISHED = "published"
PIN_HIDDEN = "hidden"
PIN_REMOVED = "removed"

REPORT_OPEN = "open"
REPORT_RESOLVED = "resolved"

FEEDBACK_NEW = "new"
FEEDBACK_DONE = "done"


# AUTOINCREMENT on SQLite: a deleted row's id is never handed out again, so
# nothing that outlives a row (a cached link, an audit entry) can end up
# pointing at a different user or pin. Postgres sequences behave this way
# already; the flag is ignored there.
_NO_ID_REUSE = {"sqlite_autoincrement": True}


class User(Base):
    __tablename__ = "users"
    __table_args__ = _NO_ID_REUSE

    id: Mapped[int] = mapped_column(primary_key=True)
    # Stored lowercased and trimmed; uniqueness is on that normal form.
    email: Mapped[str] = mapped_column(String(254), unique=True, index=True)
    display_name: Mapped[str] = mapped_column(String(40))
    # None for accounts that have only ever signed in with Google.
    password_hash: Mapped[str | None] = mapped_column(String(255), nullable=True)
    google_sub: Mapped[str | None] = mapped_column(String(64), unique=True, nullable=True)
    role: Mapped[str] = mapped_column(String(16), default=ROLE_USER)
    status: Mapped[str] = mapped_column(String(16), default=USER_ACTIVE)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_login_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    # When the address was confirmed (services/email_verification.py): by
    # the emailed link, or by Google, which only signs in verified addresses.
    email_verified_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    # Leaves the leaderboards (services/social.py): their catches stay public.
    hide_from_rankings: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    # FishEye Plus runs until this moment; None or past means a free account.
    # Unlimited AI answers on Ask (services/ai_quota.py). Set by an admin
    # until payments are built (the product owner, 2026-11-12).
    plus_until: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    # May FishEye count the gear and fish of this person's catches in its
    # totals (ADR 0056)? None: never chosen, and on the website that means
    # yes, as the privacy policy says. False: no, wherever it was said; the
    # gear stays in their own catches. The App Store app asks first while
    # it is None (Apple 5.1.1). `counts_gear` is the answer to use.
    gear_stats: Mapped[bool | None] = mapped_column(Boolean, nullable=True)

    sessions: Mapped[list[UserSession]] = relationship(
        back_populates="user", cascade="all, delete-orphan"
    )
    email_tokens: Mapped[list[EmailToken]] = relationship(cascade="all, delete-orphan")
    reset_tokens: Mapped[list[PasswordResetToken]] = relationship(cascade="all, delete-orphan")
    pins: Mapped[list[CatchPin]] = relationship(
        back_populates="user", cascade="all, delete-orphan", foreign_keys="CatchPin.user_id"
    )
    likes: Mapped[list[PinLike]] = relationship(cascade="all, delete-orphan")
    comments: Mapped[list[PinComment]] = relationship(back_populates="user", cascade="all, delete-orphan")
    alerts: Mapped[list[SpeciesAlert]] = relationship(back_populates="user", cascade="all, delete-orphan")

    @property
    def is_admin(self) -> bool:
        return self.role == ROLE_ADMIN

    @property
    def is_plus(self) -> bool:
        return self.plus_until is not None and self.plus_until > utcnow()

    @property
    def is_active(self) -> bool:
        return self.status == USER_ACTIVE

    @property
    def counts_gear(self) -> bool:
        return self.gear_stats is not False


class UserSession(Base):
    """A server-side session. The cookie holds a random token; only its
    SHA-256 is stored, so a leaked database can't be replayed as logins,
    and logging out or suspending a user actually ends their sessions —
    which a stateless JWT can't do before it expires."""

    __tablename__ = "user_sessions"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    revoked_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    user_agent: Mapped[str | None] = mapped_column(String(200), nullable=True)

    user: Mapped[User] = relationship(back_populates="sessions")


class LakeReport(Base):
    """"Something's wrong with this lake" and "a lake is missing", sent from
    the map by anyone, for an admin to check against a source (ADR 0039).
    It never changes a lake by itself: it is a to-do for a person, like the
    pins in this file, it never flows into the official tiers."""

    __tablename__ = "lake_reports"
    __table_args__ = _NO_ID_REUSE

    id: Mapped[int] = mapped_column(primary_key=True)
    # services/lake_reports.REASONS, or "missing" for a lake not on the map.
    reason: Mapped[str] = mapped_column(String(24))
    waterbody_id: Mapped[int | None] = mapped_column(
        ForeignKey("waterbodies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # A missing lake: its name and where it is.
    name: Mapped[str | None] = mapped_column(String(120), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    state_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Anyone may report; signed in, the report says who. No IP is kept.
    reporter_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    status: Mapped[str] = mapped_column(String(16), default=REPORT_OPEN, index=True)
    # "fixed" | "dismissed"
    resolution: Mapped[str | None] = mapped_column(String(16), nullable=True)
    resolved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class EmailToken(Base):
    """A link emailed to confirm an address. As with sessions, the email
    holds the token and the database only its SHA-256."""

    __tablename__ = "email_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class PasswordResetToken(Base):
    """A link to set a new password (services/password_reset.py). As with
    sessions, the link holds the token and the database only its SHA-256."""

    __tablename__ = "password_reset_tokens"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    expires_at: Mapped[datetime] = mapped_column(UTCDateTime)


class Feedback(Base):
    """What someone told FishEye from "Send feedback" (services/feedback.py).
    Outlives the account, without saying whose it was, like a report."""

    __tablename__ = "feedback"
    __table_args__ = _NO_ID_REUSE

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), index=True, nullable=True)
    message: Mapped[str] = mapped_column(Text)
    page: Mapped[str | None] = mapped_column(String(200), nullable=True)
    lang: Mapped[str | None] = mapped_column(String(8), nullable=True)
    # Sent without an account. Null on rows from before signed-out feedback,
    # which all came from an account; a null user_id alone can also mean
    # the account was deleted since.
    signed_out: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # An address a signed-out sender left so we can reply; optional.
    contact: Mapped[str | None] = mapped_column(String(254), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default=FEEDBACK_NEW, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)
    handled_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    user: Mapped[User | None] = relationship()


class CatchPin(Base):
    __tablename__ = "catch_pins"
    __table_args__ = (
        Index("ix_catch_pins_status_visibility", "status", "visibility"),
        Index("ix_catch_pins_lat_lng", "latitude", "longitude"),
        Index("ix_catch_pins_place", "state_code", "county_geoid"),
        Index("ix_catch_pins_public_lat_lng", "public_latitude", "public_longitude"),
        _NO_ID_REUSE,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    title: Mapped[str] = mapped_column(String(80))
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    # A guide species (app/knowledge/species_guides.py) or free text for
    # anything else; both may be empty ("didn't catch anything" is a
    # useful pin too).
    species_slug: Mapped[str | None] = mapped_column(String(64), nullable=True)
    species_other: Mapped[str | None] = mapped_column(String(60), nullable=True)
    caught_on: Mapped[date | None] = mapped_column(Date, nullable=True)
    # When on that day, by the clock where the angler was (minutes, no
    # seconds), and that clock's offset from UTC in minutes (-300 for
    # Central daylight time), sent by the angler's device with the time.
    # Together they place the catch against sunrise and sunset and the
    # weather station's hourly reports (services/catch_weather.py).
    caught_time: Mapped[time | None] = mapped_column(Time, nullable=True)
    caught_utc_offset: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Gear that isn't on the /gear list, in the angler's words (ADR 0056);
    # the listed items are in `gear`.
    gear_other: Mapped[str | None] = mapped_column(String(60), nullable=True)
    # The photo check (services/fish_id.py) of the species named, against
    # `species_check_photo_id`: "confirmed" (the photo shows that species),
    # "group" (a look-alike of it; the species is the angler's call), or
    # None (no species named, or the check was off).
    species_check: Mapped[str | None] = mapped_column(String(16), nullable=True)
    species_check_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    species_detected: Mapped[str | None] = mapped_column(String(64), nullable=True)
    species_check_model: Mapped[str | None] = mapped_column(String(64), nullable=True)
    species_check_photo_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    visibility: Mapped[str] = mapped_column(String(16), default=VISIBILITY_PUBLIC)
    status: Mapped[str] = mapped_column(String(16), default=PIN_PUBLISHED)
    # Why a pin isn't published: "reports" (auto-hidden) or "moderator".
    status_reason: Mapped[str | None] = mapped_column(String(32), nullable=True)
    # The water the catch is on (ADR 0040): a lake, or a named river
    # (services/water.py), never both. Where the catch is, never evidence
    # about the lake. Pins saved before ADR 0040 may have neither, or a lake
    # whose centre was merely within 3 km; startup checks them again
    # (services/pins.fill_water).
    waterbody_id: Mapped[int | None] = mapped_column(
        ForeignKey("waterbodies.id", ondelete="SET NULL"), nullable=True, index=True
    )
    river_id: Mapped[int | None] = mapped_column(
        ForeignKey("rivers.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Metres from the spot to that water's shore or line (0: on it); -1:
    # checked, and not on any; None: not checked against the shapes yet.
    water_distance_m: Mapped[float | None] = mapped_column(Float, nullable=True)
    # A photo's own GPS puts it within PHOTO_AT_SPOT_M of the spot: shown as
    # "Photo taken here". None: no photo carried a location.
    photo_at_spot: Mapped[bool | None] = mapped_column(Boolean, nullable=True)
    # Where the pin is, for browsing by state, county, lake: looked up from
    # the Census county outlines when it is saved (services/counties.py).
    # None outside the US or for a pin saved before this existed and not
    # yet filled in (startup fills those).
    state_code: Mapped[str | None] = mapped_column(String(2), nullable=True)
    county_geoid: Mapped[str | None] = mapped_column(String(5), nullable=True)
    county_name: Mapped[str | None] = mapped_column(String(64), nullable=True)
    # Where everyone but the owner and admins sees the catch (ADR 0038): the
    # exact spot only when the angler chose `share_exact`; otherwise the
    # linked lake's centre, else the county's, else the spot rounded to 0.1°
    # (~11 km). Stored rather than worked out per request so the map's bbox
    # filter runs on it: filtering other people's pins by the exact spot
    # would let anyone find it with smaller and smaller boxes.
    share_exact: Mapped[bool] = mapped_column(Boolean, default=False, server_default=false())
    public_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    public_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    # What the public point is: "exact" | "lake" | "county" | "area".
    public_place: Mapped[str | None] = mapped_column(String(8), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    updated_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, onupdate=utcnow)

    user: Mapped[User] = relationship(back_populates="pins", foreign_keys=[user_id])
    photos: Mapped[list[PinPhoto]] = relationship(
        back_populates="pin", cascade="all, delete-orphan", order_by="PinPhoto.position"
    )
    reports: Mapped[list[PinReport]] = relationship(
        back_populates="pin", cascade="all, delete-orphan"
    )
    likes: Mapped[list[PinLike]] = relationship(cascade="all, delete-orphan")
    comments: Mapped[list[PinComment]] = relationship(back_populates="pin", cascade="all, delete-orphan")
    gear: Mapped[list[CatchGear]] = relationship(cascade="all, delete-orphan", order_by="CatchGear.position")
    weather: Mapped[CatchWeather | None] = relationship(cascade="all, delete-orphan", uselist=False)


class CatchGear(Base):
    """One item of the /gear list (app/knowledge/gear.py) a catch was made
    with (ADR 0056). A row per item, so totals are a GROUP BY: which gear
    caught which fish. Totals leave out people with `User.counts_gear`
    off and never carry the spot or the angler."""

    __tablename__ = "catch_gear"
    __table_args__ = (UniqueConstraint("pin_id", "item_id", name="uq_catch_gear_pin_item"), _NO_ID_REUSE)

    id: Mapped[int] = mapped_column(primary_key=True)
    pin_id: Mapped[int] = mapped_column(ForeignKey("catch_pins.id", ondelete="CASCADE"), index=True)
    item_id: Mapped[str] = mapped_column(String(40), index=True)
    position: Mapped[int] = mapped_column(Integer, default=0)


# Where a catch's weather came from: the National Weather Service's nearest
# airport station (looked up), or the angler, for a catch older than the
# seven days of reports the weather service keeps.
WEATHER_NWS = "nws"
WEATHER_ANGLER = "angler"
SKIES = ("clear", "partly", "cloudy", "rain", "snow")
TRENDS = ("rising", "steady", "falling")


class CatchWeather(Base):
    """The weather when and where a catch was made, for the angler's own
    catch analysis (services/catch_analysis.py). Looked up from the hourly
    report of the airport station nearest the spot (services/catch_weather.py);
    only the station's id goes to the weather service, never the spot. A
    looked-up row with every reading empty means the station had no report
    then: it isn't asked again. An angler's row has the sky only."""

    __tablename__ = "catch_weather"

    pin_id: Mapped[int] = mapped_column(ForeignKey("catch_pins.id", ondelete="CASCADE"), primary_key=True)
    source: Mapped[str] = mapped_column(String(8))
    # The station's id (KATT) and the time of its report, for a looked-up row.
    station: Mapped[str | None] = mapped_column(String(8), nullable=True)
    observed_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    sky: Mapped[str | None] = mapped_column(String(8), nullable=True)
    temp_f: Mapped[float | None] = mapped_column(Float, nullable=True)
    wind_mph: Mapped[float | None] = mapped_column(Float, nullable=True)
    pressure_hpa: Mapped[float | None] = mapped_column(Float, nullable=True)
    # The pressure over the three hours before: "rising", "steady", "falling".
    trend: Mapped[str | None] = mapped_column(String(8), nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)


class PinPhoto(Base):
    __tablename__ = "pin_photos"
    __table_args__ = _NO_ID_REUSE

    id: Mapped[int] = mapped_column(primary_key=True)
    pin_id: Mapped[int] = mapped_column(ForeignKey("catch_pins.id", ondelete="CASCADE"), index=True)
    # Base key in the media store; the files are <key>.jpg and <key>_thumb.jpg.
    storage_key: Mapped[str] = mapped_column(String(128), unique=True)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    bytes: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer, default=0)
    # Where the photo says it was taken, read before the file's metadata is
    # stripped (services/media.py). Only ever compared with the pin's own
    # spot for "Photo taken here"; never sent to anyone, the owner included.
    gps_latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    gps_longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)

    pin: Mapped[CatchPin] = relationship(back_populates="photos")


class PinReport(Base):
    __tablename__ = "pin_reports"
    # One report per person per pin: repeat reports from one account can't
    # push a pin over the auto-hide threshold.
    __table_args__ = (
        UniqueConstraint("pin_id", "reporter_id", name="uq_pin_reports_pin_reporter"),
        _NO_ID_REUSE,
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    pin_id: Mapped[int] = mapped_column(ForeignKey("catch_pins.id", ondelete="CASCADE"), index=True)
    # SET NULL, not CASCADE: a reporter deleting their account mustn't erase
    # the evidence a moderator is about to look at.
    reporter_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    reason: Mapped[str] = mapped_column(String(24))
    detail: Mapped[str | None] = mapped_column(String(500), nullable=True)
    status: Mapped[str] = mapped_column(String(16), default=REPORT_OPEN)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    resolved_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True
    )
    # "dismissed" | "hidden" | "removed"
    resolution: Mapped[str | None] = mapped_column(String(24), nullable=True)

    pin: Mapped[CatchPin] = relationship(back_populates="reports")
    reporter: Mapped[User | None] = relationship(foreign_keys=[reporter_id])


class PinLike(Base):
    """One person liking one catch, once (services/social.py)."""

    __tablename__ = "pin_likes"
    __table_args__ = (UniqueConstraint("pin_id", "user_id", name="uq_pin_likes_pin_user"), _NO_ID_REUSE)

    id: Mapped[int] = mapped_column(primary_key=True)
    pin_id: Mapped[int] = mapped_column(ForeignKey("catch_pins.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)


class PinComment(Base):
    """A comment under a public catch. Published at once, like a catch, then
    possibly hidden by enough reports (services/social.report_comment)."""

    __tablename__ = "pin_comments"
    __table_args__ = _NO_ID_REUSE

    id: Mapped[int] = mapped_column(primary_key=True)
    pin_id: Mapped[int] = mapped_column(ForeignKey("catch_pins.id", ondelete="CASCADE"), index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    body: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(String(16), default=PIN_PUBLISHED, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)

    pin: Mapped[CatchPin] = relationship(back_populates="comments")
    user: Mapped[User] = relationship(back_populates="comments")
    reports: Mapped[list[CommentReport]] = relationship(back_populates="comment", cascade="all, delete-orphan")


class CommentReport(Base):
    __tablename__ = "comment_reports"
    # One report per person per comment, as for a catch.
    __table_args__ = (UniqueConstraint("comment_id", "reporter_id", name="uq_comment_reports_comment_reporter"), _NO_ID_REUSE)

    id: Mapped[int] = mapped_column(primary_key=True)
    comment_id: Mapped[int] = mapped_column(ForeignKey("pin_comments.id", ondelete="CASCADE"), index=True)
    reporter_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    reason: Mapped[str] = mapped_column(String(24))
    status: Mapped[str] = mapped_column(String(16), default=REPORT_OPEN, index=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    resolved_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)
    resolved_by_id: Mapped[int | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    # "dismissed" | "removed"
    resolution: Mapped[str | None] = mapped_column(String(24), nullable=True)

    comment: Mapped[PinComment] = relationship(back_populates="reports")


class SpeciesAlert(Base):
    """"Email me when someone confirms this fish within this far of here"
    (services/alerts.py). `token` is what the unsubscribe link holds."""

    __tablename__ = "species_alerts"
    __table_args__ = _NO_ID_REUSE

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    species_slug: Mapped[str] = mapped_column(String(64), index=True)
    # Rounded to about a kilometre when saved.
    latitude: Mapped[float] = mapped_column(Float)
    longitude: Mapped[float] = mapped_column(Float)
    place: Mapped[str] = mapped_column(String(120))
    radius_miles: Mapped[int] = mapped_column(Integer)
    # The language the emails are written in: the site's when it was set.
    lang: Mapped[str] = mapped_column(String(8), default="en")
    token: Mapped[str] = mapped_column(String(64), unique=True)
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow)
    last_sent_at: Mapped[datetime | None] = mapped_column(UTCDateTime, nullable=True)

    user: Mapped[User] = relationship(back_populates="alerts")


class AuditLog(Base):
    """Every moderation and account-management action, including the
    system's own (auto-hide), so "who hid this and why" always has an
    answer."""

    __tablename__ = "audit_log"
    __table_args__ = _NO_ID_REUSE

    id: Mapped[int] = mapped_column(primary_key=True)
    # None = the system itself (e.g. auto-hide on reports).
    actor_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    # Who it was at the time ("Name <email>"). The log must still say who
    # acted after that account is deleted, when actor_id goes NULL.
    actor_label: Mapped[str | None] = mapped_column(String(320), nullable=True)
    action: Mapped[str] = mapped_column(String(48))
    target_type: Mapped[str] = mapped_column(String(24))
    target_id: Mapped[int] = mapped_column(Integer)
    detail: Mapped[str | None] = mapped_column(Text, nullable=True)  # JSON
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, index=True)

    actor: Mapped[User | None] = relationship(foreign_keys=[actor_id])


class AiSpend(Base):
    """What the paid model has cost in a month, estimated (services/ai_budget.py)."""

    __tablename__ = "ai_spend"

    id: Mapped[int] = mapped_column(primary_key=True)
    month: Mapped[str] = mapped_column(String(7), unique=True)  # "2026-11", UTC
    usd: Mapped[float] = mapped_column(Float, default=0.0)
    calls: Mapped[int] = mapped_column(Integer, default=0)


class AiUsage(Base):
    """AI answers used on one day (UTC), for the daily allowance in
    services/ai_quota.py (docs/adr/0023). One row per email address per day
    that used any; a missing row means none used.

    Counted per email address, not per account, and kept for 30 days whether
    or not the account still exists, so deleting an account and making it
    again with the same address doesn't give the day's free answers back
    (the product owner, 2026-11-13). The address is stored only as a one-way
    key (ai_quota.email_key). Until then the count was per account, in the
    table `ai_usage`, which is no longer used."""

    __tablename__ = "ai_usage_by_email"
    __table_args__ = (UniqueConstraint("email_key", "day", name="uq_ai_usage_email_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email_key: Mapped[str] = mapped_column(String(64), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    used: Mapped[int] = mapped_column(Integer, default=0)


class TripPlanUsage(Base):
    """Trip plans made on one day (UTC), for services/trip_quota.py. Kept
    like AiUsage: per email address as a one-way key, 30 days."""

    __tablename__ = "trip_plan_usage"
    __table_args__ = (UniqueConstraint("email_key", "day", name="uq_trip_plan_usage_email_day"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    email_key: Mapped[str] = mapped_column(String(64), index=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    used: Mapped[int] = mapped_column(Integer, default=0)


class AskMiss(Base):
    """A question Ask couldn't answer from the guides (services/ask_misses.py),
    so the guides grow where people actually ask. No account, no IP: the
    question (with addresses and phone numbers taken out), its language and
    why it missed. One row per question per day and reason, with a count;
    rows older than 90 days are deleted."""

    __tablename__ = "ask_misses"
    __table_args__ = (UniqueConstraint("day", "outcome", "key", name="uq_ask_miss_day_key"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    day: Mapped[date] = mapped_column(Date, index=True)
    # no_match | unguided_fish | other_state | off_topic (rag/ask.py)
    outcome: Mapped[str] = mapped_column(String(24))
    key: Mapped[str] = mapped_column(String(300))  # the question lowercased, for counting repeats
    question: Mapped[str] = mapped_column(String(300))
    lang: Mapped[str] = mapped_column(String(8))
    state: Mapped[str | None] = mapped_column(String(2), nullable=True)
    species_slug: Mapped[str | None] = mapped_column(String(64), nullable=True)
    count: Mapped[int] = mapped_column(Integer, default=1)
