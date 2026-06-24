<script setup lang="ts">
import { initLocalDb } from '../../services/db';  
import { supabase } from '../../services/supabase';
import { ref, onMounted, onUnmounted, computed, watch } from 'vue';
import { 
  User, LogOut, History, Folder, Loader2, 
  AlertTriangle, CheckCircle2, FileSpreadsheet, 
  Activity, PlayCircle
} from 'lucide-vue-next';
import VueApexCharts from "vue3-apexcharts";
import type { ApexOptions } from 'apexcharts';

import { open } from '@tauri-apps/plugin-dialog';
import { Store } from '@tauri-apps/plugin-store';
import { exists } from '@tauri-apps/plugin-fs';
import { Command, type Child } from '@tauri-apps/plugin-shell';

import PredictionsView from './PredictionsView.vue';

// IMPORTANTE: Traz o tema para controlar o gráfico dinamicamente
import { useTheme } from '../../composables/useTheme'; 
const { isDark } = useTheme(); 

// --- ESTADO DA UI ---
const emit = defineEmits(['logout', 'open-settings']);
const viewMode = ref('dashboard');
const isLoading = ref(false);

// --- ESTADO DO CORE ---
const folderPath = ref<string | null>(null);
const folderError = ref(false); 
const totalFilesDetected = ref(0); 
const monitorStatus = ref("Aguardando"); 
let store: Store | null = null; 
let pythonProcess: Child | null = null;

// --- DADOS REAIS ---
interface ProcessedFile {
  name: string;
  time: string;
  status: 'success' | 'error';
}
const history = ref<ProcessedFile[]>([]);
const systemLogs = ref<string[]>([]);

// --- CHART STATE (REAL-TIME PULSE) ---
const chartData = ref<number[]>(new Array(20).fill(0));
let chartInterval: any = null;
let activityBuffer = 0; 

const addLog = (msg: string, level: string = 'info') => {
  const time = new Date().toLocaleTimeString('pt-BR', { hour12: false });
  systemLogs.value.unshift(`[${time}] ${level.toUpperCase()}: ${msg}`);
  if (systemLogs.value.length > 50) systemLogs.value.pop();
};

onMounted(async () => {
  try {
    await initLocalDb();
    store = await Store.load('settings.json');
    const savedPath = await store.get<string>('watch_path');
    
    if (savedPath) {
      if (await exists(savedPath)) {
        folderPath.value = savedPath;
        startWatchdog(savedPath);
      } else {
        folderPath.value = savedPath;
        folderError.value = true;
      }
    }
    startChartHeartbeat();
  } catch (err) {
    addLog(`Erro crítico: ${err}`, 'error');
  }
});

onUnmounted(async () => {
  if (pythonProcess) await pythonProcess.kill();
  if (chartInterval) clearInterval(chartInterval);
});

const startWatchdog = async (path: string) => {
  if (pythonProcess) await pythonProcess.kill();
  monitorStatus.value = "Iniciando...";

  try {
    const command = Command.sidecar('binaries/velyza-core', ['--watch', path]);
    
    command.stdout.on('data', (rawOutput) => {
      const lines = rawOutput.toString().split('\n');
      for (const line of lines) {
        if (!line.trim()) continue; 
        try {
          const data = JSON.parse(line);
          if (data.type === 'log') addLog(data.message, data.level);
          
          if (data.type === 'status' && data.message.includes('Monitoramento Iniciado')) {
             monitorStatus.value = "Ativo";
             addLog("Monitoramento confirmado.", "success");
          }

          if (data.title === 'Importação concluída' || (data.type === 'success' && data.message.includes('Mapeamento'))) {
            let fileName = "Arquivo processado";
            if (data.message && (data.message.includes('.xls') || data.message.includes('.csv'))) {
               const parts = data.message.split(' ');
               fileName = parts.find((w:string) => w.includes('.')) || fileName;
            }
            if (data.data && data.data.type) fileName = `Dados de ${data.data.type === 'sales' ? 'Vendas' : 'Estoque'}`;
            const timestamp = new Date().toLocaleTimeString('pt-BR');
            history.value.unshift({ name: fileName, time: timestamp, status: 'success' });
            if (history.value.length > 50) history.value.pop();
            totalFilesDetected.value++;
            activityBuffer += 1; 
          }
          if (data.type === 'error') addLog(data.message, 'error');
        } catch (e) { }
      }
    });

    command.stderr.on('data', (line) => {
      addLog(`Core Error: ${line}`, 'error');
    });

    pythonProcess = await command.spawn();
  } catch (err) {
    monitorStatus.value = "Erro";
    addLog(`Falha no sidecar: ${err}`, 'error');
  }
};

