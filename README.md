# Velyza

> Aplicação desktop para ingestão inteligente de dados de vendas, análise de desempenho e controle de estoque — desenvolvida para vendedores que operam em múltiplos marketplaces.

---

## O que é o Velyza?

O Velyza é uma aplicação desktop multiplataforma para vendedores de e-commerce que atuam em múltiplos canais (Mercado Livre, Shopee, Shopify, entre outros) e precisam de uma ferramenta única para:

- **Importar** relatórios de vendas de diferentes marketplaces (XLS/XLSX/CSV) sem formatação manual
- **Deduplicar** dados com versionamento baseado em hash — o mesmo arquivo importado duas vezes nunca gera duplicatas
- **Controlar estoque** em tempo real, com estoque físico, reservado e disponível por SKU
- **Analisar** receita e desempenho via dashboards com agregados mensais por canal
- **Prever** tendências com o motor de analytics integrado
- **Sincronizar** templates e configurações entre instalações via Supabase

O app roda inteiramente na máquina do usuário. Todos os dados são armazenados localmente em SQLite.

---

## Arquitetura
velyza/

├── src/                        # Frontend Vue 3 + TypeScript

│   ├── components/

│   │   └── views/

│   │       └── PredictionsView.vue

│   └── composables/

│       └── useTheme.ts

├── src-tauri/                  # Shell Rust/Tauri

│   └── binaries/

│       └── velyza-core-*       # Core Python compilado

├── app_data/                   # Dados em tempo de execução

│   ├── core/src/

│   │   ├── db.py

│   │   ├── worker.py

│   │   └── analytics.py

│   └── raw/                    # Arquivos importados por hash

├── api.py                      # Entrada Python (sidecar Tauri)

├── maintenance.py              # Reset e manutenção do banco

├── schema.sql                  # Schema do banco (referência)

└── generate_test_data.py       # Gerador de dados de teste

### Como funciona

O frontend (Vue 3) se comunica com o core Python via sidecar do Tauri. O binário `velyza-core` roda como subprocesso e cuida de todo o processamento de dados:
[Vue 3 UI] ──IPC Tauri──► [Shell Rust] ──sidecar──► [Core Python]

│                          │

[Eventos SO]             [Banco SQLite]

[Diálogos de arquivo]   [app_data/raw/]

O core Python opera em três modos:

- `--watch <pasta>` — monitora uma pasta e ingere novos arquivos automaticamente
- `--analytics` — executa o pipeline de analytics e retorna JSON
- `<caminho_arquivo>` — processa um único arquivo sob demanda

---

## Stack Tecnológica

| Camada | Tecnologia |
|---|---|
| Shell Desktop | Tauri v2 (Rust) |
| Frontend | Vue 3 + TypeScript + Vite |
| Componentes UI | Radix Vue + Lucide Icons |
| Gráficos | ApexCharts via vue3-apexcharts |
| Core de Dados | Python 3 (binário compilado via PyInstaller) |
| Banco Local | SQLite via @tauri-apps/plugin-sql |
| Sincronização | Supabase (templates e sync opcional) |
| Persistência | @tauri-apps/plugin-store |

---

## Schema do Banco de Dados

| Tabela | Finalidade |
|---|---|
| `files` | Metadados de cada arquivo: hash, versão, status e contadores de diff |
| `file_rows` | Linhas parseadas por arquivo e versão — usadas para diff e auditoria |
| `inventory_snapshot` | Estado atual do estoque por SKU (físico, reservado, disponível) |
| `canonical_sales` | Registros de vendas deduplicados de todas as fontes |
| `aggregates_monthly` | Agregados de receita e quantidade por mês, marketplace e SKU |
| `templates_local` | Cache local de templates de mapeamento de colunas |

### Decisões de design

**Deduplicação por hash:** Cada arquivo é identificado pelo seu SHA-256. Reimportar o mesmo arquivo é seguro — o sistema detecta e ignora.

**Versionamento:** Quando um arquivo é atualizado, o Velyza cria uma nova versão e calcula o diff (`n_added`, `n_changed`, `n_removed`), preservando o histórico completo.

**Chave de negócio:** Cada venda é identificada pela chave composta `YYYY-MM-DD|sku|store_id|order_id`, garantindo deduplicação entre fontes e versões.

---

## Pré-requisitos

- Node.js 18+
- Rust stable
- Tauri CLI v2
- Python 3.10+ (apenas para desenvolvimento)

---

## Como Executar

```bash
# Clone o repositório
git clone https://github.com/jpbatista-dev/velyza.git
cd velyza

# Instale as dependências
npm install

# Modo desenvolvimento
npm run tauri dev

# Build de produção
npm run tauri build
```

### Manutenção do banco

```bash
python maintenance.py
```

Deleta o banco existente, recria com o schema completo e confirma as tabelas.

### Dados de teste

```bash
python generate_test_data.py
```

Popula o banco com dados sintéticos para desenvolvimento e testes da interface.

---

## Funcionalidades

### Ingestão de Arquivos
- Importação via drag-and-drop ou monitoramento de pasta
- Detecção automática de formato e mapeamento via templates
- Deduplicação por hash — seguro reimportar o mesmo arquivo
- Rastreamento de diff por importação

### Controle de Estoque
- Snapshot em tempo real por SKU
- Estoque físico, reservado e disponível separados
- Atualizado automaticamente a cada ingestão

### Dashboard de Analytics
- Agregados de receita e quantidade por mês, marketplace e SKU
- Comparação entre canais de venda

### Tela de Previsões
- View dedicada para previsão de tendências
- Baseada no histórico canônico de vendas

### Sistema de Temas
- Modo claro/escuro via composable `useTheme.ts`

### Templates
- Cache local de mapeamento de colunas por marketplace
- Sincronização opcional via Supabase

---

## Roadmap

- [ ] Sincronização em tempo real via Supabase
- [ ] Exportação de relatórios em PDF/XLSX
- [ ] Alertas de estoque mínimo
- [ ] Suporte a Americanas, Amazon BR e TikTok Shop
- [ ] Biblioteca pública de templates

---

## Licença

Privado — todos os direitos reservados.
