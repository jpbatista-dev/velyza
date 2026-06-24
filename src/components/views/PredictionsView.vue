<script setup lang="ts">
import { ref, onMounted, computed, watch, onUnmounted, nextTick } from 'vue';
import { Command } from '@tauri-apps/plugin-shell';
import VueApexCharts from "vue3-apexcharts";
import type { ApexOptions } from 'apexcharts';

import { 
  Loader2, AlertTriangle, 
  Activity, Banknote, PackageCheck, 
  Printer, UploadCloud
} from 'lucide-vue-next';

// IMPORTANTE: Traz o tema para controlar gráficos
import { useTheme } from '../../composables/useTheme'; 
const { isDark } = useTheme();

// --- TIPO DE VISUALIZAÇÃO (ABAS) ---
type TabView = 'sales' | 'capital' | 'stockout' | 'shipping';
const activeTab = ref<TabView>('sales');

// --- ESTADO ---
const isLoading = ref(true);
const error = ref<string | null>(null);
const isEmptyState = ref(false);
const data = ref<any>(null);

// Controle de Período (Vendas)
const selectedPeriod = ref<1 | 7 | 15 | 30>(7);

// --- FILTRO DE RUPTURA ---
const stockoutFilter = ref<string>('all');

// --- AÇÃO DE IMPRIMIR ---
const printCurrentView = () => {
  const originalTitle = document.title;
  const now = new Date();
  const dateStr = now.toISOString().split('T')[0];
  
  if (activeTab.value === 'shipping') {
    document.title = `${dateStr}_EXPEDICAO_SUGERIDA`;
  } else if (activeTab.value === 'stockout') {
    const filterName = stockoutFilter.value === 'all' ? 'GERAL' : `${stockoutFilter.value}DIAS`;
    document.title = `${dateStr}_RISCO_RUPTURA_${filterName}`;
  } else if (activeTab.value === 'capital') {
    document.title = `${dateStr}_CAPITAL_PARADO`;
  } else {
     window.print(); 
     return;
  }

  setTimeout(() => {
    window.print();
    setTimeout(() => { document.title = originalTitle; }, 500);
  }, 100);
};

// --- COMPUTEDS ---
const displayedTotalRevenue = computed(() => {
  if (!data.value?.sales_forecast?.daily_projections) return 0;
  return data.value.sales_forecast.daily_projections.slice(0, selectedPeriod.value).reduce((a: number, b: number) => a + b, 0);
});

const filteredStockouts = computed(() => {
  if (!data.value?.stockout_alerts) return [];
  const allAlerts = data.value.stockout_alerts;
  const filter = stockoutFilter.value;

  return allAlerts.filter((item: any) => {
    if (filter === 'all') return true;
    if (filter === 'now') return item.days_left <= 0;
    const days = parseInt(filter);
    return item.days_left <= days; 
  });
});

// --- UTILS ---
const formatCurrency = (val: number) => {
  return new Intl.NumberFormat('pt-BR', { style: 'currency', currency: 'BRL' }).format(val);
};

// --- CHART CONFIG (Dinâmico) ---
// Computed para cores baseadas no tema
const chartLabelColor = computed(() => isDark.value ? '#aaa' : '#666');
const chartThemeMode = computed(() => isDark.value ? 'dark' : 'light');

const salesSeries = ref([{ name: "Previsão", data: [] as number[] }]);
const salesOptions = ref<ApexOptions>({
  chart: { type: 'bar', toolbar: { show: false }, fontFamily: 'inherit', animations: { enabled: true } as any, background: 'transparent' },
  colors: ['#30d158'],
  plotOptions: { bar: { borderRadius: 6, columnWidth: '60%', distributed: false } },
  dataLabels: { enabled: false },
  grid: { show: true, borderColor: 'rgba(255,255,255,0.05)', strokeDashArray: 4, padding: { top: 0, right: 0, bottom: 0, left: 10 } },
  xaxis: { categories: [], labels: { style: { colors: '#aaa', fontSize: '12px', fontWeight: 600 } }, axisBorder: { show: false }, axisTicks: { show: false } },
  yaxis: { show: false },
  theme: { mode: 'dark' },
  tooltip: { theme: 'dark', y: { formatter: (val) => formatCurrency(val) } }
});

