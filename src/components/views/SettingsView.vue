<script setup lang="ts">
import { ref, onMounted } from 'vue';
import { 
  User, Mail, Phone, Moon, Sun, 
  ExternalLink, ShieldCheck, Camera, Check, Pencil, Trash2, ChevronLeft, Loader2
} from 'lucide-vue-next';
import { open as openBrowser } from '@tauri-apps/plugin-shell';
import { supabase } from '../../services/supabase';

// 1. IMPORTA O CONTROLE DE TEMA GLOBAL
import { useTheme } from '../../composables/useTheme'; 

const emit = defineEmits(['back']);

// 2. USA O ESTADO GLOBAL (Não cria estado local para tema)
const { isDark, toggleTheme } = useTheme(); 

// --- ESTADOS ---
const isLoading = ref(true);
const isSaving = ref(false);
const isEditing = ref(false);
const showAuthModal = ref(false);
const passwordConfirm = ref('');

const userData = ref({
  id: '',
  displayId: '',
  username: '',
  full_name: '',
  email: '',
  phone: '',
  role: '',
  company_name: '',
});

// --- BUSCAR DADOS ---
const fetchUserProfile = async () => {
  try {
    isLoading.value = true;
    const { data: { user }, error: authError } = await supabase.auth.getUser();
    
    if (authError || !user) throw new Error("Sessão expirada.");

    const { data, error } = await supabase
      .from('profiles')
      .select(`id, full_name, email, phone, role, companies ( name )`)
      .eq('id', user.id)
      .single();

    if (error) throw error;

    userData.value = {
      id: data.id,
      displayId: data.id.split('-')[0].toUpperCase(),
      username: data.email ? data.email.split('@')[0] : 'usuario',
      full_name: data.full_name || 'Usuário sem nome',
      email: data.email || '',
      phone: data.phone || '',
      role: data.role === 'admin' ? 'Administrador Sênior' : 'Operador',
      company_name: Array.isArray(data.companies) ? data.companies[0]?.name : (data.companies as any)?.name || 'Velyza HQ'
    };
  } catch (error: any) {
    console.error("Erro perfil:", error);
  } finally {
    isLoading.value = false;
  }
};

onMounted(fetchUserProfile);

// --- AÇÕES ---
const validatePassword = async () => {
  if (!passwordConfirm.value) return;
  try {
    const { data: { user } } = await supabase.auth.getUser();
    const { error } = await supabase.auth.signInWithPassword({
      email: user?.email || '',
      password: passwordConfirm.value,
    });

    if (error) throw new Error("Senha incorreta.");

    isEditing.value = true;
    showAuthModal.value = false;
    passwordConfirm.value = '';
  } catch (error: any) {
    alert(error.message);
    passwordConfirm.value = '';
  }
};

const saveData = async () => {
  try {
    isSaving.value = true;
    const { error } = await supabase
      .from('profiles')
      .update({
        phone: userData.value.phone,
        full_name: userData.value.full_name
      })
      .eq('id', userData.value.id);

    if (error) throw error;

    alert("Dados atualizados com sucesso!");
    isEditing.value = false;
  } catch (error: any) {
    alert("Erro ao salvar: " + error.message);
  } finally {
    isSaving.value = false;
  }
};

const handleEditClick = () => {
  if (!isEditing.value) showAuthModal.value = true;
  else saveData();
};

const deleteAccount = async () => {
  await openBrowser('https://velyza.com/account/delete-request');
};
</script>

