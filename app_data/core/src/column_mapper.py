import json
import pandas as pd
import unicodedata
import hashlib
from typing import Dict, List, Optional, Tuple
from difflib import SequenceMatcher
import re
import unicodedata

# Mapeamentos conhecidos (multilíngue)
COLUMN_ALIASES = {
    "date": [
        "date", "data", "fecha", "dt", "dt_emissao", "data_emissao", 
        "data emissao", "dt emissão", "emission_date", "created_at",
        "data_pedido", "order_date", "data nota", "dt_nota"
    ],
    "sku": [
        "sku", "código", "codigo", "código (sku)", "codigo (sku)",
        "cod", "product_code", "item_code", "código produto",
        "codigo produto", "product_sku", "item_sku", "cod_produto"
    ],
    "quantity": [
        "quantity", "quantidade", "cantidad", "qtd", "qty", "qtde",
        "quantidade vendida", "qtd vendida", "units", "volume",
        "quantidade total", "total_quantity"
    ],
    "revenue": [
        "revenue", "valor", "valor total", "valor_total", "total",
        "receita", "faturamento", "sales", "amount", "total_amount",
        "vl_total", "vlr_total", "ingreso", "importe"
    ],
    "store_id": [
        "store_id", "loja", "store", "tienda", "filial", "branch",
        "id_loja", "store_name", "ponto_venda", "pdv",
        "pedido_canal", "canal_venda", "canal"
    ],
    "order_id": [
        "order_id", "id_pedido", "identificador pedido e-commerce", 
        "identificador_pedido", "identificador pedido ecommerce",
        "pedido", "numero_pedido", "n_pedido", "order_number",
        "nf", "numero_nota", "n_fiscal", "nota_fiscal", "invoice", 
        "invoice_number", "transacao", "transaction_id",
        "pedido_ecommerce", "identificador_pedido_ecommerce"
    ],
    "product_name": [
        "product_name", "produto", "product", "nome_produto", "descricao",
        "descricao_produto", "item_name", "description", "item_description"
    ]
}

def normalize_column_name(col: str) -> str:
    """
    Normalização determinística robusta.
    Remove acentos, espaços extras, caracteres especiais e lowercases.
    Ex: "Cód. Prod. (SKU)" -> "cod_prod_sku"
    """
    if col is None:
        return ''
    s = str(col).strip().lower()
    # Separa diacríticos (NFD) e remove
    s = unicodedata.normalize('NFD', s)
    s = re.sub(r'[\u0300-\u036f]', '', s)
    # Substitui tudo que não for letra/número por underscore
    s = re.sub(r'[^a-z0-9]+', '_', s)
    # Remove underscores repetidos e das pontas
    s = re.sub(r'_+', '_', s).strip('_')
    return s

def fuzzy_match_score(str1: str, str2: str) -> float:
    """Calcula similaridade entre duas strings (0.0 a 1.0)."""
    return SequenceMatcher(None, str1, str2).ratio()

def find_best_match(target: str, candidates: List[str], threshold: float = 0.7) -> Optional[str]:
    """
    Encontra a melhor correspondência fuzzy para a coluna target.
    Retorna None se nenhuma correspondência acima do threshold.
    """
    target_norm = normalize_column_name(target)
    
    best_match = None
    best_score = 0.0
    
    for candidate in candidates:
        candidate_norm = normalize_column_name(candidate)
        score = fuzzy_match_score(target_norm, candidate_norm)
        
        if score > best_score:
            best_score = score
            best_match = candidate
    
    return best_match if best_score >= threshold else None

def generate_signature_hash(headers: List[str], keep_order: bool = True) -> str:
    """
    Gera assinatura única (fingerprint) do arquivo de forma determinística.
    
    keep_order=True: Preserva a ordem das colunas (ideal para relatórios de ERP).
    keep_order=False: Ordena alfabeticamente (ignora mudanças de layout).
    """
    # 1. Normaliza cada cabeçalho usando a nossa função de limpeza
    normalized = [normalize_column_name(h) for h in headers]
    
    # 2. Decide se mantém a ordem original ou ordena
    if not keep_order:
        normalized = sorted(normalized)
    
    # 3. Cria a string base e gera o MD5
    signature = "|".join(normalized)
    return hashlib.md5(signature.encode('utf-8')).hexdigest()

def normalize_string(s: str) -> str:
    """Remove acentos, espaços extras e converte para minúsculo."""
    if not s: return ""
    # Remove acentos (Ex: 'Código' -> 'Codigo')
    s = str(s).strip().lower()
    s = unicodedata.normalize('NFD', s)
    s = "".join([c for c in s if unicodedata.category(c) != 'Mn'])
    return s

