<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { Mail, Lock, ChevronRight, Loader2, AlertCircle } from 'lucide-vue-next';
import { supabase } from '../../services/supabase';

const emit = defineEmits(['login']);

// --- ESTADO REATIVO ---
const email = ref('');
const password = ref('');
const isLoading = ref(true);
const errorMessage = ref('');
const rememberMe = ref(false);

// --- LÓGICA DE INICIALIZAÇÃO ---
onMounted(async () => {
  // 1. Recupera e-mail salvo (apenas conveniência, não é login)
  const savedEmail = localStorage.getItem('velyza_saved_email');
  if (savedEmail) {
    email.value = savedEmail;
    rememberMe.value = true;
  }

  try {
    // 2. Verifica sessão ATIVA
    // Se o usuário fez logout, getSession retorna null/vazio.
    // Se ele fechou o app sem sair, retorna a sessão válida.
    const { data } = await supabase.auth.getSession();
    
    if (data?.session) {
      console.log("Sessão válida encontrada. Entrando...");
      emit('login');
    } 
  } catch (error) {
    console.error("Erro ao verificar sessão:", error);
    // Em caso de erro, apenas deixa o usuário tentar logar manualmente
  } finally {
    isLoading.value = false;
  }
});

// --- LÓGICA DE LOGIN ---
const handleLogin = async () => {
  errorMessage.value = '';
  
  if (!email.value || !password.value) {
    errorMessage.value = 'Por favor, preencha todos os campos.';
    return;
  }

  isLoading.value = true;

  try {
    const { data, error } = await supabase.auth.signInWithPassword({
      email: email.value,
      password: password.value,
    });

    if (error) {
      if (error.message.includes('Invalid login credentials')) {
        throw new Error('E-mail ou senha incorretos.');
      }
      throw error;
    }

    if (data.user) {
      // Salva preferência de e-mail se solicitado
      if (rememberMe.value) {
        localStorage.setItem('velyza_saved_email', email.value);
      } else {
        localStorage.removeItem('velyza_saved_email');
      }

      emit('login');
    }

  } catch (err: any) {
    console.error('Erro de login:', err);
    errorMessage.value = err.message || 'Ocorreu um erro ao tentar entrar.';
  } finally {
    isLoading.value = false;
  }
};
</script>

<template>
  <div class="login-screen">
    <div class="login-card">

      <header>
        <h1>Velyza</h1>
        <p>Inteligência de Dados</p>
      </header>

      <div v-if="isLoading && !email && !password" class="loading-state">
         <Loader2 :size="40" class="spinner" />
      </div>

      <div v-else class="form" @keyup.enter="handleLogin">
        
        <Transition name="slide-fade">
          <div v-if="errorMessage" class="error-banner">
            <AlertCircle :size="18" />
            <span>{{ errorMessage }}</span>
          </div>
        </Transition>

        <div class="input-group" :class="{ 'has-error': errorMessage }">
          <div class="icon-wrapper">
             <Mail :size="18" />
          </div>
          <input 
            v-model="email" 
            type="email" 
            placeholder="E-mail corporativo" 
            :disabled="isLoading"
            autofocus
          />
        </div>
      
        <div class="input-group" :class="{ 'has-error': errorMessage }">
          <div class="icon-wrapper">
            <Lock :size="18" />
          </div>
          <input 
            v-model="password" 
            type="password" 
            placeholder="Senha" 
            :disabled="isLoading"
          />
        </div>
      
        <div class="options">
          <label class="checkbox-container">
            <input type="checkbox" v-model="rememberMe" />
            <span class="checkmark" aria-hidden="true"></span>
            <span class="checkbox-text">Manter conectado</span>
          </label>
        </div>
      
        <button 
          class="btn-primary" 
          @click="handleLogin" 
          :disabled="isLoading"
        >
          <span v-if="!isLoading" class="btn-content">
            Entrar <ChevronRight :size="16" />
          </span>
          <span v-else class="btn-content">
            <Loader2 :size="20" class="spinner" /> Processando...
          </span>
        </button>
      
        <div class="forgot-password-area">
          <a class="forgot-link" href="#">Esqueceu a senha?</a>
        </div>
      </div>

    </div>
  </div>
</template>

<style scoped>
/* Usando variáveis para consistência, mas forçando look "Dark" no login se desejar, 
   ou deixe como var(--bg-app) para seguir o tema do sistema */
