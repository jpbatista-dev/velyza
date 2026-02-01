import sqlite3
import contextlib
from pathlib import Path

DB_PATH = Path("app.sqlite")

@contextlib.contextmanager
def get_connection():
    """
    Context manager para conexão segura com SQLite.
    Habilita chaves estrangeiras por padrão.
    """
    conn = sqlite3.connect(DB_PATH)
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;") # Write-Ahead Logging para concorrência
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    else:
        conn.commit()
    finally:
        conn.close()

def init_db(schema_path: str = "schema.sql"):
    """Inicializa o banco de dados com o schema fornecido."""
    with open(schema_path, "r", encoding="utf-8") as f:
        schema = f.read()
    
    with get_connection() as conn:
        conn.executescript(schema)
        print("Database initialized successfully.")