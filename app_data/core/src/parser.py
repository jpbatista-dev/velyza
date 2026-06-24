import pandas as pd
import json
import hashlib
import warnings
from pathlib import Path
from io import StringIO
from typing import Tuple, Dict, Any, List

# Importação relativa
try:
    from .column_mapper import (
        auto_map_columns, 
        apply_mapping, 
        generate_signature_hash,
        fetch_template_from_supabase
    )
    MAPPER_AVAILABLE = True
except ImportError:
    MAPPER_AVAILABLE = False

# Limpa logs
warnings.filterwarnings("ignore", category=UserWarning)
warnings.filterwarnings("ignore", category=FutureWarning)

# === DEFINIÇÃO DE PERFIS DE ARQUIVO ===
REQUIRED_SALES_COLS = ["date", "quantity", "revenue"]
# Para inventário, exigimos pelo menos SKU e o saldo disponível
REQUIRED_INVENTORY_COLS = ["sku", "stock_available"] 

def is_ole2_binary(file_path: Path) -> bool:
    """Detecta assinatura de binário Excel antigo."""
    try:
        with open(file_path, 'rb') as f:
            return f.read(8) == b'\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1'
    except:
        return False

def read_excel_with_calamine_direct(file_path: Path, header_row: int = 0) -> pd.DataFrame:
    """
    Usa a biblioteca python_calamine DIRETAMENTE, bypassando o Pandas.
    Isso resolve problemas de versão do Pandas ou incompatibilidade de engines.
    """
    try:
        from python_calamine import CalamineWorkbook
        
        # Carrega o workbook usando a lib Rust
        wb = CalamineWorkbook.from_path(str(file_path))
        
        # Pega a primeira planilha (padrão)
        if len(wb.sheet_names) > 0:
            # .to_python() retorna uma lista de listas: [['header1', 'header2'], [val1, val2]]
            rows = wb.get_sheet_by_index(0).to_python()
            
            if not rows:
                return None
                
            # Se o header_row não for 0, precisamos fatiar
            if header_row < len(rows):
                header = rows[header_row]
                data = rows[header_row + 1:]
                return pd.DataFrame(data, columns=header)
            else:
                return pd.DataFrame(rows)
                
    except ImportError:
        print(json.dumps({"type": "log", "level": "error", "message": "❌ Biblioteca 'python-calamine' não encontrada. Instale com: pip install python-calamine"}, ensure_ascii=False))
        return None
    except Exception as e:
        print(json.dumps({"type": "log", "level": "warn", "message": f"Falha no Calamine Direto: {e}"}, ensure_ascii=False))
        return None
    return None

def load_dataframe_robust(file_path: Path, header_row: int = 0) -> Tuple[pd.DataFrame, str]:
    """
    Estratégia Blindada: Calamine Direto -> Excel Engines -> HTML -> CSV
    """
    ext = file_path.suffix.lower()
    is_binary = is_ole2_binary(file_path)
    
    # 1. Prioridade Absoluta: Calamine (para .xls e .xlsx binários)
    if is_binary or ext in ['.xls', '.xlsx']:
        # Tenta método direto (mais confiável)
        df = read_excel_with_calamine_direct(file_path, header_row)
        if df is not None:
             return df, "✅ Lido via Calamine (Direct Rust Mode)"
             
        # Se falhar, tenta via Pandas (openpyxl) - Calamine via Pandas costuma falhar se o direto falhou
        try:
            df = pd.read_excel(file_path, header=header_row, engine='openpyxl')
            return df, "✅ Lido via OpenPyXL"
        except:
            pass
            
        # IMPORTANTE: Não tentamos xlrd aqui para evitar o erro "Workbook Corruption" no terminal.
        if is_binary:
            return None, "❌ Arquivo binário detectado e Calamine falhou. Verifique se o arquivo não está corrompido."

    # 2. Estratégia Falso XLS (HTML)
    content = ""
    try:
        with open(file_path, 'r', encoding='latin1') as f: content = f.read()
    except:
        try:
            with open(file_path, 'r', encoding='utf-8') as f: content = f.read()
        except: pass

    if "<table" in content.lower() or "<tr" in content.lower():
        try:
            dfs = pd.read_html(StringIO(content), header=header_row, flavor=['lxml', 'bs4'])
            if dfs: return max(dfs, key=lambda x: x.shape[1]), "✅ Lido via HTML Parser"
        except: pass

    # 3. Estratégia Texto/CSV
    if not is_binary:
        try:
            df = pd.read_csv(file_path, sep=None, engine='python', header=header_row, on_bad_lines='skip')
            if len(df.columns) > 1: return df, "✅ Lido via CSV Parser"
        except: pass

    return None, "Falha crítica: Nenhum método funcionou."

