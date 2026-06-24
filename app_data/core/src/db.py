import sqlite3
import contextlib
import sys
import os
from pathlib import Path

# --- 1. O SCHEMA COMPLETO (A PLANTA DA CASA) ---
# Centralizamos aqui. Se o banco estiver vazio, este script recria tudo.
FULL_SCHEMA = """
CREATE TABLE IF NOT EXISTS files (
  file_id INTEGER PRIMARY KEY AUTOINCREMENT,
  orig_path TEXT,
  stored_path TEXT NOT NULL,
  filename TEXT,
  hash TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1,
  size INTEGER,
  mtime REAL,
  status TEXT,
  n_added INTEGER DEFAULT 0,
  n_changed INTEGER DEFAULT 0,
  n_removed INTEGER DEFAULT 0,
  imported_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE UNIQUE INDEX IF NOT EXISTS idx_files_hash_version ON files(hash, version);

CREATE TABLE IF NOT EXISTS file_rows (
  row_id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_id INTEGER NOT NULL,
  file_version INTEGER NOT NULL,
  source_row_index INTEGER,
  key TEXT NOT NULL,
  row_hash TEXT NOT NULL,
  date TEXT,
  sku TEXT,
  store_id TEXT,
  order_id TEXT,
  product_name TEXT,
  quantity REAL,
  revenue REAL,
  extras_json TEXT,
  FOREIGN KEY(file_id) REFERENCES files(file_id)
);
CREATE INDEX IF NOT EXISTS idx_file_rows_key ON file_rows(key);

CREATE TABLE IF NOT EXISTS inventory_snapshot (
  sku TEXT PRIMARY KEY,
  product_name TEXT,
  stock_physical REAL DEFAULT 0,
  stock_reserved REAL DEFAULT 0,
  stock_available REAL DEFAULT 0,
  last_updated TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS canonical_sales (
  sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
  key TEXT UNIQUE,
  date TEXT,
  sku TEXT,
  store_id TEXT,
  order_id TEXT,
  product_name TEXT,
  quantity REAL,
  revenue REAL,
  marketplace TEXT,
  file_id INTEGER,
  file_version INTEGER,
  extras_json TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_canonical_date ON canonical_sales(date);

CREATE TABLE IF NOT EXISTS aggregates_monthly (
  year_month TEXT NOT NULL,
  marketplace TEXT NOT NULL,
  sku TEXT,
  store_id TEXT,
  qty_sum REAL DEFAULT 0,
  revenue_sum REAL DEFAULT 0,
  last_updated TEXT,
  PRIMARY KEY (year_month, marketplace, sku, store_id)
);

CREATE TABLE IF NOT EXISTS templates_local (
  template_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT,
  headers_list TEXT,
  mapping_json TEXT,
  signature_hash TEXT,
  platform_tag TEXT,
  visibility TEXT DEFAULT 'private'
);
"""

# --- 2. BÚSSOLA DE CAMINHO ---
if getattr(sys, 'frozen', False):
    # Modo Executável
    exe_path = Path(sys.executable).parent
    path_str = str(exe_path)
    if "target/debug" in path_str or "target\\debug" in path_str:
        # Modo Tauri Dev (Volta para a raiz)
        APP_DATA_DIR = exe_path.parents[2] / "app_data"
    else:
        # Modo Produção
        APP_DATA_DIR = exe_path / "app_data"
else:
    # Modo Script Python
    APP_DATA_DIR = Path(__file__).resolve().parents[2] / "app_data"

DB_PATH = APP_DATA_DIR / "app.sqlite"

# --- 3. FUNÇÃO DE AUTO-REPARO ---
def ensure_tables_exist():
    """Garante que as tabelas existam. Se não existirem, cria."""
    if not DB_PATH.parent.exists():
        try:
            DB_PATH.parent.mkdir(parents=True, exist_ok=True)
        except: pass
        
    try:
        # Conecta sem o context manager para evitar loop
        conn = sqlite3.connect(str(DB_PATH))
        conn.executescript(FULL_SCHEMA)
        conn.commit()
        conn.close()
    except Exception as e:
        # Se der erro aqui, é permissão de disco
        print(f"CRITICAL DB ERROR: {e}", file=sys.stderr)

# --- 4. CONEXÃO PADRÃO ---
@contextlib.contextmanager
def get_connection():
    # Antes de conectar, garantimos (de forma barata) que as tabelas existem
    # Isso resolve o problema de "no such table" para sempre
    ensure_tables_exist()

    conn = sqlite3.connect(str(DB_PATH))
    conn.execute("PRAGMA foreign_keys = ON;")
    conn.execute("PRAGMA journal_mode = WAL;") 
    try:
        yield conn
    except Exception:
        conn.rollback()
        raise
    else:
        conn.commit()
    finally:
        conn.close()

# Mantemos para compatibilidade, mas agora ele chama o ensure_tables
def init_db(schema_path: str = None):
    ensure_tables_exist()