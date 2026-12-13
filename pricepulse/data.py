"""Customer database: loading, validation and deterministic metrics.

PricePulse reads a small SQLite database with the founder's customer history
(or a CSV export of it) and turns it into per-segment facts: churn, tenure,
usage, NPS, annual contracts, failed payments, and how each segment reacted
to past price changes. Those facts anchor the analyst agent and the proposed
estimates at the human checkpoint. All arithmetic happens here, in Python.

Why SQLite in the project and not an external API: it is free, needs no
extra service or key, runs on Streamlit Community Cloud, and judges can try
it without signing up. Uploaded databases are opened in memory only and are
never written to disk.

Schema (see ``SCHEMA_SQL``):
    customers(customer_id, segment, plan, monthly_price, signup_date,
              churn_date, monthly_usage, support_tickets, nps)
    payments(customer_id, month, amount, status)
    price_changes(change_date, old_price, new_price, note)
    business(service_name, value_proposition, currency, gross_margin_pct)  -- optional, one row
"""

from __future__ import annotations

import csv
import io
import sqlite3
from datetime import date, datetime, timedelta
from pathlib import Path

from pydantic import BaseModel, Field

ROOT = Path(__file__).resolve().parents[1]
EXAMPLE_DB_DIR = ROOT / "data"
WINDOW_DAYS = 60  # reaction window after a price change

SCHEMA_SQL = """
CREATE TABLE customers (
    customer_id     INTEGER PRIMARY KEY,
    segment         TEXT NOT NULL,
    plan            TEXT NOT NULL DEFAULT 'monthly',   -- 'monthly' or 'annual'
    monthly_price   REAL NOT NULL,                     -- price paid today (or when they left)
    signup_date     TEXT NOT NULL,                     -- YYYY-MM-DD
    churn_date      TEXT,                              -- NULL while active
    monthly_usage   REAL,                              -- sessions / uses per month
    support_tickets INTEGER DEFAULT 0,                 -- last 12 months
    nps             INTEGER                            -- 0-10, NULL if never answered
);
CREATE TABLE payments (
    customer_id INTEGER NOT NULL REFERENCES customers(customer_id),
    month       TEXT NOT NULL,                         -- YYYY-MM
    amount      REAL NOT NULL,
    status      TEXT NOT NULL DEFAULT 'paid'           -- 'paid' or 'failed'
);
CREATE TABLE price_changes (
    change_date TEXT NOT NULL,                         -- YYYY-MM-DD
    old_price   REAL NOT NULL,
    new_price   REAL NOT NULL,
    note        TEXT
);
CREATE TABLE business (                                -- optional, one row; wins over the AI draft
    service_name      TEXT,
    value_proposition TEXT,
    currency          TEXT,                            -- e.g. EUR
    gross_margin_pct  REAL                             -- 0-100
);
"""

CSV_COLUMNS = [
    "customer_id", "segment", "plan", "monthly_price", "signup_date",
    "churn_date", "monthly_usage", "support_tickets", "nps",
]
REQUIRED_CSV_COLUMNS = {"segment", "monthly_price", "signup_date"}


class DataError(ValueError):
    """The uploaded database or CSV cannot be used."""


# --------------------------------------------------------------------------- #
# Results
# --------------------------------------------------------------------------- #
class PriceReaction(BaseModel):
    """How one segment reacted to one past price change (60-day window)."""

    change_date: str
    price_change_pct: float
    customers_before: int
    churn_pct: float                  # % of the segment that left within 60 days
    baseline_churn_pct: float         # % expected to leave anyway in 60 days
    signups_change_pct: float | None  # signups 60 days after vs 60 days before


class Breakdown(BaseModel):
    """Most frequent values of an extra column (e.g. churn reason) within one segment."""

    scope: str                        # "active" or "churned": which customers the shares refer to
    top: list[tuple[str, float]]      # (value, % of those customers)


class SegmentStats(BaseModel):
    name: str
    active: int
    share_pct: float
    monthly_churn_pct: float          # last 12 months, excluding price-change windows
    avg_tenure_months: float
    avg_usage: float | None
    avg_tickets: float | None
    avg_nps: float | None
    annual_plan_pct: float
    failed_payment_pct: float | None  # last 12 months
    signups_per_month: float          # last 12 months
    avg_price: float | None = None    # average monthly fee of active customers
    price_reactions: list[PriceReaction] = Field(default_factory=list)
    breakdowns: dict[str, Breakdown] = Field(default_factory=dict)


