import pandas as pd
import json
from .db import get_connection

def safe_get(row: pd.Series, key: str, default='default'):
    """Acessa valor de forma segura."""
    try:
        return row[key] if key in row.index else default
    except KeyError:
        return default

def process_delta(df: pd.DataFrame, file_id: int, file_version: int):
    """
    Processa o DataFrame:
    1. Salva em file_rows.
    2. Upsert em canonical_sales.
    3. Atualiza aggregates_monthly.
    """
    n_added = 0
    n_changed = 0
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # 1. Inserir em file_rows (Log raw com row_hash)
        rows_to_insert = []
        for idx, row in df.iterrows():
            rows_to_insert.append((
                file_id, file_version, idx,
                row['key'], row['row_hash'], row['date'],
                row['sku'], 
                safe_get(row, 'store_id', 'default'),
                safe_get(row, 'order_id', None),  # ← NOVO
                safe_get(row, 'product_name', 'Unknown'),  # ← NOVO
                row['quantity'],
                row['revenue'], row['extras_json']
            ))
            
            cursor.executemany("""
                INSERT INTO file_rows 
                (file_id, file_version, source_row_index, key, row_hash, date, sku, store_id, order_id, product_name, quantity, revenue, extras_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, rows_to_insert)

        # 2. Busca dados existentes ANTES de processar
        keys = tuple(df['key'].unique())
        placeholders = ','.join('?' * len(keys))
        
        existing_map = {}  # {key: (quantity, revenue)}
        if keys:
            cursor.execute(f"SELECT key, quantity, revenue FROM canonical_sales WHERE key IN ({placeholders})", keys)
            existing_map = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}

        # 3. Processa cada linha com UPSERT
        for _, row in df.iterrows():
            key = row['key']
            store_id = safe_get(row, 'store_id', 'default')
            
            if key not in existing_map:
                # Nova linha - INSERT
                try:
                    order_id = safe_get(row, 'order_id', None)
                    product_name = safe_get(row, 'product_name', 'Unknown')

                    cursor.execute("""
                        INSERT INTO canonical_sales (key, date, sku, store_id, order_id, product_name, quantity, revenue, file_id, file_version, extras_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (key, row['date'], row['sku'], store_id, order_id, product_name, row['quantity'], row['revenue'], file_id, file_version, row['extras_json']))
                
                except Exception as e:
                    # Se falhar (ex: key já existe por race condition), tenta update
                    error_msg = str(e).lower()
                    if 'unique constraint' in error_msg or 'unique' in error_msg:
                        # Busca o valor atual
                        cursor.execute("SELECT quantity, revenue FROM canonical_sales WHERE key = ?", (key,))
                        existing = cursor.fetchone()
                        
                        if existing:
                            old_qty, old_rev = existing
                            
                            # Remove valores antigos dos agregados
                            old_row = {
                                'date': row['date'], 
                                'sku': row['sku'], 
                                'store_id': store_id,
                                'quantity': old_qty, 
                                'revenue': old_rev
                            }
                            update_aggregate(cursor, old_row, add=False)
                            
                            # Atualiza registro            
                            cursor.execute("""
                                UPDATE canonical_sales 
                                SET date=?, sku=?, store_id=?, order_id=?, product_name=?, quantity=?, revenue=?, file_id=?, file_version=?, extras_json=?
                                WHERE key=?
                            """, (row['date'], row['sku'], store_id, order_id, product_name, row['quantity'], row['revenue'], file_id, file_version, row['extras_json'], key))
                            n_changed += 1
                            
                            
                            # Adiciona novos valores
                            update_aggregate(cursor, row, add=True)
                    else:
                        raise  # Re-lança se for outro tipo de erro
                
            else:
                # Linha existente - UPDATE se mudou
                old_qty, old_rev = existing_map[key]
                
                if old_qty != row['quantity'] or old_rev != row['revenue']:
                    # Remove valores antigos
                    old_row = {
                        'date': row['date'], 
                        'sku': row['sku'], 
                        'store_id': store_id,
                        'quantity': old_qty, 
                        'revenue': old_rev
                    }
                    update_aggregate(cursor, old_row, add=False)

                    # Atualiza
                    cursor.execute("""
                        UPDATE canonical_sales 
                        SET date=?, sku=?, store_id=?, order_id=?, product_name=?, quantity=?, revenue=?, file_id=?, file_version=?, extras_json=?
                        WHERE key=?
                    """, (row['date'], row['sku'], store_id, order_id, product_name, row['quantity'], row['revenue'], file_id, file_version, row['extras_json'], key))
                    n_changed += 1
                    
                    # Adiciona novos valores
                    update_aggregate(cursor, row, add=True)

    return n_added, n_changed

def update_aggregate(cursor, row, add=True):
    """Atualiza tabela de agregados mensais."""
    if isinstance(row, pd.Series):
        date = row['date']
        sku = row['sku']
        store_id = safe_get(row, 'store_id', 'default')
        qty = float(row['quantity'])
        rev = float(row['revenue'])
    else:
        date = row['date']
        sku = row['sku']
        store_id = row.get('store_id', 'default')
        qty = float(row['quantity'])
        rev = float(row['revenue'])
    
    # Validação
    if not isinstance(date, str) or len(date) < 7:
        return
    
    year_month = date[:7]
    factor = 1 if add else -1
    
    qty_delta = qty * factor
    rev_delta = rev * factor
    
    cursor.execute("""
        INSERT INTO aggregates_monthly (year_month, marketplace, sku, store_id, qty_sum, revenue_sum, last_updated)
        VALUES (?, 'default', ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(year_month, marketplace, sku, store_id) DO UPDATE SET
            qty_sum = qty_sum + excluded.qty_sum,
            revenue_sum = revenue_sum + excluded.revenue_sum,
            last_updated = CURRENT_TIMESTAMP
    """, (year_month, sku, store_id, qty_delta, rev_delta))