const updateChartDisplay = () => {
  if (!data.value) return;
  const projections = data.value?.sales_forecast?.daily_projections || [];
  const days = selectedPeriod.value;
  const sliceData = projections.slice(0, days);
  const labels = Array.from({length: days}, (_, i) => `Dia ${i+1}`);
  
  salesSeries.value = [{ name: "Projeção", data: sliceData }];
  
  nextTick(() => {
    salesOptions.value = { 
      ...salesOptions.value, 
      xaxis: { 
        ...salesOptions.value.xaxis, 
        categories: labels,
        labels: { style: { colors: chartLabelColor.value, fontSize: '12px', fontWeight: 600 } }
      },
      theme: { mode: chartThemeMode.value as 'dark' | 'light' },
      tooltip: { theme: chartThemeMode.value as 'dark' | 'light', y: { formatter: (val) => formatCurrency(val) } },
      grid: { ...salesOptions.value.grid, borderColor: isDark.value ? 'rgba(255,255,255,0.05)' : 'rgba(0,0,0,0.05)' },
      plotOptions: { bar: { columnWidth: days === 1 ? '20%' : days > 15 ? '50%' : '60%' } }
    };
  });
};

const fetchAnalytics = async () => {
  isLoading.value = true;
  error.value = null;
  try {
    const command = Command.sidecar('binaries/velyza-core', ['--analytics']);
    const output = await command.execute();
    if (output.stdout) {
      const result = JSON.parse(output.stdout);
      if (result.error && (result.error.includes("Sem dados") || result.error.includes("insuficientes"))) {
        isEmptyState.value = true;
      } else if (result.error) {
        throw new Error(result.error);
      } else {
        data.value = result;
        updateChartDisplay();
      }
    } else { throw new Error("Sem resposta do núcleo."); }
  } catch (e: any) { error.value = e.message; } finally { isLoading.value = false; }
};

// Observa mudança de aba e de tema
watch([activeTab, isDark], () => {
  if (activeTab.value === 'sales') {
    setTimeout(updateChartDisplay, 100);
  }
});

watch(selectedPeriod, updateChartDisplay);

onMounted(() => {
  fetchAnalytics();
});
</script>

