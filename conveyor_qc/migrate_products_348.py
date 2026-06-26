import os
import shutil
import sqlite3
import sys
from datetime import datetime


PROJECT_ROOT = r"C:\Users\vlad\Desktop\conveyor_qc"
DB_PATH = os.path.join(PROJECT_ROOT, "conveyor_qc.db")


def main():
    sys.path.insert(0, PROJECT_ROOT)
    from app.database.db_manager import DBManager, LEGACY_QR_PAYLOADS

    backup_path = os.path.join(
        PROJECT_ROOT,
        f"conveyor_qc_backup_before_348_products_{datetime.now():%Y%m%d_%H%M%S}.db",
    )
    shutil.copy2(DB_PATH, backup_path)

    manager = DBManager()
    with manager._connect() as conn:
        for old_qr, new_qr in LEGACY_QR_PAYLOADS.items():
            conn.execute(
                """UPDATE codes
                   SET content = ?
                   WHERE code_type = 'qrcode' AND content = ?""",
                (new_qr, old_qr),
            )
        _backfill_items(conn, manager)

        product_count = conn.execute("SELECT COUNT(*) FROM products").fetchone()[0]
        item_count = conn.execute("SELECT COUNT(*) FROM items").fetchone()[0]
        qr_count = conn.execute(
            "SELECT COUNT(*) FROM codes WHERE code_type = 'qrcode'"
        ).fetchone()[0]

    updated_db = os.path.join(PROJECT_ROOT, "conveyor_qc_updated.db")
    shutil.copy2(DB_PATH, updated_db)

    print(f"backup={backup_path}")
    print(f"products={product_count}")
    print(f"items_backfilled={item_count}")
    print(f"qr_codes={qr_count}")
    print(f"updated_copy={updated_db}")


def _backfill_items(conn: sqlite3.Connection, manager):
    counters = {}
    rows = conn.execute(
        "SELECT id, item_id, batch FROM items ORDER BY id"
    ).fetchall()

    for row in rows:
        codes = [
            {
                "type": code_row["code_type"],
                "content": code_row["content"],
                "confidence": code_row["confidence"],
            }
            for code_row in conn.execute(
                """SELECT code_type, content, confidence
                   FROM codes
                   WHERE item_id = ?
                   ORDER BY id""",
                (row["item_id"],),
            ).fetchall()
        ]

        product = manager._find_product_by_barcode(conn, codes)
        qr_data = manager._parse_qr_data(codes)
        product_id = product["id"] if product else None
        product_name = product["product_name"] if product else "Не определено"
        product_type = product["product_type"] if product else "—"
        seller_id = qr_data["seller_id"]
        expected_quantity = int(qr_data["quantity"] or 0)

        actual_quantity = 0
        if product_id:
            key = (product_id, row["batch"] or "", seller_id or "", expected_quantity)
            counters[key] = counters.get(key, 0) + 1
            actual_quantity = counters[key]

        conn.execute(
            """UPDATE items
               SET product_id = ?,
                   product_name = ?,
                   product_type = ?,
                   seller_id = ?,
                   expected_quantity = ?,
                   actual_quantity = ?
               WHERE id = ?""",
            (
                product_id,
                product_name,
                product_type,
                seller_id,
                expected_quantity,
                actual_quantity,
                row["id"],
            ),
        )


if __name__ == "__main__":
    main()