def find_header_row(file_path: Path) -> int:
    keywords = ['data', 'sku', 'produto', 'quantidade', 'valor', 'total', 'estoque', 'disponível', 'físico']
    try:
        # Usa o load robusto para pegar amostra
        df_head, _ = load_dataframe_robust(file_path, header_row=0)
        if df_head is None: return 0
        
        df_head = df_head.head(25)
        best_row = 0
        max_matches = 0
        
        for i, row in df_head.iterrows():
            row_str = " ".join([str(x).lower() for x in row.values if pd.notna(x)])
            matches = sum(1 for k in keywords if k in row_str)
            if matches > max_matches:
                max_matches = matches
                best_row = i
        if max_matches >= 2: return best_row
    except: pass
    return 0

def clean_numeric_brazil(value):
    if pd.isna(value) or value == "": return 0.0
    if isinstance(value, (int, float)): return float(value)
    s = str(value).strip().replace('R$', '').replace('US$', '').strip()
    try:
        if ',' in s and '.' in s:
            if s.rfind(',') > s.rfind('.'): s = s.replace('.', '').replace(',', '.')
            else: s = s.replace(',', '')
        elif ',' in s: s = s.replace(',', '.')
        return float(s)
    except: return 0.0

def generate_row_hash(row: pd.Series) -> str:
    """
    Hash polimórfico: serializa o dicionário da linha para garantir unicidade
    independente se é venda (com data) ou estoque (sem data).
    """
    # Converte a linha para dict, ordena chaves para consistência e faz hash
    row_dict = row.to_dict()
    # Remove campos internos voláteis se existirem
    for k in ['_source_row_index', 'key', 'extras_json']:
        row_dict.pop(k, None)
        
    content = json.dumps(row_dict, sort_keys=True, default=str)
    return hashlib.md5(content.encode()).hexdigest()

def generate_business_key(row):
    """
    Gera chave baseada no tipo de dado detectado na linha.
    """
    # SE TIVER DATA = VENDA
    if pd.notna(row.get('date')) and str(row.get('date')).strip() != '':
        d = str(row['date'])
        s = str(row.get('sku', '')).strip()
        st = str(row.get('store_id', 'default')).strip()
        
        oid = str(row.get('order_id', '')).replace('.0', '').replace('nan', '').strip()
        inv = str(row.get('invoice_number', '')).replace('.0', '').replace('nan', '').strip()
        
        primary_id = oid if oid else (inv if inv else f"row_{row.get('_source_row_index', 0)}")
        return f"{d}|{s}|{st}|{primary_id}"
    
    # SENÃO = ESTOQUE (Chave é apenas o SKU)
    else:
        sku = str(row.get('sku', '')).strip()
        if not sku:
            # Fallback se não tiver SKU no estoque (raro, mas possível)
            return f"STOCK|ROW_{row.get('_source_row_index', 0)}"
        return f"STOCK|{sku}"