class PriceChangeEvent(BaseModel):
    change_date: str
    old_price: float
    new_price: float
    price_change_pct: float
    note: str = ""
    signups_change_pct: float | None = None  # all segments, 60 days after vs before


class BusinessInfo(BaseModel):
    """Optional facts the founder stored in the database (table ``business``)."""

    service_name: str = ""
    value_proposition: str = ""
    currency: str = ""
    gross_margin_pct: float | None = None


class DataSummary(BaseModel):
    source: str                       # file name or example key
    synthetic: bool = False
    as_of: str
    months_of_history: int
    active_customers: int
    current_price: float
    mrr: float
    monthly_churn_pct: float
    signups_per_month: float
    segments: list[SegmentStats]
    price_changes: list[PriceChangeEvent] = Field(default_factory=list)
    business: BusinessInfo | None = None

    def segment(self, name: str) -> SegmentStats | None:
        key = name.strip().lower()
        return next((s for s in self.segments if s.name.strip().lower() == key), None)

    def for_prompt(self) -> dict:
        """Compact, LLM-friendly view (rounded numbers, no customer rows)."""
        return {
            "as_of": self.as_of,
            "months_of_history": self.months_of_history,
            "active_customers": self.active_customers,
            "monthly_churn_pct": self.monthly_churn_pct,
            "signups_per_month": self.signups_per_month,
            "past_price_changes": [
                {"date": p.change_date, "old_price": p.old_price, "new_price": p.new_price,
                 "change_pct": p.price_change_pct, "signups_change_60d_pct": p.signups_change_pct,
                 "note": p.note or None}
                for p in self.price_changes
            ],
            "segments": [
                {
                    "name": s.name,
                    "active_customers": s.active,
                    "share_pct": s.share_pct,
                    "avg_monthly_fee": s.avg_price,
                    "monthly_churn_pct": s.monthly_churn_pct,
                    "avg_tenure_months": s.avg_tenure_months,
                    "avg_monthly_usage": s.avg_usage,
                    "support_tickets_per_customer_12m": s.avg_tickets,
                    "avg_nps_0_10": s.avg_nps,
                    "annual_plan_pct": s.annual_plan_pct,
                    "failed_payment_pct_12m": s.failed_payment_pct,
                    "breakdowns": {
                        dim: {"among": b.scope + "_customers", "top_values_pct": [[v, p] for v, p in b.top]}
                        for dim, b in s.breakdowns.items()
                    } or None,
                    "reaction_to_past_price_changes": [
                        {"date": r.change_date, "price_change_pct": r.price_change_pct,
                         "left_within_60_days_pct": r.churn_pct,
                         "would_have_left_anyway_pct": r.baseline_churn_pct}
                        for r in s.price_reactions
                    ],
                }
                for s in self.segments
            ],
        }


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
def example_db_path(key: str) -> Path:
    return EXAMPLE_DB_DIR / f"{key}.db"


def open_example(key: str) -> sqlite3.Connection:
    path = example_db_path(key)
    if not path.exists():
        raise DataError(f"Example database not found: {path.name}. Run scripts/build_example_dbs.py.")
    return open_bytes(path.read_bytes())


def open_bytes(raw: bytes) -> sqlite3.Connection:
    """Open a SQLite file from bytes, fully in memory (nothing touches disk)."""
    if not raw.startswith(b"SQLite format 3\x00"):
        raise DataError("The file is not a SQLite database.")
    conn = sqlite3.connect(":memory:")
    try:
        conn.deserialize(raw)
    except sqlite3.DatabaseError as exc:
        raise DataError(f"The SQLite file cannot be read: {exc}") from exc
    validate(conn)
    return conn


