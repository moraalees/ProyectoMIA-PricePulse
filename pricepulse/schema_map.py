"""Map any customer table onto PricePulse's internal schema.

The schema-reader agent (or, without AI, the synonym rules below) says which
column plays each role: segment, monthly price, sign-up date, churn date or
status... Python checks the mapping against the real data and then builds
the internal tables in memory, so every metric is still computed in code.
"""

from __future__ import annotations

import re
import sqlite3
import unicodedata

import pandas as pd
from pydantic import BaseModel, Field, field_validator

from .data import EXTRA_PREFIX, SCHEMA_SQL
from .profiling import DatasetProfile, TableProfile, to_date, to_number

MAX_SEGMENTS = 5
ROLES = ("customer_id", "segment", "price", "signup_date", "churn_date", "status", "plan", "usage", "tickets", "nps")


class PriceChangeMap(BaseModel):
    table: str
    date: str
    old_price: str
    new_price: str
    note: str | None = None


class ColumnMapping(BaseModel):
    """Which column plays each role. Only ``price`` and ``signup_date`` are required."""

    table: str
    customer_id: str | None = None
    segment: str | None = None
    price: str
    signup_date: str
    churn_date: str | None = None
    status: str | None = None
    churn_values: list[str] = Field(default_factory=list)   # status values meaning "left"
    status_date: str | None = None                          # when the status changed (if no churn date)
    plan: str | None = None
    annual_values: list[str] = Field(default_factory=list)  # plan values meaning annual billing
    usage: str | None = None
    tickets: str | None = None
    nps: str | None = None
    extra_dimensions: list[str] = Field(default_factory=list, max_length=3)
    price_changes: PriceChangeMap | None = None
    explanations: dict[str, str] = Field(default_factory=dict)
    warnings: list[str] = Field(default_factory=list)

    @field_validator("extra_dimensions", mode="before")
    @classmethod
    def _three(cls, v):
        return list(dict.fromkeys(v))[:3] if isinstance(v, list) else v

    @field_validator("explanations", mode="before")
    @classmethod
    def _short(cls, v):
        return {str(k): str(x)[:300] for k, x in v.items() if x} if isinstance(v, dict) else v


class SegmentFilter(BaseModel):
    """Founder's choice: analyse only some values of one column (e.g. one plan)."""

    column: str
    values: list[str]


# --------------------------------------------------------------------------- #
# Synonym rules (demo mode and fallback)
# --------------------------------------------------------------------------- #
def _norm(text: str) -> str:
    t = unicodedata.normalize("NFKD", text).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "_", t).strip("_")


SYNONYMS: dict[str, list[str]] = {
    "customer_id": ["customer_id", "id_cliente", "client_id", "cliente_id", "user_id", "account_id", "id"],
    "segment": ["segment", "segmento", "tipo_cliente", "customer_type", "client_type", "tipo", "type", "categoria",
                "category", "tier", "perfil", "type_client", "segment_client"],
    "price": ["monthly_price", "cuota_mensual", "precio_mensual", "mrr", "cuota", "precio", "price", "fee", "tarifa",
              "importe_mensual", "amount", "prix", "montant", "abonnement_mensuel", "monthly_fee", "importe"],
    "signup_date": ["signup_date", "fecha_alta", "start_date", "created_at", "fecha_inicio", "fecha_creacion",
                    "date_creation", "date_inscription", "subscribed_at", "alta", "creation", "created"],
    "churn_date": ["churn_date", "fecha_baja", "cancel_date", "cancelled_at", "canceled_at", "end_date",
                   "fecha_fin", "date_resiliation", "date_fin", "churned_at", "baja"],
    "status": ["status", "estado", "state", "estado_cliente", "statut", "active", "activo"],
    "status_date": ["ultima_actualizacion", "updated_at", "last_update", "fecha_modificacion", "modified_at",
                    "ultima_fecha_de_modificacion", "date_modification"],
    "plan": ["plan", "plan_contratado", "billing", "billing_period", "periodicidad", "subscription", "suscripcion",
             "formule", "abonnement", "producto", "product"],
    "usage": ["monthly_usage", "uso", "usage", "uso_mensual", "sessions", "sesiones", "logins", "usos"],
    "tickets": ["support_tickets", "tickets", "incidencias", "soporte", "tickets_soporte"],
    "nps": ["nps", "satisfaccion", "satisfaction", "csat", "score_nps", "puntuacion"],
}
CHURN_WORDS = ("baja", "cancel", "churn", "inactiv", "cerrad", "closed", "terminat", "ended", "lost", "perdid",
               "resili", "expired", "expirad", "former", "anulad")
