"""
db.py - Database layer (Python DB-API 2.0) for the EV Charging CRUD application.

Supports two back-ends through the same functions:
    * SQLite  -> standard-library module `sqlite3`            (placeholder style:  ?)
    * MySQL   -> `mysql-connector-python` (DB-API compliant)   (placeholder style: %s)

Every SQL statement in this file is written ONCE with `?` placeholders. The helper
`_adapt()` converts `?` to `%s` when the back-end is MySQL. User input is NEVER
pasted into SQL text - it is always passed separately as parameters, which is what
prevents SQL injection.

DB-API objects/methods used:
    connect() -> connection -> cursor() -> execute() / executemany()
    fetchone() / fetchall() / description / rowcount / lastrowid
    commit() / rollback() / close()
"""
import csv
import re
import sqlite3
import sys
import time
from datetime import date, datetime, timedelta
from pathlib import Path

import pandas as pd

# ------------------------------------------------------------------
# Domain constants (single source of truth, shared with the UI)
# ------------------------------------------------------------------
TABLE = "charging_records"
ZONES = ["Central", "East", "North", "South", "West"]
STATIONS = ["Fast", "Normal", "Supercharger"]
RISKS = ["Low", "Medium", "High"]

COLUMNS = [  # every column except the auto-generated primary key
    "date_time", "city_zone", "station_type", "vehicles_charged",
    "avg_charging_duration_minutes", "energy_dispensed_kwh",
    "grid_load_mw", "renewable_energy_pct", "peak_demand_risk",
]
ALL_COLUMNS = ["record_id"] + COLUMNS
NUMERIC = ["record_id", "vehicles_charged", "avg_charging_duration_minutes",
           "energy_dispensed_kwh", "grid_load_mw", "renewable_energy_pct"]

LABELS = {
    "record_id": "ID", "date_time": "Date & time", "city_zone": "City zone",
    "station_type": "Station type", "vehicles_charged": "Vehicles charged",
    "avg_charging_duration_minutes": "Charging duration (min)",
    "energy_dispensed_kwh": "Energy dispensed (kWh)", "grid_load_mw": "Grid load (MW)",
    "renewable_energy_pct": "Renewable energy (%)", "peak_demand_risk": "Peak demand risk",
}
GROUPABLE = ["city_zone", "station_type", "peak_demand_risk"]
DT_FORMAT = "%Y-%m-%d %H:%M:%S"

_zones_sql = ",".join(f"'{z}'" for z in ZONES)
_stations_sql = ",".join(f"'{s}'" for s in STATIONS)
_risks_sql = ",".join(f"'{r}'" for r in RISKS)