const startChartHeartbeat = () => {
  chartInterval = setInterval(() => {
    const newData = [...chartData.value.slice(1)];
    newData.push(activityBuffer);
    chartData.value = newData;
    series.value = [{ name: "Arquivos/seg", data: newData }];
    activityBuffer = 0; 
  }, 1000);
};

const selectFolder = async () => {
  try {
    const selected = await open({ directory: true, multiple: false, title: 'Selecionar pasta vigiada' });
    if (selected && typeof selected === 'string') {
      folderPath.value = selected;
      folderError.value = false;
      if (store) {
        await store.set('watch_path', selected);
        await store.save(); 
      }
      startWatchdog(selected);
    }
  } catch (err) { console.error(err); }
};

const handleViewChange = (mode: string) => {
  viewMode.value = mode;
  isLoading.value = true;
  setTimeout(() => isLoading.value = false, 300);
};

// --- CHART CONFIG DINÂMICO ---
// Computed properties para cores do gráfico baseadas no tema
const chartThemeMode = computed(() => isDark.value ? 'dark' : 'light');
const chartColor = computed(() => isDark.value ? '#0A84FF' : '#007aff');

const chartOptions = computed<ApexOptions>(() => ({
  chart: { 
    type: 'area', 
    animations: { enabled: true, easing: 'linear', dynamicAnimation: { speed: 1000 } } as any, 
    toolbar: { show: false }, 
    sparkline: { enabled: true },
    background: 'transparent',
    fontFamily: 'inherit'
  },
  colors: [chartColor.value],
  stroke: { curve: 'smooth', width: 2 },
  fill: { type: 'gradient', gradient: { shadeIntensity: 1, opacityFrom: 0.4, opacityTo: 0.0, stops: [0, 100] } },
  theme: { mode: chartThemeMode.value as 'dark' | 'light' },
  tooltip: { theme: chartThemeMode.value, x: { show: false }, y: { formatter: (val) => val.toFixed(0) } },
  yaxis: { min: 0, max: 5 } 
}));

const series = ref([{ name: "Atividade", data: chartData.value }]);
</script>

<template>
  <div class="app-layout">
    
    <header class="macos-header">
      <div class="logo-area">
        <span class="app-title">Velyza Core</span>
      </div>

      <div class="segmented-control">
        <button :class="{ active: viewMode === 'dashboard' }" @click="handleViewChange('dashboard')">
          <Activity :size="14" /> Monitor
        </button>
        <button :class="{ active: viewMode === 'predictions' }" @click="handleViewChange('predictions')">
          <FileSpreadsheet :size="14" /> Previsões
        </button>
      </div>

      <div class="user-controls">
        <button @click="emit('open-settings')" class="icon-btn" title="Configurações">
          <User :size="18" />
        </button>
        <button @click="emit('logout')" class="icon-btn logout" title="Sair">
          <LogOut :size="18" />
        </button>
      </div>
    </header>

    <main class="main-content">
      
      <div v-if="isLoading" class="loading-overlay">
        <Loader2 class="spinner" :size="48" />
      </div>

      <div v-else-if="viewMode === 'dashboard'" class="dashboard-grid fade-in">
        
        <section class="glass-card folder-section" :class="{ 'error-border': folderError }">
          <div class="folder-left">
            <div class="icon-box"><Folder :size="20" class="icon-blue" /></div>
            <div class="folder-info">
              <h3>Pasta Monitorada</h3>
              <div v-if="folderPath" class="path-text" :title="folderPath">
                {{ folderPath }} <CheckCircle2 v-if="!folderError" :size="12" class="text-green" />
              </div>
              <div v-else class="path-text placeholder">Nenhuma pasta selecionada</div>
            </div>
          </div>
          <div class="folder-right">
            <button class="btn-ios-secondary" @click="selectFolder">
              {{ folderPath ? 'Alterar' : 'Selecionar' }}
            </button>
          </div>
        </section>

        <section class="glass-card monitor-section">
          <div class="card-header-row">
            <div class="status-indicator">
              <div class="pulse-dot" :class="monitorStatus === 'Ativo' ? 'green' : 'red'"></div>
              <div class="status-titles">
                <h2>Fluxo de Dados</h2>
                <p>Status: {{ monitorStatus }}</p>
              </div>
            </div>
            <div class="monitor-stats">
              <span class="big-number">{{ totalFilesDetected }}</span>
              <span class="label">Arquivos Hoje</span>
            </div>
          </div>
          
          <div class="chart-container">
            <VueApexCharts type="area" height="100%" width="100%" :options="chartOptions" :series="series" />
          </div>
        </section>

        <section class="glass-card history-section">
          <div class="card-title">
            <History :size="18" class="icon-purple" />
            <h3>Últimos Processados</h3>
          </div>

          <div class="history-list-container custom-scroll">
            <ul v-if="history.length > 0">
              <li v-for="(file, idx) in history" :key="idx" class="history-item">
                <div class="file-icon-box">
                  <FileSpreadsheet :size="16" />
                </div>
                <div class="file-details">
                  <span class="fname" :title="file.name">{{ file.name }}</span>
                  <span class="fmeta">{{ file.time }}</span>
                </div>
                <div class="status-badge success">OK</div>
              </li>
            </ul>
            <div v-else class="empty-state">
              <PlayCircle :size="32" class="icon-mute" />
              <p>Aguardando novos arquivos...</p>
            </div>
          </div>
        </section>

        <section class="glass-card console-section">
          <div class="terminal-header">
            <div class="term-dots"><span></span><span></span><span></span></div>
            <span class="term-title">System Log (Debug Mode)</span>
            <button @click="systemLogs = []" class="clear-btn">Limpar</button>
          </div>
          <div class="terminal-body custom-scroll">
            <div v-for="(log, i) in systemLogs" :key="i" class="log-line">
              <span class="prompt">></span> {{ log }}
            </div>
            <div v-if="systemLogs.length === 0" class="log-placeholder">
              Aguardando logs...
            </div>
          </div>
        </section>

      </div>

      <PredictionsView v-else-if="viewMode === 'predictions'" />

    </main>
  </div>
