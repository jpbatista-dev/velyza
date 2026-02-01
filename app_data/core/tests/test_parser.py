import pytest
import pandas as pd
from src.parser import parse_file

def test_parse_valid_csv(tmp_path):
    # Setup
    p = tmp_path / "vendas.csv"
    p.write_text("date,sku,quantity,revenue\n2023-01-01,SKU123,10,100.0", encoding='utf-8')
    
    df, err = parse_file(p)
    assert err is None
    assert len(df) == 1
    assert df.iloc[0]['sku'] == 'sku123' # lower check

def test_missing_column(tmp_path):
    p = tmp_path / "errado.csv"
    p.write_text("date,quantity,revenue", encoding='utf-8') # Faltou SKU
    
    df, err = parse_file(p)
    assert df is None
    assert "Coluna obrigatória ausente" in err['title']

def test_invalid_date(tmp_path):
    p = tmp_path / "dates.csv"
    p.write_text("date,sku,quantity,revenue\nDATA_RUIM,SKU1,1,10", encoding='utf-8')
    
    df, err = parse_file(p)
    assert df is None
    assert "Datas inválidas" in err['title']