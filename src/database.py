import os
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker, declarative_base
from config import DB_URL, DB_TYPE
from utils.logger import get_logger

logger = get_logger(__name__)

Base = declarative_base()

# Initialize Engine
engine = create_engine(DB_URL, echo=False)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

def get_db_session():
    """Provides a transactional scope around a series of operations."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception as e:
        session.rollback()
        logger.error(f"Database session error: {e}")
        raise
    finally:
        session.close()

def init_db():
    """Initializes database schemas by executing schema.sql or using metadata."""
    logger.info(f"Initializing database. Type: {DB_TYPE}")
    
    # Path to schema.sql
    schema_path = os.path.join("database", "schema.sql")
    if not os.path.exists(schema_path):
        logger.error("schema.sql not found!")
        return False
        
    try:
        with open(schema_path, "r") as f:
            schema_sql = f.read()
            
        with engine.connect() as conn:
            # For SQLite, we can split commands by semicolon, or execute direct
            if DB_TYPE == "sqlite":
                # sqlite allows executing multiple statements using executescript on the raw DBAPI connection
                dbapi_conn = conn.connection
                dbapi_conn.executescript(schema_sql)
            else:
                # PostgreSQL
                conn.execute(text(schema_sql))
                conn.commit()
        logger.info("Database initialized successfully.")
        return True
    except Exception as e:
        logger.error(f"Error initializing database: {e}")
        return False
