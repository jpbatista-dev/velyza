import time
import sys
import json
import logging
from pathlib import Path
from watchdog.observers import Observer
from watchdog.events import FileSystemEventHandler

from .db import get_connection
from .storage import calculate_hash, wait_for_stability, atomic_move
from .parser import parse_file
from .delta import process_delta

# === CONFIGURAÇÃO DO SUPABASE (OPCIONAL) ===
try:
    from supabase import create_client
    import os
    
    # Tenta carregar variáveis de ambiente
    try:
        from dotenv import load_dotenv
        load_dotenv()
    except ImportError:
        pass  # python-dotenv não instalado, tudo bem
    
    SUPABASE_URL = os.getenv("SUPABASE_URL", "")
    SUPABASE_KEY = os.getenv("SUPABASE_KEY", "")
    
    if SUPABASE_URL and SUPABASE_KEY:
        supabase_client = create_client(SUPABASE_URL, SUPABASE_KEY)
        print(json.dumps({
            "type": "log", "level": "info",
            "message": "🔗 Supabase conectado. Mapeamento inteligente ativado."
        }, ensure_ascii=False), flush=True)
    else:
        supabase_client = None
        print(json.dumps({
            "type": "log", "level": "info",
            "message": "ℹ️ Supabase não configurado. Usando mapeamento fuzzy local."
        }, ensure_ascii=False), flush=True)
        
except ImportError:
    supabase_client = None
    print(json.dumps({
        "type": "log", "level": "info",
        "message": "ℹ️ Supabase não instalado. Usando mapeamento fuzzy local."
    }, ensure_ascii=False), flush=True)


class IngestionHandler(FileSystemEventHandler):
    def __init__(self, watch_dir):
        self.watch_dir = watch_dir

    def process_entry(self, file_path: Path):
        # 1. Estabilidade (espera o arquivo terminar de ser copiado)
        if not wait_for_stability(file_path):
            self.notify_error("Falha na leitura", f"Arquivo {file_path.name} está instável.")
            return

        try:
            # --- PASSO CRUCIAL: Captura dados ANTES de mover ---
            file_size = file_path.stat().st_size  
            file_hash = calculate_hash(file_path)
            
            with get_connection() as conn:
                cursor = conn.cursor()
                
                # Verifica Duplicidade
                cursor.execute("SELECT file_id, status FROM files WHERE hash = ? ORDER BY version DESC LIMIT 1", (file_hash,))
                existing = cursor.fetchone()
                
                if existing and existing[1] == 'imported':
                    print(json.dumps({
                        "title": "Arquivo duplicado",
                        "message": f"O arquivo {file_path.name} já foi processado.",
                        "actions": ["OK"]
                    }, ensure_ascii=False), flush=True)
                    return
                
                new_version = existing[0] + 1 if existing else 1

                # 2. Mover Arquivo
                stored_path = atomic_move(file_path, file_hash, new_version)

                # === 3. PARSING COM MAPEAMENTO INTELIGENTE ===
                print(json.dumps({
                    "type": "log", "level": "info",
                    "message": f"📄 Analisando: {file_path.name}"
                }, ensure_ascii=False), flush=True)
                
                # Passa o supabase_client para o parser
                df, error_json = parse_file(Path(stored_path), supabase_client=supabase_client)
                
                if error_json:
                    # Registra arquivo com erro
                    cursor.execute("""
                        INSERT INTO files (orig_path, stored_path, filename, hash, version, size, status)
                        VALUES (?, ?, ?, ?, ?, ?, 'error')
                    """, (str(file_path), stored_path, file_path.name, file_hash, new_version, file_size))
                    
                    conn.commit()
                    
                    # Verifica se é erro de mapeamento
                    if error_json.get("title") == "Mapeamento necessário":
                        print(json.dumps({
                            "type": "mapping_required",
                            "file": file_path.name,
                            "file_id": cursor.lastrowid,
                            "error": error_json
                        }, ensure_ascii=False), flush=True)
                    
                    print(json.dumps(error_json, ensure_ascii=False), flush=True)
                    return

                # === SUCESSO NO MAPEAMENTO ===
                print(json.dumps({
                    "type": "log", "level": "success",
                    "message": f"✅ Mapeamento aplicado: {len(df)} linhas"
                }, ensure_ascii=False), flush=True)

                # 4. Registro no DB (Sucesso)
                cursor.execute("""
                    INSERT INTO files (orig_path, stored_path, filename, hash, version, size, status)
                    VALUES (?, ?, ?, ?, ?, ?, 'processing')
                """, (str(file_path), stored_path, file_path.name, file_hash, new_version, file_size))
                
                file_id = cursor.lastrowid
                conn.commit()

            # 5. Processamento Delta
            print(json.dumps({
                "type": "log", "level": "info",
                "message": "🔄 Processando delta..."
            }, ensure_ascii=False), flush=True)
            
            n_added, n_changed = process_delta(df, file_id, new_version)
            
            with get_connection() as conn:
                conn.execute("UPDATE files SET status='imported', n_added=?, n_changed=? WHERE file_id=?", 
                             (n_added, n_changed, file_id))
            
            print(json.dumps({
                "title": "Importação concluída",
                "message": f"Sucesso! {n_added} novas, {n_changed} alteradas.",
                "actions": ["OK"],
                "data": {"file_id": file_id, "n_added": n_added, "n_changed": n_changed}
            }, ensure_ascii=False), flush=True)

        except Exception as e:
            import traceback
            print(json.dumps({
                "type": "error",
                "title": "Erro Interno",
                "message": str(e),
                "traceback": traceback.format_exc()
            }, ensure_ascii=False), flush=True)

    def notify_error(self, title, msg):
        print(json.dumps({
            "title": title, 
            "message": msg, 
            "actions": ["OK"]
        }, ensure_ascii=False), flush=True)

    def on_created(self, event):
        if not event.is_directory and event.src_path.endswith(('.csv', '.xlsx', '.xls')):
            self.process_entry(Path(event.src_path))
    
    def on_moved(self, event):
        if not event.is_directory and event.dest_path.endswith(('.csv', '.xlsx', '.xls')):
            self.process_entry(Path(event.dest_path))


