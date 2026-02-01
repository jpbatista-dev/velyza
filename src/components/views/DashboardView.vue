<script setup lang="ts">
import { initLocalDb, getRecentFiles } from '../../services/db';  
import { supabase } from '../../services/supabase';
import { ref, onMounted, onUnmounted } from 'vue';
import { 
  User, LogOut, History, Folder, Loader2, 
  AlertTriangle, CheckCircle2, FileSpreadsheet, 
  ChevronDown, ChevronUp, Activity, PlayCircle, StopCircle
} from 'lucide-vue-next';
import VueApexCharts from "vue3-apexcharts";
import type { ApexOptions } from 'apexcharts';

import { open } from '@tauri-apps/plugin-dialog';
import { Store } from '@tauri-apps/plugin-store';
import { exists } from '@tauri-apps/plugin-fs';
import { Command, type Child } from '@tauri-apps/plugin-shell';

// --- ESTADO DA UI ---
const emit = defineEmits(['logout', 'open-settings']);
const viewMode = ref('dashboard');
const isLoading = ref(false);

// --- ESTADO DO CORE ---
const folderPath = ref<string | null>(null);
const folderError = ref(false); 
const totalFilesDetected = ref(0); 
const monitorStatus = ref("Inativo"); 
let store: Store | null = null; 
let pythonProcess: Child | null = null;

// --- DADOS ---
interface ProcessedFile {
  name: string;
  time: string;
  status: 'success' | 'error';
}
const history = ref<ProcessedFile[]>([]);
const isHistoryOpen = ref(true); // Começa aberto para preencher o layout
const systemLogs = ref<string[]>([]);

const addLog = (msg: string, level: string = 'info') => {
  const time = new Date().toLocaleTimeString('pt-BR', { hour12: false });
  systemLogs.value.unshift(`[${time}] ${level.toUpperCase()}: ${msg}`);
  if (systemLogs.value.length > 50) systemLogs.value.pop();
};

onMounted(async () => {
  try {
    await initLocalDb();
    // Carregar histórico real do banco se necessário
    // const localHistory = await getRecentFiles(); 
    
    // Teste Supabase silencioso
    supabase.from('templates').select('id').limit(1).then(({ error }) => {
      if (!error) console.log("✅ Supabase conectado");
    });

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
  } catch (err) {
    addLog(`Erro crítico: ${err}`, 'error');
  }
});

onUnmounted(async () => {
  if (pythonProcess) await pythonProcess.kill();
});

const startWatchdog = async (path: string) => {
  if (pythonProcess) await pythonProcess.kill();
  monitorStatus.value = "Iniciando...";

  try {
    const command = Command.sidecar('binaries/velyza-core', ['--watch', path]);
    
    command.stdout.on('data', (line) => {
      try {
        const data = JSON.parse(line);
        if (data.type === 'log') addLog(data.message, data.level);
        if (data.type === 'stats') {
          totalFilesDetected.value = data.total_existing;
          monitorStatus.value = "Ativo";
          addLog(`Monitoramento iniciado. ${data.total_existing} arquivos na fila.`);
        }
        if (data.type === 'success') {
          history.value.unshift({ name: data.file_name, time: data.timestamp, status: 'success' });
          if (history.value.length > 30) history.value.pop();
          updateChart();
          totalFilesDetected.value++;
        }
        if (data.type === 'error') addLog(data.message, 'error');
      } catch (e) {
        // Ignora logs brutos que não são JSON
      }
    });

    pythonProcess = await command.spawn();
  } catch (err) {
    monitorStatus.value = "Erro";
    addLog(`Falha no sidecar: ${err}`, 'error');
  }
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
  } catch (err) {
    console.error(err);
  }
};

const toggleHistory = () => isHistoryOpen.value = !isHistoryOpen.value;

const handleViewChange = (mode: string) => {
  viewMode.value = mode;
  isLoading.value = true;
  setTimeout(() => isLoading.value = false, 500);
};

const updateChart = () => {
  const newData = [...series.value[0].data];
  newData.push(Math.floor(Math.random() * 10) + 5); // Simulação visual
  if (newData.length > 15) newData.shift();
  series.value = [{ ...series.value[0], data: newData }];
};

// --- CHART CONFIG (Apple Style) ---
const chartOptions: ApexOptions = {
  chart: { type: 'area', toolbar: { show: false }, zoom: { enabled: false }, sparkline: { enabled: false } },
  colors: ['#0A84FF'], // Apple Blue Dark Mode
  stroke: { curve: 'smooth', width: 3 },
  fill: { type: 'gradient', gradient: { shadeIntensity: 1, opacityFrom: 0.4, opacityTo: 0.05, stops: [0, 90, 100] } },
  theme: { mode: 'dark' },
  grid: { show: true, borderColor: 'rgba(255,255,255,0.05)', strokeDashArray: 4 },
  dataLabels: { enabled: false },
  tooltip: { theme: 'dark', x: { show: false } },
  xaxis: { labels: { show: false }, axisBorder: { show: false }, axisTicks: { show: false } },
  yaxis: { show: false }
};
const series = ref([{ name: "Processados", data: [10, 15, 12, 20, 18, 25, 22] }]);
</script>