.login-screen {
  height: 100vh;
  margin: 0;
  padding: 0;
  border: none;
  display: flex;
  align-items: center;
  justify-content: center;
  background: var(--bg-app); /* Agora usa o fundo do tema */
  color: var(--text-primary);
}

.login-card {
  background: var(--bg-card);
  backdrop-filter: blur(30px);
  -webkit-backdrop-filter: blur(30px);
  border: 1px solid var(--border-color);

  width: 80%;
  max-width: 900px;
  height: 80%;
  max-height: 700px;

  display: flex;
  flex-direction: column;
  justify-content: center;
  align-items: center;

  padding: 60px;
  border-radius: 40px;
  box-shadow: 0 25px 50px rgba(0, 0, 0, 0.2);
  transition: background 0.3s, border-color 0.3s;
}

.loading-state {
  display: flex;
  justify-content: center;
  align-items: center;
  padding: 40px;
  color: var(--accent-color);
}
.spinner { animation: spin 1s linear infinite; }
@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }

header { text-align: center; margin-bottom: 50px; }

h1 { 
  font-size: 64px;
  font-weight: 800; 
  letter-spacing: -2px;
  margin-bottom: 10px;
  /* Gradiente no texto funciona melhor em fundo escuro, no claro pode simplificar */
  background: linear-gradient(to bottom, var(--text-primary), var(--text-secondary));
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

p { 
  color: var(--text-secondary); 
  font-size: 20px;
}

.form {
  width: 100%;
  max-width: 500px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.input-group {
  background: var(--bg-input);
  border: 1px solid var(--border-color);
  border-radius: 20px;
  display: flex;
  align-items: center;
  padding: 0 20px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
  color: var(--text-secondary);
}

.input-group:focus-within {
  border-color: var(--accent-color);
  background: var(--bg-card);
  transform: translateY(-2px);
  box-shadow: 0 10px 20px rgba(0, 122, 255, 0.1);
  color: var(--accent-color);
}

input {
  background: transparent;
  border: none;
  color: var(--text-primary);
  padding: 24px 15px;
  width: 100%;
  outline: none;
  font-size: 18px;
}

/* ERROR BANNER */
.error-banner {
  background: rgba(255, 69, 58, 0.1);
  border: 1px solid rgba(255, 69, 58, 0.3);
  color: #ff453a;
  padding: 12px;
  border-radius: 12px;
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 14px;
}
.input-group.has-error { border-color: #ff453a; }

/* OPTIONS */
.options {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 12px;
  margin-top: 10px;
}

.forgot-link,
.checkbox-container .checkbox-text {
  color: var(--text-secondary);
  font-size: 14px;
  text-decoration: underline;
  transition: color 0.2s;
}
.forgot-link:hover { color: var(--text-primary); }

.forgot-password-area { text-align: center; }

/* CHECKBOX */
.checkbox-container {
  display: inline-flex;
  align-items: center;
  cursor: pointer;
  gap: 12px;
  user-select: none;
  position: relative;
  padding: 6px 10px;
  border-radius: 8px;
}
.checkbox-container input { position: absolute; opacity: 0; width: 1px; height: 1px; left: -9999px; }

.checkmark {
  width: 24px;
  height: 24px;
  background: var(--bg-input);
  border: 1px solid var(--border-color);
  border-radius: 6px;
  position: relative;
  flex: 0 0 auto;
  display: inline-block;
  transition: all 0.2s;
}

.checkbox-container input:checked ~ .checkmark {
  background: var(--accent-color);
  border-color: var(--accent-color);
}

.checkmark:after {
  content: "";
  position: absolute;
  display: none;
  left: 8px; top: 4px;
  width: 6px; height: 12px;
  border: solid white;
  border-width: 0 2px 2px 0;
  transform: rotate(45deg);
}
.checkbox-container input:checked ~ .checkmark:after { display: block; }

/* BUTTON */
.btn-primary {
  background: var(--accent-color);
  color: white;
  border: none;
  width: 100%;
  padding: 20px;
  border-radius: 20px;
  font-size: 18px;
  font-weight: 600;
  display: flex; align-items: center; justify-content: center; gap: 10px;
  cursor: pointer; transition: all 0.3s ease;
  box-shadow: 0 10px 20px rgba(0, 122, 255, 0.3);
}
.btn-primary:hover { 
  background: var(--accent-hover);
  transform: scale(1.02);
  box-shadow: 0 15px 30px rgba(0, 122, 255, 0.4);
}
.btn-primary:active { transform: scale(0.98); }
.btn-content { display: flex; align-items: center; gap: 10px; }
</style>