<template>
  <div class="app-container fade-in">
    
    <aside class="sidebar">
      <div class="sidebar-menu">
        <button 
          class="menu-btn" 
          :class="{ active: activeTab === 'sales' }" 
          @click="activeTab = 'sales'"
          title="Previsão de Receita"
        >
          <Activity :size="24" />
          <span class="btn-label">Receita</span>
        </button>

        <button 
          class="menu-btn" 
          :class="{ active: activeTab === 'capital' }" 
          @click="activeTab = 'capital'"
          title="Capital Parado"
        >
          <Banknote :size="24" />
          <span class="btn-label">Capital</span>
        </button>

        <button 
          class="menu-btn" 
          :class="{ active: activeTab === 'stockout' }" 
          @click="activeTab = 'stockout'"
          title="Risco de Ruptura"
        >
          <AlertTriangle :size="24" />
          <span class="btn-label">Risco</span>
        </button>

        <button 
          class="menu-btn" 
          :class="{ active: activeTab === 'shipping' }" 
          @click="activeTab = 'shipping'"
          title="Expedição Sugerida"
        >
          <PackageCheck :size="24" />
          <span class="btn-label">Expedição</span>
        </button>
      </div>
    </aside>

    <main class="content-area">
      
      <div v-if="isLoading" class="center-state"><Loader2 class="spinner" :size="48" /><p>Processando Inteligência...</p></div>
      <div v-else-if="isEmptyState" class="center-state"><UploadCloud :size="48" class="icon-blue" /><h3>Dados Insuficientes</h3><button class="btn-retry" @click="fetchAnalytics">Recarregar</button></div>
      <div v-else-if="error" class="center-state"><AlertTriangle :size="40" class="text-red" /><h3>Erro</h3><p>{{ error }}</p><button class="btn-retry" @click="fetchAnalytics">Tentar Novamente</button></div>

      <div v-else-if="data" class="content-wrapper">

        <section v-if="activeTab === 'sales'" class="full-view sales-view fade-enter">
          <header class="view-header">
            <div class="header-left">
              <h1>Previsão de Receita</h1>
              <p class="subtitle">Projeção baseada no histórico recente de vendas.</p>
            </div>
            <div class="period-selector">
              <button v-for="d in [1,7,15,30]" :key="d" :class="{ active: selectedPeriod === d }" @click="selectedPeriod = d as any">
                {{ d }} {{ d===1?'Dia':'Dias' }}
              </button>
            </div>
          </header>

          <div class="sales-content">
            <div class="big-metrics">
              <span class="currency-symbol">R$</span>
              <span class="main-value">{{ formatCurrency(displayedTotalRevenue).replace('R$', '').trim() }}</span>
              <span class="trend-pill" :class="data?.sales_forecast?.trend">
                {{ data?.sales_forecast?.trend === 'Alta' ? '▲' : '▼' }} {{ data?.sales_forecast?.trend }}
              </span>
            </div>
            <div class="chart-wrapper">
              <VueApexCharts type="bar" height="100%" width="100%" :options="salesOptions" :series="salesSeries" />
            </div>
          </div>
        </section>

        <section v-if="activeTab === 'capital'" class="full-view capital-view fade-enter">
          <header class="view-header">
            <div class="header-left">
              <h1>Capital Parado</h1>
              <div class="header-stats">
                <span class="highlight-value">{{ formatCurrency(data.obsolete_inventory.total_frozen_money) }}</span>
                <span class="highlight-desc">travados em {{ data.obsolete_inventory.total_items_count }} itens sem giro (>60 dias)</span>
              </div>
            </div>
          </header>

          <div class="table-container custom-scroll">
            <div class="table-header">
              <span class="col-cap-prod">Produto / Item</span>
              <span class="col-cap-sku">SKU</span>
              <span class="col-cap-days">Tempo Sem Vendas</span>
              <span class="col-cap-val">Capital Travado</span>
            </div>
            <div v-for="item in data.obsolete_inventory.top_worst_items" :key="item.sku" class="table-row">
              <div class="col-cap-prod product-text">{{ item.name || 'Nome Indisponível' }}</div>
              <div class="col-cap-sku sku-txt">{{ item.sku }}</div>
              <div class="col-cap-days warning-text">{{ item.days_stopped }} dias</div>
              <div class="col-cap-val money-text">
                <span v-if="item.has_price">{{ formatCurrency(item.money_lost) }}</span>
                <span v-else class="text-muted">N/D</span>
              </div>
            </div>
          </div>
        </section>

        <section v-if="activeTab === 'stockout'" class="full-view stockout-view fade-enter">
          <header class="view-header">
            <div class="header-left">
              <h1>Risco de Ruptura</h1>
              <div class="filter-pills">
                <button :class="{ active: stockoutFilter === 'all' }" @click="stockoutFilter = 'all'">Todos</button>
                <button :class="{ active: stockoutFilter === 'now' }" @click="stockoutFilter = 'now'">Já Ocorreu</button>
                <button :class="{ active: stockoutFilter === '7' }" @click="stockoutFilter = '7'">7 Dias</button>
                <button :class="{ active: stockoutFilter === '15' }" @click="stockoutFilter = '15'">15 Dias</button>
                <button :class="{ active: stockoutFilter === '30' }" @click="stockoutFilter = '30'">30 Dias</button>
              </div>
            </div>
            <button class="action-btn" @click="printCurrentView" title="Imprimir Relatório">
              <Printer :size="20" /> Imprimir Lista
            </button>
          </header>

          <div class="table-container custom-scroll">
            <div class="table-header">
              <span class="col-sku">SKU</span>
              <span class="col-prod">Produto</span>
              <span class="col-date">Data Ruptura</span>
              <span class="col-stock">Estoque Atual</span>
              <span class="col-buy">Sugestão Compra</span>
            </div>
            <div v-for="alert in filteredStockouts" :key="alert.sku" class="table-row" :class="{ 'crit-row': alert.days_left <= 3 }">
              <div class="col-sku">
                <span class="sku-txt">{{ alert.sku }}</span>
              </div>
              <div class="col-prod">{{ alert.name }}</div>
              <div class="col-date warning-text">
                 {{ alert.days_left <= 0 ? 'IMEDIATO' : alert.rupture_date }}
              </div>
              <div class="col-stock">{{ alert.current_stock }} un</div>
              <div class="col-buy success-text">+{{ alert.suggested_restock }} un</div>
            </div>
            
            <div v-if="filteredStockouts.length === 0" class="empty-state-msg">
              Estoque saudável para este período.
            </div>
          </div>
        </section>

        <section v-if="activeTab === 'shipping'" class="full-view shipping-view fade-enter">
          <header class="view-header">
            <div class="header-left">
              <h1>Expedição Sugerida</h1>
              <p class="subtitle">Itens com alta probabilidade de venda para: <strong class="text-highlight">{{ data.expedition_forecast[0]?.target_day || 'Amanhã' }}</strong></p>
            </div>
            <button class="action-btn" @click="printCurrentView" title="Imprimir Lista de Separação">
              <Printer :size="20" /> Imprimir Separação
            </button>
          </header>

          <div class="table-container custom-scroll">
             <div class="table-header">
              <span class="col-qty">Separar</span>
              <span class="col-sku">SKU</span>
              <span class="col-prod-wide">Produto</span>
            </div>
            <div v-for="item in data.expedition_forecast" :key="item.sku" class="table-row">
              <div class="col-qty qty-highlight">{{ item.probabilistic_qty }} un</div>
              <div class="col-sku sku-txt">{{ item.sku }}</div>
              <div class="col-prod-wide">{{ item.name }}</div>
            </div>
             <div v-if="data.expedition_forecast.length === 0" class="empty-state-msg">
              Nenhuma separação sugerida para hoje.
            </div>
          </div>
        </section>

      </div>
    </main>
  </div>
