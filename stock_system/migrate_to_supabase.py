# migrate_to_supabase.py
# Copies all data from local SQLite to Supabase PostgreSQL

import os
from sqlalchemy import create_engine, text
from dotenv import load_dotenv

load_dotenv()

SQLITE_URL   = "sqlite:///stock_system.db"
POSTGRES_URL = os.getenv("DATABASE_URL", "").strip()

if not POSTGRES_URL:
    print("ERROR: DATABASE_URL not set in .env")
    exit(1)

if POSTGRES_URL.startswith("postgres://"):
    POSTGRES_URL = POSTGRES_URL.replace("postgres://", "postgresql://", 1)

print("Connecting to SQLite...")
sqlite_engine = create_engine(SQLITE_URL)

print("Connecting to Supabase...")
postgres_engine = create_engine(
    POSTGRES_URL,
    pool_pre_ping=True,
    connect_args={"sslmode": "require"}
)

# Create all tables in Postgres
from database import Base
Base.metadata.create_all(postgres_engine)
print("Tables created in Supabase ✅")

# Tables to migrate
tables = [
    "price_data",
    "macro_data",
    "quarterly_results",
    "fundamental_snapshots",
    "derivatives_snapshots",
    "fii_dii_flows",
    "news",
    "corporate_events",
]

with sqlite_engine.connect() as src:
    with postgres_engine.connect() as dst:
        for table in tables:
            try:
                # Get row count first
                count_result = src.execute(text(f"SELECT COUNT(*) FROM {table}"))
                total = count_result.scalar()

                if total == 0:
                    print(f"  {table}: empty, skipping")
                    continue

                # Get column names from SQLite
                cols_result = src.execute(text(f"PRAGMA table_info({table})"))
                col_names   = [row[1] for row in cols_result.fetchall()]

                # Skip the 'id' column — let Postgres auto-generate it
                insert_cols = [c for c in col_names if c != 'id']

                # Fetch all rows
                rows = src.execute(text(f"SELECT {','.join(insert_cols)} FROM {table}")).fetchall()

                # Insert in batches of 500
                batch_size = 500
                inserted   = 0

                for i in range(0, len(rows), batch_size):
                    batch = rows[i:i + batch_size]
                    batch_dicts = [dict(zip(insert_cols, row)) for row in batch]

                    dst.execute(
                        text(
                            f"INSERT INTO {table} ({','.join(insert_cols)}) "
                            f"VALUES ({','.join([':' + c for c in insert_cols])}) "
                            f"ON CONFLICT DO NOTHING"
                        ),
                        batch_dicts
                    )
                    dst.commit()
                    inserted += len(batch)

                print(f"  {table}: {inserted} / {total} rows migrated ✅")

            except Exception as e:
                print(f"  {table}: ERROR — {e}")
                continue

print("\n✅ Migration complete!")
print("Verify in Supabase dashboard → Table Editor")