</template>

<style scoped>
/* =========================================
   SISTEMA DE TEMAS (Mesmas vars do Settings)
   ========================================= */
.app-layout {
  height: 100vh;
  width: 100vw;
  background: var(--bg-app); /* Variável Mágica */
  color: var(--text-primary);     /* Variável Mágica */
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: background 0.3s, color 0.3s;
}

/* HEADER */
.macos-header {
  height: 50px;
  background: var(--bg-header);
  border-bottom: 1px solid var(--border-color);
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 16px;
  backdrop-filter: blur(10px);
  z-index: 10;
}
.app-title { font-weight: 700; font-size: 14px; color: var(--text-primary); }

/* SEGMENTED CONTROL */
.segmented-control {
  background: var(--bg-input);
  padding: 2px;
  border-radius: 8px;
  display: flex;
}
.segmented-control button {
  background: transparent;
  border: none;
  color: var(--text-muted);
  padding: 4px 12px;
  font-size: 12px;
  font-weight: 500;
  border-radius: 6px;
  cursor: pointer;
  display: flex; align-items: center; gap: 6px;
  transition: all 0.2s;
}
.segmented-control button.active {
  background: var(--bg-card); /* Botão ativo fica "solido" */
  color: var(--text-primary);
  box-shadow: 0 1px 3px rgba(0,0,0,0.1);
}
.segmented-control button:hover:not(.active) { color: var(--text-secondary); }

