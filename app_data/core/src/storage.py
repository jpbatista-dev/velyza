import shutil
import time
import os
import hashlib
import sys
from pathlib import Path

# Tenta importar blake3, fallback para sha256
try:
    from blake3 import blake3
except ImportError:
    # Apenas printa se não estiver rodando como executável para não sujar o log do Tauri
    if not getattr(sys, 'frozen', False):
        print("Aviso: blake3 não encontrado. Usando sha256.")
    blake3 = None

def get_raw_dir():
    """Garante que a pasta raw seja criada no diretório de trabalho ATUAL."""
    # Como o api.py já fez os.chdir() para a raiz, isso vai criar em velyza/app_data/raw
    raw = Path("app_data/raw")
    raw.mkdir(parents=True, exist_ok=True)
    return raw

def calculate_hash(file_path: Path) -> str:
    """Calcula hash do arquivo de forma eficiente (streaming)."""
    hasher = blake3() if blake3 else hashlib.sha256()
    
    with open(file_path, "rb") as f:
        while chunk := f.read(8192):
            hasher.update(chunk)
            
    return hasher.hexdigest()

def wait_for_stability(file_path: Path, checks=5, interval=2.0) -> bool:
    """Verifica se o arquivo parou de ser escrito."""
    last_size = -1
    for _ in range(checks):
        try:
            current_size = os.stat(file_path).st_size
            if current_size == last_size and current_size > 0:
                return True
            last_size = current_size
            time.sleep(interval)
        except OSError:
            return False
    return False

def atomic_move(source: Path, file_hash: str, version: int = 1) -> str:
    """
    Move o arquivo para a pasta RAW com nome padronizado.
    """
    raw_dir = get_raw_dir()
    extension = source.suffix.lower()
    new_filename = f"{file_hash}-v{version}{extension}"
    destination = raw_dir / new_filename
    
    # Se já existe (colisão teórica), incrementa timestamp
    if destination.exists():
        new_filename = f"{file_hash}-v{version}-{int(time.time())}{extension}"
        destination = raw_dir / new_filename

    shutil.move(str(source), str(destination))
    return str(destination)