<template>
  <div class="app-layout">
    
    <header class="macos-header">
      <div class="logo-area">
        <!--
        <div class="window-controls">
          <span class="dot red"></span>
          <span class="dot yellow"></span>
          <span class="dot green"></span>
        </div>
        -->
        <span class="app-title">Velyza Core</span>
      </div>

      <div class="segmented-control">
        <button :class="{ active: viewMode === 'dashboard' }" @click="handleViewChange('dashboard')">
          <Activity :size="14" /> Dashboard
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

      <div v-else class="dashboard-grid">
        
        <section class="glass-card monitor-section">
          <div class="card-header-row">
            <div class="status-indicator">
              <div class="pulse-dot" :class="monitorStatus === 'Ativo' ? 'green' : 'red'"></div>
              <div class="status-titles">
                <h2>Monitoramento em Tempo Real</h2>
                <p v-if="folderPath">{{ monitorStatus }} • {{ folderPath }}</p>
                <p v-else>Nenhuma pasta configurada</p>
              </div>
            </div>
            <div class="monitor-stats">
              <span class="big-number">{{ totalFilesDetected }}</span>
              <span class="label">Arquivos</span>
            </div>
          </div>
          
          <div class="chart-container">
            <VueApexCharts type="area" height="100%" width="100%" :options="chartOptions" :series="series" />
          </div>
        </section>

        <section class="glass-card folder-section" :class="{ 'error-border': folderError }">
          <div class="card-title">
            <Folder :size="20" class="icon-blue" />
            <h3>Origem dos Dados</h3>
          </div>

          <div class="folder-content">
            <div v-if="folderPath" class="path-display" :title="folderPath">
              <span class="path-text">{{ folderPath }}</span>
              <CheckCircle2 v-if="!folderError" :size="16" class="text-green" />
              <AlertTriangle v-else :size="16" class="text-red" />
            </div>
            <div v-else class="empty-path">
              Selecione a pasta onde os relatórios de vendas são salvos.
            </div>

            <button class="btn-ios-secondary" @click="selectFolder">
              {{ folderPath ? 'Alterar Local' : 'Selecionar Pasta' }}
            </button>
          </div>
        </section>

        <section class="glass-card history-section">
          <div class="card-title click" @click="toggleHistory">
            <div class="flex-row">
              <History :size="20" class="icon-purple" />
              <h3>Histórico de Processamento</h3>
            </div>
          </div>

          <div class="history-list-container custom-scroll">
            <ul v-if="history.length > 0">
              <li v-for="(file, idx) in history" :key="idx" class="history-item">
                <div class="file-icon-box">
                  <FileSpreadsheet :size="18" />
                </div>
                <div class="file-details">
                  <span class="fname">{{ file.name }}</span>
                  <span class="fmeta">{{ file.time }} • Processado</span>
                </div>
                <div class="status-badge success">OK</div>
              </li>
            </ul>
            <div v-else class="empty-state">
              <p>Nenhum arquivo processado nesta sessão.</p>
            </div>
          </div>
        </section>

        <section class="glass-card console-section">
          <div class="terminal-header">
            <div class="term-dots">
              <span></span><span></span><span></span>
            </div>
            <span class="term-title">System Log (Python Watchdog)</span>
            <button @click="systemLogs = []" class="clear-btn">Limpar</button>
          </div>
          <div class="terminal-body custom-scroll">
            <div v-for="(log, i) in systemLogs" :key="i" class="log-line">
              <span class="prompt">></span> {{ log }}
            </div>
            <div v-if="systemLogs.length === 0" class="log-placeholder">
              Aguardando output do core...
            </div>
          </div>
        </section>

      </div>
    </main>
  </div>
</template>

