
import os
from dotenv import load_dotenv

BASE_DIR = os.path.dirname(
    os.path.dirname(os.path.abspath(__file__))
)

ENV_FILE = os.path.join(BASE_DIR, ".env")

load_dotenv(ENV_FILE)

DATABASE_URL = os.getenv("DATABASE_URL")

JWT_SECRET_KEY = os.getenv("JWT_SECRET_KEY")
JWT_ALGORITHM = os.getenv("JWT_ALGORITHM", "HS256")

ACCESS_TOKEN_EXPIRE_MINUTES = int(
    os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "60")
)

if not DATABASE_URL:
    
    raise ValueError("DATABASE_URL is missing.")

if not JWT_SECRET_KEY:
    raise ValueError("JWT_SECRET_KEY is missing.")

from sqlalchemy.engine import make_url

db_url = make_url(DATABASE_URL)

print("================================")
print("DATABASE CONNECTION DETAILS")
print("Database Host:", db_url.host)
print("Database Name:", db_url.database)
print("================================")