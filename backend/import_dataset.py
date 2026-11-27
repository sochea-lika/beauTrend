"""Import the normalized project CSV/XLSX dataset into PostgreSQL."""
import os

import psycopg

from server import load_source_data

DATABASE_URL = os.environ.get("DATABASE_URL_UNPOOLED") or os.environ.get("DATABASE_URL")
if not DATABASE_URL:
    raise SystemExit("Set DATABASE_URL to your PostgreSQL connection string before importing.")

rows = load_source_data()
create_table = """
CREATE TABLE IF NOT EXISTS beauty_sales (
    id BIGSERIAL PRIMARY KEY,
    country TEXT NOT NULL,
    date DATE NOT NULL,
    product TEXT NOT NULL,
    brand TEXT,
    category TEXT NOT NULL,
    price DOUBLE PRECISION,
    units_sold DOUBLE PRECISION,
    quantity DOUBLE PRECISION
)
"""
indexes = [
    "CREATE INDEX IF NOT EXISTS beauty_sales_country_date_idx ON beauty_sales (country, date)",
    "CREATE INDEX IF NOT EXISTS beauty_sales_category_idx ON beauty_sales (category)",
    "CREATE INDEX IF NOT EXISTS beauty_sales_product_idx ON beauty_sales (product)",
]

with psycopg.connect(DATABASE_URL) as connection:
    with connection.cursor() as cursor:
        cursor.execute(create_table)
        for statement in indexes:
            cursor.execute(statement)
        cursor.execute("TRUNCATE TABLE beauty_sales RESTART IDENTITY")
        with cursor.copy(
            "COPY beauty_sales (country, date, product, brand, category, price, units_sold, quantity) FROM STDIN"
        ) as copy:
            for row in rows:
                copy.write_row((
                    row["country"], row["date"], row["product"], row["brand"], row["category"],
                    row["price"], row["units_sold"], row["quantity"],
                ))

print(f"Imported {len(rows):,} normalized records into PostgreSQL table beauty_sales.")

