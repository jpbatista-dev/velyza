
-- TABLE: files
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

-- TABLE: file_rows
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

-- TABLE: inventory_snapshot
CREATE TABLE IF NOT EXISTS inventory_snapshot (
  sku TEXT PRIMARY KEY,
  product_name TEXT,
  stock_physical REAL DEFAULT 0,
  stock_reserved REAL DEFAULT 0,
  stock_available REAL DEFAULT 0,
  last_updated TEXT DEFAULT CURRENT_TIMESTAMP
);

-- TABLE: canonical_sales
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

-- TABLE: aggregates_monthly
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

-- TABLE: templates
CREATE TABLE IF NOT EXISTS templates_local (
  template_id INTEGER PRIMARY KEY AUTOINCREMENT,
  name TEXT,
  headers_list TEXT,
  mapping_json TEXT,
  signature_hash TEXT,
  platform_tag TEXT,
  visibility TEXT DEFAULT 'private'
);