ANNUAL_WORDS = ("anual", "annual", "yearly", "year", "ano", "annuel", "12_mes", "12_month")
EXTRA_HINTS = ("motivo", "reason", "raison", "canal", "channel", "source", "metodo_pago", "payment", "pago",
               "region", "provincia", "pais", "country", "industry", "sector", "plan")

KIND_FOR = {
    "customer_id": {"id", "number", "category", "text"}, "segment": {"category"}, "price": {"number"},
    "signup_date": {"date"}, "churn_date": {"date"}, "status": {"category"}, "status_date": {"date"},
    "plan": {"category"}, "usage": {"number"}, "tickets": {"number"}, "nps": {"number", "category"},
}


def _best(table: TableProfile, role: str, used: set[str]) -> str | None:
    best, score = None, 0
    for c in table.columns:
        if c.name in used or c.personal or c.kind not in KIND_FOR[role]:
            continue
        n = _norm(c.name)
        for rank, syn in enumerate(SYNONYMS[role]):
            s = 0
            if n == syn:
                s = 100 - rank
            elif syn in n.split("_") or (len(syn) > 4 and syn in n):
                s = 60 - rank
            if s > score:
                best, score = c.name, s
    return best


def guess_mapping(profile: DatasetProfile) -> ColumnMapping | None:
    """Rule-based mapping from column names (Spanish, English, French)."""
    candidates = []
    for t in profile.tables:
        used: set[str] = set()
        roles = {}
        for role in ("price", "signup_date", "churn_date", "status_date", "segment", "status", "plan",
                     "customer_id", "usage", "tickets", "nps"):
            col = _best(t, role, used)
            if col:
                roles[role] = col
                used.add(col)
        if "price" in roles and "signup_date" in roles:
            candidates.append((len(roles) * 10 + t.rows / 1e9, t, roles))
    if not candidates:
        return None
    _, t, roles = max(candidates, key=lambda x: x[0])
    churn_values: list[str] = []
    if "status" in roles:
        col = t.column(roles["status"])
        churn_values = [v for v, _ in (col.top_values or []) if any(w in _norm(v) for w in CHURN_WORDS)]
        if not churn_values and "churn_date" not in roles:
            roles.pop("status")
    if "status" not in roles:
        roles.pop("status_date", None)
    annual_values = []
    if "plan" in roles:
        col = t.column(roles["plan"])
        annual_values = [v for v, _ in (col.top_values or []) if any(w in _norm(v) for w in ANNUAL_WORDS)]
    used = set(roles.values())
    extras = []
    for c in t.columns:
        if c.name in used or c.personal or c.kind != "category" or c.distinct < 2:
            continue
        ranks = [i for i, h in enumerate(EXTRA_HINTS) if h in _norm(c.name)]
        if ranks:
            extras.append((min(ranks), c.name))
    extras = [name for _, name in sorted(extras)]
    return ColumnMapping(
        table=t.name, churn_values=churn_values, annual_values=annual_values,
        extra_dimensions=extras[:3], **roles,
    )


