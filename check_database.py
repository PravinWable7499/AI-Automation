
from sqlalchemy import text
from backend.database import engine

try:
    # Add missing column to the exact database used by backend
    with engine.begin() as connection:

        connection.execute(text("""
            ALTER TABLE public.users
            ADD COLUMN IF NOT EXISTS designation VARCHAR(100);
        """))

        print("Designation column checked successfully.")

    # Verify table columns
    with engine.connect() as connection:

        print("\n========== DATABASE VERIFICATION ==========")

        result = connection.execute(text("""
            SELECT column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'public'
              AND table_name = 'users'
            ORDER BY ordinal_position;
        """))

        for row in result:
            print(row)

        print("\n========== COMPLETED ==========")

except Exception as e:
    print("DATABASE ERROR:", str(e))
