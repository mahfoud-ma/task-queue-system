#!/usr/bin/env python
"""Database initialization script"""

import sys
import time
from sqlalchemy import text

# Add parent directory to path
sys.path.insert(0, '/app')

from app.database import engine, Base
from app.models import Job  # Import models to register them

def wait_for_db(max_retries=30, delay=1):
    """Wait for database to be ready"""
    for i in range(max_retries):
        try:
            with engine.connect() as conn:
                conn.execute(text("SELECT 1"))
            print(f"Database is ready!")
            return True
        except Exception as e:
            if i < max_retries - 1:
                print(f"Waiting for database... ({i+1}/{max_retries})")
                time.sleep(delay)
            else:
                print(f"Failed to connect to database: {e}")
                return False
    return False

def init_database():
    """Initialize database tables"""
    try:
        print("Creating database tables...")
        Base.metadata.create_all(bind=engine)
        print("Database tables created successfully!")
        return True
    except Exception as e:
        print(f"Failed to create tables: {e}")
        return False

if __name__ == "__main__":
    print("Starting database initialization...")

    if not wait_for_db():
        sys.exit(1)

    if not init_database():
        sys.exit(1)

    print("Database initialization complete!")
    sys.exit(0)
