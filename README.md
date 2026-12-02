# ⚡ EV Charging Records Manager

A Streamlit web application for managing EV charging station records with full **Create, Read, Update and Delete (CRUD)** operations, built on Python's **DB-API 2.0**. It works with both **SQLite** and **MySQL** through the same code, and the user switches databases from the sidebar.

**Domain:** EV charging station usage and grid load (2,800 hourly records, Jan to Apr 2024).
**Lab:** Regular Lab Exercise-10 (Q9), a continuation of Exercise-6 (analytics dashboard).

## Features

| Page | What it does |
|---|---|
| 📊 Dashboard | KPIs and charts computed in SQL (`COUNT`, `SUM`, `AVG`, `GROUP BY`) |
| ➕ Create | Validated form that inserts a record, with duplicate detection |
| 🔎 Read | Search box, zone/station/risk filters, date range, load slider, sorting, pagination, "no records found" message |
| ✏️ Update | Select by ID, edit in a pre-filled form, see a before/after table of what changed |
| 🗑️ Delete | Two-step confirmation (checkbox plus typing the ID), with an **Undo** button |
| 🧾 SQL Inspector | Live log of every executed query, a SQL injection demo, and the schemas |

## Project structure

```
app.py               Streamlit user interface (pages, forms, charts, styling)
db.py                Database layer: DB-API connections, CRUD functions, validation
setup_db.py          One-time setup script for SQLite and MySQL
schema_mysql.sql     MySQL schema (SQL script version)
ev_charging.db       Ready-made SQLite database (2,800 records)
ev_charging_data.csv Source data used to seed either database
requirements.txt     Python dependencies
.streamlit/config.toml            Theme
.streamlit/secrets.toml.example   Template for MySQL credentials
```

## Setup and run (SQLite)

```bash
pip install -r requirements.txt
streamlit run app.py
```

The app opens at http://localhost:8501 and uses the included `ev_charging.db`. If the file is missing, the app recreates the table automatically and offers a **Load sample data** button.

## Setup MySQL

1. Install and start MySQL (8.0.16 or newer, so that CHECK constraints are enforced).
2. Create the database, table and load the data in one command:
   ```bash
   python setup_db.py mysql --host localhost --port 3306 --user root --password YOUR_PASSWORD --database ev_charging
   ```
   Alternatively, run `schema_mysql.sql` in MySQL Workbench, then click **Load sample data** in the app.
3. In the app sidebar choose **MySQL**, open **MySQL connection** and enter your details.
   To avoid retyping, copy `.streamlit/secrets.toml.example` to `.streamlit/secrets.toml` and fill it in.

## Deploying on Streamlit Community Cloud

1. Push this folder to a public GitHub repository (keep `.streamlit/config.toml` and `ev_charging.db`).
2. At https://share.streamlit.io click **Create app**, pick the repository and set the main file to `app.py`.
3. **SQLite works immediately.** Note that the cloud file system is temporary, so changes made online can reset when the app restarts.
4. **MySQL needs a database reachable from the internet** (a cloud MySQL service). Add its credentials under *App settings → Secrets* using the format in `secrets.toml.example`.

## How the requirements are met

| Requirement | Where |
|---|---|
| DB-API connectivity, SQLite and MySQL | `db.connect()` uses `sqlite3.connect` or `mysql.connector.connect` |
| Cursor and connection management | `db.execute()` opens a cursor, runs the statement, and closes both in a `finally` block |
| Parameterized queries everywhere | All SQL uses `?` placeholders (converted to `%s` for MySQL by `db._adapt`); values are passed separately |
| Separate functions for operations | `insert_record`, `fetch_records`, `get_record`, `update_record`, `delete_record`, `count_records`, ... |
| Transactions | `commit()` after a successful write, `rollback()` on any exception |
| Exception handling | Database errors become a friendly `DBError`, shown in the UI instead of crashing |
| Validation | `db.validate_record()` checks all fields before any INSERT/UPDATE; CHECK constraints repeat the key rules in the database |
| SQL injection protection | Values are never concatenated into SQL; the **SQL Inspector → Security lab** demonstrates this live |
| Database selection and navigation | Sidebar: page navigation and the SQLite/MySQL switch |

## DB-API flow (simplified)

```python
conn = sqlite3.connect(path)          # or mysql.connector.connect(...)
cur = conn.cursor()
cur.execute("UPDATE charging_records SET city_zone = ? WHERE record_id = ?", (zone, rid))
conn.commit()                         # on error: conn.rollback()
cur.close(); conn.close()
```

## Schema

Table `charging_records`: `record_id` (primary key, auto-increment), `date_time`, `city_zone`, `station_type`, `vehicles_charged`, `avg_charging_duration_minutes`, `energy_dispensed_kwh`, `grid_load_mw`, `renewable_energy_pct`, `peak_demand_risk`.
See `db.py` (`DDL_SQLITE`, `DDL_MYSQL`) or `schema_mysql.sql` for the full definitions.

## Screenshots to capture for the report

1. Dashboard (SQLite) and the same page with MySQL selected
2. Create: filled form, validation error, success message
3. Read: search results, filters, "no records found" message
4. Update: current values, edited form, before/after table
5. Delete: confirmation step, success message, Undo
6. SQL Inspector: query log and the injection demo