<template>
  <div class="settings-screen">
    
    <header class="macos-header">
      <div class="header-left">
        <button @click="emit('back')" class="back-btn">
          <ChevronLeft :size="20" />
        </button>
        <span class="app-title">Ajustes de Conta</span>
      </div>
      
      <div class="theme-switch-wrapper">
        <Sun v-if="!isDark" :size="16" class="icon-theme" />
        <Moon v-else :size="16" class="icon-theme" />
        <label class="switch">
          <input type="checkbox" :checked="isDark" @change="toggleTheme">
          <span class="slider round"></span>
        </label>
      </div>
    </header>

    <div v-if="isLoading" class="loading-overlay">
      <div class="loading-content">
        <Loader2 class="spinner" :size="32" stroke-width="1.5" />
        <p class="loading-text">Sincronizando com Velyza Cloud</p>
      </div>
    </div>

    <main v-else class="settings-container custom-scroll">
      
      <section class="glass-card profile-main">
        <div class="avatar-wrapper">
          <div class="avatar-circle">
            <User :size="60" />
            <button class="edit-photo-btn"><Camera :size="14" /></button>
          </div>
        </div>

        <div class="profile-titles">
          <div class="username-row">
            <h1>@{{ userData.username }}</h1>
            <span class="user-id">({{ userData.displayId }})</span>
          </div>
          <p class="company-name">{{ userData.company_name }}</p>
          <div class="badge-role">
            <ShieldCheck :size="12" /> {{ userData.role }}
          </div>
        </div>
      </section>

      <section class="glass-card info-grid">
        <div class="section-title">Informações de Contato</div>
        
        <div class="input-field">
          <label><User :size="14" /> Nome Completo</label>
          <input v-model="userData.full_name" :disabled="!isEditing" type="text">
        </div>

        <div class="input-field">
          <label><Mail :size="14" /> E-mail (Não editável)</label>
          <input v-model="userData.email" disabled type="email">
        </div>

        <div class="input-field">
          <label><Phone :size="14" /> Telefone</label>
          <input v-model="userData.phone" :disabled="!isEditing" type="text" placeholder="(00) 00000-0000">
        </div>

        <div class="actions-area">
          <button 
            :disabled="isSaving"
            :class="['btn-primary-ios', isEditing ? 'save' : 'edit']" 
            @click="handleEditClick"
          >
            <Loader2 v-if="isSaving" :size="16" class="spinner" />
            <component v-else :is="isEditing ? Check : Pencil" :size="16" />
            {{ isEditing ? 'Confirmar Alterações' : 'Editar Informações' }}
          </button>
        </div>
      </section>

      <section class="danger-zone">
        <p>Precisa encerrar sua jornada?</p>
        <button class="btn-outline-red" @click="deleteAccount">
          <Trash2 :size="14" /> Deletar minha conta permanentemente
          <ExternalLink :size="12" />
        </button>
      </section>

    </main>

    <Transition name="fade">
      <div v-if="showAuthModal" class="modal-overlay">
        <div class="glass-card auth-modal">
          <h3>Confirmar Identidade</h3>
          <p>Para alterar seus dados sensíveis, insira sua senha atual.</p>
          <input 
            v-model="passwordConfirm" 
            type="password" 
            placeholder="Sua senha" 
            class="modal-input"
            @keyup.enter="validatePassword"
          >
          <div class="modal-buttons">
            <button @click="showAuthModal = false; passwordConfirm = ''" class="btn-link">Cancelar</button>
            <button @click="validatePassword" class="btn-primary-small">Validar</button>
          </div>
        </div>
      </div>
    </Transition>

  </div>
</template>

<style scoped>
/* NOTA: As variáveis globais (var(--bg-app), etc.) 
  já estão definidas no App.vue (reset global).
  Aqui apenas as consumimos.
*/

.settings-screen {
  height: 100vh;
  /* Fundo reativo ao tema global */
  background: var(--bg-app); 
  color: var(--text-primary);
  display: flex;
  flex-direction: column;
  overflow: hidden;
  transition: background 0.3s, color 0.3s;
}

/* HEADER */
.macos-header {
  height: 60px;
  background: var(--bg-header);
  backdrop-filter: blur(20px);
  border-bottom: 1px solid var(--border-color);
  display: flex; align-items: center; justify-content: space-between;
  padding: 0 20px;
  transition: background 0.3s, border-color 0.3s;
}
.header-left { display: flex; align-items: center; gap: 15px; }
.back-btn { background: none; border: none; color: var(--text-primary); cursor: pointer; opacity: 0.7; transition: 0.2s; }
.back-btn:hover { opacity: 1; transform: translateX(-2px); }
.app-title { font-weight: 600; font-size: 15px; letter-spacing: -0.01em; color: var(--text-primary); }

/* LOADING */
.loading-overlay {
  position: absolute; top: 60px; left: 0; right: 0; bottom: 0;
  display: flex; align-items: center; justify-content: center;
  background: var(--bg-app); /* Cobre a tela com a cor certa do tema */
  z-index: 10;
}
.loading-content { display: flex; flex-direction: column; align-items: center; gap: 16px; }
.spinner { color: var(--accent-color); opacity: 0.8; animation: spin 1.2s infinite; }
.loading-text { font-size: 14px; font-weight: 500; color: var(--text-muted); letter-spacing: 0.02em; }

/* CONTAINER PRINCIPAL */
.settings-container {
  flex: 1;
  padding: 40px 20px;
  max-width: 800px;
  margin: 0 auto;
  width: 100%;
  overflow-y: auto;
}

/* CARDS DE VIDRO (Adaptáveis) */
.glass-card {
  background: var(--bg-card);
  backdrop-filter: blur(30px);
  border: 1px solid var(--border-color);
  border-radius: 24px;
  padding: 30px;
  margin-bottom: 24px;
  box-shadow: 0 4px 24px rgba(0,0,0,0.03); 
  transition: background 0.3s, border-color 0.3s;
}

/* PERFIL */
.profile-main { display: flex; align-items: center; gap: 30px; }
.avatar-circle {
  width: 110px; height: 110px;
  background: var(--bg-input); /* Melhor contraste no light mode */
  border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  position: relative;
  border: 2px solid var(--border-color);
  color: var(--text-primary);
}
.edit-photo-btn {
  position: absolute; bottom: 0; right: 0;
  background: var(--accent-color); border: none; color: white;
  width: 32px; height: 32px; border-radius: 50%;
  display: flex; align-items: center; justify-content: center;
  cursor: pointer; box-shadow: 0 4px 10px rgba(0,0,0,0.3);
}

