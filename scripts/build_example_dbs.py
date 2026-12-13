"""Build the three synthetic customer databases used by the examples.

Usage:
    python scripts/build_example_dbs.py

Writes data/fitflow.db, data/linguabox.db and data/datanest.db. Every row is
FICTIONAL and generated with a fixed seed, so the files are reproducible.

The generator simulates 36 months of each business month by month: sign-ups,
normal churn (lower for annual plans), and an extra wave of cancellations and
fewer sign-ups in the 60 days after each past price change. How strongly each
segment reacts is a parameter here; the app never sees these parameters, it
only measures the result from the rows, as it would with real data.
"""

from __future__ import annotations

import math
import random
import sqlite3
import sys
from datetime import date, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from pricepulse.data import SCHEMA_SQL, WINDOW_DAYS  # noqa: E402

AS_OF = date(2026, 11, 30)
MONTHS = 36

# churn: monthly %, sens: extra % leaving per +1 % price, usage/nps: means,
# annual: share of annual plans, failed: failed-payment rate, signups: per month.
CONFIGS = {
    "fitflow": {
        "seed": 2901,
        "price": 29.0,
        "history": [("2024-10-01", 25.0, 29.0, "Subida tras añadir cobros automáticos / Increase after adding automatic billing")],
        "acq_elasticity": -1.2,
        "segments": [
            {"code": "price_sensitive", "active": 168, "churn": 3.2, "sens": 0.9, "usage": 6, "tickets": 2.4, "nps": 6.1, "annual": 0.05, "failed": 0.06, "signups": 7},
            {"code": "roi_focused", "active": 189, "churn": 1.4, "sens": 0.35, "usage": 15, "tickets": 1.1, "nps": 7.8, "annual": 0.25, "failed": 0.02, "signups": 6},
            {"code": "power_users", "active": 63, "churn": 0.6, "sens": 0.1, "usage": 40, "tickets": 0.7, "nps": 8.6, "annual": 0.6, "failed": 0.005, "signups": 2},
        ],
    },
    "linguabox": {
        "seed": 4939,
        "price": 49.0,
        "history": [("2025-09-01", 45.0, 49.0, "Subida por nuevos profesores nativos / Increase for new native teachers")],
        "acq_elasticity": -2.0,
        "segments": [
            {"code": "students", "active": 130, "churn": 6.0, "sens": 1.6, "usage": 5, "tickets": 1.6, "nps": 6.8, "annual": 0.02, "failed": 0.08, "signups": 14},
            {"code": "professionals", "active": 91, "churn": 2.5, "sens": 0.4, "usage": 7, "tickets": 0.9, "nps": 7.6, "annual": 0.2, "failed": 0.02, "signups": 6},
            {"code": "loyal", "active": 39, "churn": 0.8, "sens": 0.1, "usage": 8, "tickets": 0.4, "nps": 9.1, "annual": 0.45, "failed": 0.01, "signups": 1},
        ],
    },
    "datanest": {
        "seed": 9911,
        "price": 99.0,
        "history": [("2025-04-01", 89.0, 99.0, "Subida del plan básico / Basic plan increase")],
        "acq_elasticity": -0.8,
        "segments": [
            {"code": "small_shops", "active": 42, "churn": 3.5, "sens": 1.2, "usage": 9, "tickets": 1.8, "nps": 6.4, "annual": 0.1, "failed": 0.05, "signups": 2.2},
            {"code": "marketing_teams", "active": 60, "churn": 1.2, "sens": 0.3, "usage": 26, "tickets": 1.0, "nps": 8.0, "annual": 0.35, "failed": 0.015, "signups": 2.0},
            {"code": "agencies", "active": 18, "churn": 0.9, "sens": 0.15, "usage": 55, "tickets": 2.6, "nps": 7.9, "annual": 0.5, "failed": 0.01, "signups": 0.7},
        ],
    },
}


def _poisson(rng: random.Random, lam: float) -> int:
    if lam <= 0:
        return 0
    limit, k, p = math.exp(-lam), 0, 1.0
    while True:
        p *= rng.random()
        if p <= limit:
            return k
        k += 1


def _price_on(day: date, base_price: float, history: list) -> float:
    price = history[0][1] if history else base_price
    for d, _old, new, _note in history:
        if day >= date.fromisoformat(d):
            price = new
    return price


def _simulate(cfg: dict, seg: dict, rng: random.Random, scale: float) -> list[dict]:
    start = AS_OF - timedelta(days=round(MONTHS * 30.44))
    changes = [(date.fromisoformat(d), (new - old) / old * 100) for d, old, new, _ in cfg["history"]]
    customers: list[dict] = []

    def new_customer(signup: date) -> dict:
        return {"signup": signup, "churn": None, "plan": "annual" if rng.random() < seg["annual"] else "monthly"}

    # Customers already there when the history starts.
    initial = round(seg["active"] * 0.8 * scale)
    for _ in range(initial):
        customers.append(new_customer(start - timedelta(days=rng.randint(30, 900))))

    day = start
    while day < AS_OF:
        nxt = min(AS_OF, day + timedelta(days=30))
        # Sign-ups this month, fewer right after a price increase.
        lam = seg["signups"] * scale
        for cdate, pct in changes:
            if cdate <= day < cdate + timedelta(days=WINDOW_DAYS):
                lam *= max(0.1, 1 + cfg["acq_elasticity"] * pct / 100)
        for _ in range(_poisson(rng, lam)):
            customers.append(new_customer(day + timedelta(days=rng.randint(0, (nxt - day).days - 1))))
        # Normal churn this month.
        for c in customers:
            if c["churn"] is None and c["signup"] < day:
                p = seg["churn"] / 100 * (0.35 if c["plan"] == "annual" else 1.0)
                if rng.random() < p:
                    c["churn"] = day + timedelta(days=rng.randint(0, (nxt - day).days - 1))
        # Extra cancellations in the 60 days after a price change.
        for cdate, pct in changes:
            if day <= cdate < nxt:
                for c in customers:
                    if c["churn"] is None and c["signup"] < cdate:
                        p = seg["sens"] * pct / 100 * (0.3 if c["plan"] == "annual" else 1.0)
                        if rng.random() < p:
                            c["churn"] = cdate + timedelta(days=rng.randint(1, WINDOW_DAYS - 1))
        day = nxt
    return [c for c in customers if c["churn"] is None or c["churn"] >= start]


