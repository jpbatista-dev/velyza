<script setup lang="ts">
import { ref } from 'vue';
import { Mail, Lock, ChevronRight, Loader2, AlertCircle } from 'lucide-vue-next';
import { supabase } from '../../services/supabase'; // Importando nosso serviço configurado

const emit = defineEmits(['login']);

// --- ESTADO REATIVO ---
const email = ref('');
const password = ref('');
const isLoading = ref(false);
const errorMessage = ref('');
const rememberMe = ref(false);

// --- LÓGICA DE LOGIN ---
const handleLogin = async () => {
  // 1. Limpa erros anteriores
  errorMessage.value = '';
  
  // 2. Validação básica de frontend
  if (!email.value || !password.value) {
    errorMessage.value = 'Por favor, preencha todos os campos.';
    return;
  }

  // 3. Inicia estado de carregamento
  isLoading.value = true;

  try {
    // 4. Chamada ao Supabase (O coração da segurança)
    const { data, error } = await supabase.auth.signInWithPassword({
      email: email.value,
      password: password.value,
    });

    if (error) {
      // Tratamento de erros comuns para mensagem amigável
      if (error.message.includes('Invalid login credentials')) {
        throw new Error('E-mail ou senha incorretos.');
      }
      throw error; // Lança outros erros para o catch genérico
    }

    if (data.user) {
      // 5. SUCESSO!
      // Opcional: Aqui poderíamos buscar os dados do profile, 
      // mas vamos deixar o dashboard fazer isso depois.
      
      // Persistência (se "Manter conectado" estiver marcado) é automático no Supabase JS,
      // mas podemos configurar persistência de sessão depois no main.ts se precisar.
      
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

      <div class="form" @keyup.enter="handleLogin">
        
        <Transition name="slide-fade">
          <div v-if="errorMessage" class="error-banner">
            <AlertCircle :size="18" />
            <span>{{ errorMessage }}</span>
          </div>
        </Transition>

        <div class="input-group" :class="{ 'has-error': errorMessage }">
          <Mail :size="18" />
          <input 
            v-model="email" 
            type="email" 
            placeholder="E-mail corporativo" 
            :disabled="isLoading"
            autofocus
          />
        </div>
      
        <div class="input-group" :class="{ 'has-error': errorMessage }">
          <Lock :size="18" />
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

.login-screen {
  height: 100vh;
  margin: 0;
  padding: 0;
  border: none;

  display: flex;
  align-items: center;
  justify-content: center;
  background: radial-gradient(circle at center, #1e1e2e 0%, #0d0d0d 100%);
}

.login-card {
  background: rgba(255, 255, 255, 0.04);
  backdrop-filter: blur(30px);
  -webkit-backdrop-filter: blur(30px);
  border: 1px solid rgba(255, 255, 255, 0.1);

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
  box-shadow: 0 25px 50px rgba(0, 0, 0, 0.5);
}

header {
  text-align: center;
  margin-bottom: 50px;
}

h1 { 
  font-size: 64px;
  font-weight: 800; 
  letter-spacing: -2px;
  margin-bottom: 10px;
  background: linear-gradient(to bottom, #fff, #888);
  -webkit-background-clip: text;
  -webkit-text-fill-color: transparent;
}

p { 
  color: white; 
  font-size: 20px;
  opacity: 0.8;
}

.form {
  width: 100%;
  max-width: 500px;
  display: flex;
  flex-direction: column;
  gap: 20px;
}

.input-group {
  background: rgba(255, 255, 255, 0.06);
  border: 1px solid rgba(255, 255, 255, 0.1);
  border-radius: 20px;
  display: flex;
  align-items: center;
  padding: 0 20px;
  transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
}

.input-group:focus-within {
  border-color: #007aff;
  background: rgba(255, 255, 255, 0.1);
  transform: translateY(-2px);
  box-shadow: 0 10px 20px rgba(0, 122, 255, 0.1);
}

input {
  background: transparent;
  border: none;
  color: white;
  padding: 24px 15px;
  width: 100%;
  outline: none;
  font-size: 18px;
}

/* ---------- OPTIONS: empilhado, centralizado e com cor unificada ---------- */
/* CHANGED: .options passa a ser coluna e centralizada */
.options {
  display: flex;
  flex-direction: column; /* empilha um abaixo do outro */
  align-items: center;    /* centraliza horizontalmente */
  gap: 12px;
  margin-top: 10px;
}

/* CHANGED: estilo do link e do texto do checkbox ficam iguais */
.forgot-link,
.checkbox-container .checkbox-text {
  color: rgb(255, 255, 255);    /* mesma cor pedida */
  opacity: 0.8;
  font-size: 14px;
  text-decoration: underline;
}

/* pequenos ajustes do area do link */
.forgot-password-area {
  text-align: center;
}

/* ---------- CHECKBOX customizado (aumentado) ---------- */
/* CHANGED: container do checkbox com layout em linha */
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

/* CHANGED: input invisível mas focável (acessível) */
.checkbox-container input {
  position: absolute;
  opacity: 0;
  width: 1px;
  height: 1px;
  left: -9999px; /* mantém acessível via label/for behavior */
}

/* CHANGED: tamanho ampliado da caixa do checkbox */
.checkmark {
  width: 28px;   /* aumentado */
  height: 28px;  /* aumentado */
  background: rgba(255, 255, 255, 0.1);
  border: 1px solid rgba(255, 255, 255, 0.2);
  border-radius: 6px;
  position: relative;
  flex: 0 0 auto;
  display: inline-block;
}

/* Checked visual */
.checkbox-container input:checked ~ .checkmark {
  background: #007aff;
  border-color: #007aff;
}

/* Checkmark "tick" */
.checkmark:after {
  content: "";
  position: absolute;
  display: none;
  left: 9px;   /* ajustado para o novo tamanho */
  top: 6px;    /* ajustado para o novo tamanho */
  width: 8px;
  height: 14px;
  border: solid white;
  border-width: 0 2px 2px 0;
  transform: rotate(45deg);
}

.checkbox-container input:checked ~ .checkmark:after {
  display: block;
}

/* ---------- BOTÃO ---------- */
.btn-primary {
  background: #007aff;
  color: white;
  border: none;
  width: 100%;
  padding: 20px;
  border-radius: 20px;
  font-size: 18px;
  font-weight: 600;
  display: flex;
  align-items: center;
  justify-content: center;
  gap: 10px;
  cursor: pointer;
  transition: all 0.3s ease;
  box-shadow: 0 10px 20px rgba(0, 122, 255, 0.3);
}

.btn-primary:hover { 
  background: #0063ce;
  transform: scale(1.02);
  box-shadow: 0 15px 30px rgba(0, 122, 255, 0.4);
}

.btn-primary:active {
  transform: scale(0.98);
}
</style>
