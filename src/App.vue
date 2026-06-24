<script setup lang="ts">
import { ref } from 'vue';
import LoginView from './components/views/LoginView.vue';
import DashboardView from './components/views/DashboardView.vue';
import SettingsView from './components/views/SettingsView.vue';

// 1. IMPORTANTE: Importar Supabase para realizar o logout real
import { supabase } from './services/supabase';

// 2. IMPORTANTE: Inicializar o Tema Globalmente
import { useTheme } from './composables/useTheme';
useTheme(); 

// Estado de navegação
type Screen = 'login' | 'dashboard' | 'settings';
const currentScreen = ref<Screen>('login');

const login = () => currentScreen.value = 'dashboard';
const goToSettings = () => currentScreen.value = 'settings';
const backToDash = () => currentScreen.value = 'dashboard';

// --- A CORREÇÃO DO LOGOUT ESTÁ AQUI ---
const logout = async () => {
  try {
    // Avisa o servidor/backend que a sessão acabou.
    // Isso impede que o LoginView faça auto-login imediato.
    await supabase.auth.signOut();
  } catch (error) {
    console.error("Erro ao desconectar:", error);
  } finally {
    // Só depois de limpar a sessão, muda a tela
    currentScreen.value = 'login';
  }
};
</script>

<template>
  <div class="app-container">
    <Transition name="fade" mode="out-in">
      <component 
        :is="currentScreen === 'login' ? LoginView : 
             currentScreen === 'dashboard' ? DashboardView : 
             SettingsView"
        @login="login"
        @open-settings="goToSettings"
        @logout="logout"
        @back="backToDash"
      />
    </Transition>
  </div>
</template>

<style>
/* =================================================================
   1. RESET GLOBAL SEGURO (CORREÇÃO SÊNIOR)
   Mantemos box-sizing para inputs funcionarem, mas removemos 
   o reset de margem/padding que quebrou o Dashboard.
   ================================================================= */
*, *::before, *::after {
  box-sizing: border-box; /* Essencial para layouts precisos */
  outline: none;
  /* REMOVIDO: margin: 0; -> Isso quebrava o layout nativo */
  /* REMOVIDO: padding: 0; -> Isso colapsava os gráficos */
}

/* =================================================================
   2. VARIÁVEIS DE TEMA
   ================================================================= */

/* TEMA ESCURO (PADRÃO) */
:root {
  /* Fundos */
  --bg-app: radial-gradient(circle at center, #1e1e2e 0%, #0d0d0d 100%);
  --bg-card: rgba(30, 30, 35, 0.6);
  --bg-header: rgba(255, 255, 255, 0.03);
  --bg-input: rgba(0, 0, 0, 0.3);
  
  /* Bordas */
  --border-color: rgba(255, 255, 255, 0.08);
  --border-color-strong: rgba(255, 255, 255, 0.15);

  /* Textos */
  --text-primary: #ffffff;
  --text-secondary: rgba(255, 255, 255, 0.6);
  --text-muted: rgba(255, 255, 255, 0.4);

  /* Cores de Ação */
  --accent-color: #007aff;
  --accent-hover: #0063ce;
  --danger-color: #ff453a;
  --success-color: #30d158;
  
  /* Avatar */
  --avatar-bg: linear-gradient(135deg, #3a3a4c, #1e1e2e);
}

/* TEMA CLARO (OVERRIDE) */
:root.light-mode {
  --bg-app: #f2f2f7;
  --bg-card: #ffffff;
  --bg-header: rgba(255, 255, 255, 0.85);
  --bg-input: #e5e5ea;
  --border-color: rgba(0, 0, 0, 0.1);
  --border-color-strong: rgba(0, 0, 0, 0.2);
  --text-primary: #000000;
  --text-secondary: #3c3c43;
  --text-muted: #8e8e93;
  --accent-color: #007aff;
  --avatar-bg: linear-gradient(135deg, #e9e9eb, #d1d1d6);
}

/* =================================================================
   3. ESTILOS GLOBAIS
   ================================================================= */
html, body {
  height: 100%;
  width: 100%;
  overflow: hidden;
}

body {
  background: var(--bg-app);
  color: var(--text-primary);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
  transition: background 0.3s ease, color 0.3s ease;
  /* Reset apenas no body para evitar bordas brancas na janela */
  margin: 0; 
  padding: 0;
}

.app-container {
  height: 100vh;
  width: 100vw;
  display: flex;
  flex-direction: column;
}

/* --- CAMADA DE ELEGÂNCIA DESKTOP (Tauri) --- */
* {
  -webkit-user-select: none;
  user-select: none;
  -webkit-tap-highlight-color: transparent;
  -webkit-user-drag: none;
}

input, textarea, [contenteditable="true"], .selectable-text {
  -webkit-user-select: text;
  user-select: text;
  cursor: text;
}

.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
</style>