def parse_file(file_path: Path, supabase_client=None) -> Tuple[pd.DataFrame, Dict[str, Any]]:
    # 1. Carga Inicial
    header_row = find_header_row(file_path)
    load_result = load_dataframe_robust(file_path, header_row=header_row)
    if load_result[0] is None: return None, {"title": "Erro", "message": load_result[1], "actions": []}
    
    df, success_msg = load_result
    print(json.dumps({"type": "log", "level": "info", "message": success_msg}, ensure_ascii=False))
    
    # 2. Mapeamento
    df.columns = [str(c).strip() for c in df.columns]
    sig_hash = generate_signature_hash(list(df.columns))
    
    if MAPPER_AVAILABLE and supabase_client:
        template = fetch_template_from_supabase(sig_hash, supabase_client)
        if template:
            print(json.dumps({"type": "log", "level": "info", "message": f"✅ Template: {template.get('name')}"}, ensure_ascii=False))
            mapping = template.get('mapping', {})
            if isinstance(mapping, str): mapping = json.loads(mapping)
            df = apply_mapping(df, mapping)
    
    # Auto-Map se não tiver template
    if MAPPER_AVAILABLE:
        auto_mapping, _ = auto_map_columns(list(df.columns))
        # Aplica o que achou (seja venda ou estoque)
        df = apply_mapping(df, {k: v for k, v in auto_mapping.items()})

    # 3. DETECÇÃO DE TIPO (Cérebro Sênior)
    # Verifica presença de colunas obrigatórias para decidir o fluxo
    has_sales_cols = all(c in df.columns for c in REQUIRED_SALES_COLS)
    has_inventory_cols = all(c in df.columns for c in REQUIRED_INVENTORY_COLS)
    
    file_type = "unknown"
    
    if has_sales_cols:
        file_type = "sales"
    elif has_inventory_cols:
        file_type = "inventory"
        print(json.dumps({"type": "log", "level": "info", "message": "📦 Modo Inventário Ativado"}, ensure_ascii=False))
    else:
        # Debug: mostra o que tem para ajudar o usuário
        return None, {
            "title": "Formato Desconhecido", 
            "message": f"Não detectei Vendas (falta {REQUIRED_SALES_COLS}) nem Estoque (falta {REQUIRED_INVENTORY_COLS}). Colunas: {list(df.columns)[:5]}", 
            "actions": ["Verificar Template"]
        }

    # 4. Processamento Específico
    if file_type == "sales":
        # Lógica de Vendas
        if 'sku' not in df.columns and 'product_name' not in df.columns:
            return None, {"title": "Erro", "message": "Vendas precisam de SKU ou Nome.", "actions": []}
            
        df['date'] = pd.to_datetime(df['date'], dayfirst=True, errors='coerce')
        df = df.dropna(subset=['date'])
        df['date'] = df['date'].dt.strftime('%Y-%m-%d')
        
        for col in ['quantity', 'revenue']:
            if col in df.columns: df[col] = df[col].apply(clean_numeric_brazil)
            
    elif file_type == "inventory":
        # Lógica de Estoque
        for col in ['stock_physical', 'stock_available', 'stock_reserved']:
            if col in df.columns: df[col] = df[col].apply(clean_numeric_brazil)
            else: df[col] = 0.0 # Se não tiver coluna, assume 0

    # 5. Tratamento Comum (Defaults e Limpeza)
    common_defaults = ['store_id', 'order_id', 'invoice_number', 'product_name', 'sku']
    for col in common_defaults:
        if col not in df.columns: df[col] = ''

    # Fallback SKU (se for venda sem sku, usa nome; se estoque sem sku, é erro crítico mas geramos temp)
    if 'sku' not in df.columns:
        df['sku'] = df['product_name'].apply(lambda x: hashlib.md5(str(x).encode()).hexdigest()[:10].upper())

    # Limpeza Strings
    for col in ['sku', 'order_id', 'invoice_number', 'product_name']:
        df[col] = df[col].astype(str).str.replace(r'\.0$', '', regex=True).str.strip().replace('nan', '')

    # 6. Chaves Finais
    df['_source_row_index'] = range(len(df))
    df['key'] = df.apply(generate_business_key, axis=1)
    df['row_hash'] = df.apply(generate_row_hash, axis=1)

    # 7. Extras
    # Define colunas "core" que não vão para o JSON
    core_cols = REQUIRED_SALES_COLS + REQUIRED_INVENTORY_COLS + common_defaults + \
                ['key', 'row_hash', '_source_row_index', 'stock_physical', 'stock_reserved']
    
    extra_cols = [c for c in df.columns if c not in core_cols]
    df['extras_json'] = df.apply(lambda row: json.dumps({c: str(row[c]) for c in extra_cols}, ensure_ascii=False), axis=1)

    # Debug
    debug_cols = ['date', 'sku', 'quantity', 'revenue'] if file_type == 'sales' else ['sku', 'stock_available', 'stock_reserved']
    print(json.dumps({"type": "log", "level": "debug", "message": f"🔬 DADOS ({file_type.upper()}):"}, ensure_ascii=False))
    print(df[[c for c in debug_cols if c in df.columns]].head(3).to_string(index=False))

    # Retorna DF e metadados com o tipo
    return df, {"file_type": file_type}