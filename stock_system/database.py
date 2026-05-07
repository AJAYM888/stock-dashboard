# ─────────────────────────────────────────────
#  database.py — all table definitions
#  Supports both SQLite (local) and PostgreSQL (Supabase)
#  Set DATABASE_URL in .env for Supabase
#  Leave DATABASE_URL empty to use local SQLite
# ─────────────────────────────────────────────

import os
from dotenv import load_dotenv
from sqlalchemy import (
    create_engine, Column, String, Float, Integer,
    Date, DateTime, Text, UniqueConstraint
)
from sqlalchemy.orm import declarative_base, sessionmaker
from datetime import datetime

load_dotenv()

Base = declarative_base()


# ── 1. Daily price + delivery data ───────────
class PriceData(Base):
    __tablename__ = "price_data"
    __table_args__ = (UniqueConstraint("symbol", "date"),)

    id           = Column(Integer, primary_key=True, autoincrement=True)
    symbol       = Column(String(20), nullable=False, index=True)
    date         = Column(Date, nullable=False, index=True)
    open         = Column(Float)
    high         = Column(Float)
    low          = Column(Float)
    close        = Column(Float)
    volume       = Column(Float)
    delivery_qty = Column(Float)
    delivery_pct = Column(Float)
    created_at   = Column(DateTime, default=datetime.utcnow)


# ── 2. Quarterly financial results ───────────
class QuarterlyResult(Base):
    __tablename__ = "quarterly_results"
    __table_args__ = (UniqueConstraint("symbol", "period"),)

    id               = Column(Integer, primary_key=True, autoincrement=True)
    symbol           = Column(String(20), nullable=False, index=True)
    period           = Column(String(20), nullable=False)
    revenue          = Column(Float)
    ebitda           = Column(Float)
    pat              = Column(Float)
    eps              = Column(Float)
    revenue_yoy      = Column(Float)
    pat_yoy          = Column(Float)
    ebitda_margin    = Column(Float)
    result_date      = Column(Date)
    beat_miss        = Column(String(10))
    created_at       = Column(DateTime, default=datetime.utcnow)


# ── 3. Fundamental ratios snapshot ───────────
class FundamentalSnapshot(Base):
    __tablename__ = "fundamental_snapshots"
    __table_args__ = (UniqueConstraint("symbol", "date"),)

    id            = Column(Integer, primary_key=True, autoincrement=True)
    symbol        = Column(String(20), nullable=False, index=True)
    date          = Column(Date, nullable=False, index=True)
    pe            = Column(Float)
    pb            = Column(Float)
    roe           = Column(Float)
    roce          = Column(Float)
    ev_ebitda     = Column(Float)
    debt_equity   = Column(Float)
    div_yield     = Column(Float)
    market_cap    = Column(Float)
    promoter_hold = Column(Float)
    fii_hold      = Column(Float)
    dii_hold      = Column(Float)
    created_at    = Column(DateTime, default=datetime.utcnow)


# ── 4. Derivatives daily snapshot ────────────
class DerivativesSnapshot(Base):
    __tablename__ = "derivatives_snapshots"
    __table_args__ = (UniqueConstraint("symbol", "date"),)

    id             = Column(Integer, primary_key=True, autoincrement=True)
    symbol         = Column(String(20), nullable=False, index=True)
    date           = Column(Date, nullable=False, index=True)
    pcr            = Column(Float)
    max_pain       = Column(Float)
    total_ce_oi    = Column(Float)
    total_pe_oi    = Column(Float)
    atm_iv         = Column(Float)
    nearest_expiry = Column(Date)
    created_at     = Column(DateTime, default=datetime.utcnow)


# ── 5. FII / DII daily flows ─────────────────
class FIIDIIFlow(Base):
    __tablename__ = "fii_dii_flows"
    __table_args__ = (UniqueConstraint("date", "category"),)

    id         = Column(Integer, primary_key=True, autoincrement=True)
    date       = Column(Date, nullable=False, index=True)
    category   = Column(String(10), nullable=False)
    buy_value  = Column(Float)
    sell_value = Column(Float)
    net_value  = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)


# ── 6. Macro indicators ───────────────────────
class MacroData(Base):
    __tablename__ = "macro_data"
    __table_args__ = (UniqueConstraint("date", "metric"),)

    id         = Column(Integer, primary_key=True, autoincrement=True)
    date       = Column(Date, nullable=False, index=True)
    metric     = Column(String(30), nullable=False)
    value      = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)


# ── 7. News & sentiment ───────────────────────
class NewsItem(Base):
    __tablename__ = "news"

    id         = Column(Integer, primary_key=True, autoincrement=True)
    date       = Column(Date, nullable=False, index=True)
    symbol     = Column(String(20), index=True)
    headline   = Column(Text, nullable=False)
    source     = Column(String(50))
    sentiment  = Column(Float)
    url        = Column(Text)
    created_at = Column(DateTime, default=datetime.utcnow)


# ── 8. Corporate events calendar ─────────────
class CorporateEvent(Base):
    __tablename__ = "corporate_events"
    __table_args__ = (UniqueConstraint("symbol", "event_date", "event_type"),)

    id          = Column(Integer, primary_key=True, autoincrement=True)
    symbol      = Column(String(20), nullable=False, index=True)
    event_date  = Column(Date, nullable=False, index=True)
    event_type  = Column(String(50))
    description = Column(Text)
    created_at  = Column(DateTime, default=datetime.utcnow)


# ─────────────────────────────────────────────
#  Engine setup — SQLite locally, PostgreSQL on Supabase
# ─────────────────────────────────────────────

DATABASE_URL = os.getenv("DATABASE_URL")
DB_PATH      = os.getenv("DB_PATH", "stock_system.db")

if DATABASE_URL:
    # ── Supabase / PostgreSQL ─────────────────
    # Fix Supabase URL format if needed
    # Supabase gives "postgres://" but SQLAlchemy needs "postgresql://"
    if DATABASE_URL.startswith("postgres://"):
        DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql://", 1)

    engine = create_engine(
        DATABASE_URL,
        echo=False,
        pool_pre_ping=True,       # test connection before using
        pool_recycle=300,         # recycle connections every 5 min
        connect_args={
            "sslmode": "require"  # Supabase requires SSL
        }
    )
    print(f"[DB] Connected to PostgreSQL (Supabase)")
else:
    # ── Local SQLite ──────────────────────────
    engine = create_engine(
        f"sqlite:///{DB_PATH}",
        echo=False,
        connect_args={"check_same_thread": False}
    )
    print(f"[DB] Connected to SQLite — {DB_PATH}")


SessionLocal = sessionmaker(bind=engine)


def init_db():
    """Create all tables if they don't exist yet."""
    Base.metadata.create_all(engine)
    db_type = "PostgreSQL" if DATABASE_URL else "SQLite"
    print(f"[DB] Initialised — {db_type}")


def get_session():
    """Return a new database session. Always close after use."""
    return SessionLocal()


def upsert(session, model, unique_fields: dict, data: dict):
    """
    Insert a row if it doesn't exist, update if it does.
    Works identically on both SQLite and PostgreSQL.
    """
    obj = session.query(model).filter_by(**unique_fields).first()
    if obj:
        for k, v in data.items():
            setattr(obj, k, v)
    else:
        obj = model(**{**unique_fields, **data})
        session.add(obj)
    return obj