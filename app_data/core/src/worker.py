import time
import sys
import json
import logging
import traceback
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

# Imports locais
from .db import get_connection
from .storage import calculate_hash, wait_for_stability, atomic_move
from .parser import parse_file
from .delta import process_delta

# === CONFIGURAÇÃO DO SUPABASE (BLINDADA) ===
supabase_client = None
try:
    # Tenta importar apenas se necessário, sem quebrar o app
    from supabase import create_client
    import os
    
    # Dotenv é opcional e perigoso em produção (pyinstaller), ignoramos erro
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError: 
        pass
    
    SUPABASE_URL = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
    
    if SUPABASE_URL and SUPABASE_KEY:
        try:
            supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
            # NÃO printar nada aqui fora das funções, pois pode quebrar o JSON inicial
        except:
            supabase_client = None
except ImportError:
    supabase_client = None

class IngestionHandler(FileSystemEventHandler):
    def __init__(self, watch_dir):
        self.watch_dir = watch_dir

    def process_entry(self, file_path: Path):
        # 1. Estabilidade
        if not wait_for_stability(file_path):
            self.notify_error("Falha", f"Arquivo {file_path.name} instável ou bloqueado.")
            return

        try:
            # Verifica se arquivo ainda existe (pode ter sido movido)
            if not file_path.exists(): 
                return

            file_size = file_path.stat().st_size  
            file_hash = calculate_hash(file_path)
            
            with get_connection() as conn:
                cursor = conn.cursor()
                cursor.execute("SELECT file_id, status FROM files WHERE hash = ? ORDER BY version DESC LIMIT 1", (file_hash,))
                existing = cursor.fetchone()
                
                if existing and existing[1] == 'imported':
                    print(json.dumps({"title": "Arquivo duplicado", "message": f"Arquivo {file_path.name} já processado.", "actions": ["OK"]}, ensure_ascii=False), flush=True)
                    # Opcional: Remover o duplicado da pasta de entrada para não acumular
                    try:
                        os.remove(file_path)
                    except: pass
                    return
                
                new_version = existing[0] + 1 if existing else 1
                
                # Move para pasta RAW (Storage corrigido)
                stored_path = atomic_move(file_path, file_hash, new_version)

                # 2. Parsing
                print(json.dumps({"type": "log", "level": "info", "message": f"📄 Analisando: {file_path.name}"}, ensure_ascii=False), flush=True)
                
                # Parser
                result = parse_file(Path(stored_path), supabase_client=supabase_client)
                
                if result is None or result[0] is None:
                    error_json = result[1] if result else {"message": "Erro desconhecido no Parser"}
                    cursor.execute("INSERT INTO files (orig_path, stored_path, filename, hash, version, size, status) VALUES (?, ?, ?, ?, ?, ?, 'error')", 
                                   (str(file_path), stored_path, file_path.name, file_hash, new_version, file_size))
                    conn.commit()
                    print(json.dumps(error_json, ensure_ascii=False), flush=True)
                    return

                df, metadata = result
                file_type = metadata.get("file_type", "unknown")
                
                print(json.dumps({"type": "log", "level": "success", "message": f"✅ Leitura OK ({file_type}): {len(df)} linhas"}, ensure_ascii=False), flush=True)

                # 3. Registro no DB
                cursor.execute("INSERT INTO files (orig_path, stored_path, filename, hash, version, size, status) VALUES (?, ?, ?, ?, ?, ?, 'processing')", 
                               (str(file_path), stored_path, file_path.name, file_hash, new_version, file_size))
                file_id = cursor.lastrowid
                conn.commit()

            # 4. Processamento
            n_added, n_changed = 0, 0
            
            if file_type == "sales":
                print(json.dumps({"type": "log", "level": "info", "message": "🔄 Processando Vendas..."}, ensure_ascii=False), flush=True)
                n_added, n_changed = process_delta(df, file_id, new_version)
            
            elif file_type == "inventory":
                print(json.dumps({"type": "log", "level": "info", "message": "📦 Atualizando Estoque..."}, ensure_ascii=False), flush=True)
                n_added = save_inventory_snapshot(df)
                n_changed = 0
            
            else:
                # Se for desconhecido, marcamos erro mas não crashamos
                with get_connection() as conn:
                     conn.execute("UPDATE files SET status='error' WHERE file_id=?", (file_id,))
                print(json.dumps({"title": "Erro", "message": f"Tipo desconhecido: {file_type}"}, ensure_ascii=False), flush=True)
                return
            
            # 5. Finalização
            with get_connection() as conn:
                conn.execute("UPDATE files SET status='imported', n_added=?, n_changed=? WHERE file_id=?", (n_added, n_changed, file_id))
            
            # JSON Final limpo
            print(json.dumps({
                "title": "Importação concluída",
                "message": f"Sucesso! {n_added} processados.",
                "actions": ["OK"],
                "data": {"file_id": file_id, "n_added": n_added, "type": file_type}
            }, ensure_ascii=False), flush=True)

        except Exception as e:
            # Catch-all para evitar crash do worker
            print(json.dumps({"type": "error", "title": "Erro Interno", "message": str(e), "traceback": traceback.format_exc()}, ensure_ascii=False), flush=True)

    def notify_error(self, title, msg):
        print(json.dumps({"title": title, "message": msg, "actions": ["OK"]}, ensure_ascii=False), flush=True)

    def on_created(self, event):
        if not event.is_directory and event.src_path.endswith(('.csv', '.xlsx', '.xls')):
            self.process_entry(Path(event.src_path))
    
    def on_moved(self, event):
        if not event.is_directory and event.dest_path.endswith(('.csv', '.xlsx', '.xls')):
            self.process_entry(Path(event.dest_path))

