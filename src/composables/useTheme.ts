import { ref, watch, onMounted } from 'vue';

// Estado global fora da função para ser compartilhado
const isDark = ref(true);

export function useTheme() {
  
  // Função para aplicar as mudanças no DOM
  const applyTheme = () => {
    const html = document.documentElement;
    if (isDark.value) {
      html.classList.remove('light-mode');
      html.classList.add('dark-mode');
    } else {
      html.classList.remove('dark-mode');
      html.classList.add('light-mode');
    }
    // Salva na memória do navegador
    localStorage.setItem('user-theme', isDark.value ? 'dark' : 'light');
  };

  // Alternar
  const toggleTheme = () => {
    isDark.value = !isDark.value;
    applyTheme();
  };

  // Ao iniciar o app, verifica a preferência salva
  onMounted(() => {
    const savedTheme = localStorage.getItem('user-theme');
    if (savedTheme) {
      isDark.value = savedTheme === 'dark';
    } else {
      // Se não tiver salvo, usa a preferência do sistema operacional
      isDark.value = window.matchMedia('(prefers-color-scheme: dark)').matches;
    }
    applyTheme();
  });

  return { isDark, toggleTheme };
}