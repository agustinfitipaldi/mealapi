import os
import psycopg
from contextlib import contextmanager

DATABASE_URL = os.environ.get('DATABASE_URL')

@contextmanager
def get_db():
    """Context manager for database connections"""
    with psycopg.connect(DATABASE_URL, row_factory=psycopg.rows.dict_row) as conn:
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
