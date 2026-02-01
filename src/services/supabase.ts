import { createClient } from '@supabase/supabase-js'

const supabaseUrl = import.meta.env.VITE_SUPABASE_URL
const supabaseKey = import.meta.env.VITE_SUPABASE_ANON_KEY

// Validação de sênior: evita que o app quebre sem aviso se o .env sumir
if (!supabaseUrl || !supabaseKey) {
  throw new Error("⚠️ Variáveis de ambiente VITE_SUPABASE_URL ou VITE_SUPABASE_KEY não foram definidas!")
}

export const supabase = createClient(supabaseUrl, supabaseKey)