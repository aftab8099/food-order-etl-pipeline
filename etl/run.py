"""Main ETL runner.

Flow:  Extract (raw CSVs) -> Transform + DQ checks -> Load (star schema)
        -> Quarantine rejected rows -> Write run log -> Print summary.

Usage:
    python -m etl.run --sqlite          # local verification (no server)
    python -m etl.run --mysql           # MySQL via docker-compose (primary)
    python -m etl.run --mysql --fresh   # drop + recreate schema first
    python etl/run_sqlite.py            # shortcut for --sqlite

Exit code 0 = success (even if some rows were quarantined — that is
expected and reported). Exit code 1 = pipeline failure (e.g. MySQL down).
"""

import argparse
import logging
import os
import sys
import uuid
from datetime import datetime

import pandas as pd

# Allow running as `python etl/run.py` from the project root.
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from etl.config import Config  # noqa: E402
from etl.db import Database  # noqa: E402
from etl.load import (load_dim_date, load_dimensions, load_fact,  # noqa: E402
                      load_quarantine, write_run_log)
from etl.transform import build_dim_date, clean_orders  # noqa: E402


def setup_logging():
    os.makedirs(Config.LOG_DIR, exist_ok=True)
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    log_path = os.path.join(Config.LOG_DIR, f"etl_{stamp}.log")
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(message)s",
        handlers=[logging.FileHandler(log_path), logging.StreamHandler()],
    )
    return log_path


def run(engine, fresh=False):
    run_id = uuid.uuid4().hex[:12]
    started = datetime.now()
    log_path = setup_logging()
    log = logging.getLogger(__name__)
    log.info("ETL run %s started (engine=%s, fresh=%s)", run_id, engine, fresh)

    db = Database(engine)
    try:
        db.connect()
    except Exception as exc:
        log.error("Could not connect to %s: %s", engine, exc)
        if engine == "mysql":
            log.error("Start MySQL with:  docker compose up -d")
            log.error("Or verify locally with:  python etl/run_sqlite.py")
        return None

    counts = {"rows_read": 0, "rows_loaded": 0, "rows_rejected": 0,
              "duplicates_found": 0}
    try:
        # --- 1. Schema ------------------------------------------------
        schema_file = ("sql/schema.sql" if engine == "mysql"
                       else "sql/schema_sqlite.sql")
        schema_path = os.path.join(
            os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
            schema_file)
        with open(schema_path, encoding="utf-8") as f:
            schema_sql = f.read()
        if fresh:
            # Drop in dependency order (fact first), then recreate.
            for tbl in ("fact_orders", "dq_quarantine", "etl_run_log",
                        "dim_date", "dim_customer", "dim_restaurant",
                        "dim_menu_item", "dim_delivery_partner",
                        "dim_location"):
                db.execute(f"DROP TABLE IF EXISTS {tbl}")
            db.commit()
        db.execute_script(schema_sql)
        db.commit()
        log.info("Schema ready (%s)", schema_file)

        # --- 2. Extract ------------------------------------------------
        orders_raw = pd.read_csv(os.path.join(Config.RAW_DIR, "orders.csv"),
                                 dtype=str, keep_default_na=False)
        counts["rows_read"] = len(orders_raw)
        log.info("Extracted %d raw order rows", counts["rows_read"])

        # --- 3. Load dimensions (needed for reference checks) ----------
        key_maps = load_dimensions(db, Config.RAW_DIR)
        log.info("Dimensions loaded: customers=%d restaurants=%d items=%d "
                 "partners=%d locations=%d",
                 len(key_maps["customer"]), len(key_maps["restaurant"]),
                 len(key_maps["menu_item"]), len(key_maps["partner"]),
                 len(key_maps["location"]))

        # --- 4. Transform + DQ -----------------------------------------
        clean, rejected = clean_orders(
            orders_raw,
            set(key_maps["customer"]), set(key_maps["restaurant"]),
            set(key_maps["menu_item"]))
        counts["rows_rejected"] = len(rejected)
        counts["duplicates_found"] = int(
            rejected["reason"].str.startswith("duplicate_order_id").sum()
            ) if not rejected.empty else 0
        log.info("Transform done: clean=%d rejected=%d (duplicates=%d)",
                 len(clean), counts["rows_rejected"],
                 counts["duplicates_found"])
        if not rejected.empty:
            log.info("Rejection reasons:\n%s",
                     rejected["reason"].str.split(":").str[0]
                     .value_counts().to_string())

        # --- 5. Load fact + quarantine ----------------------------------
        dim_date = build_dim_date(clean["order_date"])
        load_dim_date(db, dim_date)
        fact_before = db.fetchone("SELECT COUNT(*) FROM fact_orders")[0]
        load_fact(db, clean, key_maps)
        fact_after = db.fetchone("SELECT COUNT(*) FROM fact_orders")[0]
        counts["rows_loaded"] = fact_after - fact_before
        load_quarantine(db, run_id, rejected)

        # --- 6. Run log + summary ---------------------------------------
        finished = datetime.now()
        write_run_log(db, run_id, started, finished, counts, "SUCCESS")
        log.info("Run log written (run_id=%s)", run_id)

        summary = (
            "\n==================== ETL RUN SUMMARY ====================\n"
            f"Run ID            : {run_id}\n"
            f"Engine            : {engine}\n"
            f"Started           : {started}\n"
            f"Finished          : {finished}\n"
            f"Rows read         : {counts['rows_read']}\n"
            f"Rows loaded (fact): {counts['rows_loaded']}\n"
            f"Rows rejected     : {counts['rows_rejected']}\n"
            f"  of which dupes  : {counts['duplicates_found']}\n"
            f"Load rate         : "
            f"{counts['rows_loaded'] / max(counts['rows_read'], 1) * 100:.1f}%\n"
            f"Log file          : {log_path}\n"
            "==========================================================="
        )
        print(summary)
        log.info("ETL run %s finished SUCCESSFULLY", run_id)
        return counts
    except Exception as exc:
        log.exception("ETL run %s FAILED: %s", run_id, exc)
        try:
            write_run_log(db, run_id, started, datetime.now(), counts,
                          "FAILED", notes=str(exc)[:500])
        except Exception:
            pass
        return None
    finally:
        db.close()


def main():
    parser = argparse.ArgumentParser(description="Food Order ETL Pipeline")
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--mysql", action="store_true",
                       help="Load into MySQL (primary target)")
    group.add_argument("--sqlite", action="store_true",
                       help="Load into SQLite (local verification)")
    parser.add_argument("--fresh", action="store_true",
                        help="Drop and recreate all tables first")
    args = parser.parse_args()
    engine = "mysql" if args.mysql else "sqlite"
    result = run(engine, fresh=args.fresh)
    sys.exit(0 if result is not None else 1)


if __name__ == "__main__":
    main()