def open_csv(raw: bytes) -> sqlite3.Connection:
    """Build an in-memory database from a customers CSV (comma or semicolon)."""
    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    sample = text[:2000]
    delimiter = ";" if sample.count(";") > sample.count(",") else ","
    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    cols = {c.strip().lower() for c in (reader.fieldnames or [])}
    missing = REQUIRED_CSV_COLUMNS - cols
    if missing:
        raise DataError("Missing CSV columns: " + ", ".join(sorted(missing)))

    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_SQL)
    rows = []
    for i, raw_row in enumerate(reader, start=1):
        r = {k.strip().lower(): (v or "").strip() for k, v in raw_row.items() if k}
        try:
            rows.append((
                int(r.get("customer_id") or i),
                r["segment"] or "—",
                (r.get("plan") or "monthly").lower(),
                float(r["monthly_price"].replace(",", ".")),
                _iso(r["signup_date"]),
                _iso(r["churn_date"]) if r.get("churn_date") else None,
                _num(r.get("monthly_usage")),
                int(_num(r.get("support_tickets")) or 0),
                int(_num(r.get("nps"))) if _num(r.get("nps")) is not None else None,
            ))
        except (ValueError, KeyError) as exc:
            raise DataError(f"Row {i}: {exc}") from exc
    if not rows:
        raise DataError("The CSV has no rows.")
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?,?,?,?)", rows)
    conn.commit()
    return conn


def _iso(value: str) -> str:
    value = value.strip()
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(value, fmt).date().isoformat()
        except ValueError:
            continue
    raise ValueError(f"unrecognised date '{value}' (use YYYY-MM-DD)")


def _num(value: str | None) -> float | None:
    if value is None or str(value).strip() == "":
        return None
    return float(str(value).replace(",", "."))


def validate(conn: sqlite3.Connection) -> None:
    tables = {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}
    if "customers" not in tables:
        raise DataError("The database has no 'customers' table (see the template).")
    cols = {r[1] for r in conn.execute("PRAGMA table_info(customers)")}
    missing = {"segment", "monthly_price", "signup_date", "churn_date"} - cols
    if missing:
        raise DataError("Missing columns in 'customers': " + ", ".join(sorted(missing)))
    n = conn.execute("SELECT COUNT(*) FROM customers WHERE churn_date IS NULL").fetchone()[0]
    if n == 0:
        raise DataError("The database has no active customers (churn_date empty).")


# --------------------------------------------------------------------------- #
# Metrics
# --------------------------------------------------------------------------- #
def _d(s: str | None) -> date | None:
    return date.fromisoformat(s[:10]) if s else None


def _has(conn: sqlite3.Connection, table: str, column: str | None = None) -> bool:
    if column is None:
        return bool(conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name=?", (table,)
        ).fetchone())
    return column in {r[1] for r in conn.execute(f"PRAGMA table_info({table})")}


def _mean(values: list[float]) -> float | None:
    vals = [v for v in values if v is not None]
    return round(sum(vals) / len(vals), 1) if vals else None


def _active_on(rows: list[dict], day: date) -> list[dict]:
    return [r for r in rows if r["signup"] <= day and (r["churn"] is None or r["churn"] > day)]


