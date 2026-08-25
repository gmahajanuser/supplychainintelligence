import os
from dotenv import load_dotenv

# Load environment variables
load_dotenv()

# Database Config
DB_TYPE = os.getenv("DATABASE_TYPE", "sqlite")
DB_HOST = os.getenv("DATABASE_HOST", "localhost")
DB_PORT = os.getenv("DATABASE_PORT", "5432")
DB_NAME = os.getenv("DATABASE_NAME", "supply_chain")
DB_USER = os.getenv("DATABASE_USER", "postgres")
DB_PASSWORD = os.getenv("DATABASE_PASSWORD", "postgres")

# Construct Database URL
if DB_TYPE == "sqlite":
    DB_URL = f"sqlite:///sqlite.db"
else:
    DB_URL = f"postgresql://{DB_USER}:{DB_PASSWORD}@{DB_HOST}:{DB_PORT}/{DB_NAME}"

# Directories
DATA_RAW_DIR = "data/raw"
DATA_PROCESSED_DIR = "data/processed"
MODELS_DIR = "models"
LOGS_DIR = "logs"

# Ensure dirs exist
for d in [DATA_RAW_DIR, DATA_PROCESSED_DIR, MODELS_DIR, LOGS_DIR]:
    os.makedirs(d, exist_ok=True)