# ------------------------------------------------------------------
# Schemas (same logical structure on both databases)
# ------------------------------------------------------------------
DDL_SQLITE = [
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
    record_id                      INTEGER PRIMARY KEY AUTOINCREMENT,
    date_time                      TEXT    NOT NULL,
    city_zone                      TEXT    NOT NULL CHECK (city_zone IN ({_zones_sql})),
    station_type                   TEXT    NOT NULL CHECK (station_type IN ({_stations_sql})),
    vehicles_charged               INTEGER NOT NULL CHECK (vehicles_charged >= 0),
    avg_charging_duration_minutes  REAL    NOT NULL CHECK (avg_charging_duration_minutes > 0),
    energy_dispensed_kwh           REAL    NOT NULL CHECK (energy_dispensed_kwh >= 0),
    grid_load_mw                   REAL    NOT NULL CHECK (grid_load_mw >= 0),
    renewable_energy_pct           REAL    NOT NULL CHECK (renewable_energy_pct BETWEEN 0 AND 100),
    peak_demand_risk               TEXT    NOT NULL CHECK (peak_demand_risk IN ({_risks_sql}))
)""",
    f"CREATE INDEX IF NOT EXISTS idx_dt   ON {TABLE}(date_time)",
    f"CREATE INDEX IF NOT EXISTS idx_zone ON {TABLE}(city_zone)",
]

DDL_MYSQL = [
    f"""CREATE TABLE IF NOT EXISTS {TABLE} (
    record_id                      INT AUTO_INCREMENT PRIMARY KEY,
    date_time                      DATETIME    NOT NULL,
    city_zone                      VARCHAR(20) NOT NULL,
    station_type                   VARCHAR(20) NOT NULL,
    vehicles_charged               INT         NOT NULL,
    avg_charging_duration_minutes  DOUBLE      NOT NULL,
    energy_dispensed_kwh           DOUBLE      NOT NULL,
    grid_load_mw                   DOUBLE      NOT NULL,
    renewable_energy_pct           DOUBLE      NOT NULL,
    peak_demand_risk               VARCHAR(10) NOT NULL,
    CONSTRAINT chk_zone     CHECK (city_zone IN ({_zones_sql})),
    CONSTRAINT chk_station  CHECK (station_type IN ({_stations_sql})),
    CONSTRAINT chk_risk     CHECK (peak_demand_risk IN ({_risks_sql})),
    CONSTRAINT chk_vehicles CHECK (vehicles_charged >= 0),
    CONSTRAINT chk_renew    CHECK (renewable_energy_pct BETWEEN 0 AND 100),
    INDEX idx_dt (date_time),
    INDEX idx_zone (city_zone)
) ENGINE=InnoDB""",
]


class DBError(Exception):
    """Friendly database error. kind = 'connect' (cannot reach DB) or 'query' (SQL failed)."""

    def __init__(self, message, kind="query"):
        super().__init__(message)
        self.kind = kind


# ------------------------------------------------------------------
# Connection + generic executor (connection / cursor management)
# ------------------------------------------------------------------
def make_cfg(backend="sqlite", sqlite_path="ev_charging.db", mysql=None, log=None):
    """Bundle connection settings. `log` is a list that records executed statements."""
    mysql = mysql or {"host": "localhost", "port": 3306, "user": "root", "password": "", "database": "ev_charging"}
    return {"backend": backend, "sqlite_path": str(sqlite_path), "mysql": mysql,
            "log": log if log is not None else []}


def connect(cfg, with_database=True):
    """Open and return a DB-API connection for the selected back-end."""
    try:
        if cfg["backend"] == "sqlite":
            return sqlite3.connect(cfg["sqlite_path"])
        import mysql.connector  # imported lazily so SQLite works without it

        m = cfg["mysql"]
        kwargs = dict(host=str(m["host"]).strip(), port=int(str(m["port"]).strip()), user=str(m["user"]).strip(),
                      password=m["password"], connection_timeout=5)
        if with_database:
            kwargs["database"] = str(m["database"]).strip()
        return mysql.connector.connect(**kwargs)
    except ImportError:
        raise DBError(
            "The MySQL driver is not installed for the Python that runs this app. "
            f'Close the app, run:  "{sys.executable}" -m pip install mysql-connector-python  '
            "then start the app again.", "connect")
    except Exception as exc:
        raise DBError(f"Could not connect to {cfg['backend'].upper()}: {exc}", "connect") from exc


def _adapt(cfg, sql):
    """Write SQL once with '?' placeholders; convert to '%s' for MySQL."""
    return sql.replace("?", "%s") if cfg["backend"] == "mysql" else sql


def _log(cfg, sql, params, status, started, rows, error=""):
    entry = {
        "time": datetime.now().strftime("%H:%M:%S"),
        "database": cfg["backend"].upper(),
        "operation": sql.strip().split()[0].upper(),
        "status": status,
        "ms": round((time.perf_counter() - started) * 1000, 1),
        "rows": rows,
        "sql": " ".join(sql.split()),
        "params": repr(params)[:160],
        "error": error,
    }
    cfg["log"].append(entry)
    del cfg["log"][:-300]  # keep the log short


def execute(cfg, sql, params=(), fetch=None, many=False, with_database=True):
    """
    Run ONE parameterized statement safely.
      fetch=None   -> write statement: commit on success, rollback on error
      fetch="all"  -> SELECT, returns all rows
      fetch="one"  -> SELECT, returns one row
    The cursor and the connection are always closed (finally block).
    """
    conn = connect(cfg, with_database)
    cur = None
    started = time.perf_counter()
    try:
        cur = conn.cursor()
        statement = _adapt(cfg, sql)
        if many:
            cur.executemany(statement, params)
        else:
            cur.execute(statement, params)
        rows, cols = None, []
        if fetch:
            cols = [d[0] for d in cur.description]
            rows = cur.fetchall() if fetch == "all" else cur.fetchone()
        else:
            conn.commit()
        result = {"cols": cols, "rows": rows, "rowcount": cur.rowcount, "lastrowid": cur.lastrowid}
        shown = len(rows) if (fetch == "all" and rows is not None) else (cur.rowcount if not fetch else 1 if rows else 0)
        _log(cfg, sql, params if not many else f"{len(params)} rows", "OK", started, shown)
        return result
    except Exception as exc:
        try:
            conn.rollback()  # undo any half-finished work
        except Exception:
            pass
        _log(cfg, sql, params if not many else f"{len(params)} rows", "ERROR", started, 0, str(exc))
        raise DBError(str(exc), "query") from exc
    finally:
        if cur is not None:
            cur.close()
        conn.close()


def _to_df(out):
    """Turn a SELECT result into a tidy DataFrame (handles datetime/Decimal differences between DBs)."""
    df = pd.DataFrame(out["rows"] or [], columns=out["cols"])
    if "date_time" in df.columns:
        df["date_time"] = df["date_time"].astype(str).str.slice(0, 19)
    for col in NUMERIC:
        if col in df.columns:
            df[col] = pd.to_numeric(df[col])
    return df


# ------------------------------------------------------------------
# Validation
# ------------------------------------------------------------------
def _dt_str(value):
    if isinstance(value, (datetime, date)) and not isinstance(value, str):
        return value.strftime(DT_FORMAT) if isinstance(value, datetime) else f"{value:%Y-%m-%d} 00:00:00"
    return str(value)[:19]


def validate_record(rec):
    """Return a list of human-readable problems (empty list = record is valid)."""
    errors = []
    try:
        datetime.strptime(_dt_str(rec.get("date_time")), DT_FORMAT)
    except (ValueError, TypeError):
        errors.append("Date and time are required and must be valid.")
    if rec.get("city_zone") not in ZONES:
        errors.append(f"City zone must be one of: {', '.join(ZONES)}.")
    if rec.get("station_type") not in STATIONS:
        errors.append(f"Station type must be one of: {', '.join(STATIONS)}.")
    if rec.get("peak_demand_risk") not in RISKS:
        errors.append(f"Peak demand risk must be one of: {', '.join(RISKS)}.")

    def number(field, label, low, high, integer=False):
        try:
            value = float(rec.get(field))
        except (TypeError, ValueError):
            errors.append(f"{label} must be a number.")
            return
        if value != value:  # NaN check
            errors.append(f"{label} must be a number.")
        elif integer and value != int(value):
            errors.append(f"{label} must be a whole number.")
        elif not (low <= value <= high):
            errors.append(f"{label} must be between {low:g} and {high:g}.")

    number("vehicles_charged", "Vehicles charged", 0, 500, integer=True)
    number("avg_charging_duration_minutes", "Charging duration", 0.1, 1440)
    number("energy_dispensed_kwh", "Energy dispensed", 0, 10000)
    number("grid_load_mw", "Grid load", 0, 5000)
    number("renewable_energy_pct", "Renewable energy", 0, 100)
    return errors


def _params(rec):
    """Record dict -> tuple in COLUMNS order, with clean Python types."""
    return (
        _dt_str(rec["date_time"]), rec["city_zone"], rec["station_type"], int(rec["vehicles_charged"]),
        float(rec["avg_charging_duration_minutes"]), float(rec["energy_dispensed_kwh"]),
        float(rec["grid_load_mw"]), float(rec["renewable_energy_pct"]), rec["peak_demand_risk"],
    )


# ------------------------------------------------------------------
# Schema / setup
# ------------------------------------------------------------------
def init_schema(cfg):
    """CREATE TABLE IF NOT EXISTS (safe to call many times)."""
    for statement in (DDL_SQLITE if cfg["backend"] == "sqlite" else DDL_MYSQL):
        execute(cfg, statement)


def create_mysql_database(cfg):
    """Create the MySQL database if needed (identifiers cannot be parameters, so the name is validated)."""
    name = str(cfg["mysql"]["database"]).strip()
    if not re.fullmatch(r"[A-Za-z0-9_]{1,64}", name):
        raise DBError(f"The database name {name!r} is not allowed. Use only letters, digits and underscores "
                      "(for example: ev_charging). Fix the 'Database name' box in the sidebar.", "query")
    execute(cfg, f"CREATE DATABASE IF NOT EXISTS `{name}`", with_database=False)


def seed_from_csv(cfg, csv_path, chunk=500):
    """Bulk-load the dataset with executemany() and a parameterized INSERT. Returns rows inserted."""
    insert_sql = f"INSERT INTO {TABLE} (record_id, {', '.join(COLUMNS)}) VALUES ({', '.join(['?'] * (len(COLUMNS) + 1))})"
    with open(csv_path, newline="", encoding="utf-8") as handle:
        rows = [
            (int(r["record_id"]),) + _params(r)
            for r in csv.DictReader(handle)
        ]
    for start in range(0, len(rows), chunk):
        execute(cfg, insert_sql, rows[start:start + chunk], many=True)
    return len(rows)


# ------------------------------------------------------------------
# Conditional retrieval helpers
# ------------------------------------------------------------------
def build_where(f):
    """Build a WHERE clause + parameter list from a filter dict. Column names come from a fixed whitelist."""
    f = f or {}
    conds, params = [], []

    text = (f.get("text") or "").strip()
    if text:
        like = f"%{text}%"
        parts = ["city_zone LIKE ?", "station_type LIKE ?", "peak_demand_risk LIKE ?", "date_time LIKE ?"]
        values = [like] * 4
        if text.isdigit():
            parts.append("record_id = ?")
            values.append(int(text))
        conds.append("(" + " OR ".join(parts) + ")")
        params += values

    for field, key in (("city_zone", "zones"), ("station_type", "stations"), ("peak_demand_risk", "risks")):
        chosen = f.get(key)
        if chosen:
            conds.append(f"{field} IN ({','.join('?' * len(chosen))})")
            params += list(chosen)

    if f.get("date_from"):
        conds.append("date_time >= ?")
        params.append(f"{f['date_from']:%Y-%m-%d} 00:00:00")
    if f.get("date_to"):
        conds.append("date_time < ?")
        params.append(f"{f['date_to'] + timedelta(days=1):%Y-%m-%d} 00:00:00")
    if f.get("load_min") is not None and f.get("load_max") is not None:
        conds.append("grid_load_mw BETWEEN ? AND ?")
        params += [float(f["load_min"]), float(f["load_max"])]
    if f.get("renew_min"):
        conds.append("renewable_energy_pct >= ?")
        params.append(float(f["renew_min"]))

    return (" WHERE " + " AND ".join(conds)) if conds else "", params


# ------------------------------------------------------------------
# READ
# ------------------------------------------------------------------
def count_records(cfg, filters=None):
    where, params = build_where(filters)
    out = execute(cfg, f"SELECT COUNT(*) FROM {TABLE}{where}", params, fetch="one")
    return int(out["rows"][0])


def fetch_records(cfg, filters=None, order_by="record_id", ascending=True, limit=25, offset=0):
    where, params = build_where(filters)
    order_by = order_by if order_by in ALL_COLUMNS else "record_id"  # whitelist (identifiers can't be parameters)
    direction = "ASC" if ascending else "DESC"
    sql = (f"SELECT {', '.join(ALL_COLUMNS)} FROM {TABLE}{where} "
           f"ORDER BY {order_by} {direction}, record_id ASC LIMIT ? OFFSET ?")
    return _to_df(execute(cfg, sql, params + [int(limit), int(offset)], fetch="all"))


def get_record(cfg, record_id):
    out = execute(cfg, f"SELECT {', '.join(ALL_COLUMNS)} FROM {TABLE} WHERE record_id = ?",
                  (int(record_id),), fetch="one")
    if not out["rows"]:
        return None
    rec = dict(zip(out["cols"], out["rows"]))
    rec["date_time"] = str(rec["date_time"])[:19]
    return rec


def id_bounds(cfg):
    out = execute(cfg, f"SELECT MIN(record_id), MAX(record_id) FROM {TABLE}", fetch="one")
    return out["rows"][0], out["rows"][1]


def group_counts(cfg, field, filters=None):
    if field not in GROUPABLE:
        raise DBError("Invalid grouping column.")
    where, params = build_where(filters)
    sql = f"SELECT {field}, COUNT(*) AS records FROM {TABLE}{where} GROUP BY {field} ORDER BY {field}"
    return _to_df(execute(cfg, sql, params, fetch="all"))


def summary_stats(cfg):
    sql = (f"SELECT COUNT(*), COALESCE(SUM(vehicles_charged), 0), COALESCE(AVG(grid_load_mw), 0), "
           f"COALESCE(AVG(renewable_energy_pct), 0), COALESCE(SUM(energy_dispensed_kwh), 0), "
           f"COALESCE(SUM(CASE WHEN peak_demand_risk = ? THEN 1 ELSE 0 END), 0), "
           f"COALESCE(MIN(grid_load_mw), 0), COALESCE(MAX(grid_load_mw), 0) FROM {TABLE}")
    r = execute(cfg, sql, ("High",), fetch="one")["rows"]
    keys = ["total", "vehicles", "avg_load", "avg_renew", "energy", "high", "min_load", "max_load"]
    return {k: float(v) for k, v in zip(keys, r)}


def zone_averages(cfg):
    sql = (f"SELECT city_zone, AVG(grid_load_mw) AS avg_load, AVG(renewable_energy_pct) AS avg_renew, "
           f"SUM(energy_dispensed_kwh) AS energy FROM {TABLE} GROUP BY city_zone ORDER BY city_zone")
    return _to_df(execute(cfg, sql, fetch="all"))


def daily_trend(cfg):
    sql = (f"SELECT DATE(date_time) AS day, AVG(grid_load_mw) AS avg_load, COUNT(*) AS records "
           f"FROM {TABLE} GROUP BY DATE(date_time) ORDER BY DATE(date_time)")
    return pd.DataFrame(execute(cfg, sql, fetch="all")["rows"], columns=["day", "avg_load", "records"]).astype(
        {"day": str, "avg_load": float, "records": int})


def duplicate_exists(cfg, rec, exclude_id=None):
    sql = f"SELECT COUNT(*) FROM {TABLE} WHERE date_time = ? AND city_zone = ? AND station_type = ?"
    params = [_dt_str(rec["date_time"]), rec["city_zone"], rec["station_type"]]
    if exclude_id is not None:
        sql += " AND record_id <> ?"
        params.append(int(exclude_id))
    return int(execute(cfg, sql, params, fetch="one")["rows"][0]) > 0


# ------------------------------------------------------------------
# CREATE / UPDATE / DELETE
# ------------------------------------------------------------------
def insert_record(cfg, rec, record_id=None):
    """INSERT one record. Returns the new record_id (cursor.lastrowid)."""
    errors = validate_record(rec)
    if errors:
        raise DBError(" ".join(errors), "query")
    if record_id is None:
        sql = f"INSERT INTO {TABLE} ({', '.join(COLUMNS)}) VALUES ({', '.join(['?'] * len(COLUMNS))})"
        out = execute(cfg, sql, _params(rec))
        return out["lastrowid"]
    sql = f"INSERT INTO {TABLE} (record_id, {', '.join(COLUMNS)}) VALUES ({', '.join(['?'] * (len(COLUMNS) + 1))})"
    execute(cfg, sql, (int(record_id),) + _params(rec))
    return int(record_id)


def update_record(cfg, record_id, rec):
    """UPDATE one record by id. Returns the number of rows changed."""
    errors = validate_record(rec)
    if errors:
        raise DBError(" ".join(errors), "query")
    sets = ", ".join(f"{c} = ?" for c in COLUMNS)
    out = execute(cfg, f"UPDATE {TABLE} SET {sets} WHERE record_id = ?", _params(rec) + (int(record_id),))
    return out["rowcount"]


def delete_record(cfg, record_id):
    """DELETE one record by id. Returns the number of rows removed."""
    return execute(cfg, f"DELETE FROM {TABLE} WHERE record_id = ?", (int(record_id),))["rowcount"]