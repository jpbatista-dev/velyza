import sys
import json
import contextlib
import os
from pathlib import Path

# Adiciona o caminho para encontrar os módulos internos
sys.path.append(str(Path(__file__).parent))

# --- SILENCIADOR ---
@contextlib.contextmanager
def silence_stdout():
    old_target = sys.stdout
    try:
        sys.stdout = sys.stderr
        yield
    finally:
        sys.stdout = old_target

# Imports protegidos
with silence_stdout():
    try:
        # Importa do db.py que acabamos de atualizar
        from app_data.core.src.db import init_db 
        from app_data.core.src.worker import start_worker
        from app_data.core.src.analytics import AnalyticsEngine
        ANALYTICS_AVAILABLE = True
    except ImportError as e:
        ANALYTICS_AVAILABLE = False
        INIT_ERROR = str(e)

def get_project_root():
    """Força a raiz do projeto."""
    if getattr(sys, 'frozen', False):
        exe_path = Path(sys.executable).parent
        path_str = str(exe_path)
        if "target/debug" in path_str or "target\\debug" in path_str:
            return exe_path.parents[2]
        return exe_path
    else:
        return Path(__file__).parent

def main():
    # 1. Trava o diretório de trabalho na raiz
    root_dir = get_project_root()
    try:
        os.chdir(root_dir)
    except: pass # Se falhar, segue a vida

    if len(sys.argv) < 2:
        print(json.dumps({"type": "error", "message": "Argumentos insuficientes."}))
        return
    
    mode = sys.argv[1]

    # 2. Inicializa o Banco (Cria tabelas se faltarem)
    try:
        with silence_stdout():
            init_db() # Agora usa o Schema embutido no db.py
    except Exception as e:
        print(json.dumps({"type": "error", "message": f"Erro Init DB: {e}"}))
        return

    # 3. Execução
    if mode == "--watch":
        if len(sys.argv) < 3:
            print(json.dumps({"type": "error", "message": "Path ausente."}))
            return
        
        watch_path = sys.argv[2]
        
        print(json.dumps({
            "type": "log", 
            "level": "info", 
            "message": f"Core Iniciado. Raiz: {root_dir}"
        }), flush=True)

        try:
            start_worker(watch_path)
        except Exception as e:
            print(json.dumps({
                "type": "error", 
                "message": f"Worker Crash: {str(e)}",
                "details": "O processo falhou."
            }), flush=True)

    elif mode == "--analytics":
        if not ANALYTICS_AVAILABLE:
            print(json.dumps({"error": "Analytics indisponível."}))
            return
        
        try:
            with silence_stdout():
                engine = AnalyticsEngine()
                report = engine.run_dashboard_analytics()
            print(json.dumps(report, ensure_ascii=False))
        except Exception as e:
            print(json.dumps({"error": str(e), "details": "Erro no Analytics"}))
        
    else:
        # Modo Single File
        try:
            from app_data.core.src.worker import IngestionHandler
            with silence_stdout():
                handler = IngestionHandler(Path(mode).parent)
                handler.process_entry(Path(mode))
        except Exception as e:
             print(json.dumps({"type": "error", "message": f"Erro Single File: {e}"}))

if __name__ == "__main__":
    main()