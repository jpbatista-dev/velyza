import pandas as pd
import json
import hashlib
from datetime import datetime
from pathlib import Path
from typing import Tuple, Dict, Any, List, Optional

# Importa o mapeador de colunas
try:
    from .column_mapper import (
        auto_map_columns, 
        apply_mapping, 
        generate_signature_hash,
        map_columns_from_template,
        fetch_template_from_supabase,
        get_mapping_confidence
    )
    MAPPER_AVAILABLE = True
except ImportError:
    MAPPER_AVAILABLE = False
    print(json.dumps({
        "type": "log", "level": "warn",
        "message": "column_mapper não disponível. Usando validação estrita."
    }, ensure_ascii=False))

REQUIRED_COLS = ["date", "sku", "quantity", "revenue"]
OPTIONAL_COLS = ["store_id", "order_id", "product_name"] 

def generate_row_hash(row: pd.Series) -> str:
    """Gera hash único para o conteúdo da linha."""
    order_id = row.get('order_id', '')
    order_id_str = str(order_id) if pd.notna(order_id) else ''
    
    content = f"{row['date']}|{row['sku']}|{row.get('store_id', '')}|{order_id_str}|{row['quantity']}|{row['revenue']}"
    return hashlib.md5(content.encode()).hexdigest()

def generate_business_key(row: pd.Series) -> str:
    """
    Gera chave de negócio única para upsert.
    Formato: YYYY-MM-DD|sku|store_id|order_id
    
    Se order_id não existir, usa source_row_index como fallback.
    """
    date = row['date']
    sku = row['sku']
    store_id = row.get('store_id', 'default')
    
    # Tenta usar order_id se disponível
    order_id = row.get('order_id', None)
    
    if order_id and pd.notna(order_id) and str(order_id).strip():
        # Limpa o order_id (remove espaços e caracteres especiais)
        order_id_clean = str(order_id).strip().replace('|', '-')
        return f"{date}|{sku}|{store_id}|{order_id_clean}"
    else:
        # Fallback: usa o índice da linha no arquivo original
        row_index = row.get('_source_row_index', row.name)
        return f"{date}|{sku}|{store_id}|row_{row_index}"
    
def get_error_response(title: str, message: str, actions: List[str]) -> Dict[str, Any]:
    return {
        "title": title,
        "message": message,
        "actions": actions
    }

