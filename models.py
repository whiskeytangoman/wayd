from sqlalchemy import Column
from sqlalchemy import Integer
from sqlalchemy import String
from sqlalchemy import DateTime
from sqlalchemy import Boolean

from database import Base


class CheckIn(Base):
    __tablename__ = "checkins"

    id = Column(Integer, primary_key=True)

    timestamp = Column(DateTime)

    category = Column(String)

    task = Column(String)

    synced = Column(Boolean, default=False)


class Settings(Base):
    """
    Single-row table holding app-wide settings. Always read/write the
    row with id=1 — there's only ever one, since this is a single-user
    app with one active reminder frequency at a time.
    """
    __tablename__ = "settings"

    id = Column(Integer, primary_key=True)

    frequency = Column(Integer, default=60)  # minutes: 30, 60, or 120

    last_notified = Column(DateTime, nullable=True)  # last clock boundary a reminder fired for

    tracking_enabled = Column(Boolean, default=True)  # False = reminders paused (e.g. end of day)
