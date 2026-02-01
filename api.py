import sys
import json
from pathlib import Path
from app_data.core.src.worker import start_worker
from app_data.core.src.db import init_db

def main():
    """
    Ponto de Entrada do Sidecar Tauri.
    Este script serve como a ponte entre o Rust (Tauri) e o Core em Python.
    """
    if len(sys.argv) < 2:
        print(json.dumps({"type": "error", "message": "Argumentos insuficientes."}))
        return
    
    mode = sys.argv[1]

    # --- FASE 1: AUTO-REPARO DO DB ---
    # Sempre garantimos que o DB existe antes de iniciar o monitor
    try:
        db_file = Path("app_data/app.sqlite")
        if not db_file.exists():
            db_file.parent.mkdir(parents=True, exist_ok=True)
            init_db("schema.sql")
    except Exception as e:
        print(json.dumps({"type": "error", "message": f"Erro ao preparar DB: {e}"}))
        return

    # --- FASE 2: EXECUÇÃO ---
    if mode == "--watch":
        if len(sys.argv) < 3:
            print(json.dumps({"type": "error", "message": "Caminho da pasta não fornecido."}))
            return
        
        watch_path = sys.argv[2]
        
        # Avisa o Frontend que o monitoramento vai começar
        print(json.dumps({
            "type": "log", 
            "level": "info", 
            "message": f"Iniciando Core Engine em: {watch_path}"
        }), flush=True)

        # Chama o worker sênior (loop infinito do watchdog está aqui dentro)
        start_worker(watch_path)
        
    else:
        # Modo de processamento único (se necessário)
        from app_data.core.src.worker import IngestionHandler
        handler = IngestionHandler(Path(mode).parent)
        handler.process_entry(Path(mode))

if __name__ == "__main__":
    main()