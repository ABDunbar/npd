"""
data.py — SODIR data fetching, caching, and cleaning.
"""
import io
import requests
import pandas as pd

# ---------------------------------------------------------------------------
# URL registry
# ---------------------------------------------------------------------------
_URLS = {
    "exploration": (
        "https://factpages.sodir.no/public?/Factpages/external/tableview/"
        "wellbore_exploration_all&rs:Command=Render&rc:Toolbar=false"
        "&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false"
    ),
    "development": (
        "https://factpages.sodir.no/public?/Factpages/external/tableview/"
        "wellbore_development_all&rs:Command=Render&rc:Toolbar=false"
        "&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false"
    ),
    "discovery": (
        "https://factpages.sodir.no/public?/Factpages/external/tableview/"
        "discovery&rs:Command=Render&rc:Toolbar=false"
        "&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false"
    ),
    "field": (
        "https://factpages.sodir.no/public?/Factpages/external/tableview/"
        "field&rs:Command=Render&rc:Toolbar=false"
        "&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false"
    ),
    "company": (
        "https://factpages.sodir.no/public?/Factpages/external/tableview/"
        "company&rs:Command=Render&rc:Toolbar=false"
        "&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false"
    ),
    "licence": (
        "https://factpages.sodir.no/public?/Factpages/external/tableview/"
        "licence&rs:Command=Render&rc:Toolbar=false"
        "&rc:Parameters=f&IpAddress=not_used&CultureCode=en&rs:Format=CSV&Top100=false"
    ),
}

HC_MAP = {
    "OIL": "OIL",
    "GAS": "GAS",
    "OIL/GAS": "OIL/GAS",
    "GAS/CONDENSATE": "GAS/CONDENSATE",
    "OIL SHOWS": "SHOWS",
    "GAS SHOWS": "SHOWS",
    "": "UNKNOWN",
}

_CACHE: dict = {}


# ---------------------------------------------------------------------------
# Internal helpers
# ---------------------------------------------------------------------------

def _fetch(key: str) -> pd.DataFrame:
    """Return cached DataFrame or download and cache it."""
    if key not in _CACHE:
        url = _URLS[key]
        resp = requests.get(url, timeout=120)
        resp.raise_for_status()
        # SODIR CSVs are semicolon-delimited
        df = pd.read_csv(io.StringIO(resp.text), sep=",", encoding_errors="replace", low_memory=False)
        _CACHE[key] = df
    return _CACHE[key].copy()


def _parse_dates(df: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    for col in cols:
        if col in df.columns:
            df[col] = pd.to_datetime(df[col], format="%d.%m.%Y", errors="coerce")
    return df


# ---------------------------------------------------------------------------
# Public pre-warm
# ---------------------------------------------------------------------------

def load_all() -> None:
    """Pre-warm all datasets at startup."""
    for key in _URLS:
        print(f"  Loading {key}…", flush=True)
        _fetch(key)
    print("All datasets loaded.", flush=True)


# ---------------------------------------------------------------------------
# Public getters
# ---------------------------------------------------------------------------

def get_wellbores() -> pd.DataFrame:
    """Return combined exploration + development wellbores."""
    exp = _fetch("exploration")
    dev = _fetch("development")

    common_cols = list(set(exp.columns) & set(dev.columns))
    exp = exp[common_cols].copy()
    dev = dev[common_cols].copy()

    exp["wlbWellType_src"] = "Exploration"
    dev["wlbWellType_src"] = "Development"

    df = pd.concat([exp, dev], ignore_index=True)

    # Parse date columns
    date_cols = [c for c in df.columns if "Date" in c or "date" in c]
    df = _parse_dates(df, date_cols)

    # Cast year columns
    for col in ("wlbEntryYear", "wlbCompletionYear"):
        if col in df.columns:
            df[col] = pd.to_numeric(df[col], errors="coerce").astype("Int64")

    # Normalize area
    if "wlbMainArea" in df.columns:
        df["wlbMainArea"] = df["wlbMainArea"].str.strip().str.title()

    # Fill blank operator
    if "wlbDrillingOperator" in df.columns:
        df["wlbDrillingOperator"] = df["wlbDrillingOperator"].fillna("Unknown").replace("", "Unknown")

    # Map HC content
    if "wlbContent" in df.columns:
        df["hcCategory"] = (
            df["wlbContent"]
            .fillna("")
            .str.strip()
            .str.upper()
            .map(HC_MAP)
            .fillna("UNKNOWN")
        )
    else:
        df["hcCategory"] = "UNKNOWN"

    return df


def get_discoveries() -> pd.DataFrame:
    df = _fetch("discovery")
    if "dscDiscoveryYear" in df.columns:
        df["dscDiscoveryYear"] = pd.to_numeric(df["dscDiscoveryYear"], errors="coerce").astype("Int64")
    if "nmaName" in df.columns:
        df["nmaName"] = df["nmaName"].str.title()
    return df


def get_fields() -> pd.DataFrame:
    df = _fetch("field")
    # Tolerate the misspelled column name
    status_col = next(
        (c for c in df.columns if c.startswith("fldCurrentActivity")), None
    )
    if status_col and status_col != "fldCurrentActivityStatus":
        df = df.rename(columns={status_col: "fldCurrentActivityStatus"})
    if "fldMainArea" in df.columns:
        df["fldMainArea"] = df["fldMainArea"].str.title()
    return df


def get_companies() -> pd.DataFrame:
    return _fetch("company")
