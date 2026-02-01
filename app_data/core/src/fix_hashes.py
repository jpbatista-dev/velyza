import pandas as pd
import sys
import os
import json
from io import StringIO

# Configuração de caminhos para importar o column_mapper
current_dir = os.path.dirname(os.path.abspath(__file__))
sys.path.append(current_dir)

try:
    from column_mapper import generate_signature_hash
except ImportError:
    # Tenta subir um nível se não achar
    sys.path.append(os.path.dirname(current_dir))
    from column_mapper import generate_signature_hash

def descobrir_hash(caminho_arquivo):
    print(f"\n🔍 Iniciando análise de: {caminho_arquivo}")
    
    if not os.path.exists(caminho_arquivo):
        print(f"❌ ERRO: O arquivo '{caminho_arquivo}' não foi encontrado.")
        return

    df = None
    
    # === TENTATIVA 1: EXCEL COM CALAMINE (A Recomendada pelo Sênior) ===
    print("--- 1. Tentando engine 'calamine' (Alta Performance)...")
    try:
        df = pd.read_excel(caminho_arquivo, engine='calamine')
        print("✅ Sucesso com Calamine!")
    except ImportError:
        print("⚠️ Biblioteca 'python-calamine' não instalada (pip install python-calamine).")
    except Exception as e:
        print(f"⚠️ Calamine falhou: {str(e)[:100]}")

    # === TENTATIVA 2: EXCEL COM XLRD (Padrão Antigo) ===
    if df is None:
        print("--- 2. Tentando engine 'xlrd'...")
        try:
            df = pd.read_excel(caminho_arquivo, engine='xlrd')
            print("✅ Sucesso com xlrd!")
        except Exception as e:
            print(f"⚠️ xlrd falhou: {str(e)[:100]}")

    # === TENTATIVA 3: EXCEL COM OPENPYXL (Para .xlsx) ===
    if df is None:
        print("--- 3. Tentando engine 'openpyxl'...")
        try:
            df = pd.read_excel(caminho_arquivo, engine='openpyxl')
            print("✅ Sucesso com openpyxl!")
        except Exception as e:
            print(f"⚠️ openpyxl falhou: {str(e)[:100]}")

    # === TENTATIVA 4: HTML (Falso XLS) ===
    if df is None:
        print("--- 4. Tentando ler como HTML (Modo Compatibilidade)...")
        encodings = ['latin1', 'utf-8', 'cp1252']
        for enc in encodings:
            try:
                with open(caminho_arquivo, 'r', encoding=enc) as f:
                    conteudo = f.read()
                dfs = pd.read_html(StringIO(conteudo))
                if dfs:
                    df = dfs[0]
                    print(f"✅ Sucesso como HTML usando encoding: {enc}")
                    break
            except Exception:
                continue

    # === TENTATIVA 5: CSV ===
    if df is None:
        print("--- 5. Tentando ler como CSV...")
        try:
            df = pd.read_csv(caminho_arquivo, sep=None, engine='python', on_bad_lines='skip')
            print("✅ Sucesso como CSV.")
        except Exception:
            pass

    # === RESULTADO FINAL ===
    if df is not None and not df.empty:
        # Limpeza básica igual ao parser principal
        # Pega as colunas, converte para string e remove espaços
        raw_headers = list(df.columns)
        
        # Filtra colunas "Unnamed" (lixo do Excel)
        clean_headers = [h for h in raw_headers if "Unnamed" not in str(h)]
        
        print(f"\n📋 Colunas detectadas ({len(clean_headers)}):")
        print(clean_headers)
        
        # Gera o Hash determinístico
        meu_hash = generate_signature_hash(clean_headers, keep_order=True)
        
        print("\n" + "🚀" * 40)
        print(f"SUCESSO! COPIE O HASH ABAIXO PARA O SUPABASE:")
        print(f"{meu_hash}")
        print("🚀" * 40 + "\n")
    else:
        print("\n❌ FALHA TOTAL: Não foi possível ler o arquivo com nenhuma engine.")
        print("Dica: Verifique se 'pip install python-calamine' foi executado.")

if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("❌ Faltou o arquivo! Use: python app_data/core/src/fix_hashes.py <caminho_do_arquivo>")
    else:
        descobrir_hash(sys.argv[1])