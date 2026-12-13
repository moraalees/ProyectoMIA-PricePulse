"""Read any customer database and describe it without exposing personal data.

Founders export customers from very different tools, so PricePulse does not
require a fixed schema. This module loads the file into pandas (in memory,
nothing touches disk) and builds a *profile*: for every column its kind,
empty share, distinct values, ranges and, for low-cardinality categories, the
most frequent values. The profile is the only thing the schema-reader agent
sees. Columns that look personal (names, e-mails, phones, addresses, IDs,
bank accounts) are flagged and none of their values are ever included.
"""

from __future__ import annotations

import io
import re
import sqlite3
import warnings
from pathlib import PurePath
from typing import Literal

import pandas as pd
from pydantic import BaseModel, Field

Kind = Literal["number", "date", "category", "text", "id", "empty"]

MAX_TOP = 10           # most frequent values shown for a category
MAX_CATEGORY = 40      # more distinct values than this is "text", not a category
DATE_OK = 0.8          # share of values that must parse to call a column a date

_PERSONAL_NAME = re.compile(
    r"(e-?mail|correo|courriel|^mail|nombre|^name$|full.?name|first.?name|last.?name|apellido|surname|"
    r"^nom$|pr[eé]nom|phone|tel[eé]?f|^tel$|m[oó]vil|mobile|portable|direcci[oó]n|address|adresse|calle|street|"
    r"\bdni\b|\bnif\b|\bnie\b|passport|pasaporte|\bssn\b|iban|\bbic\b|swift|cuenta.?bancaria|bank.?account|"
    r"tarjeta.?num|card.?number|password|contrase|\bip\b|ip.?address|birth|nacimiento|naissance|"
    r"apodo|nickname|alias|postal|\bzip\b|c[oó]digo.?postal|code.?postal)",
    re.IGNORECASE,
)
_EMAIL = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
_PHONE = re.compile(r"^\+?[\d\s().-]{8,}$")


class ColumnProfile(BaseModel):
    name: str
    kind: Kind
    personal: bool = False
    null_pct: float
    distinct: int
    min: float | None = None
    median: float | None = None
    max: float | None = None
    date_min: str | None = None
    date_max: str | None = None
    date_parse_pct: float | None = None
    top_values: list[tuple[str, int]] | None = None


class TableProfile(BaseModel):
    name: str
    rows: int
    columns: list[ColumnProfile]

    def column(self, name: str) -> ColumnProfile | None:
        return next((c for c in self.columns if c.name == name), None)


class DatasetProfile(BaseModel):
    source: str
    tables: list[TableProfile] = Field(min_length=1)

    def table(self, name: str) -> TableProfile | None:
        return next((t for t in self.tables if t.name == name), None)

    def for_prompt(self) -> dict:
        """What the model sees: structure and aggregates only, never personal values."""
        out = []
        for t in self.tables:
            cols = []
            for c in t.columns:
                d: dict = {"name": c.name, "kind": c.kind, "empty_pct": c.null_pct, "distinct": c.distinct}
                if c.personal:
                    d["personal_data"] = "values hidden"
                else:
                    for k in ("min", "median", "max", "date_min", "date_max", "date_parse_pct"):
                        if getattr(c, k) is not None:
                            d[k] = getattr(c, k)
                    if c.top_values:
                        d["top_values"] = [[v, n] for v, n in c.top_values]
                cols.append(d)
            out.append({"table": t.name, "rows": t.rows, "columns": cols})
        return {"file_name": self.source, "tables": out}


# --------------------------------------------------------------------------- #
# Loading
# --------------------------------------------------------------------------- #
class LoadError(ValueError):
    """The file cannot be read as a table."""


def load_tables(raw: bytes, filename: str) -> dict[str, pd.DataFrame]:
    """CSV (comma, semicolon or tab; utf-8 or latin-1) or SQLite, fully in memory."""
    if raw.startswith(b"SQLite format 3\x00"):
        conn = sqlite3.connect(":memory:")
        try:
            conn.deserialize(raw)
            names = [r[0] for r in conn.execute(
                "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%'"
            )]
            tables = {n: pd.read_sql_query(f'SELECT * FROM "{n}"', conn) for n in names}
        except (sqlite3.DatabaseError, pd.errors.DatabaseError) as exc:
            raise LoadError(f"The SQLite file cannot be read: {exc}") from exc
        finally:
            conn.close()
        tables = {n: df for n, df in tables.items() if len(df.columns)}
        if not tables:
            raise LoadError("The SQLite file has no tables.")
        return tables

    try:
        text = raw.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = raw.decode("latin-1")
    head = text[:5000]
    first = head.splitlines()[0] if head else ""
    sep = max([",", ";", "\t", "|"], key=first.count)
    if not first.count(sep):
        raise LoadError("The file does not look like a table (CSV with a header row, or SQLite).")
    try:
        df = pd.read_csv(io.StringIO(text), sep=sep, low_memory=False, skipinitialspace=True)
    except (pd.errors.ParserError, ValueError) as exc:
        raise LoadError(f"The CSV cannot be read: {exc}") from exc
    df.columns = [str(c).strip() for c in df.columns]
    df = df.loc[:, [c for c in df.columns if c and not c.startswith("Unnamed:")]]
    if df.empty:
        raise LoadError("The CSV has no rows.")
    return {PurePath(filename).stem or "data": df}