def summarize(
    conn: sqlite3.Connection,
    source: str,
    synthetic: bool = False,
    segment_labels: dict[str, str] | None = None,
) -> DataSummary:
    """Compute every metric the app and the agents use. Deterministic.

    ``segment_labels`` maps the database's segment codes to display names
    (used by the bilingual examples). The reference date is the latest date
    found in the data, so results do not change with the calendar.
    """
    labels = segment_labels or {}
    validate(conn)
    get = lambda col: col if _has(conn, "customers", col) else "NULL"  # noqa: E731
    rows = [
        {
            "id": r[0], "segment": labels.get(r[1], r[1]), "plan": (r[2] or "monthly").lower(),
            "price": float(r[3]), "signup": _d(r[4]), "churn": _d(r[5]),
            "usage": r[6], "tickets": r[7], "nps": r[8],
        }
        for r in conn.execute(
            f"SELECT customer_id, segment, {get('plan')}, monthly_price, signup_date, churn_date, "
            f"{get('monthly_usage')}, {get('support_tickets')}, {get('nps')} FROM customers"
        )
    ]
    all_dates = [r["signup"] for r in rows] + [r["churn"] for r in rows if r["churn"]]
    as_of = max(all_dates)
    first = min(r["signup"] for r in rows)
    months_hist = max(1, round((as_of - first).days / 30.44))
    year_ago = as_of - timedelta(days=365)

    changes: list[PriceChangeEvent] = []
    if _has(conn, "price_changes"):
        for c in conn.execute("SELECT change_date, old_price, new_price, note FROM price_changes ORDER BY change_date"):
            pct = (c[2] - c[1]) / c[1] * 100 if c[1] else 0.0
            changes.append(PriceChangeEvent(
                change_date=c[0][:10], old_price=c[1], new_price=c[2],
                price_change_pct=round(pct, 1), note=c[3] or "",
            ))
    windows = [(_d(c.change_date), _d(c.change_date) + timedelta(days=WINDOW_DAYS)) for c in changes]

    def in_window(day: date) -> bool:
        return any(a <= day < b for a, b in windows)

    def monthly_churn(group: list[dict]) -> float:
        """Churn per month over the last 12 months, outside price-change windows."""
        excluded_days = sum(
            max(0, (min(b, as_of) - max(a, year_ago)).days) for a, b in windows
        )
        months = max(1.0, (365 - excluded_days) / 30.44)
        left = [r for r in group if r["churn"] and year_ago < r["churn"] <= as_of and not in_window(r["churn"])]
        avg_base = (len(_active_on(group, year_ago)) + len(_active_on(group, as_of))) / 2 or 1
        return round(len(left) / avg_base / months * 100, 2)

    failed: dict[int, tuple[int, int]] = {}
    if _has(conn, "payments"):
        since = year_ago.isoformat()[:7]
        for cid, status, n in conn.execute(
            "SELECT customer_id, status, COUNT(*) FROM payments WHERE month > ? GROUP BY customer_id, status",
            (since,),
        ):
            f, tot = failed.get(cid, (0, 0))
            failed[cid] = (f + (n if status == "failed" else 0), tot + n)

    active_all = [r for r in rows if r["churn"] is None]
    seg_names = list(dict.fromkeys(r["segment"] for r in rows))
    segments: list[SegmentStats] = []
    for name in seg_names:
        group = [r for r in rows if r["segment"] == name]
        active = [r for r in group if r["churn"] is None]
        if not active:
            continue
        m_churn = monthly_churn(group)
        reactions = []
        for c, (a, b) in zip(changes, windows, strict=True):
            before = _active_on(group, a)
            if not before:
                continue
            left = [r for r in before if r["churn"] and a <= r["churn"] < b]
            s_before = sum(1 for r in group if a - timedelta(days=WINDOW_DAYS) <= r["signup"] < a)
            s_after = sum(1 for r in group if a <= r["signup"] < b)
            reactions.append(PriceReaction(
                change_date=c.change_date,
                price_change_pct=c.price_change_pct,
                customers_before=len(before),
                churn_pct=round(len(left) / len(before) * 100, 1),
                baseline_churn_pct=round((1 - (1 - m_churn / 100) ** 2) * 100, 1),
                signups_change_pct=round((s_after - s_before) / s_before * 100, 1) if s_before else None,
            ))
        pay = [failed[r["id"]] for r in group if r["id"] in failed]
        pay_total = sum(t for _, t in pay)
        segments.append(SegmentStats(
            name=name,
            active=len(active),
            share_pct=round(len(active) / len(active_all) * 100, 1),
            monthly_churn_pct=m_churn,
            avg_tenure_months=round(sum((as_of - r["signup"]).days for r in active) / len(active) / 30.44, 1),
            avg_usage=_mean([r["usage"] for r in active]),
            avg_tickets=_mean([r["tickets"] for r in active]),
            avg_nps=_mean([r["nps"] for r in active]),
            annual_plan_pct=round(sum(r["plan"] == "annual" for r in active) / len(active) * 100, 1),
            failed_payment_pct=round(sum(f for f, _ in pay) / pay_total * 100, 1) if pay_total else None,
            signups_per_month=round(sum(1 for r in group if year_ago < r["signup"] <= as_of) / 12, 1),
            avg_price=round(sum(r["price"] for r in active) / len(active), 2),
            price_reactions=reactions,
        ))

    for c, (a, b) in zip(changes, windows, strict=True):
        s_before = sum(1 for r in rows if a - timedelta(days=WINDOW_DAYS) <= r["signup"] < a)
        s_after = sum(1 for r in rows if a <= r["signup"] < b)
        if s_before:
            c.signups_change_pct = round((s_after - s_before) / s_before * 100, 1)

    _add_breakdowns(conn, segments, labels)

    business = None
    if _has(conn, "business"):
        cols = [c for c in ("service_name", "value_proposition", "currency", "gross_margin_pct") if _has(conn, "business", c)]
        row = conn.execute(f"SELECT {', '.join(cols)} FROM business LIMIT 1").fetchone() if cols else None
        if row:
            vals = dict(zip(cols, row, strict=True))
            margin = vals.get("gross_margin_pct")
            info = BusinessInfo(
                service_name=str(vals.get("service_name") or "").strip()[:80],
                value_proposition=str(vals.get("value_proposition") or "").strip()[:1500],
                currency=str(vals.get("currency") or "").strip().upper()[:5],
                gross_margin_pct=float(margin) if margin not in (None, "") and 0 <= float(margin) <= 100 else None,
            )
            if any([info.service_name, info.value_proposition, info.currency, info.gross_margin_pct is not None]):
                business = info

    prices = sorted(r["price"] for r in active_all)
    current_price = prices[len(prices) // 2]
    return DataSummary(
        source=source,
        synthetic=synthetic,
        as_of=as_of.isoformat(),
        months_of_history=months_hist,
        active_customers=len(active_all),
        current_price=current_price,
        mrr=round(sum(r["price"] for r in active_all), 2),
        monthly_churn_pct=monthly_churn(rows),
        signups_per_month=round(sum(1 for r in rows if year_ago < r["signup"] <= as_of) / 12, 1),
        segments=segments,
        price_changes=changes,
        business=business,
    )


EXTRA_PREFIX = "x__"


def _add_breakdowns(conn: sqlite3.Connection, segments: list[SegmentStats], labels: dict[str, str]) -> None:
    """Top values of the extra columns chosen in the mapping (``x__<name>``), per segment.

    A column filled mostly for churned customers (like a churn reason) is
    summarised over churned customers; any other over active ones.
    """
    extras = [c for c in (r[1] for r in conn.execute("PRAGMA table_info(customers)")) if c.startswith(EXTRA_PREFIX)]
    if not extras:
        return
    import pandas as pd  # local: only needed for mapped databases

    df = pd.read_sql_query(
        "SELECT segment, churn_date, " + ", ".join(f'"{c}"' for c in extras) + " FROM customers", conn
    )
    df["segment"] = df["segment"].map(lambda x: labels.get(x, x))
    churned = df["churn_date"].notna() & (df["churn_date"].astype(str).str.strip() != "")
    by_name = {s.name: s for s in segments}
    for col in extras:
        filled = df[col].notna() & (df[col].astype(str).str.strip() != "")
        if not filled.any():
            continue
        scope = "churned" if (churned & filled).sum() >= 0.8 * filled.sum() else "active"
        part = df[(churned if scope == "churned" else ~churned) & filled]
        for name, group in part.groupby("segment"):
            stats = by_name.get(name)
            if stats is None or group.empty:
                continue
            vc = group[col].astype(str).str.strip().value_counts(normalize=True).head(3)
            stats.breakdowns[col[len(EXTRA_PREFIX):]] = Breakdown(
                scope=scope, top=[(str(k)[:60], round(float(v) * 100, 1)) for k, v in vc.items()]
            )


def csv_template() -> bytes:
    """A small CSV template the founder can download and fill."""
    sample = [
        ["1", "Price-sensitive", "monthly", "29", "2024-03-14", "", "6", "1", "6"],
        ["2", "ROI-focused", "annual", "29", "2023-11-02", "", "18", "0", "9"],
        ["3", "Price-sensitive", "monthly", "25", "2023-06-20", "2025-01-10", "3", "2", "4"],
    ]
    out = io.StringIO()
    w = csv.writer(out)
    w.writerow(CSV_COLUMNS)
    w.writerows(sample)
    return out.getvalue().encode("utf-8")
