"""
setup_db.py - one-time database setup (run from the project folder).

SQLite (creates ev_charging.db and loads the 2,800 records):
    python setup_db.py sqlite

MySQL (creates the database, the table and loads the records):
    python setup_db.py mysql --host localhost --port 3306 --user root --password YOUR_PASSWORD --database ev_charging
"""
import argparse
from pathlib import Path

import db

HERE = Path(__file__).parent
CSV_PATH = HERE / "ev_charging_data.csv"


def main():
    parser = argparse.ArgumentParser(description="Create and seed the EV charging database.")
    parser.add_argument("backend", choices=["sqlite", "mysql"])
    parser.add_argument("--sqlite-path", default=str(HERE / "ev_charging.db"))
    parser.add_argument("--host", default="localhost")
    parser.add_argument("--port", default=3306, type=int)
    parser.add_argument("--user", default="root")
    parser.add_argument("--password", default="")
    parser.add_argument("--database", default="ev_charging")
    parser.add_argument("--force", action="store_true", help="load data even if the table already has rows")
    args = parser.parse_args()

    cfg = db.make_cfg(
        backend=args.backend,
        sqlite_path=args.sqlite_path,
        mysql={"host": args.host, "port": args.port, "user": args.user,
               "password": args.password, "database": args.database},
    )
    try:
        if args.backend == "mysql":
            db.create_mysql_database(cfg)
            print(f"Database '{args.database}' is ready.")
        db.init_schema(cfg)
        print("Table 'charging_records' is ready.")
        existing = db.count_records(cfg)
        if existing and not args.force:
            print(f"Table already has {existing} rows - nothing loaded (use --force to load anyway).")
            return
        inserted = db.seed_from_csv(cfg, CSV_PATH)
        print(f"Loaded {inserted} records into {args.backend.upper()}.")
    except db.DBError as err:
        raise SystemExit(f"Setup failed: {err}")


if __name__ == "__main__":
    main()