/* ÍCONES HEADER */
.icon-btn { 
  background: transparent; border: none; color: var(--text-secondary); 
  padding: 6px; border-radius: 6px; cursor: pointer; transition: 0.2s; 
}
.icon-btn:hover { background: var(--bg-input); color: var(--text-primary); }
.icon-btn.logout:hover { color: #ff453a; background: rgba(255, 69, 58, 0.1); }

/* MAIN LAYOUT */
.main-content { flex: 1; position: relative; overflow: hidden; }

.dashboard-grid {
  display: grid;
  grid-template-columns: 1.5fr 1fr;
  grid-template-rows: auto 1fr 1fr;
  gap: 20px;
  padding: 20px;
  height: 100%;
  max-width: 1400px; margin: 0 auto;
}

/* CARDS PADRÃO */
.glass-card {
  background: var(--bg-card);
  border: 1px solid var(--border-color);
  border-radius: 16px;
  padding: 20px;
  backdrop-filter: blur(20px);
  box-shadow: 0 4px 20px rgba(0,0,0,0.02);
  transition: background 0.3s, border-color 0.3s;
}

/* PASTA */
.folder-section { grid-column: 1 / 3; display: flex; justify-content: space-between; align-items: center; padding: 16px 24px; }
.folder-left { display: flex; align-items: center; gap: 16px; overflow: hidden; }
.icon-box { 
  width: 40px; height: 40px; 
  background: var(--bg-input); 
  border-radius: 10px; display: flex; align-items: center; justify-content: center; 
}
.folder-info h3 { font-size: 11px; text-transform: uppercase; color: var(--text-muted); margin-bottom: 2px; font-weight: 700; }
.path-text { font-family: monospace; font-size: 14px; color: var(--text-primary); display: flex; align-items: center; gap: 8px; white-space: nowrap; }
.path-text.placeholder { color: var(--text-muted); font-style: italic; }
.btn-ios-secondary { 
  background: var(--bg-input); color: var(--text-primary); 
  border: 1px solid var(--border-color);
  padding: 6px 16px; border-radius: 8px; font-size: 13px; font-weight: 600; cursor: pointer; transition: 0.2s; 
}
.btn-ios-secondary:hover { border-color: var(--accent-color); color: var(--accent-color); }

/* MONITOR */
.monitor-section { grid-column: 1 / 2; grid-row: 2 / 4; display: flex; flex-direction: column; }
.card-header-row { display: flex; justify-content: space-between; margin-bottom: 20px; }
.status-indicator { display: flex; align-items: center; gap: 12px; }
.pulse-dot { width: 10px; height: 10px; border-radius: 50%; }
.pulse-dot.green { background: #30d158; box-shadow: 0 0 10px #30d158; }
.pulse-dot.red { background: #ff453a; box-shadow: 0 0 10px #ff453a; }
.status-titles h2 { font-size: 18px; color: var(--text-primary); font-weight: 600; }
.status-titles p { font-size: 12px; color: var(--text-muted); }
.monitor-stats { text-align: right; }
.big-number { font-size: 32px; font-weight: 700; color: var(--accent-color); display: block; line-height: 1; }
.label { font-size: 10px; color: var(--text-muted); text-transform: uppercase; }
.chart-container { flex: 1; min-height: 0; }

/* HISTÓRICO */
.history-section { grid-column: 2 / 3; grid-row: 2 / 3; display: flex; flex-direction: column; overflow: hidden; }
.card-title { display: flex; align-items: center; gap: 10px; margin-bottom: 15px; color: var(--text-secondary); font-size: 13px; font-weight: 600; text-transform: uppercase; }
.history-list-container { flex: 1; overflow-y: auto; padding-right: 5px; }
.history-item { 
  display: flex; align-items: center; gap: 12px; padding: 10px; 
  border-radius: 8px; border-bottom: 1px solid var(--border-color); 
}
.history-item:last-child { border-bottom: none; }
.file-icon-box { width: 32px; height: 32px; background: var(--bg-input); border-radius: 8px; display: flex; align-items: center; justify-content: center; color: var(--text-secondary); }
.file-details { flex: 1; display: flex; flex-direction: column; overflow: hidden; }
.fname { font-size: 13px; font-weight: 500; color: var(--text-primary); white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fmeta { font-size: 11px; color: var(--text-muted); }
.status-badge { font-size: 10px; padding: 2px 6px; border-radius: 4px; font-weight: 700; background: rgba(48, 209, 88, 0.1); color: #30d158; }
.empty-state { height: 100%; display: flex; flex-direction: column; align-items: center; justify-content: center; color: var(--text-muted); gap: 10px; font-size: 13px; }

/* CONSOLE (Mantendo visual escuro "hacker" mas com bordas adaptadas) */
.console-section { grid-column: 2 / 3; grid-row: 3 / 4; background: #0d0d0d !important; color: #30d158; font-family: 'JetBrains Mono', monospace; display: flex; flex-direction: column; padding: 0; overflow: hidden; border: 1px solid var(--border-color); }

.terminal-header { 
  background: var(--bg-input); /* Fica cinza no light */
  padding: 8px 12px; display: flex; align-items: center; justify-content: space-between; border-bottom: 1px solid var(--border-color); 
}
.term-dots { display: flex; gap: 4px; }
.term-dots span { width: 8px; height: 8px; border-radius: 50%; background: var(--text-muted); opacity: 0.3; }
.term-title { font-size: 11px; color: var(--text-muted); }
.clear-btn { background: none; border: none; color: var(--accent-color); font-size: 11px; cursor: pointer; }
.terminal-body { flex: 1; padding: 10px; overflow-y: auto; font-size: 11px; background: transparent; } 
.log-line { margin-bottom: 4px; word-break: break-all; color: #30d158; }
.prompt { color: #555; margin-right: 6px; }

/* UTILS */
.custom-scroll::-webkit-scrollbar { width: 5px; }
.custom-scroll::-webkit-scrollbar-thumb { background: var(--border-color); border-radius: 10px; }
.icon-blue { color: var(--accent-color); }
.icon-purple { color: #BF5AF2; }
.text-green { color: #30d158; }

/* LOADING */
.loading-overlay { position: absolute; top: 0; left: 0; width: 100%; height: 100%; background: var(--bg-app); display: flex; align-items: center; justify-content: center; z-index: 50; }
.spinner { color: var(--accent-color); animation: spin 1s linear infinite; }
@keyframes spin { to { transform: rotate(360deg); } }
.fade-in { animation: fadeIn 0.4s ease; }
@keyframes fadeIn { from { opacity: 0; transform: translateY(5px); } to { opacity: 1; transform: translateY(0); } }

</style>