</template>

<style scoped>
/* --- LAYOUT GERAL (CORREÇÃO DE ESTRUTURA) --- */
.app-container {
  display: flex;           /* Flexbox ativado */
  flex-direction: row;     /* GARANTE QUE FIQUEM LADO A LADO */
  width: 100%;
  height: 100%;            /* Ocupa a altura disponível do pai (Dashboard) */
  background: transparent;
  color: var(--text-primary);
  overflow: hidden;        /* Impede scroll na janela inteira */
}

/* --- SIDEBAR (MENU VERTICAL) --- */
.sidebar {
  width: 90px;             /* Largura fixa */
  height: 100%;            /* Altura total GARANTIDA */
  background: var(--bg-card);
  border-right: 1px solid var(--border-color);
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 20px 0;
  z-index: 10;
  flex-shrink: 0;          /* Impede que a sidebar seja esmagada */
}

.sidebar-menu {
  display: flex;
  flex-direction: column;
  gap: 16px;
  width: 100%;
  align-items: center;
}

/* ... (Mantenha os estilos de .menu-btn e outros botões iguais) ... */
.menu-btn {
  width: 64px;
  height: 64px;
  background: transparent;
  border: 1px solid transparent;
  border-radius: 16px;
  color: var(--text-muted);
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: center;
  gap: 6px;
  cursor: pointer;
  transition: all 0.3s ease;
}
.menu-btn:hover { background: var(--bg-input); color: var(--text-primary); }
.menu-btn.active { background: var(--bg-input); border-color: var(--border-color); color: var(--text-primary); box-shadow: 0 4px 12px rgba(0,0,0,0.05); }
.menu-btn.active:nth-child(1) { color: #30d158; }
.menu-btn.active:nth-child(2) { color: #BF5AF2; }
.menu-btn.active:nth-child(3) { color: #ff453a; }
.menu-btn.active:nth-child(4) { color: #0A84FF; }
.btn-label { font-size: 10px; font-weight: 600; text-transform: uppercase; letter-spacing: 0.5px; }

/* --- ÁREA DE CONTEÚDO (CORREÇÃO DE ESPAÇO) --- */
.content-area {
  flex: 1;                 /* Ocupa todo o espaço restante */
  height: 100%;            /* Altura total */
  position: relative;
  background: transparent;
  display: flex;
  flex-direction: column;
  padding: 0;
  overflow: hidden;        /* Conteúdo interno que rola, não a área toda */
}

.content-wrapper {
  width: 100%;
  height: 100%;
  padding: 32px; 
  box-sizing: border-box;
  overflow-y: auto;        /* Scroll acontece AQUI dentro se precisar */
}

/* ... (Mantenha o resto dos estilos de cards, gráficos, tabelas iguais) ... */

/* REFORÇO PARA GARANTIR QUE NADA QUEBRE */
.full-view {
  display: flex;
  flex-direction: column;
  height: 100%; /* Garante que a view ocupe a altura */
  min-height: 0; /* Corrige bug de flexbox no Firefox/alguns browsers */
}

.sales-content, .capital-content {
  flex: 1;
  min-height: 0; /* Permite que o conteúdo encolha se precisar scrollar */
  display: flex;
  flex-direction: column;
}

/* ... (Resto do CSS permanece idêntico ao que você já tinha) ... */
.center-state { flex: 1; display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 20px; color: var(--text-muted); height: 100%; }
.spinner { animation: spin 1s linear infinite; color: var(--accent-color); }
@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
.view-header { display: flex; justify-content: space-between; align-items: flex-end; margin-bottom: 32px; padding-bottom: 16px; border-bottom: 1px solid var(--border-color); }
.header-left h1 { font-size: 28px; font-weight: 700; margin: 0 0 4px 0; letter-spacing: -0.5px; color: var(--text-primary); }
.subtitle { color: var(--text-muted); font-size: 14px; margin: 0; }
.action-btn { display: flex; align-items: center; gap: 8px; background: var(--bg-card); border: 1px solid var(--border-color); color: var(--text-primary); padding: 10px 20px; border-radius: 8px; cursor: pointer; font-weight: 600; font-size: 13px; transition: all 0.2s; }
.action-btn:hover { background: var(--bg-input); }
.big-metrics { display: flex; align-items: baseline; gap: 4px; }
.currency-symbol { font-size: 32px; color: var(--text-muted); }
.main-value { font-size: 80px; font-weight: 800; letter-spacing: -2px; line-height: 1; color: var(--text-primary); }
.trend-pill { font-size: 16px; font-weight: 700; margin-left: 20px; padding: 6px 16px; border-radius: 20px; transform: translateY(-15px); }
.trend-pill.Alta { background: rgba(48, 209, 88, 0.2); color: #30d158; }
.trend-pill.Baixa { background: rgba(255, 69, 58, 0.2); color: #ff453a; }
.chart-wrapper { flex: 1; min-height: 0; background: var(--bg-card); border-radius: 16px; padding: 20px; border: 1px solid var(--border-color); }
.period-selector { background: var(--bg-input); padding: 4px; border-radius: 10px; display: flex; gap: 2px; }
.period-selector button { background: transparent; border: none; color: var(--text-muted); padding: 8px 16px; font-size: 13px; font-weight: 600; border-radius: 8px; cursor: pointer; transition: 0.2s; }
.period-selector button:hover { color: var(--text-primary); }
.period-selector button.active { background: var(--bg-card); color: var(--text-primary); box-shadow: 0 1px 4px rgba(0,0,0,0.1); }
.highlight-value { font-size: 32px; font-weight: 700; color: #BF5AF2; margin-right: 12px; }
.highlight-desc { color: var(--text-muted); font-size: 14px; }
.filter-pills { display: flex; gap: 8px; }
.filter-pills button { background: var(--bg-input); border: 1px solid var(--border-color); color: var(--text-muted); padding: 6px 16px; font-size: 13px; font-weight: 500; border-radius: 20px; cursor: pointer; transition: all 0.2s; }
.filter-pills button:hover { background: var(--bg-card); color: var(--text-primary); }
.filter-pills button.active { background: rgba(255, 69, 58, 0.15); color: #ff453a; border-color: rgba(255, 69, 58, 0.3); font-weight: 600; }
.table-container { flex: 1; background: var(--bg-card); border: 1px solid var(--border-color); border-radius: 16px; overflow-y: auto; display: flex; flex-direction: column; }
.table-header { display: flex; padding: 16px 24px; background: var(--bg-input); border-bottom: 1px solid var(--border-color); position: sticky; top: 0; backdrop-filter: blur(10px); z-index: 2; font-size: 12px; font-weight: 700; color: var(--text-muted); text-transform: uppercase; letter-spacing: 1px; }
.table-row { display: flex; align-items: center; padding: 16px 24px; border-bottom: 1px solid var(--border-color); transition: background 0.1s; font-size: 15px; }
.table-row:hover { background: var(--bg-input); }
.sku-txt { font-family: 'JetBrains Mono', monospace; font-size: 13px; color: var(--text-muted); }
.product-text, .col-prod, .col-prod-wide { color: var(--text-primary); font-weight: 500; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.warning-text { color: #ff453a; font-weight: 600; }
.success-text { color: #30d158; font-weight: 700; }
.money-text { color: #BF5AF2; font-family: 'JetBrains Mono', monospace; font-weight: 600; }
.qty-highlight { color: #0A84FF; font-weight: 700; font-size: 16px; }
.col-cap-prod { width: 40%; } .col-cap-sku { width: 20%; } .col-cap-days { width: 20%; } .col-cap-val { width: 20%; text-align: right; }
.col-sku { width: 15%; } .col-prod { width: 35%; } .col-date { width: 20%; } .col-stock { width: 15%; } .col-buy { width: 15%; text-align: right; }
.col-qty { width: 15%; } .col-prod-wide { width: 70%; }
.crit-row { background: rgba(255, 69, 58, 0.05); border-left: 2px solid #ff453a; }
.empty-state-msg { padding: 60px; text-align: center; color: var(--text-muted); font-style: italic; }
.fade-enter { animation: fadeIn 0.4s cubic-bezier(0.2, 0.8, 0.2, 1); }
@keyframes fadeIn { from { opacity: 0; transform: translateY(10px); } to { opacity: 1; transform: translateY(0); } }
.custom-scroll::-webkit-scrollbar { width: 8px; }
.custom-scroll::-webkit-scrollbar-thumb { background: var(--border-color); border-radius: 4px; }
.custom-scroll::-webkit-scrollbar-thumb:hover { background: var(--border-color-strong); }
@media print { .sidebar, .action-btn, .period-selector, .filter-pills, .btn-retry { display: none !important; } .app-container { height: auto; background: white; color: black; display: block; } .content-area, .content-wrapper, .full-view { background: white; padding: 0; margin: 0; overflow: visible; display: block; } .view-header { border-bottom: 2px solid #000; margin-bottom: 20px; } .view-header h1, .highlight-value, .main-value, .col-prod { color: #000 !important; } .table-header { background: #ddd !important; color: #000 !important; border: 1px solid #000; position: static; } .table-row { border: 1px solid #ccc; color: #000; page-break-inside: avoid; } .warning-text { color: #d32f2f !important; } .success-text { color: #388e3c !important; } .sku-txt { color: #444 !important; } }
</style>