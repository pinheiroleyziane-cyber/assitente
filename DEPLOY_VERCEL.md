# Guia de Publicação no GitHub e Implantação na Vercel

Este guia detalha o passo a passo para colocar o **ASSISTENTE INTELIGENTE DE ATIVIDADES** online na **Vercel** através do **GitHub**.

---

## 📋 Arquivos Já Preparados no Projeto

O projeto já contém toda a estrutura exigida pela Vercel:

1. `vercel.json` — Configuração de rotas e redirecionamento de `/api/*` para o runtime serverless Python e `/` para a interface estática.
2. `requirements.txt` — Dependências Python necessárias (FastAPI, Uvicorn, Python-Multipart, Openpyxl, HTTPX).
3. `api/index.py` — Ponto de entrada (*serverless handler*) da API na Vercel.
4. `.gitignore` — Impede envio de banco de dados SQLite local, caches e arquivos temporários.
5. `app/database.py` — Configurado para utilizar `/tmp/atividades.db` automaticamente quando executado na Vercel, com seed automático de dados de demonstração no primeiro boot.

---

## 🚀 Passo 1: Publicar no GitHub

### Opção A: Usando o Script Automático (Recomendado se tiver Git instalado)
1. Dê um duplo clique no arquivo `publish_github.bat` (ou execute `./publish_github.ps1` no PowerShell).
2. O script inicializará o Git local, adicionará todos os arquivos e criará o commit inicial.
3. Cole a URL do repositório que você criou no GitHub (ex: `https://github.com/seu-usuario/assistente-atividades.git`).
4. O script enviará o código automaticamente para a branch `main`.

### Opção B: Manualmente via Terminal Git
```bash
# 1. Navegue até a pasta do projeto
cd "C:\Users\Viana e Moura\assistente-atividades"

# 2. Inicialize o Git
git init

# 3. Adicione todos os arquivos
git add .

# 4. Crie o primeiro commit
git commit -m "feat: Assistente Inteligente de Atividades pronto para Vercel"

# 5. Defina a branch principal como main
git branch -M main

# 6. Conecte ao seu repositório no GitHub (crie em https://github.com/new)
git remote add origin https://github.com/SEU-USUARIO/assistente-atividades.git

# 7. Envie os arquivos
git push -u origin main
```

### Opção C: Sem Git (Upload Direto no GitHub)
1. Acesse [github.com/new](https://github.com/new) e crie um repositório chamado `assistente-atividades`.
2. Na página do repositório criado, clique no link **"uploading an existing file"**.
3. Arraste e solte todos os arquivos e pastas da pasta `assistente-atividades` (exceto `atividades.db`).
4. Clique em **"Commit changes"**.

---

## 🌐 Passo 2: Implantar na Vercel

1. Acesse **[https://vercel.com](https://vercel.com)** e faça login (pode usar sua conta do GitHub).
2. Clique no botão **"Add New..."** e selecione **"Project"** (ou acesse [https://vercel.com/new](https://vercel.com/new)).
3. Na lista de repositórios do GitHub, localize `assistente-atividades` e clique em **"Import"**.
4. Nas configurações do projeto:
   - **Framework Preset:** Deixe como *Other*.
   - **Root Directory:** `./` (raiz do projeto).
   - **Environment Variables (Opcional):** Se desejar habilitar a IA Generativa do Gemini para respostas avançadas no chat, adicione a variável `GEMINI_API_KEY` com sua chave. Caso contrário, não precisa preencher nada (o app funciona 100% gratuito com inteligência local!).
5. Clique em **"Deploy"**.

Em cerca de 1 a 2 minutos, a Vercel gerará o seu link de produção HTTPS (por exemplo: `https://assistente-atividades.vercel.app`), gratuito, seguro e acessível em qualquer computador, tablet ou celular!

---

## 💡 Como Funciona o Banco de Dados na Vercel (Serverless)

- **Armazenamento no Vercel Serverless:** As funções da Vercel operam em ambiente *read-only*, com permissão de escrita apenas na pasta `/tmp`. O aplicativo já detecta o ambiente Vercel automaticamente (`os.environ.get("VERCEL")`) e cria o banco em `/tmp/atividades.db`.
- **Persistência em Nuvem Definitiva (Produção):** Se no futuro você quiser manter dados salvos permanentemente mesmo após semanas de inatividade sem reset do `/tmp`, o projeto pode ser conectado gratuitamente ao **Turso** (SQLite em nuvem distribuído) ou **Supabase / Neon** (PostgreSQL gratuito) apenas alterando a string de conexão em `database.py`.
