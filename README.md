# Velyza

> Aplicação desktop para ingestão inteligente de dados de vendas, análise de desempenho e controle de estoque — desenvolvida para vendedores que operam em múltiplos marketplaces.

![Versão](https://img.shields.io/badge/versão-0.1.0-blue)
![Plataforma](https://img.shields.io/badge/plataforma-Linux%20%7C%20Windows%20%7C%20macOS-lightgrey)
![Stack](https://img.shields.io/badge/stack-Tauri%20%7C%20Vue%203%20%7C%20TypeScript%20%7C%20Python-green)
![Licença](https://img.shields.io/badge/licença-privado-red)

---

## O que é o Velyza?

O Velyza é uma aplicação desktop multiplataforma desenvolvida para vendedores de e-commerce que atuam em múltiplos canais (Mercado Livre, Shopee, Shopify, entre outros) e precisam de uma ferramenta única e confiável para:

- **Importar** relatórios de vendas de diferentes marketplaces (XLS/XLSX/CSV) sem formatação manual
- **Deduplicar** dados de forma inteligente com versionamento baseado em hash — o mesmo arquivo importado duas vezes nunca gera registros duplicados
- **Controlar estoque** em tempo real, com estoque físico, reservado e disponível por SKU
- **Analisar** receita e desempenho de vendas via dashboards com agregados mensais por canal
- **Prever** tendências futuras com o motor de analytics integrado
- **Sincronizar** templates e configurações entre instalações via Supabase

O app roda inteiramente na máquina do usuário. Não há dependência de nuvem obrigatória — todos os dados são armazenados localmente em SQLite.

---

## Arquitetura

\`\`\`
velyza/
├── src/                    # Frontend Vue 3 + TypeScript
│   ├── components/
│   │   └── views/
│   │       └── PredictionsView.vue   # Dashboard de previsões e analytics
│   └── composables/
│       └── useTheme.ts               # Sistema de temas (claro/escuro)
│
├── src-tauri/              # Shell Rust/Tauri — integração nativa com o SO
│   └── binaries/
│       └── velyza-core-*   # Core Python compilado (binário embutido)
│
├── app_data/               # Dados em tempo de execução (criado automaticamente)
│   ├── core/src/
│   │   ├── db.py           # Inicialização e gerenciamento do SQLite
│   │   ├── worker.py       # Watcher de arquivos e handler de ingestão
│   │   └── analytics.py    # Motor de analytics (métricas do dashboard)
│   └── raw/                # Arquivos importados (armazenados por hash)
│
├── api.py                  # Ponto de entrada Python — chamado pelo Tauri via sidecar
├── maintenance.py          # Utilitário de reset e manutenção do banco
├── schema.sql              # Schema do banco de dados (referência)
└── generate_test_data.py   # Gerador de dados de teste para desenvolvimento
\`\`\`

### Como funciona

O frontend (Vue 3) se comunica com o core Python através do mecanismo de sidecar do Tauri. O binário Python (\`velyza-core\`) roda como subprocesso e é responsável por todo o processamento pesado de dados:

\`\`\`
[Vue 3 UI] ──IPC Tauri──► [Shell Rust] ──sidecar──► [Core Python]
                                │                          │
                           [Eventos SO]             [Banco SQLite]
                           [Diálogos de arquivo]   [app_data/raw/]
\`\`\`

O core Python opera em três modos:
- \`--watch <pasta>\` — monitora uma pasta e ingere novos arquivos automaticamente
- \`--analytics\` — executa o pipeline completo de analytics e retorna JSON
- \`<caminho_arquivo>\` — processa um único arquivo sob demanda

---

## Stack Tecnológica

| Camada | Tecnologia |
|---|---|
| Shell Desktop | Tauri v2 (Rust) |
| Frontend | Vue 3 + TypeScript + Vite |
| Componentes UI | Radix Vue + Lucide Icons |
| Gráficos | ApexCharts via vue3-apexcharts |
| Core de Dados | Python 3 (binário compilado via PyInstaller) |
| Banco Local | SQLite (via @tauri-apps/plugin-sql) |
| Sincronização | Supabase (templates e sync opcional) |
| Persistência | @tauri-apps/plugin-store (configurações do app) |

---

## Schema do Banco de Dados

O Velyza utiliza um banco SQLite local com as seguintes tabelas:

| Tabela | Finalidade |
|---|---|
| \`files\` | Metadados de cada arquivo importado: hash, versão, status e contadores de diff |
| \`file_rows\` | Todas as linhas parseadas por arquivo e versão — usadas para diff e auditoria |
| \`inventory_snapshot\` | Estado atual do estoque por SKU (físico, reservado, disponível) |
| \`canonical_sales\` | Registros de vendas deduplicados e autoritativos de todas as fontes |
| \`aggregates_monthly\` | Agregados pré-calculados de receita e quantidade por mês, marketplace e SKU |
| \`templates_local\` | Cache local de templates de mapeamento de colunas por formato de marketplace |

### Decisões de design

**Deduplicação por hash:** Cada arquivo importado é identificado pelo seu hash SHA-256. Importar o mesmo arquivo duas vezes é seguro — o sistema detecta a duplicata e ignora o reprocessamento.

**Versionamento:** Quando um arquivo é atualizado (ex.: um marketplace exporta um relatório corrigido), o Velyza cria uma nova versão e calcula um diff (\`n_added\`, \`n_changed\`, \`n_removed\`), preservando o histórico completo.

**Chave de negócio:** Cada linha de venda é identificada pela chave composta \`YYYY-MM-DD|sku|store_id|order_id\`, garantindo deduplicação correta entre fontes e versões.

---

## Pré-requisitos

- Node.js 18+
- Rust (stable)
- Tauri CLI v2
- Python 3.10+ (apenas para desenvolvimento — o binário de produção já está compilado)

---

## Como Executar

\`\`\`bash
# Clone o repositório
git clone https://github.com/jpbatista-dev/velyza.git
cd velyza

# Instale as dependências do frontend
npm install

# Execute em modo de desenvolvimento (hot reload)
npm run tauri dev

# Gere o build de produção
npm run tauri build
\`\`\`

### Manutenção do banco de dados

\`\`\`bash
python maintenance.py
\`\`\`

Deleta o \`app_data/app.sqlite\` existente, recria com o schema completo e confirma as tabelas criadas.

### Gerando dados de teste

\`\`\`bash
python generate_test_data.py
\`\`\`

Popula o banco com dados sintéticos de vendas para desenvolvimento e testes da interface.

---

## Funcionalidades

### Ingestão de Arquivos
- Importação via drag-and-drop ou monitoramento de pasta
- Detecção automática de formato e mapeamento de colunas via templates
- Deduplicação por hash — seguro reimportar o mesmo arquivo
- Rastreamento de diff: registra quantas linhas foram adicionadas, alteradas ou removidas por importação

### Controle de Estoque
- Snapshot em tempo real do estoque por SKU
- Rastreia estoque físico, reservado e disponível separadamente
- Atualizado automaticamente a cada ingestão

### Dashboard de Analytics
- Agregados de receita e quantidade por mês, marketplace e SKU
- Comparação entre canais de venda
- Alimentado pela classe \`AnalyticsEngine\` em Python

### Tela de Previsões
- View dedicada (\`PredictionsView.vue\`) para previsão de tendências
- Baseada no histórico canônico de vendas

### Sistema de Temas
- Suporte completo a modo claro/escuro via composable \`useTheme.ts\`

### Sistema de Templates
- Cache local de templates de mapeamento de colunas por formato de marketplace
- Sincronização opcional via Supabase para compartilhar templates entre dispositivos

---

## Roadmap

- [ ] Sincronização em tempo real via Supabase para múltiplos dispositivos
- [ ] Exportação de relatórios em PDF/XLSX
- [ ] Alertas automáticos para estoque abaixo do mínimo
- [ ] Suporte a mais marketplaces (Americanas, Amazon BR, TikTok Shop)
- [ ] Biblioteca pública de templates via Supabase

---

## Licença

Privado — todos os direitos reservados.
