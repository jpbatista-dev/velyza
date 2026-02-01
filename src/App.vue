<script setup lang="ts">
import { ref } from 'vue';
import LoginView from './components/views/LoginView.vue';
import DashboardView from './components/views/DashboardView.vue';
import SettingsView from './components/views/SettingsView.vue';

// Estado de navegação simples (Máquina de estados)
type Screen = 'login' | 'dashboard' | 'settings' | 'predictions';
const currentScreen = ref<Screen>('login');

const login = () => currentScreen.value = 'dashboard';
const goToSettings = () => currentScreen.value = 'settings';
const logout = () => currentScreen.value = 'login';
const backToDash = () => currentScreen.value = 'dashboard';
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
:root {
  --bg-app: #0d0d0d;
  --glass-bg: rgba(255, 255, 255, 0.03);
  --glass-border: rgba(255, 255, 255, 0.08);
  --accent-color: #007aff; /* Azul Apple */
  --text-primary: #ffffff;
  --text-secondary: #a1a1a1;
  --radius-lg: 18px;
  --radius-md: 12px;
}

body {
  background-color: var(--bg-app);
  color: var(--text-primary);
  font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
  -webkit-font-smoothing: antialiased;
}

/* --- CAMADA DE ELEGÂNCIA DESKTOP --- */

/* 1. Impede a seleção de texto em todo o app */
* {
  -webkit-user-select: none;  /* Safari/Tauri */
  user-select: none;         /* Padrão */
  
  /* 2. Remove o "tap highlight" azul em dispositivos touch (prevenção) */
  -webkit-tap-highlight-color: transparent;
  
  /* 3. Impede o arraste de imagens e links (evita aquele fantasma da imagem ao puxar) */
  -webkit-user-drag: none;
}

/* 4. EXCEÇÃO CRÍTICA: Inputs e Textareas 
   Sem isso, o usuário não consegue clicar para digitar ou corrigir o e-mail! */
input, textarea, [contenteditable="true"] {
  -webkit-user-select: text;
  user-select: text;
  cursor: text;
}

/* 5. Melhora o cursor global para parecer mais nativo */
html, body {
  cursor: default;
  /* Impede o scroll de "mola" (bounce) que denuncia que é um navegador */
  overflow: hidden; 
}
</style>