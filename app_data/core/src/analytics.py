import sqlite3
import pandas as pd
import numpy as np
from datetime import datetime, timedelta
from typing import Dict, List, Any
import locale

# Tenta configurar locale para PT-BR
try:
    locale.setlocale(locale.LC_TIME, 'pt_BR.UTF-8')
except:
    try:
        locale.setlocale(locale.LC_TIME, 'pt_BR')
    except:
        pass 

from .db import get_connection

class AnalyticsEngine:
    def __init__(self):
        self.conn_ctx = get_connection()

    def _get_dataframes(self):
        with self.conn_ctx as conn:
            # 120 dias de histórico para projeção precisa
            query_sales = """
                SELECT date, sku, product_name, quantity, revenue 
                FROM canonical_sales 
                WHERE date >= date('now', '-120 days')
            """
            df_sales = pd.read_sql_query(query_sales, conn)
            
            query_inv = "SELECT sku, stock_available FROM inventory_snapshot"
            try:
                df_inv = pd.read_sql_query(query_inv, conn)
            except:
                df_inv = pd.DataFrame(columns=['sku', 'stock_available'])
        
        if not df_sales.empty:
            df_sales['date'] = pd.to_datetime(df_sales['date'])
            df_sales['revenue'] = pd.to_numeric(df_sales['revenue'], errors='coerce').fillna(0)
            df_sales['quantity'] = pd.to_numeric(df_sales['quantity'], errors='coerce').fillna(0)
            
        return df_sales, df_inv

    def run_dashboard_analytics(self) -> Dict[str, Any]:
        df_sales, df_inv = self._get_dataframes()
        
        if df_sales.empty:
            return {"error": "Sem dados de vendas suficientes."}

        # 1. Preço Médio e Curva ABC
        grouped = df_sales.groupby('sku').agg({'revenue': 'sum', 'quantity': 'sum'})
        avg_prices = grouped['revenue'] / grouped['quantity'].replace(0, 1)
        
        sku_revenue = df_sales.groupby('sku')['revenue'].sum().sort_values(ascending=False)
        total_revenue = sku_revenue.sum()
        cumulative = sku_revenue.cumsum() / total_revenue
        
        abc_map = {}
        for sku, val in cumulative.items():
            if val <= 0.8: abc_map[sku] = 'A'
            elif val <= 0.95: abc_map[sku] = 'B'
            else: abc_map[sku] = 'C'

        # Executa os sub-módulos
        return {
            "sales_forecast": self._forecast_sales(df_sales),
            "stockout_alerts": self._predict_stockouts(df_sales, df_inv, abc_map),
            "obsolete_inventory": self._analyze_obsolete(df_sales, df_inv, avg_prices),
            "expedition_forecast": self._predict_expedition(df_sales),
            "metadata": {"generated_at": datetime.now().isoformat()}
        }

    def _forecast_sales(self, df: pd.DataFrame) -> Dict:
        daily_sales = df.groupby('date')['revenue'].sum().reset_index()
        daily_sales = daily_sales.set_index('date').asfreq('D').fillna(0)
        
        x = np.arange(len(daily_sales))
        y = daily_sales['revenue'].values
        
        slope, intercept = 0, 0
        if len(x) > 1:
            slope, intercept = np.polyfit(x, y, 1)
        elif len(y) > 0:
            intercept = y[0]

        if slope > 0.5: trend_str = "Alta"
        elif slope < -0.5: trend_str = "Baixa"
        else: trend_str = "Estável"

        # Gera array de 30 dias futuros
        future_rev = []
        last_x = x[-1] if len(x) > 0 else 0
        recent_avg = daily_sales['revenue'].tail(7).mean() if not daily_sales.empty else 0
        
        for i in range(1, 31):
            next_x = last_x + i
            trend_val = max(0, slope * next_x + intercept)
            # Ponderação: 60% Tendência matemática, 40% Média recente
            val = (trend_val * 0.6) + (recent_avg * 0.4)
            future_rev.append(val)

        return {
            "daily_projections": [round(float(x), 2) for x in future_rev],
            "trend": trend_str
        }

    def _predict_stockouts(self, df_sales: pd.DataFrame, df_inv: pd.DataFrame, abc_map: Dict) -> List[Dict]:
        if df_inv.empty: return []

        stats = df_sales.groupby('sku').agg({
            'quantity': 'sum',
            'date': lambda x: (x.max() - x.min()).days + 1,
            'product_name': 'first'
        })
        
        stats['ads'] = stats['quantity'] / stats['date'].clip(lower=1) 
        stats = stats[stats['ads'] > 0.1] 

        merged = df_inv.merge(stats, on='sku', how='inner')
        alerts = []
        today = datetime.now()
        
        # MUDANÇA: Aumentei o range para 65 dias para suportar o filtro de 60 dias no front
        threshold_days = 65 
        
        for _, row in merged.iterrows():
            sku = row['sku']
            curve = abc_map.get(sku, 'C')
            stock = row['stock_available']
            ads = row['ads']
            
            # Se for Curva C e tiver estoque positivo, ignoramos para não poluir
            if curve == 'C' and stock > 0: continue 

            if stock <= 0:
                alerts.append({
                    "sku": sku,
                    "name": row['product_name'],
                    "curve": curve,
                    "current_stock": int(stock),
                    "days_left": 0,
                    "rupture_date": "JÁ OCORREU",
                    "status": "CRÍTICO",
                    "suggested_restock": int(ads * 30)
                })
            else:
                days_coverage = stock / ads
                
                # AQUI: Usamos o novo threshold maior (65 dias)
                if days_coverage < threshold_days:
                    out_date = today + timedelta(days=int(days_coverage))
                    date_str = out_date.strftime('%d/%m')
                    weekday = out_date.strftime('%A').title()[:3] # Seg, Ter...
                    
                    alerts.append({
                        "sku": sku,
                        "name": row['product_name'],
                        "curve": curve,
                        "current_stock": int(stock),
                        "days_left": int(days_coverage),
                        "rupture_date": f"{date_str} ({weekday})",
                        "status": "ALERTA" if days_coverage > 7 else "URGENTE",
                        "suggested_restock": int(ads * 30)
                    })
        
        # MUDANÇA CRUCIAL: Aumentei o limite de 50 para 500 itens.
        # Isso garante que itens com ruptura futura (ex: em 20 dias) sejam incluídos na lista
        # enviada ao front-end, mesmo que existam muitos itens com ruptura "JÁ OCORREU".
        return sorted(alerts, key=lambda x: (1 if x['current_stock'] > 0 else 0, x['days_left']))[:1000]

    def _analyze_obsolete(self, df_sales: pd.DataFrame, df_inv: pd.DataFrame, avg_prices: pd.Series) -> Dict:
        if df_inv.empty: return {}
        
        last_sale = df_sales.groupby('sku')['date'].max().rename('last_sale')
        merged = df_inv.merge(last_sale, on='sku', how='left')
        in_stock = merged[merged['stock_available'] > 0].copy()
        
        today = pd.to_datetime(datetime.now().date())
        in_stock['last_sale'] = pd.to_datetime(in_stock['last_sale']).fillna(today - timedelta(days=365))
        in_stock['days_inactive'] = (today - in_stock['last_sale']).dt.days
        
        # Itens parados há mais de 60 dias
        obsolete = in_stock[in_stock['days_inactive'] > 60].copy()
        
        # Calcula capital (preenchendo com 0 se não tiver preço conhecido)
        obsolete['unit_price'] = obsolete['sku'].map(avg_prices).fillna(0)
        obsolete['frozen_capital'] = obsolete['stock_available'] * obsolete['unit_price']
        
        # Ordena: Quem tem mais dinheiro parado aparece primeiro
        # Mas mantemos na lista mesmo quem tem valor 0 (sem preço histórico)
        all_obsolete = obsolete.sort_values('frozen_capital', ascending=False)
        
        # Mapa de nomes para garantir que apareça algo legível
        sku_names = df_sales.groupby('sku')['product_name'].first().to_dict()
        items_list = []

        # Pegamos os top 50 itens
        for _, row in all_obsolete.head(50).iterrows():
            product_name = sku_names.get(row['sku'], 'Produto S/ Venda Recente')
            
            items_list.append({
                "sku": row['sku'],
                "name": product_name,
                "days_stopped": int(row['days_inactive']),
                "qty_frozen": int(row['stock_available']),
                "money_lost": round(row['frozen_capital'], 2),
                # Flag para o front saber se mostra o preço ou "N/D"
                "has_price": row['unit_price'] > 0 
            })
            
        return {
            "total_frozen_money": round(all_obsolete['frozen_capital'].sum(), 2),
            "total_items_count": len(obsolete),
            "top_worst_items": items_list
        }

    def _predict_expedition(self, df_sales: pd.DataFrame) -> List[Dict]:
        tomorrow = datetime.now() + timedelta(days=1)
        weekday = tomorrow.weekday() 
        tomorrow_name = tomorrow.strftime('%A').title()
        
        history = df_sales[df_sales['date'].dt.weekday == weekday]
        if history.empty: return []
            
        stats = history.groupby(['sku', 'product_name'])['quantity'].agg(['mean', 'count']).reset_index()
        # Regra: Deve ter vendido pelo menos 2x nesse dia da semana no passado
        to_pack = stats[(stats['count'] >= 2) & (stats['mean'] >= 1)].copy()
        to_pack['suggested_pack'] = np.ceil(to_pack['mean'] * 1.2).astype(int) 
        
        to_pack = to_pack.sort_values('suggested_pack', ascending=False).head(50)
        
        result = []
        for _, row in to_pack.iterrows():
            result.append({
                "sku": row['sku'],
                "name": row['product_name'],
                "probabilistic_qty": int(row['suggested_pack']),
                "target_day": tomorrow_name
            })
            
        return result