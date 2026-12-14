
from backend.database import Base, engine

# Import models to register all tables
from backend.models import *

def create_tables():
    try:
        Base.metadata.create_all(bind=engine)

        print("====================================")
        print("DATABASE TABLES CREATED SUCCESSFULLY")
        print("====================================")

        for table_name in Base.metadata.tables:
            print(f"Created/Verified: {table_name}")

        print(f"\nTotal tables: {len(Base.metadata.tables)}")

    except Exception as e:
        print("Error creating database tables:")
        print(str(e))


if __name__ == "__main__":
    create_tables()