# --------------------------------------------------------------------------- #
# Validation against the real data
# --------------------------------------------------------------------------- #
def validate_mapping(tables: dict[str, pd.DataFrame], m: ColumnMapping) -> list[str]:
    """Problems that make the mapping unusable (empty list = OK)."""
    errors: list[str] = []
    df = tables.get(m.table)
    if df is None:
        return [f"Table '{m.table}' does not exist."]
    for role in (*ROLES, "status_date"):
        col = getattr(m, role)
        if col is not None and col not in df.columns:
            errors.append(f"Column '{col}' ({role}) does not exist.")
    for col in m.extra_dimensions:
        if col not in df.columns:
            errors.append(f"Column '{col}' (extra) does not exist.")
    if errors:
        return errors
    price = to_number(df[m.price])
    if price.notna().mean() < 0.9 or (price.dropna() <= 0).mean() > 0.1:
        errors.append(f"'{m.price}' is not a positive price in most rows.")
    if to_date(df[m.signup_date]).notna().mean() < 0.8:
        errors.append(f"'{m.signup_date}' is not a readable date in most rows.")
    if m.churn_date is not None:
        filled = df[m.churn_date].notna() & (df[m.churn_date].astype(str).str.strip() != "")
        if filled.any() and to_date(df.loc[filled, m.churn_date]).notna().mean() < 0.8:
            errors.append(f"'{m.churn_date}' is not a readable date.")
    if m.status is not None:
        present = set(df[m.status].dropna().astype(str).str.strip())
        missing = [v for v in m.churn_values if v not in present]
        if missing:
            errors.append(f"Values not found in '{m.status}': {', '.join(missing)}.")
    pc = m.price_changes
    if pc is not None:
        t = tables.get(pc.table)
        if t is None or any(c not in t.columns for c in (pc.date, pc.old_price, pc.new_price)):
            errors.append("The price-change table or its columns do not exist.")
    return errors


def mapping_warnings(tables: dict[str, pd.DataFrame], m: ColumnMapping, lang: str) -> list[str]:
    """Plain-language notes on how the data will be read (computed, not from the model)."""
    es = lang == "es"
    fr = lang == "fr"
    out = []
    df = tables[m.table]
    if m.churn_date is None and m.status is None:
        out.append("No hay fecha de baja ni estado: todos los clientes se tratarán como activos."
                   if es else "Aucune date de résiliation ni statut : tous les clients seront considérés comme actifs."
                   if fr else "No churn date or status: every customer is treated as active.")
    elif m.churn_date is None:
        out.append(f"No hay fecha de baja: se usa «{m.status}» ({', '.join(m.churn_values)})."
                   if es else f"Pas de date de résiliation : « {m.status} » est utilisé ({', '.join(m.churn_values)})."
                   if fr else f"No churn date: '{m.status}' is used ({', '.join(m.churn_values)}).")
    if m.segment is None:
        out.append("No hay columna de segmento: se crean 3 segmentos por tramos de precio."
                   if es else "Aucune colonne de segment : 3 segments sont créés par tranche de prix."
                   if fr else "No segment column: 3 segments are created by price band.")
    if m.plan and m.plan != m.segment:
        price = to_number(df[m.price])
        med = price.groupby(df[m.plan]).median().dropna()
        if len(med) > 1 and med.max() > med.min() * 2:
            out.append(f"La cuota varía mucho según «{m.plan}» ({med.min():.0f}–{med.max():.0f}): "
                       "puedes analizar solo algunos planes con el filtro."
                       if es else f"Le tarif varie beaucoup selon « {m.plan} » ({med.min():.0f}–{med.max():.0f}) : "
                       "vous pouvez filtrer certains forfaits pour les analyser."
                       if fr else f"The fee varies a lot by '{m.plan}' ({med.min():.0f}–{med.max():.0f}): "
                       "you can analyse some plans only with the filter.")
    if m.price_changes is None:
        out.append("No hay historial de cambios de precio: la sensibilidad al precio no se puede medir."
                   if es else "Aucun historique de changement de prix : la sensibilité au prix ne peut pas être mesurée."
                   if fr else "No price-change history: price sensitivity cannot be measured.")
    return out