def map_columns_from_template(file_columns: List[str], template_mapping: Dict[str, str]) -> Dict[str, str]:
    """Cria um dicionário de renomeação (Ex: {'Data': 'date'}) garantindo o match."""
    final_mapping = {}
    
    # USA normalize_column_name ao invés de normalize_string
    file_cols_normalized = {normalize_column_name(c): c for c in file_columns}
    
    for excel_col_name, internal_key in template_mapping.items():
        norm_excel_name = normalize_column_name(excel_col_name)  # Mudança aqui também
        
        if norm_excel_name in file_cols_normalized:
            final_mapping[file_cols_normalized[norm_excel_name]] = internal_key
            
    return final_mapping

def apply_mapping(df: pd.DataFrame, mapping: Dict[str, str]) -> pd.DataFrame:
    """Aplica a renomeação de colunas no DataFrame."""
    # Apenas renomeia as colunas que realmente existem no DF
    return df.rename(columns=mapping)

def get_mapping_confidence(mapping: Dict[str, str], file_columns: List[str]) -> float:
    """Retorna a porcentagem de colunas obrigatórias mapeadas."""
    required = {"date", "sku", "quantity", "revenue"}
    found = set(mapping.values())
    matches = required.intersection(found)
    return (len(matches) / len(required)) * 100

def auto_map_columns(df_columns: List[str]) -> Tuple[Dict[str, str], List[str]]:
    mapping = {}
    df_norm_map = { normalize_column_name(c): c for c in df_columns }

    for required_field, aliases in COLUMN_ALIASES.items():
        found = False
        # 1) verificar aliases exatos
        for alias in aliases:
            alias_norm = normalize_column_name(alias)
            if alias_norm in df_norm_map:
                mapping[required_field] = df_norm_map[alias_norm]
                found = True
                break
        if found:
            continue

        # 2) fuzzy match entre aliases e colunas
        best = None
        best_score = 0.0
        for col in df_columns:
            col_norm = normalize_column_name(col)
            for alias in aliases:
                alias_norm = normalize_column_name(alias)
                score = fuzzy_match_score(col_norm, alias_norm)
                if score > best_score:
                    best_score = score
                    best = col
        if best_score >= 0.75 and best:
            mapping[required_field] = best

    required_fields = ["date", "sku", "quantity", "revenue"]
    missing = [f for f in required_fields if f not in mapping]
    return mapping, missing

def apply_mapping(df, mapping: Dict[str, str]):
    """
    Aplica o mapeamento ao DataFrame, renomeando colunas.
    
    Args:
        df: DataFrame com colunas já em lowercase
        mapping: Dict com formato {nome_original_template: campo_interno}
                 Ex: {'Data': 'date', 'Código (SKU)': 'sku'}
    
    Returns:
        DataFrame com colunas renomeadas
    """
    rename_dict = {}
    
    # Cria índice de colunas do DF normalizadas
    df_cols_normalized = {normalize_column_name(c): c for c in df.columns}
    
    for template_col, internal_field in mapping.items():
        template_col_normalized = normalize_column_name(template_col)
        
        if template_col_normalized in df_cols_normalized:
            actual_df_column = df_cols_normalized[template_col_normalized]
            rename_dict[actual_df_column] = internal_field
    
    return df.rename(columns=rename_dict)

# Exemplo de uso com Supabase
def fetch_template_from_supabase(signature_hash: str, supabase_client) -> Optional[Dict]:
    """
    Busca template no Supabase pelo hash.
    Retorna o template ou None se não encontrado.
    """
    try:
        response = supabase_client.table('templates')\
            .select('*')\
            .eq('signature_hash', signature_hash)\
            .eq('visibility', 'public')\
            .execute()
        
        if response.data and len(response.data) > 0:
            return response.data[0]
        return None
    except Exception as e:
        print(f"Erro ao buscar template: {e}")
        return None

def get_mapping_confidence(mapping: Dict[str, str], df_columns: List[str]) -> Dict[str, float]:
    """
    Retorna o nível de confiança de cada mapeamento (0.0 a 1.0).
    Útil para mostrar ao usuário quais mapeamentos são incertos.
    """
    confidence = {}
    
    for required_field, actual_col in mapping.items():
        aliases = COLUMN_ALIASES.get(required_field, [])
        actual_norm = normalize_column_name(actual_col)
        
        # Verifica se é match exato
        exact_match = any(normalize_column_name(alias) == actual_norm for alias in aliases)
        
        if exact_match:
            confidence[required_field] = 1.0
        else:
            # Calcula melhor score fuzzy
            scores = [fuzzy_match_score(actual_norm, normalize_column_name(alias)) for alias in aliases]
            confidence[required_field] = max(scores) if scores else 0.0
    
    return confidence