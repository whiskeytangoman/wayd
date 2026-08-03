import logging
from datetime import datetime

from apscheduler.schedulers.background import BackgroundScheduler

from database import SessionLocal
from models import Settings
from ntfy import send_reminder

logger = logging.getLogger("wayd.scheduler")


def _get_or_create_settings(db) -> Settings:
    settings = db.query(Settings).filter(Settings.id == 1).first()
    if settings is None:
        settings = Settings(id=1, frequency=60)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


def _should_fire(now: datetime, frequency_minutes: int) -> bool:
    """
    Clock-aligned boundary check — not a rolling interval from app
    start. Called once per minute; returns True only on the minute
    that matches the configured frequency's real-world clock boundary.
    """
    if frequency_minutes == 30:
        return now.minute in (0, 30)
    if frequency_minutes == 60:
        return now.minute == 0
    if frequency_minutes == 120:
        return now.minute == 0 and now.hour % 2 == 0
    return False


def check_and_notify() -> None:
    db = SessionLocal()
    try:
        settings = _get_or_create_settings(db)
        now = datetime.now().replace(second=0, microsecond=0)

        if not _should_fire(now, settings.frequency):
            return

        if not settings.tracking_enabled:
            return

        # Guards against firing twice for the same boundary minute
        # (e.g. if the tick job somehow runs more than once in a minute,
        # or the app restarts right at a boundary).
        if settings.last_notified == now:
            return

        try:
            send_reminder()
            logger.info("Sent WAYD reminder for boundary %s", now)
        except Exception:
            logger.exception("Failed to send ntfy reminder")
            return  # don't mark as notified — a failed push shouldn't be recorded as sent

        settings.last_notified = now
        db.commit()
    finally:
        db.close()


def start_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler()
    # Runs at the top of every minute (second=0) — this is just the
    # check's own tick rate, not the reminder frequency itself. The
    # actual reminder cadence is decided inside _should_fire above.
    scheduler.add_job(check_and_notify, "cron", second=0, id="wayd_reminder_tick")
    scheduler.start()
    return scheduler
