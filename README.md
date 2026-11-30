# ASSISTENTE INTELIGENTE DE ATIVIDADES

Aplicativo web completo, moderno e responsivo para gestão inteligente de atividades, cronogramas diários, importação de planilhas e comandos de voz com inteligência artificial.

---

## 🌟 Funcionalidades Principais

### 1. Importação de Planilhas (Excel e Smartsheet)
- **Copiar e Colar Direto:** Selecione qualquer tabela no Excel ou Smartsheet, copie (Ctrl+C) e cole (Ctrl+V) diretamente no aplicativo.
- **Upload de Arquivos:** Suporte a arquivos `.xlsx`, `.xls` e `.csv`.
- **Mapeamento Heurístico Inteligente:** Reconhecimento automático de colunas (Atividade, Projeto, Responsável, Prioridade, % Concluído, Data Início, Data Entrega, Status, Grupo, Notas).
- **Preservação de Hierarquia:** Detecção automática de grupos, fases e recuos/subtarefas vinculadas.
- **Auto-cadastro de Integrantes:** Membros citados na planilha são automaticamente adicionados à equipe.

### 2. Entrada por Áudio & Reconhecimento de Voz
- **Gravação em Tempo Real Gratuita:** Utiliza a Web Speech API no navegador em português (`pt-BR`) sem consumir nenhum token de API externa.
- **Processamento de Linguagem Natural (NLP):**
  - Identifica comandos para criar novas tarefas, atualizar status para "Concluída", prorrogar prazos e delegar tarefas para membros da equipe.
  - Reconhece datas relativas ("hoje", "amanhã", "dia 30", "próxima sexta-feira", etc.).
- **Prevenção de Duplicidades:** Algoritmo de similaridade textual (Fuzzy Matching) que detecta quando uma tarefa parecida já existe e abre diálogo para escolher entre atualizar ou criar nova.

### 3. Montagem Automática do Cronograma Diário
- **Visualização Operacional Diária:**
  - O que preciso fazer hoje;
  - Entregas dos próximos dias;
  - Atividades em andamento;
  - Alerta de atividades atrasadas (com contagem de dias em atraso).
- **Regra Rígida de Integridade:** Não inventa datas nem altera prazos originais sem autorização expressa.
- **Distribuição Sugerida para Atividades Sem Prazo:** Motor que sugere distribuição equilibrada de carga de trabalho para atividades sem data, aguardando aprovação com 1 clique do gestor.

### 4. Delegação e Gestão de Equipe
- Cadastro de membros da equipe com cor visual, cargo e e-mail.
- Identificação de Responsável Principal (Owner) vs. Delegado (Executor).
- Dropdown de delegação rápida diretamente na tabela de atividades.
- Visão individual da carga de trabalho de cada membro (Total, Em curso, Atrasadas e Concluídas).

### 5. Visualizações do Painel
- **Meu Cronograma Diário:** Foco nas prioridades imediatas.
- **Calendário Semanal e Mensal:** Matriz interativa com visualização dos prazos em cada dia.
- **Todas as Atividades:** Tabela dinâmica com filtros rápidos por status (Minhas, Delegadas, Em andamento, Atrasadas, Concluídas, Sem prazo), busca em tempo real e árvore de subtarefas.
- **Equipe & Delegação:** Cards com métricas de cada integrante.

### 6. Assistente IA Integrado
- Chat lateral com chips de perguntas rápidas:
  - *"O que preciso fazer hoje?"*
  - *"O que tenho para entregar dia 30?"*
  - *"Quais atividades posso delegar?"*
  - *"O que está atrasado?"*
  - *"Quais atividades estão com cada responsável?"*
  - *"Como está minha programação desta semana?"*
- Motor híbrido: respostas locais instantâneas com 0 custo de token + suporte opcional a chave de API Gemini para expansão generativa.

---

## 🚀 Como Executar

O servidor já se encontra ativo na porta 8000.
Para acessar a qualquer momento:

```bash
# Navegar até a pasta do projeto
cd "assistente-atividades"

# Iniciar o servidor
python run.py
```

Acesse em seu navegador:
👉 **[http://localhost:8000](http://localhost:8000)**

Para acessar via celular na mesma rede Wi-Fi, basta abrir o IP da máquina na porta 8000 (ex: `http://192.168.x.x:8000`).

---

## 🌐 Publicação no GitHub e Deploy na Vercel

O projeto está 100% estruturado para deploy serverless na Vercel:

1. **Repositório GitHub:** Execute `publish_github.bat` ou siga o passo a passo em [DEPLOY_VERCEL.md](DEPLOY_VERCEL.md).
2. **Deploy na Vercel:**
   - Acesse [https://vercel.com/new](https://vercel.com/new)
   - Conecte sua conta do GitHub e importe o repositório `assistente-atividades`.
   - Clique em **Deploy**.
3. O `vercel.json` roteia automaticamente a interface estática e os endpoints Python FastAPI serverless em `/api/index.py`.
