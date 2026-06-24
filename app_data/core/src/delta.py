import pandas as pd
import json
from .db import get_connection

def safe_get(row: pd.Series, key: str, default='default'):
    """Acessa valor de forma segura."""
    try:
        val = row[key]
        return val if pd.notna(val) else default
    except KeyError:
        return default

def process_delta(df: pd.DataFrame, file_id: int, file_version: int):
    """
    Processa o DataFrame:
    1. Salva em file_rows (Log bruto).
    2. Upsert em canonical_sales (Tabela Mestra).
    3. Atualiza aggregates_monthly (Relatórios).
    """
    n_added = 0
    n_changed = 0
    
    with get_connection() as conn:
        cursor = conn.cursor()
        
        # === 1. Inserção Otimizada em file_rows ===
        # CORREÇÃO: Preparamos a lista toda primeiro, executamos UMA vez fora do loop.
        rows_to_insert = []
        for idx, row in df.iterrows():
            rows_to_insert.append((
                file_id, 
                file_version, 
                idx,
                str(row['key']), 
                str(row['row_hash']), # Aqui ele espera que o parser.py tenha gerado
                str(row['date']),
                str(row['sku']), 
                str(safe_get(row, 'store_id', 'default')),
                str(safe_get(row, 'order_id', '')),
                str(safe_get(row, 'product_name', 'Unknown')),
                float(row['quantity']),
                float(row['revenue']), 
                str(row['extras_json'])
            ))
            
        if rows_to_insert:
            cursor.executemany("""
                INSERT INTO file_rows 
                (file_id, file_version, source_row_index, key, row_hash, date, sku, store_id, order_id, product_name, quantity, revenue, extras_json)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, rows_to_insert)

        # === 2. Busca dados existentes para Comparação ===
        keys = tuple(df['key'].unique())
        existing_map = {}  # {key: (quantity, revenue)}
        
        if keys:
            placeholders = ','.join('?' * len(keys))
            cursor.execute(f"SELECT key, quantity, revenue FROM canonical_sales WHERE key IN ({placeholders})", keys)
            existing_map = {row[0]: (row[1], row[2]) for row in cursor.fetchall()}

        # === 3. Processa Upsert Linha a Linha ===
        for _, row in df.iterrows():
            key = str(row['key'])
            store_id = str(safe_get(row, 'store_id', 'default'))
            order_id = str(safe_get(row, 'order_id', ''))
            product_name = str(safe_get(row, 'product_name', 'Unknown'))
            qty = float(row['quantity'])
            rev = float(row['revenue'])
            
            if key not in existing_map:
                # --- INSERT (Nova Venda) ---
                try:
                    cursor.execute("""
                        INSERT INTO canonical_sales (key, date, sku, store_id, order_id, product_name, quantity, revenue, file_id, file_version, extras_json)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """, (key, row['date'], row['sku'], store_id, order_id, product_name, qty, rev, file_id, file_version, row['extras_json']))
                    
                    # Atualiza Dashboard
                    update_aggregate(cursor, row, add=True)
                    n_added += 1
                
                except Exception as e:
                    # Fallback para Race Condition (se outro processo inseriu milissegundos antes)
                    if 'unique' in str(e).lower():
                        pass # Ignora, vai cair no update na próxima leitura ou assumimos que já está lá
                    else:
                        print(f"Erro ao inserir {key}: {e}")

            else:
                # --- UPDATE (Venda Existente) ---
                old_qty, old_rev = existing_map[key]
                
                # Só atualiza se valores mudaram (evita I/O desnecessário)
                if old_qty != qty or old_rev != rev:
                    # 1. Remove valores antigos do Dashboard
                    old_row = {
                        'date': row['date'], 'sku': row['sku'], 'store_id': store_id,
                        'quantity': old_qty, 'revenue': old_rev
                    }
                    update_aggregate(cursor, old_row, add=False)

                    # 2. Atualiza Registro Mestre
                    cursor.execute("""
                        UPDATE canonical_sales 
                        SET date=?, sku=?, store_id=?, order_id=?, product_name=?, quantity=?, revenue=?, file_id=?, file_version=?, extras_json=?
                        WHERE key=?
                    """, (row['date'], row['sku'], store_id, order_id, product_name, qty, rev, file_id, file_version, row['extras_json'], key))
                    
                    # 3. Adiciona novos valores ao Dashboard
                    update_aggregate(cursor, row, add=True)
                    n_changed += 1

    return n_added, n_changed

def update_aggregate(cursor, row, add=True):
    """Atualiza tabela de agregados mensais (Performance Report)."""
    # Normaliza acesso aos dados (pode vir de dict ou Series)
    if isinstance(row, pd.Series):
        date = row['date']
        sku = row['sku']
        store_id = safe_get(row, 'store_id', 'default')
        qty = float(row['quantity'])
        rev = float(row['revenue'])
    else:
        date = row.get('date')
        sku = row.get('sku')
        store_id = row.get('store_id', 'default')
        qty = float(row.get('quantity', 0))
        rev = float(row.get('revenue', 0))
    
    if not date or len(str(date)) < 7:
        return
    
    year_month = str(date)[:7]
    factor = 1 if add else -1
    
    cursor.execute("""
        INSERT INTO aggregates_monthly (year_month, marketplace, sku, store_id, qty_sum, revenue_sum, last_updated)
        VALUES (?, 'default', ?, ?, ?, ?, CURRENT_TIMESTAMP)
        ON CONFLICT(year_month, marketplace, sku, store_id) DO UPDATE SET
            qty_sum = qty_sum + excluded.qty_sum,
            revenue_sum = revenue_sum + excluded.revenue_sum,
            last_updated = CURRENT_TIMESTAMP
    """, (year_month, sku, store_id, qty * factor, rev * factor))