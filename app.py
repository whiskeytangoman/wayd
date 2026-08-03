import logging
from datetime import datetime

from dotenv import load_dotenv

load_dotenv()  # must run before any local module that reads env vars at import time

from fastapi import Depends, FastAPI, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from sqlalchemy import inspect, text
from sqlalchemy.orm import Session

from database import Base, engine, SessionLocal
from models import CheckIn, Settings
from scheduler import start_scheduler
from sheets_sync import sync_to_sheets

logger = logging.getLogger("wayd")

# Create any missing tables
Base.metadata.create_all(bind=engine)


def _run_column_migrations() -> None:
    """
    Base.metadata.create_all() only creates missing TABLES — it never
    alters existing ones. This adds any columns the models have grown
    since a table was first created, so schema changes don't require
    deleting the database each time.
    """
    inspector = inspect(engine)
    existing_columns = {col["name"] for col in inspector.get_columns("settings")}

    if "last_notified" not in existing_columns:
        with engine.connect() as conn:
            conn.execute(text("ALTER TABLE settings ADD COLUMN last_notified DATETIME"))
            conn.commit()
        logger.info("Migrated: added settings.last_notified column")

    if "tracking_enabled" not in existing_columns:
        with engine.connect() as conn:
            conn.execute(
                text("ALTER TABLE settings ADD COLUMN tracking_enabled BOOLEAN DEFAULT 1")
            )
            conn.commit()
        logger.info("Migrated: added settings.tracking_enabled column")


_run_column_migrations()

app = FastAPI()

# Serve CSS and JavaScript
app.mount("/static", StaticFiles(directory="static"), name="static")

templates = Jinja2Templates(directory="templates")


@app.on_event("startup")
def _launch_scheduler():
    start_scheduler()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def get_settings(db: Session) -> Settings:
    settings = db.query(Settings).filter(Settings.id == 1).first()
    if settings is None:
        settings = Settings(id=1, frequency=60)
        db.add(settings)
        db.commit()
        db.refresh(settings)
    return settings


@app.get("/", response_class=HTMLResponse)
async def home(request: Request, db: Session = Depends(get_db)):
    last_entry = (
        db.query(CheckIn)
        .order_by(CheckIn.timestamp.desc())
        .first()
    )
    settings = get_settings(db)

    return templates.TemplateResponse(
        request,
        "index.html",
        {
            "last_entry": last_entry,
            "current_time": datetime.now().strftime("%Y-%m-%dT%H:%M"),
            "frequency": settings.frequency,
            "tracking_enabled": settings.tracking_enabled,
            "sync_status": request.query_params.get("sync_status"),
        },
    )


@app.post("/checkin")
async def create_checkin(
    timestamp: str = Form(...),
    category: str = Form(...),
    task: str = Form(...),
    frequency: int = Form(...),
    db: Session = Depends(get_db),
):
    entry = CheckIn(
        timestamp=datetime.fromisoformat(timestamp),
        category=category,
        task=task,
    )
    db.add(entry)

    settings = get_settings(db)
    settings.frequency = frequency
    settings.tracking_enabled = True  # logging an entry always resumes reminders

    db.commit()

    sync_status = _try_sync(db)

    return RedirectResponse(url=f"/?sync_status={sync_status}", status_code=303)


@app.post("/toggle-tracking")
async def toggle_tracking(db: Session = Depends(get_db)):
    settings = get_settings(db)
    settings.tracking_enabled = not settings.tracking_enabled
    db.commit()

    status = "tracking-off" if not settings.tracking_enabled else "tracking-on"
    return RedirectResponse(url=f"/?sync_status={status}", status_code=303)


@app.post("/sync")
async def manual_sync(db: Session = Depends(get_db)):
    sync_status = _try_sync(db)
    return RedirectResponse(url=f"/?sync_status={sync_status}", status_code=303)


@app.post("/test-notify")
async def test_notify():
    """
    Fires an ntfy push immediately, bypassing the clock-boundary check
    in scheduler.py — for testing the notification path without
    waiting for a real :00/:30 to roll around. Not part of the normal
    reminder flow.
    """
    from ntfy import send_reminder

    try:
        send_reminder()
        status = "notify-ok"
    except Exception:
        logger.exception("Test notification failed")
        status = "notify-error"

    return RedirectResponse(url=f"/?sync_status={status}", status_code=303)


def _try_sync(db: Session) -> str:
    """
    Attempts a sync and returns a short status string for display.
    Sync failures never raise past this point — a broken Sheets
    connection shouldn't block logging a check-in, but the user still
    needs to see that it failed rather than assume it silently worked.
    """
    try:
        count = sync_to_sheets(db)
        if count == 0:
            return "up-to-date"
        return f"synced-{count}"
    except Exception:
        logger.exception("Google Sheets sync failed")
        return "error"