def save_inventory_snapshot(df):
    count = 0
    # 1. Normaliza as colunas do DataFrame para minúsculas para evitar erro de 'SKU' vs 'sku'
    df.columns = [c.lower().strip() for c in df.columns]

    # Debug: Mostra as colunas que o worker está enxergando (vai aparecer no log)
    print(json.dumps({"type": "log", "level": "debug", "message": f"Colunas detectadas: {list(df.columns)}"}, ensure_ascii=False), flush=True)

    with get_connection() as conn:
        cursor = conn.cursor()
        # Limpa o snapshot anterior
        cursor.execute("DELETE FROM inventory_snapshot")
        
        rows_to_insert = []
        for _, row in df.iterrows():
            # Tenta pegar 'sku', se não achar tenta 'codigo' ou 'id', senão usa 'DESCONHECIDO'
            sku = row.get('sku') or row.get('codigo') or row.get('id') or 'DESCONHECIDO'
            
            rows_to_insert.append((
                str(sku),
                str(row.get('product_name', '')),
                float(row.get('stock_physical', 0)),
                float(row.get('stock_reserved', 0)),
                float(row.get('stock_available', 0))
            ))
            
        if rows_to_insert:
            cursor.executemany("""
                INSERT INTO inventory_snapshot (sku, product_name, stock_physical, stock_reserved, stock_available, last_updated)
                VALUES (?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, rows_to_insert)
            count = len(rows_to_insert)
            conn.commit()
    return count

def run_initial_scan(watch_dir: Path, handler: IngestionHandler):
    valid_extensions = ('.csv', '.xlsx', '.xls')
    # Use logs simples JSON
    print(json.dumps({"type": "log", "level": "info", "message": f"🔍 Escaneando pasta..."}, ensure_ascii=False), flush=True)
    
    try:
        files_found = [f for f in watch_dir.iterdir() if f.is_file() and f.suffix.lower() in valid_extensions and not f.name.startswith('~$')]
        if files_found:
            for file_path in files_found:
                handler.process_entry(file_path)
    except Exception as e:
        print(json.dumps({"type": "log", "level": "error", "message": f"Erro scan inicial: {e}"}, ensure_ascii=False), flush=True)

def start_worker(path_str):
    folder_path = Path(path_str).resolve()
    
    handler = IngestionHandler(folder_path)
    run_initial_scan(folder_path, handler)
    
    observer = Observer()
    observer.schedule(handler, str(folder_path), recursive=False)
    observer.start()
    
    print(json.dumps({"type": "status", "message": "Monitoramento Iniciado"}, ensure_ascii=False), flush=True)
    try:
        while True: time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
    observer.join()