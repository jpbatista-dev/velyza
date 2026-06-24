-- TABLE: files (metadados do ficheiro importado)
CREATE TABLE IF NOT EXISTS files (
  file_id INTEGER PRIMARY KEY AUTOINCREMENT,
  orig_path TEXT,          -- caminho original do usuário (opcional)
  stored_path TEXT NOT NULL, -- caminho em app_data/raw/
  filename TEXT,
  hash TEXT NOT NULL,
  version INTEGER NOT NULL DEFAULT 1,
  size INTEGER,
  mtime REAL,
  status TEXT,             -- imported, duplicate, error
  n_added INTEGER DEFAULT 0,
  n_changed INTEGER DEFAULT 0,
  n_removed INTEGER DEFAULT 0,
  imported_at TEXT DEFAULT CURRENT_TIMESTAMP
);

CREATE UNIQUE INDEX IF NOT EXISTS idx_files_hash_version ON files(hash, version);

-- TABLE: file_rows (linhas parseadas por file/version) — útil para calcular diffs
CREATE TABLE IF NOT EXISTS file_rows (
  row_id INTEGER PRIMARY KEY AUTOINCREMENT,
  file_id INTEGER NOT NULL,
  file_version INTEGER NOT NULL,
  source_row_index INTEGER,  -- número da linha no CSV/XLSX (útil pra debug)
  key TEXT NOT NULL,         -- business key: YYYY-MM-DD|sku|store_id|order_id
  row_hash TEXT NOT NULL,    -- hash do conteúdo da linha
  date TEXT,                 -- ISO date YYYY-MM-DD
  sku TEXT,
  store_id TEXT,
  order_id TEXT,             -- ← ADICIONADO
  product_name TEXT,         -- ← ADICIONADO
  quantity REAL,
  revenue REAL,
  extras_json TEXT,
  FOREIGN KEY(file_id) REFERENCES files(file_id)
);
CREATE INDEX IF NOT EXISTS idx_file_rows_key ON file_rows(key);

-- TABLE: inventory_snapshot (O estado atual do estoque do usuário)
CREATE TABLE IF NOT EXISTS inventory_snapshot (
  sku TEXT PRIMARY KEY,
  product_name TEXT,
  stock_physical REAL DEFAULT 0,
  stock_reserved REAL DEFAULT 0,
  stock_available REAL DEFAULT 0, -- O mais importante para nós
  last_updated TEXT DEFAULT CURRENT_TIMESTAMP
);

-- TABLE: canonical_sales (estado canônico)
CREATE TABLE IF NOT EXISTS canonical_sales (
  sale_id INTEGER PRIMARY KEY AUTOINCREMENT,
  key TEXT UNIQUE,           -- mesma key usada em file_rows (YYYY-MM-DD|sku|store_id|order_id)
  date TEXT,
  sku TEXT,
  store_id TEXT,
  order_id TEXT,             -- já estava aqui ✅
  product_name TEXT,         -- ← ADICIONADO
  quantity REAL,
  revenue REAL,
  marketplace TEXT,
  file_id INTEGER,
  file_version INTEGER,
  extras_json TEXT,
  created_at TEXT DEFAULT CURRENT_TIMESTAMP
);
CREATE INDEX IF NOT EXISTS idx_canonical_date ON canonical_sales(date);

-- TABLE: aggregates_monthly (cache de agregados)
CREATE TABLE IF NOT EXISTS aggregates_monthly (
  year_month TEXT NOT NULL,  -- YYYY-MM
  marketplace TEXT NOT NULL,
  sku TEXT,
  store_id TEXT,
  qty_sum REAL DEFAULT 0,
  revenue_sum REAL DEFAULT 0,
  last_updated TEXT,
  PRIMARY KEY (year_month, marketplace, sku, store_id)
);

-- TABLE: templates (cache local de templates para MVP — supabase pode ser consultado offline depois)
CREATE TABLE IF NOT EXISTS templates_local (
  template_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT,
  headers_list TEXT,         -- JSON array de headers
  mapping_json TEXT,         -- JSON {target_col: source_col}
  signature_hash TEXT,
  platform_tag TEXT,
  visibility TEXT DEFAULT 'private'
);