# --------------------------------------------------------------------------- #
# Type helpers (shared with the normaliser)
# --------------------------------------------------------------------------- #
def to_number(s: pd.Series) -> pd.Series:
    """Numbers written as 29.9, 29,9, 1.234,5, '29 €' or '$29' → floats."""
    if pd.api.types.is_numeric_dtype(s):
        return pd.to_numeric(s, errors="coerce")
    t = s.astype("string").str.strip().str.replace(r"(?i)\s*(€|eur|usd|\$|£|%)\s*", "", regex=True)
    t = t.where(t.str.fullmatch(r"-?[\d.,]+", na=False))  # anything else (codes, words) is not a number
    euro = t.str.contains(r"\d\.\d{3},", regex=True, na=False) | t.str.fullmatch(r"-?\d+,\d{1,2}", na=False)
    t = t.where(~euro, t.str.replace(".", "", regex=False).str.replace(",", ".", regex=False))
    t = t.str.replace(",", "", regex=False)
    return pd.to_numeric(t, errors="coerce")


def to_date(s: pd.Series) -> pd.Series:
    """Dates in ISO, dd/mm/yyyy, yyyy/mm/dd, with or without time, or 'YYYY-MM'."""
    if pd.api.types.is_datetime64_any_dtype(s):
        return s.dt.tz_localize(None) if getattr(s.dt, "tz", None) is not None else s
    t = s.astype("string").str.strip()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        iso = pd.to_datetime(t, errors="coerce", format="ISO8601")
        rest = iso.isna() & t.notna()
        if rest.any():
            iso = iso.where(~rest, pd.to_datetime(t[rest], errors="coerce", dayfirst=True, format="mixed"))
    if getattr(iso.dt, "tz", None) is not None:
        iso = iso.dt.tz_localize(None)
    return iso


def _looks_personal(name: str, s: pd.Series) -> bool:
    if _PERSONAL_NAME.search(name):
        return True
    sample = s.dropna().astype(str).head(300)
    if sample.empty:
        return False
    if sample.str.match(_EMAIL).mean() > 0.5:
        return True
    if pd.api.types.is_numeric_dtype(s) or to_date(sample.head(100)).notna().mean() >= DATE_OK:
        return False  # dates look like phone numbers to the regex
    return bool(sample.str.match(_PHONE).mean() > 0.6)


def _profile_column(name: str, s: pd.Series, rows: int) -> ColumnProfile:
    nonnull = s.dropna()
    if not pd.api.types.is_numeric_dtype(s):
        nonnull = nonnull[nonnull.astype(str).str.strip() != ""]
    null_pct = round((1 - len(nonnull) / rows) * 100, 1) if rows else 100.0
    distinct = int(nonnull.nunique())
    personal = _looks_personal(name, s)
    base = {"name": name, "personal": personal, "null_pct": null_pct, "distinct": distinct}
    if nonnull.empty:
        return ColumnProfile(kind="empty", **base)

    if pd.api.types.is_bool_dtype(s):
        kind: Kind = "category"
    elif pd.api.types.is_numeric_dtype(s):
        unique_ratio = distinct / len(nonnull)
        kind = "id" if unique_ratio > 0.95 and len(nonnull) > 50 and (nonnull % 1 == 0).all() else "number"
        if distinct <= 12 and kind == "number" and (nonnull % 1 == 0).all():
            kind = "category" if distinct <= 3 else "number"
    else:
        sample = nonnull.astype(str).head(2000)
        num = to_number(sample)
        dates = to_date(sample)
        has_sep = sample.str.contains(r"\d[-/.]\d", regex=True).mean()
        if dates.notna().mean() >= DATE_OK and has_sep > 0.8:
            kind = "date"
        elif num.notna().mean() >= 0.95:
            kind = "number"
            nonnull = to_number(nonnull)
        elif distinct <= MAX_CATEGORY:
            kind = "category"
        elif distinct / len(nonnull) > 0.9:
            kind = "id"
        else:
            kind = "text"

    prof = ColumnProfile(kind=kind, **base)
    if personal:
        return prof  # structure only, no values
    if kind == "number":
        n = pd.to_numeric(nonnull, errors="coerce").dropna()
        if not n.empty:
            prof.min, prof.median, prof.max = (round(float(v), 2) for v in (n.min(), n.median(), n.max()))
    elif kind == "date":
        d = to_date(nonnull)
        ok = d.dropna()
        prof.date_parse_pct = round(len(ok) / len(nonnull) * 100, 1)
        if not ok.empty:
            prof.date_min, prof.date_max = ok.min().date().isoformat(), ok.max().date().isoformat()
    if kind == "category" or (kind == "text" and distinct <= MAX_CATEGORY * 2):
        vc = nonnull.astype(str).str.strip().value_counts().head(MAX_TOP)
        prof.top_values = [(str(k)[:60], int(v)) for k, v in vc.items()]
    return prof


def profile(tables: dict[str, pd.DataFrame], source: str) -> DatasetProfile:
    return DatasetProfile(
        source=source,
        tables=[
            TableProfile(name=n, rows=len(df), columns=[_profile_column(str(c), df[c], len(df)) for c in df.columns])
            for n, df in tables.items()
        ],
    )