def _segment_rows(cfg: dict, seg: dict, rng: random.Random) -> list[dict]:
    """Simulate, then rescale so the active count matches the example exactly."""
    scale = 1.0
    for _ in range(8):
        state = rng.getstate()
        rows = _simulate(cfg, seg, rng, scale)
        active = sum(c["churn"] is None for c in rows)
        if abs(active - seg["active"]) <= max(2, seg["active"] * 0.03):
            break
        rng.setstate(state)
        scale *= seg["active"] / max(active, 1)
        rng.random()
    active_rows = [c for c in rows if c["churn"] is None]
    while len(active_rows) > seg["active"]:  # drop the most recent sign-ups
        victim = max(active_rows, key=lambda c: c["signup"])
        rows.remove(victim)
        active_rows.remove(victim)
    while len(active_rows) < seg["active"]:  # add long-standing customers
        c = {"signup": AS_OF - timedelta(days=rng.randint(200, 1000)), "churn": None,
             "plan": "annual" if rng.random() < seg["annual"] else "monthly"}
        rows.append(c)
        active_rows.append(c)
    return rows


def build(key: str, out_dir: Path) -> Path:
    cfg = CONFIGS[key]
    rng = random.Random(cfg["seed"])
    path = out_dir / f"{key}.db"
    path.unlink(missing_ok=True)
    conn = sqlite3.connect(path)
    conn.executescript(SCHEMA_SQL)
    for d, old, new, note in cfg["history"]:
        conn.execute("INSERT INTO price_changes VALUES (?,?,?,?)", (d, old, new, note))
    # Optional business facts (English, as a founder would store them once).
    from pricepulse.demo import EXAMPLES  # noqa: PLC0415 (script-only import)

    ex = EXAMPLES[key]["en"]
    conn.execute(
        "INSERT INTO business VALUES (?,?,?,?)",
        (ex["service_name"], ex["value_proposition"], ex["currency"], ex["gross_margin_pct"]),
    )

    cid = 0
    customer_rows, payment_rows = [], []
    year_ago = AS_OF - timedelta(days=365)
    for seg in cfg["segments"]:
        for c in sorted(_segment_rows(cfg, seg, rng), key=lambda c: c["signup"]):
            cid += 1
            active = c["churn"] is None
            ref = AS_OF if active else c["churn"]
            price = _price_on(ref, cfg["price"], cfg["history"])
            usage = max(0.0, rng.gauss(seg["usage"], seg["usage"] * 0.3) * (1 if active else 0.6))
            tickets = _poisson(rng, seg["tickets"] * (1 if active else 1.4))
            nps = None
            if rng.random() < 0.6:
                nps = int(min(10, max(0, round(rng.gauss(seg["nps"] - (0 if active else 1.5), 1.6)))))
            customer_rows.append((
                cid, seg["code"], c["plan"], price, c["signup"].isoformat(),
                None if active else c["churn"].isoformat(), round(usage, 1), tickets, nps,
            ))
            # Monthly payments over the last 12 months while the customer was active.
            m = date(year_ago.year, year_ago.month, 1)
            while m <= AS_OF:
                month_end = (m.replace(day=28) + timedelta(days=4)).replace(day=1)
                if c["signup"] < month_end and (active or c["churn"] >= m):
                    status = "failed" if rng.random() < seg["failed"] else "paid"
                    payment_rows.append((cid, m.strftime("%Y-%m"), _price_on(m, cfg["price"], cfg["history"]), status))
                m = month_end
    conn.executemany("INSERT INTO customers VALUES (?,?,?,?,?,?,?,?,?)", customer_rows)
    conn.executemany("INSERT INTO payments VALUES (?,?,?,?)", payment_rows)
    conn.commit()
    conn.execute("VACUUM")
    conn.close()
    return path


def main() -> None:
    out = ROOT / "data"
    out.mkdir(exist_ok=True)
    from pricepulse.data import open_example, summarize

    for key in CONFIGS:
        path = build(key, out)
        s = summarize(open_example(key), key, synthetic=True)
        print(f"{path.name}: {s.active_customers} active, churn {s.monthly_churn_pct}%/month, "
              f"{s.signups_per_month} sign-ups/month, {path.stat().st_size // 1024} KB")
        for seg in s.segments:
            r = seg.price_reactions[0] if seg.price_reactions else None
            print(f"  {seg.name:16} {seg.active:4} ({seg.share_pct:4}%) churn {seg.monthly_churn_pct:5}%/m "
                  f"tenure {seg.avg_tenure_months:5}m NPS {seg.avg_nps} annual {seg.annual_plan_pct}% "
                  + (f"| past change {r.price_change_pct:+}% -> left {r.churn_pct}% (base {r.baseline_churn_pct}%), "
                     f"signups {r.signups_change_pct}%" if r else ""))


if __name__ == "__main__":
    main()
