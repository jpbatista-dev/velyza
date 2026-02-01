from pathlib import Path
from app_data.core.src.db import init_db

def setup():
    # Garante que a pasta de dados exista antes de tentar criar o DB
    db_path = Path("app_data/app.sqlite")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    
    print(f"🔧 Inicializando banco de dados em: {db_path}...")
    
    try:
        # Chama a lógica centralizada no src/db.py
        init_db("schema.sql")
        print("✅ Banco de dados e tabelas criados com sucesso!")
    except Exception as e:
        print(f"❌ Erro fatal na inicialização: {e}")

if __name__ == "__main__":
    setup()