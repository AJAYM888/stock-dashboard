# migrate_to_supabase.py
# Copies all data from local SQLite to Supabase PostgreSQL

import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv
load_dotenv()

SQLITE_URL  = "sqlite:///stock_system.db"
POSTGRES_URL = os.getenv("DATABASE_URL")

print("Connecting to both databases...")
sqlite_engine   = create_engine(SQLITE_URL)
postgres_engine = create_engine(POSTGRES_URL)

# Create all tables in Postgres
from database import Base
Base.metadata.create_all(postgres_engine)
print("Tables created in Supabase ✅")

# Copy each table
tables = [
    "price_data", "macro_data", "quarterly_results",
    "fundamental_snapshots", "derivatives_snapshots",
    "fii_dii_flows", "news", "corporate_events"
]

with sqlite_engine.connect() as src, postgres_engine.connect() as dst:
    for table in tables:
        rows = src.execute(text(f"SELECT * FROM {table}")).fetchall()
        if not rows:
            print(f"  {table}: empty, skipping")
            continue

        cols = src.execute(text(f"PRAGMA table_info({table})")
                          ).fetchall()
        col_names = [c[1] for c in cols]

        # Insert in batches
        batch = []
        for row in rows:
            batch.append(dict(zip(col_names, row)))
            if len(batch) >= 500:
                dst.execute(text(
                    f"INSERT INTO {table} ({','.join(col_names)}) "
                    f"VALUES ({','.join([':'+c for c in col_names])}) "
                    f"ON CONFLICT DO NOTHING"
                ), batch)
                dst.commit()
                batch = []

        if batch:
            dst.execute(text(
                f"INSERT INTO {table} ({','.join(col_names)}) "
                f"VALUES ({','.join([':'+c for c in col_names])}) "
                f"ON CONFLICT DO NOTHING"
            ), batch)
            dst.commit()

        print(f"  {table}: {len(rows)} rows copied ✅")

print("\nMigration complete! All data is now in Supabase.")