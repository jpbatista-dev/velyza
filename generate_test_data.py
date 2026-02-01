import pandas as pd

# Dados fictícios simulando uma planilha de vendas real (bagunçada)
data = {
    "Item de Venda": ["Notebook Dell", "Mouse Gamer", "Teclado Mecânico", "Monitor 24'"],
    "SKU_ID": ["DELL-123", "MOU-99", "TEC-55", "MON-88"],
    "Canal": ["Mercado Livre", "Amazon", "Site Próprio", "Mercado Livre"],
    "Vlr Unitario": [4500.00, 150.00, 350.00, 1200.00],
    "Qtd": [1, 2, 1, 5],
    "Data da Compra": ["2026-01-10", "2026-01-11", "2026-01-12", "2026-01-13"]
}

df = pd.DataFrame(data)

# Salva no caminho que você definiu no App.vue
file_path = "/home/midasau/Documents/vendas_janeiro.xlsx"
df.to_excel(file_path, index=False)

print(f"✅ Arquivo de teste gerado em: {file_path}")