<style scoped>
/* --- RESET & LAYOUT --- */
.app-layout {
  height: 100vh;
  width: 100vw;
  display: flex;
  flex-direction: column;
  /* Fundo idêntico ao LoginView para consistência */
  background: radial-gradient(circle at center, #1e1e2e 0%, #0d0d0d 100%);
  color: #ffffff;
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  overflow: hidden;
}

/* --- MACOS HEADER STYLE --- */
.macos-header {
  height: 60px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 0 24px;
  background: rgba(255, 255, 255, 0.03);
  backdrop-filter: blur(20px);
  -webkit-backdrop-filter: blur(20px);
  border-bottom: 1px solid rgba(255, 255, 255, 0.08);
  z-index: 10;
}

.logo-area { display: flex; align-items: center; gap: 16px; }
.window-controls { display: flex; gap: 8px; }
.dot { width: 12px; height: 12px; border-radius: 50%; }
.dot.red { background: #FF5F56; }
.dot.yellow { background: #FFBD2E; }
.dot.green { background: #27C93F; }

.app-title { font-weight: 600; font-size: 14px; color: rgba(255,255,255,0.8); letter-spacing: -0.02em; }

/* Segmented Control (iOS Style) */
.segmented-control {
  background: rgba(0, 0, 0, 0.2);
  padding: 4px;
  border-radius: 10px;
  display: flex;
  gap: 4px;
}
.segmented-control button {
  background: transparent;
  border: none;
  color: rgba(255, 255, 255, 0.6);
  padding: 6px 16px;
  border-radius: 7px;
  font-size: 13px;
  font-weight: 500;
  display: flex;
  align-items: center;
  gap: 6px;
  cursor: pointer;
  transition: all 0.2s ease;
}
.segmented-control button:hover { color: white; }
.segmented-control button.active {
  background: rgba(255, 255, 255, 0.15);
  color: white;
  box-shadow: 0 2px 8px rgba(0,0,0,0.2);
}

.user-controls { display: flex; gap: 10px; }
.icon-btn {
  background: rgba(255,255,255,0.05);
  border: 1px solid rgba(255,255,255,0.1);
  color: white;
  width: 36px; height: 36px;
  border-radius: 10px;
  display: flex; align-items: center; justify-content: center;
  cursor: pointer;
  transition: background 0.2s;
}
.icon-btn:hover { background: rgba(255,255,255,0.15); }
.icon-btn.logout:hover { background: rgba(255, 69, 58, 0.2); border-color: rgba(255, 69, 58, 0.3); color: #ff453a; }

/* --- GRID LAYOUT --- */
.main-content {
  flex: 1;
  padding: 24px;
  overflow: hidden;
}

.dashboard-grid {
  display: grid;
  /* Grid de 3 colunas e 2 linhas */
  grid-template-columns: 2fr 1fr; 
  grid-template-rows: 1.5fr 1fr; 
  gap: 20px;
  height: 100%;
  max-width: 1400px;
  margin: 0 auto;
}

/* --- GLASS CARDS (Reusable) --- */
.glass-card {
  background: rgba(255, 255, 255, 0.04);
  backdrop-filter: blur(30px);
  -webkit-backdrop-filter: blur(30px);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 24px; /* Arredondamento suave */
  padding: 24px;
  display: flex;
  flex-direction: column;
  box-shadow: 0 10px 30px rgba(0, 0, 0, 0.2);
  transition: transform 0.2s;
}

.card-title {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 16px;
  font-size: 14px;
  color: rgba(255,255,255,0.7);
  text-transform: uppercase;
  letter-spacing: 0.05em;
  font-weight: 600;
}
.card-title.click { cursor: pointer; justify-content: space-between; }
.flex-row { display: flex; align-items: center; gap: 10px; }

/* --- SECTION 1: MONITOR (Maior destaque) --- */
.monitor-section {
  grid-column: 1 / 2;
  grid-row: 1 / 2;
  position: relative;
  overflow: hidden;
}
.card-header-row {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  z-index: 2;
}
.status-indicator { display: flex; gap: 16px; align-items: flex-start; }
.pulse-dot {
  width: 12px; height: 12px; border-radius: 50%; margin-top: 6px;
  box-shadow: 0 0 0 0 rgba(255,255,255,0.2);
}
.pulse-dot.green { background: #30d158; animation: pulse-green 2s infinite; }
.pulse-dot.red { background: #ff453a; }

.status-titles h2 { margin: 0; font-size: 22px; font-weight: 700; background: linear-gradient(to right, #fff, #bbb); -webkit-background-clip: text; -webkit-text-fill-color: transparent; }
.status-titles p { margin: 4px 0 0 0; font-size: 13px; color: rgba(255,255,255,0.5); font-family: monospace; }

.monitor-stats { text-align: right; }
.big-number { display: block; font-size: 42px; font-weight: 800; line-height: 1; color: #0A84FF; }
.monitor-stats .label { font-size: 12px; color: rgba(255,255,255,0.4); text-transform: uppercase; letter-spacing: 0.1em; }

.chart-container {
  flex: 1;
  margin-top: -20px; /* Sobrepor levemente */
  margin-left: -20px; 
  margin-right: -20px;
  margin-bottom: -25px;
  opacity: 0.8;
}

/* --- SECTION 2: FOLDER (Menor) --- */
.folder-section {
  grid-column: 2 / 3;
  grid-row: 2 / 3;
  justify-content: space-between;
}
.folder-section.error-border { border-color: rgba(255, 69, 58, 0.4); background: rgba(255, 69, 58, 0.05); }

.folder-content { display: flex; flex-direction: column; gap: 15px; height: 100%; justify-content: center; }
.path-display {
  background: rgba(0,0,0,0.2);
  padding: 12px;
  border-radius: 12px;
  display: flex; align-items: center; justify-content: space-between;
  border: 1px solid rgba(255,255,255,0.05);
}
.path-text { font-family: 'SF Mono', monospace; font-size: 11px; color: #fff; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; max-width: 85%; }
.empty-path { font-size: 13px; color: rgba(255,255,255,0.4); text-align: center; }

.btn-ios-secondary {
  width: 100%;
  padding: 12px;
  background: rgba(255,255,255,0.1);
  border: none;
  color: white;
  border-radius: 12px;
  font-weight: 600;
  font-size: 13px;
  cursor: pointer;
  transition: background 0.2s;
}
.btn-ios-secondary:hover { background: rgba(255,255,255,0.2); }

/* --- SECTION 3: HISTORY (Lateral inteira superior) --- */
.history-section {
  grid-column: 2 / 3;
  grid-row: 1 / 2;
  display: flex;
  flex-direction: column;
}
.history-list-container { flex: 1; overflow-y: auto; padding-right: 4px; }
.history-item {
  display: flex; align-items: center; gap: 12px;
  padding: 12px;
  margin-bottom: 8px;
  background: rgba(255,255,255,0.03);
  border-radius: 12px;
  transition: background 0.2s;
}
.history-item:hover { background: rgba(255,255,255,0.06); }

.file-icon-box { 
  width: 36px; height: 36px; 
  background: rgba(10, 132, 255, 0.15); 
  color: #0A84FF; 
  border-radius: 8px; 
  display: flex; align-items: center; justify-content: center; 
}
.file-details { flex: 1; overflow: hidden; }
.fname { display: block; font-size: 13px; font-weight: 500; color: #eee; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.fmeta { font-size: 11px; color: rgba(255,255,255,0.4); }
.status-badge { 
  font-size: 10px; padding: 2px 6px; border-radius: 4px; font-weight: 700; text-transform: uppercase; 
}
.status-badge.success { background: rgba(48, 209, 88, 0.2); color: #30d158; }

/* --- SECTION 4: CONSOLE (Largo embaixo) --- */
.console-section {
  grid-column: 1 / 2;
  grid-row: 2 / 3;
  background: #1e1e1e !important; /* Fundo mais escuro tipo terminal */
  border: 1px solid rgba(255,255,255,0.08);
  padding: 0; /* Controle total do padding interno */
  overflow: hidden;
}
.terminal-header {
  background: rgba(255,255,255,0.05);
  padding: 8px 16px;
  display: flex; justify-content: space-between; align-items: center;
  border-bottom: 1px solid rgba(255,255,255,0.05);
}
.term-dots span { display: inline-block; width: 6px; height: 6px; background: rgba(255,255,255,0.2); border-radius: 50%; margin-right: 4px; }
.term-title { font-family: monospace; font-size: 11px; color: rgba(255,255,255,0.4); }
.clear-btn { background: none; border: none; color: #0A84FF; font-size: 11px; cursor: pointer; }

.terminal-body {
  padding: 12px;
  height: 100%;
  overflow-y: auto;
  font-family: 'SF Mono', 'Menlo', 'Consolas', monospace;
  font-size: 11px;
}
.log-line { margin-bottom: 4px; color: #eee; line-height: 1.4; word-break: break-all; }
.prompt { color: #30d158; margin-right: 6px; }

/* Scrollbar Customizada */
.custom-scroll::-webkit-scrollbar { width: 6px; }
.custom-scroll::-webkit-scrollbar-track { background: transparent; }
.custom-scroll::-webkit-scrollbar-thumb { background: rgba(255,255,255,0.1); border-radius: 3px; }

/* Animations */
@keyframes pulse-green {
  0% { box-shadow: 0 0 0 0 rgba(48, 209, 88, 0.4); }
  70% { box-shadow: 0 0 0 8px rgba(48, 209, 88, 0); }
  100% { box-shadow: 0 0 0 0 rgba(48, 209, 88, 0); }
}

/* Ícones coloridos */
.icon-blue { color: #0A84FF; }
.icon-purple { color: #BF5AF2; }
.text-green { color: #30d158; }
.text-red { color: #ff453a; }

/* Spinner */
.loading-overlay { display: flex; align-items: center; justify-content: center; height: 100%; }
.spinner { animation: spin 1s linear infinite; color: #0A84FF; }
@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
</style>