def run_initial_scan(watch_dir: Path, handler: IngestionHandler):
    """
    Varredura que prepara o terreno antes do monitoramento começar.
    """
    valid_extensions = ('.csv', '.xlsx', '.xls')
    
    print(json.dumps({
        "type": "log", "level": "info",
        "message": f"🔍 Escaneando pasta: {watch_dir}"
    }, ensure_ascii=False), flush=True)
    
    # Lista arquivos e filtra
    files_found = []
    for file_path in watch_dir.iterdir():
        if (file_path.is_file() and 
            file_path.suffix.lower() in valid_extensions and 
            not file_path.name.startswith('~$')):
            files_found.append(file_path)
    
    if files_found:
        print(json.dumps({
            "type": "log", "level": "info",
            "message": f"📋 Encontrados {len(files_found)} arquivos para processar"
        }, ensure_ascii=False), flush=True)
        
        for file_path in files_found:
            try:
                handler.process_entry(file_path)
            except Exception as e:
                import traceback
                print(json.dumps({
                    "type": "error", 
                    "message": f"Erro na varredura inicial do arquivo {file_path.name}: {e}",
                    "traceback": traceback.format_exc()
                }, ensure_ascii=False), flush=True)
    else:
        print(json.dumps({
            "type": "log", "level": "info",
            "message": "📭 Nenhum arquivo encontrado na varredura inicial"
        }, ensure_ascii=False), flush=True)


def start_worker(path_str):
    folder_path = Path(path_str).resolve()
    if not folder_path.exists():
        print(json.dumps({"title": "Erro", "message": "Pasta não encontrada"}, ensure_ascii=False))
        return

    handler = IngestionHandler(folder_path)

    # Varredura inicial
    run_initial_scan(folder_path, handler)
    
    # Inicia monitoramento contínuo
    observer = Observer()
    observer.schedule(handler, str(folder_path), recursive=False)
    observer.start()
    
    print(json.dumps({
        "type": "status", 
        "message": "Monitoramento Iniciado"
    }, ensure_ascii=False), flush=True)
    
    try:
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        observer.stop()
        print(json.dumps({
            "type": "status",
            "message": "Monitoramento Encerrado"
        }, ensure_ascii=False), flush=True)
    observer.join()


if __name__ == "__main__":
    if len(sys.argv) > 1:
        start_worker(sys.argv[1])