def parse_file(file_path: Path, supabase_client=None) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    """
    Lê CSV/XLSX e normaliza.
    Retorna: (DataFrame Processado, Erro/None)
    """
    ext = file_path.suffix.lower()
    
    try:
        if ext == '.csv':
            try:
                df = pd.read_csv(file_path, encoding='utf-8')
            except UnicodeDecodeError:
                df = pd.read_csv(file_path, encoding='latin1', sep=None, engine='python')

        elif ext in ['.xlsx', '.xls']:
            df = None
            
            # === ESTRATÉGIA DE LEITURA DE EXCEL ===
            # Tentamos múltiplas engines na ordem de robustez
            
            if ext == '.xlsx':
                # Para .xlsx, openpyxl é suficiente
                try:
                    df = pd.read_excel(file_path, engine='openpyxl')
                except Exception as e:
                    return None, get_error_response("Erro ao ler .xlsx", f"Falha ao processar arquivo Excel: {str(e)}", ["OK"])
            
            elif ext == '.xls':
                # Para .xls antigos, tentamos várias estratégias
                engines_to_try = [
                    ('xlrd', 'xlrd'),
                    ('calamine', 'python-calamine'),
                ]
                
                for engine_name, package_name in engines_to_try:
                    try:
                        print(json.dumps({
                            "type": "log", "level": "info",
                            "message": f"Tentando engine {engine_name}..."
                        }, ensure_ascii=False))
                        
                        df = pd.read_excel(file_path, engine=engine_name)
                        
                        print(json.dumps({
                            "type": "log", "level": "info",
                            "message": f"✅ Sucesso ao ler com {engine_name}"
                        }, ensure_ascii=False))
                        break
                    
                    except ImportError:
                        print(json.dumps({
                            "type": "log", "level": "debug",
                            "message": f"Engine {engine_name} não instalada (pip install {package_name})"
                        }, ensure_ascii=False))
                        continue
                    
                    except Exception as e:
                        error_msg = str(e).lower()
                        print(json.dumps({
                            "type": "log", "level": "debug",
                            "message": f"Engine {engine_name} falhou: {str(e)[:100]}"
                        }, ensure_ascii=False))
                        
                        # Se for erro de formato, não é Excel real
                        if "unsupported format" in error_msg or "workbook" in error_msg or "ole2" in error_msg:
                            continue
                        # Se for erro de corrupção, tenta próxima engine
                        elif "corruption" in error_msg or "not a valid" in error_msg:
                            continue
                        else:
                            # Erro desconhecido, tenta próxima engine
                            continue
                
                # Se nenhuma engine funcionou, tenta "falso XLS"
                if df is None:
                    print(json.dumps({
                        "type": "log", "level": "warn", 
                        "message": "Nenhuma engine Excel funcionou. Tentando como 'falso XLS' (HTML/CSV)..."
                    }, ensure_ascii=False))
                    
                    encodings_to_try = ['utf-8', 'latin1', 'cp1252', 'iso-8859-1']
                    last_error = None
                    
                    # TENTATIVA: Ler como HTML Table
                    for enc in encodings_to_try:
                        try:
                            from io import StringIO
                            with open(file_path, 'r', encoding=enc) as f:
                                html_content = f.read()
                            
                            dfs = pd.read_html(StringIO(html_content))
                            
                            if dfs and len(dfs) > 0:
                                df = dfs[0]
                                print(json.dumps({
                                    "type": "log", "level": "info", 
                                    "message": f"Sucesso ao ler HTML com encoding: {enc}"
                                }, ensure_ascii=False))
                                break
                        
                        except (UnicodeDecodeError, ValueError, Exception) as read_error:
                            last_error = read_error
                            continue
                    
                    # TENTATIVA: Ler como CSV/TSV
                    if df is None:
                        print(json.dumps({
                            "type": "log", "level": "warn", 
                            "message": "HTML falhou. Tentando como CSV/TSV..."
                        }, ensure_ascii=False))
                        
                        encodings_to_try_csv = ['utf-8', 'latin1', 'cp1252', 'iso-8859-1', 'utf-16', 'utf-16-le', 'utf-16-be']
                        
                        for enc in encodings_to_try_csv:
                            for sep in ['\t', ';', ',']:
                                try:
                                    test_df = pd.read_csv(file_path, sep=sep, encoding=enc, on_bad_lines='skip', nrows=5)
                                    
                                    if test_df is not None and len(test_df.columns) > 1:
                                        first_col = str(test_df.columns[0])
                                        
                                        # Valida se não tem gibberish
                                        if len(first_col) > 0 and not any(ord(c) > 127 and ord(c) < 160 for c in first_col[:50]):
                                            df = pd.read_csv(file_path, sep=sep, encoding=enc, on_bad_lines='skip')
                                            
                                            print(json.dumps({
                                                "type": "log", "level": "info", 
                                                "message": f"Sucesso ao ler como CSV com sep='{sep}' e encoding: {enc}"
                                            }, ensure_ascii=False))
                                            break
                                
                                except Exception as csv_error:
                                    last_error = csv_error
                                    continue
                            
                            if df is not None and len(df.columns) > 1:
                                break
                    
                    if df is None:
                        return None, get_error_response(
                            "Erro ao ler arquivo", 
                            f"Não foi possível ler o arquivo .xls com nenhum método. Verifique se o arquivo não está corrompido.",
                            ["OK", "Ver logs"]
                        )
        else:
            return None, get_error_response("Formato inválido", f"Extensão {ext} não suportada.", ["OK"])

    except Exception as e:
        return None, get_error_response("Erro ao importar", f"Falha crítica na leitura: {str(e)}", ["OK", "Abrir logs"])

    # 1. Primeiro: Captura os headers puros (sem mexer em nada)
    raw_headers = list(df.columns)

    # 2. Segundo: Normaliza para o Pandas trabalhar (o que já existia)
    df.columns = [str(c).strip().lower() for c in df.columns]
    
    # 3. Terceiro: Segue o baile com o mapeador usando o raw_headers
    if MAPPER_AVAILABLE:
        sig_hash = generate_signature_hash(raw_headers, keep_order=True)
    
    # === DEBUG: Log das colunas detectadas ===
    print(json.dumps({
        "type": "log", "level": "debug",
        "message": f"Colunas detectadas ({len(df.columns)}): {df.columns.tolist()[:10]}"  # Mostra só as 10 primeiras
    }, ensure_ascii=False))
    
    # === SISTEMA DE MAPEAMENTO INTELIGENTE ===
    original_file_columns = df.columns.tolist()
    
    if MAPPER_AVAILABLE:
        # Busca template usando o sig_hash gerado lá em cima (com cabeçalhos puros)
        template = None
        if supabase_client:
            template = fetch_template_from_supabase(sig_hash, supabase_client)
            
            if template:
                print(json.dumps({"type": "log", "level": "info", "message": f"✅ Template: {template['name']}"}, ensure_ascii=False))

                raw_mapping = template.get('mapping', {})
                template_mapping = json.loads(raw_mapping) if isinstance(raw_mapping, str) else raw_mapping

                # Aplica o mapeamento (agora funciona corretamente)
                df = apply_mapping(df, template_mapping)

                from .column_mapper import COLUMN_ALIASES

                print(json.dumps({
                    "type": "log", 
                    "level": "debug", 
                    "message": "🔄 Rodando Padronização Canônica..."
                    }, ensure_ascii=False))
                
                cols_to_rename = {}
                existing_cols = set(df.columns) # Cache para performance

                for canonical_name, aliases in COLUMN_ALIASES.items():
                    # Se a coluna oficial já existe, pula
                    if canonical_name in existing_cols:
                        continue
                    
                    # Se não existe, procura se algum apelido está presente no DataFrame
                    for alias in aliases:
                        if alias in existing_cols:
                            # ACHOU! Ex: achou 'numero_nota', vai virar 'order_id'
                            cols_to_rename[alias] = canonical_name
                            print(json.dumps({
                                "type": "log", "level": "debug", 
                                "message": f"✨ Padronizando: '{alias}' -> '{canonical_name}'"
                            }, ensure_ascii=False))
                            break # Para de procurar aliases para este campo
                
                if cols_to_rename:
                    df = df.rename(columns=cols_to_rename)

    # === LIMPEZA E VALIDAÇÃO ===
    # 1. Valida colunas obrigatórias
    missing = [col for col in REQUIRED_COLS if col not in df.columns]
    if missing:
        return None, get_error_response("Erro de Mapeamento", f"Faltam colunas: {', '.join(missing)}", ["Mapear"])

    # 2. Garante que colunas opcionais existam com valores padrão
    optional_defaults = {
        'store_id': 'default',
        'order_id': None,  # Será tratado na geração da key
        'product_name': 'Unknown Product'
    }
    
    for col, default_value in optional_defaults.items():
        if col not in df.columns:
            df[col] = default_value
            if col == 'order_id':
                print(json.dumps({
                    "type": "log", 
                    "level": "warn", 
                    "message": f"⚠️ Coluna '{col}' ausente. Chaves usarão índice da linha como fallback."
                }, ensure_ascii=False))
            else:
                print(json.dumps({
                    "type": "log", 
                    "level": "debug", 
                    "message": f"⚠️ Coluna '{col}' ausente. Usando valor padrão: '{default_value}'"
                }, ensure_ascii=False))

    # 3. Limpeza de tipos (Data e Números)
    # Lista de formatos para tentar (do mais específico ao mais genérico)
    date_formats_to_try = [
    '%d/%m/%Y',      # 01/09/2025 (brasileiro)
    '%Y-%m-%d',      # 2025-09-01 (ISO)
    '%d-%m-%Y',      # 01-09-2025
    '%d/%m/%y',      # 01/09/25
    ]

    date_converted = False
    for fmt in date_formats_to_try:
        try:
            df['date'] = pd.to_datetime(df['date'], format=fmt, errors='coerce')
            invalid = df['date'].isna().sum()

            # Se conseguiu converter mais de 90% das datas, aceita
            if invalid < len(df) * 0.1:
                print(json.dumps({
                    "type": "log", 
                    "level": "info",
                    "message": f"✅ Datas convertidas usando formato: {fmt}"
                }, ensure_ascii=False))
                date_converted = True
                break
        except Exception as e:
            continue

    # Se nenhum formato específico funcionou, tenta detecção automática
    if not date_converted:
        print(json.dumps({
            "type": "log", 
            "level": "warn",
            "message": "⚠️ Formatos padrão falharam. Usando detecção automática (dayfirst=True)..."
        }, ensure_ascii=False))

        df['date'] = pd.to_datetime(df['date'], dayfirst=True, errors='coerce')

    # Remove linhas com datas inválidas
    invalid_dates = df['date'].isna().sum()
    if invalid_dates > 0:
        print(json.dumps({
            "type": "log", 
            "level": "warn",
            "message": f"⚠️ Removendo {invalid_dates} linhas com datas inválidas"
        }, ensure_ascii=False))
        df = df.dropna(subset=['date'])

    # Validação: verifica se sobrou dados
    if len(df) == 0:
        return None, get_error_response(
            "Erro de Dados", 
            "Nenhuma linha válida após limpeza de datas. Verifique o formato das datas no arquivo.",
            ["OK"]
        )

    # Converte para string formato ISO de forma segura
    try:
        df['date'] = df['date'].dt.strftime('%Y-%m-%d')
    except AttributeError:
        # Fallback se .dt não funcionar
        df['date'] = df['date'].apply(lambda x: x.strftime('%Y-%m-%d') if pd.notna(x) else None)
        df = df.dropna(subset=['date'])

    for col in ['quantity', 'revenue']:
        if col in df.columns:
            # Converte para string -> remove pontos e R$ -> troca vírgula por ponto -> float
            df[col] = df[col].astype(str).str.replace(r'[R$\.\s]', '', regex=True).str.replace(',', '.').astype(float)

    # === [NOVO] LIMPEZA NUMÉRICA (BRAZILIAN STYLE) ===
    # Esta função remove pontos de milhar e troca vírgula por ponto
    def clean_numeric(value):
        if pd.isna(value) or value == "":
            return 0.0
        try:
            if isinstance(value, str):
                # Remove R$, remove pontos de milhar, troca vírgula decimal por ponto
                value = value.replace('R$', '').replace('.', '').replace(',', '.').strip()
            return float(value)
        except:
            return 0.0

    print(json.dumps({
        "type": "log", "level": "info",
        "message": "Limpando valores numéricos (Quantidade e Receita)..."
    }, ensure_ascii=False))

    # Aplicamos a limpeza nas colunas principais
    if 'quantity' in df.columns:
        df['quantity'] = df['quantity'].apply(clean_numeric)
    
    if 'revenue' in df.columns:
        df['revenue'] = df['revenue'].apply(clean_numeric)

    # === GERAÇÃO DE HASHES E CHAVES ===
    # Adiciona índice da linha fonte para uso na chave (fallback)
    df['_source_row_index'] = range(len(df))

    # Agora que os dados estão limpos, os hashes serão consistentes
    df['row_hash'] = df.apply(generate_row_hash, axis=1)
    df['key'] = df.apply(generate_business_key, axis=1)
    
    # Serialização de Extras (colunas que não são obrigatórias)
    core_cols = REQUIRED_COLS + ['store_id', 'order_id', 'product_name', 'row_hash', 'key', '_source_row_index']
    extra_cols = [c for c in df.columns if c not in core_cols]
    
    def serialize_extras(row):
        # Garante que campos extras também sejam convertidos para string de forma segura
        return json.dumps({c: str(row[c]) for c in extra_cols}, ensure_ascii=False)
        
    df['extras_json'] = df.apply(serialize_extras, axis=1)

    # === [DEBUG SENIOR] INSPEÇÃO FINAL ===
    print(json.dumps({
        "type": "log", "level": "debug",
        "message": "🔬 RAIO-X DOS DADOS PROCESSADOS (Primeiras 3 linhas):"
    }, ensure_ascii=False))
    
    # Seleciona apenas as colunas vitais para visualização limpa
    cols_to_show = ['date', 'sku', 'quantity', 'revenue', 'store_id', 'order_id', 'product_name', 'key']
    cols_present = [c for c in cols_to_show if c in df.columns]
    
    # Imprime como tabela formatada no terminal
    print(df[cols_present].head(3).to_markdown(index=False)) 
    
    print(json.dumps({
        "type": "log", "level": "debug",
        "message": f"📊 Totais verificados: Qtd={df['quantity'].sum():.2f} | Receita={df['revenue'].sum():.2f}"
    }, ensure_ascii=False))
    # =====================================

    return df, None