.username-row { display: flex; align-items: center; gap: 10px; }
.username-row h1 { font-size: 28px; margin: 0; font-weight: 700; color: var(--text-primary); }
.user-id { color: var(--text-muted); font-family: monospace; font-size: 16px; }
.company-name { font-size: 18px; margin: 5px 0; color: var(--text-secondary); }
.badge-role {
  display: inline-flex; align-items: center; gap: 6px;
  background: rgba(0, 122, 255, 0.15);
  color: #0A84FF; padding: 4px 12px;
  border-radius: 20px; font-size: 12px; font-weight: 600;
}

/* CAMPOS DE FORMULÁRIO (Inputs alinhados) */
.section-title { font-size: 14px; text-transform: uppercase; color: var(--text-muted); letter-spacing: 0.1em; margin-bottom: 25px; font-weight: 700; }
.input-field { margin-bottom: 20px; }
.input-field label { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--text-secondary); margin-bottom: 8px; }

.input-field input {
  width: 100%; /* Agora respeita as margens graças ao box-sizing global */
  background: var(--bg-input);
  border: 1px solid var(--border-color);
  border-radius: 12px; 
  padding: 14px; 
  color: var(--text-primary);
  font-size: 15px; 
  transition: all 0.3s;
}
.input-field input:focus { border-color: var(--accent-color); outline: none; background: var(--bg-card); }
.input-field input:disabled { opacity: 0.6; cursor: not-allowed; border-style: dashed; }

/* BOTÕES */
.btn-primary-ios {
  width: 100%; padding: 16px; border-radius: 16px; border: none;
  font-size: 15px; font-weight: 600; cursor: pointer;
  display: flex; align-items: center; justify-content: center; gap: 10px;
  transition: 0.3s;
}
.btn-primary-ios.edit { 
  background: var(--bg-input); 
  color: var(--text-primary); 
  border: 1px solid transparent; 
}
.btn-primary-ios.edit:hover { border-color: var(--border-color-strong); }

.btn-primary-ios.save { background: #30d158; color: white; box-shadow: 0 10px 20px rgba(48, 209, 88, 0.2); }
.btn-primary-ios:hover { transform: translateY(-2px); opacity: 0.9; }

/* DANGER ZONE */
.danger-zone { text-align: center; margin-top: 20px; padding-bottom: 50px; }
.danger-zone p { color: var(--text-muted); font-size: 14px; }
.btn-outline-red {
  background: transparent; border: 1px solid rgba(255, 69, 58, 0.3);
  color: #ff453a; padding: 12px 20px; border-radius: 12px;
  cursor: pointer; display: inline-flex; align-items: center; gap: 10px;
  font-size: 13px; transition: 0.2s;
}
.btn-outline-red:hover { background: rgba(255, 69, 58, 0.1); border-color: #ff453a; }

/* SWITCH TEMA */
.icon-theme { color: var(--text-primary); }
.theme-switch-wrapper { display: flex; align-items: center; }
.switch { position: relative; display: inline-block; width: 44px; height: 24px; margin: 0 10px; }
.switch input { opacity: 0; width: 0; height: 0; }
.slider {
  position: absolute; cursor: pointer; top: 0; left: 0; right: 0; bottom: 0;
  background-color: var(--bg-input); 
  transition: .4s; border-radius: 34px; border: 1px solid var(--border-color);
}
.slider:before {
  position: absolute; content: ""; height: 18px; width: 18px;
  left: 2px; bottom: 2px; background-color: var(--text-primary); transition: .4s; border-radius: 50%;
}
input:checked + .slider { background-color: #30d158; border-color: #30d158; }
input:checked + .slider:before { transform: translateX(20px); background-color: white; }

/* MODAL */
.modal-overlay {
  position: fixed; top: 0; left: 0; width: 100%; height: 100%;
  background: rgba(0,0,0,0.6); backdrop-filter: blur(5px);
  display: flex; align-items: center; justify-content: center; z-index: 100;
}
.auth-modal { max-width: 400px; text-align: center; background: var(--bg-card); color: var(--text-primary); }
.modal-input {
  width: 100%; padding: 12px; border-radius: 10px; 
  background: var(--bg-input); border: 1px solid var(--border-color); 
  color: var(--text-primary); margin: 20px 0;
}
.modal-buttons { display: flex; justify-content: flex-end; gap: 10px; }
.btn-link { background: none; border: none; color: var(--text-secondary); cursor: pointer; opacity: 0.8; }
.btn-primary-small { background: #007aff; border: none; color: white; padding: 8px 20px; border-radius: 8px; cursor: pointer; }

/* SCROLLBAR */
.custom-scroll::-webkit-scrollbar { width: 6px; }
.custom-scroll::-webkit-scrollbar-thumb { background: var(--border-color); border-radius: 10px; }

/* ANIMAÇÕES */
@keyframes spin { from { transform: rotate(0deg); } to { transform: rotate(360deg); } }
.fade-enter-active, .fade-leave-active { transition: opacity 0.4s ease; }
.fade-enter-from, .fade-leave-to { opacity: 0; }
</style>