# --------------------------------------------------------------------------- #
# Normalisation into the internal schema (in memory)
# --------------------------------------------------------------------------- #
def normalize(
    tables: dict[str, pd.DataFrame],
    m: ColumnMapping,
    lang: str = "en",
    flt: SegmentFilter | None = None,
) -> sqlite3.Connection:
    df = tables[m.table]
    if flt is not None and flt.values and flt.column in df.columns:
        df = df[df[flt.column].astype(str).str.strip().isin(flt.values)]
        if df.empty:
            raise ValueError("The filter leaves no customers.")
    out = pd.DataFrame(index=df.index)
    out["customer_id"] = range(1, len(df) + 1)
    out["monthly_price"] = to_number(df[m.price])
    out["signup_date"] = to_date(df[m.signup_date])
    churn = to_date(df[m.churn_date]) if m.churn_date else pd.Series(pd.NaT, index=df.index)
    if m.status and m.churn_values:
        left = df[m.status].astype(str).str.strip().isin(m.churn_values)
        when = to_date(df[m.status_date]) if m.status_date else pd.Series(pd.NaT, index=df.index)
        fallback = max(out["signup_date"].max(), churn.max() if churn.notna().any() else out["signup_date"].max())
        # Customers marked as gone but without a churn date: use the status date, else the latest date.
        churn = churn.where(~left | churn.notna(), when.fillna(fallback))
    out["churn_date"] = churn
    out = out[out["monthly_price"].notna() & (out["monthly_price"] > 0) & out["signup_date"].notna()]
    if out.empty:
        raise ValueError("No usable rows after reading price and sign-up date.")
    df = df.loc[out.index]

    if m.segment:
        seg = df[m.segment].astype(str).str.strip().replace({"": None, "nan": None}).fillna("—")
    else:
        q = out["monthly_price"].quantile([1 / 3, 2 / 3]).tolist()
        names = (["Precio bajo", "Precio medio", "Precio alto"] if lang == "es"
                 else ["Prix bas", "Prix moyen", "Prix élevé"] if lang == "fr"
                 else ["Low price", "Mid price", "High price"])
        seg = pd.Series(names[1], index=out.index)
        seg[out["monthly_price"] <= q[0]] = f"{names[0]} (≤ {q[0]:.0f})"
        seg[out["monthly_price"] > q[1]] = f"{names[2]} (> {q[1]:.0f})"
        seg[seg == names[1]] = f"{names[1]} ({q[0]:.0f}–{q[1]:.0f})"
    active = out["churn_date"].isna()
    counts = seg[active].value_counts()
    if len(counts) > MAX_SEGMENTS:
        keep = set(counts.index[: MAX_SEGMENTS - 1])
        seg = seg.where(seg.isin(keep), "Otros" if lang == "es" else "Autres" if lang == "fr" else "Others")
    out["segment"] = seg

    if m.plan:
        plan = df[m.plan].astype(str).str.strip()
        out["plan"] = plan.isin(m.annual_values).map({True: "annual", False: "monthly"})
    else:
        out["plan"] = "monthly"
    out["monthly_usage"] = to_number(df[m.usage]) if m.usage else None
    out["support_tickets"] = to_number(df[m.tickets]) if m.tickets else None
    out["nps"] = to_number(df[m.nps]) if m.nps else None
    for col in m.extra_dimensions:
        out[EXTRA_PREFIX + col] = df[col].astype("string").str.strip()

    for c in ("signup_date", "churn_date"):
        out[c] = out[c].dt.strftime("%Y-%m-%d")
    conn = sqlite3.connect(":memory:")
    conn.executescript(SCHEMA_SQL)
    conn.execute("DROP TABLE customers")
    out.to_sql("customers", conn, index=False)

    pc = m.price_changes
    if pc is not None:
        t = tables[pc.table]
        changes = pd.DataFrame({
            "change_date": to_date(t[pc.date]).dt.strftime("%Y-%m-%d"),
            "old_price": to_number(t[pc.old_price]),
            "new_price": to_number(t[pc.new_price]),
            "note": t[pc.note].astype("string") if pc.note else None,
        }).dropna(subset=["change_date", "old_price", "new_price"])
        changes.to_sql("price_changes", conn, index=False, if_exists="append")
    conn.commit()
    return conn


def is_template(tables: dict[str, pd.DataFrame]) -> bool:
    """True when the file already follows PricePulse's template (no AI needed)."""
    need = {"segment", "monthly_price", "signup_date", "churn_date"}
    if "customers" in tables and need <= set(tables["customers"].columns):
        return True
    return len(tables) == 1 and {"segment", "monthly_price", "signup_date"} <= set(next(iter(tables.values())).columns)
