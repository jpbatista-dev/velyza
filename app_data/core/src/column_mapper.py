import json
import pandas as pd
import unicodedata
import hashlib
from typing import Dict, List, Optional, Tuple
from difflib import SequenceMatcher
import re

# === CONFIGURAÇÃO DE ALIASES (VOCABULÁRIO DO SISTEMA) ===
COLUMN_ALIASES = {
    # --- VENDAS ---
    "date": [
        "date", "data", "fecha", "dt", "dt_emissao", "data_emissao", 
        "data emissao", "dt emissão", "emission_date", "created_at",
        "data_pedido", "order_date", "data nota", "dt_nota"
    ],
    "sku": [
        "sku", "código (sku)", "codigo (sku)", "cod sku",
        "product_sku", "item_sku", "cod_produto", "part_number"
    ],
    "quantity": [
        "quantity", "quantidade", "cantidad", "qtd", "qty", "qtde",
        "units", "volume", "quantidade total"
    ],
    "revenue": [
        "revenue", "valor total", "valor_total", "total",
        "receita", "faturamento", "sales", "amount",
        "vl_total", "vlr_total", "valor_liquido"
    ],
    "store_id": [
        "store_id", "loja", "store", "filial", "branch",
        "pedido canal venda", "canal_venda", "canal", "marketplace"
    ],
    "order_id": [
        "order_id", "identificador pedido e-commerce", "id_pedido",
        "identificador_pedido", "numero_pedido", "n_pedido",
        "invoice", "transaction_id"
    ],
    "invoice_number": [
        "invoice_number", "nf", "n_fiscal", "nota_fiscal", 
        "numero_nota", "numero_nf", "danfe"
    ],
    "product_name": [
        "product_name", "produto", "product", "nome_produto", 
        "descricao", "descricao_produto", "description"
    ],
    
    # --- ESTOQUE (NOVOS) ---
    "stock_physical": [
        "stock_physical", "estoque fisico", "estoque físico",
        "saldo fisico", "physical_stock", "fisico", "qtd_estoque"
    ],
    "stock_reserved": [
        "stock_reserved", "estoque reservado", "reservado",
        "reserved", "pedidos em aberto", "bloqueado", "reservas"
    ],
    "stock_available": [
        "stock_available", "estoque disponivel", "estoque disponível",
        "disponivel", "saldo disponivel", "available", "virtual"
    ]
}

def normalize_column_name(col: str) -> str:
    """Normalização para comparação de chaves."""
    if col is None:
        return ''
    s = str(col).strip().lower()
    s = unicodedata.normalize('NFD', s)
    s = re.sub(r'[\u0300-\u036f]', '', s)
    s = re.sub(r'[^a-z0-9]', '_', s) # Mantém apenas alfanumérico e vira underscore
    s = re.sub(r'_+', '_', s).strip('_')
    return s

def fuzzy_match_score(str1: str, str2: str) -> float:
    return SequenceMatcher(None, str1, str2).ratio()

def generate_signature_hash(headers: List[str], keep_order: bool = True) -> str:
    normalized = [normalize_column_name(h) for h in headers]
    if not keep_order:
        normalized = sorted(normalized)
    signature = "|".join(normalized)
    return hashlib.md5(signature.encode('utf-8')).hexdigest()

def apply_mapping(df: pd.DataFrame, mapping: Dict[str, str]) -> pd.DataFrame:
    """
    Aplica o mapeamento ao DataFrame.
    """
    rename_dict = {}
    
    # Cria mapa reverso das colunas atuais do DF normalizadas -> nome real
    df_cols_map = {normalize_column_name(c): c for c in df.columns}
    
    for template_col, internal_field in mapping.items():
        template_norm = normalize_column_name(template_col)
        
        # Tenta match exato primeiro
        if template_col in df.columns:
             rename_dict[template_col] = internal_field
        # Tenta match normalizado
        elif template_norm in df_cols_map:
            real_col_name = df_cols_map[template_norm]
            rename_dict[real_col_name] = internal_field
            
    return df.rename(columns=rename_dict)

def auto_map_columns(df_columns: List[str]) -> Tuple[Dict[str, str], List[str]]:
    """Tenta adivinhar as colunas baseado nos aliases."""
    mapping = {}
    used_columns = set()
    
    df_norm_map = {normalize_column_name(c): c for c in df_columns}

    # Ordem de prioridade importa! Primeiro tentamos achar as chaves principais
    priority_order = [
        # Chaves
        "sku", "order_id", "invoice_number", 
        # Vendas
        "date", "revenue", "quantity", 
        # Estoque
        "stock_available", "stock_physical", "stock_reserved",
        # Descritivos
        "product_name", "store_id"
    ]

    for required_field in priority_order:
        aliases = COLUMN_ALIASES.get(required_field, [])
        best_col = None
        best_score = 0.0

        # 1. Match Exato (Normalizado)
        for alias in aliases:
            alias_norm = normalize_column_name(alias)
            if alias_norm in df_norm_map:
                real_col = df_norm_map[alias_norm]
                if real_col not in used_columns:
                    best_col = real_col
                    best_score = 1.0
                    break
        
        # 2. Match Fuzzy (se não achou exato)
        if not best_col:
            for col in df_columns:
                if col in used_columns: continue
                col_norm = normalize_column_name(col)
                
                for alias in aliases:
                    alias_norm = normalize_column_name(alias)
                    score = fuzzy_match_score(col_norm, alias_norm)
                    if score > best_score:
                        best_score = score
                        best_col = col

        # Limiar de aceitação
        if best_col and best_score >= 0.85:
            mapping[best_col] = required_field
            used_columns.add(best_col)

    # Nota: Não retornamos mais "missing" baseado em uma lista fixa, 
    # pois agora o arquivo pode ser de Venda OU Estoque.
    # O parser.py fará a validação do que falta.
    missing = [] 
    
    # Inverte o dict para o formato {NomeOriginal: slug}
    # O código que chama espera {Origem: Destino}
    return mapping, missing

def fetch_template_from_supabase(signature_hash: str, supabase_client) -> Optional[Dict]:
    if not supabase_client: return None
    try:
        response = supabase_client.table('templates')\
            .select('*')\
            .eq('signature_hash', signature_hash)\
            .execute()
        return response.data[0] if response.data else None
    except Exception:
        return None