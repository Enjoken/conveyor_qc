-- Расширение базы данных Conveyor QC.
-- Логика кодов:
--   штрихкод -> товар из справочника products;
--   QR-код   -> продавец id и артикул, например: id=101;artcl=000101.

CREATE TABLE IF NOT EXISTS products (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    product_name TEXT NOT NULL,
    product_type TEXT,
    barcode TEXT UNIQUE,
    unit TEXT DEFAULT 'шт.'
);

ALTER TABLE items ADD COLUMN product_id INTEGER;
ALTER TABLE items ADD COLUMN product_name TEXT;
ALTER TABLE items ADD COLUMN product_type TEXT;
ALTER TABLE items ADD COLUMN seller_id TEXT;
ALTER TABLE items ADD COLUMN expected_quantity INTEGER DEFAULT 0;
ALTER TABLE items ADD COLUMN actual_quantity INTEGER DEFAULT 0;

WITH RECURSIVE nums(n) AS (
    SELECT 1
    UNION ALL
    SELECT n + 1 FROM nums WHERE n < 348
),
base_products AS (
    SELECT
        n,
        printf('Товар %03d', n) AS product_name,
        CASE ((n - 1) % 12)
            WHEN 0 THEN 'Одежда'
            WHEN 1 THEN 'Обувь'
            WHEN 2 THEN 'Электроника'
            WHEN 3 THEN 'Бытовая химия'
            WHEN 4 THEN 'Канцтовары'
            WHEN 5 THEN 'Косметика'
            WHEN 6 THEN 'Игрушки'
            WHEN 7 THEN 'Посуда'
            WHEN 8 THEN 'Инструменты'
            WHEN 9 THEN 'Продукты'
            WHEN 10 THEN 'Медтовары'
            ELSE 'Автотовары'
        END AS product_type,
        CASE n
            WHEN 1 THEN '2048171727362'
            WHEN 2 THEN '9783981305449'
            WHEN 3 THEN '2047293529076'
            WHEN 4 THEN '2047688491162'
            ELSE NULL
        END AS known_barcode,
        printf('200000%06d', n) AS body
    FROM nums
),
generated_products AS (
    SELECT
        product_name,
        product_type,
        COALESCE(
            known_barcode,
            body || CAST(
                ((10 - ((
                    CAST(substr(body, 1, 1) AS INTEGER) +
                    3 * CAST(substr(body, 2, 1) AS INTEGER) +
                    CAST(substr(body, 3, 1) AS INTEGER) +
                    3 * CAST(substr(body, 4, 1) AS INTEGER) +
                    CAST(substr(body, 5, 1) AS INTEGER) +
                    3 * CAST(substr(body, 6, 1) AS INTEGER) +
                    CAST(substr(body, 7, 1) AS INTEGER) +
                    3 * CAST(substr(body, 8, 1) AS INTEGER) +
                    CAST(substr(body, 9, 1) AS INTEGER) +
                    3 * CAST(substr(body, 10, 1) AS INTEGER) +
                    CAST(substr(body, 11, 1) AS INTEGER) +
                    3 * CAST(substr(body, 12, 1) AS INTEGER)
                ) % 10)) % 10) AS TEXT
            )
        ) AS barcode
    FROM base_products
)
INSERT OR IGNORE INTO products
(product_name, product_type, barcode, unit)
SELECT product_name, product_type, barcode, 'шт.'
FROM generated_products;
