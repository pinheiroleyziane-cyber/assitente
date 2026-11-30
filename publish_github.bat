@echo off
chcp 65001 >nul
echo =======================================================
echo   ASSISTENTE INTELIGENTE DE ATIVIDADES
echo   Assistente de Publicacao no GitHub
echo =======================================================
echo.

where git >nul 2>nul
if %ERRORLEVEL% neq 0 (
    echo [AVISO] O Git nao foi encontrado no seu PATH.
    echo Para publicar no GitHub, instale o Git para Windows em:
    echo https://git-scm.com/download/win
    echo.
    echo Apos instalar, execute este script novamente.
    echo.
    pause
    exit /b 1
)

echo [1/4] Inicializando repositorio Git local...
if not exist ".git" (
    git init
)

echo.
echo [2/4] Adicionando arquivos e preparando commit...
git add .
git commit -m "feat: Assistente Inteligente de Atividades para Vercel"

echo.
echo [3/4] Configuracao da branch principal (main)...
git branch -M main

echo.
echo =======================================================
echo   Crie um novo repositorio vazio no GitHub:
echo   https://github.com/new
echo   (Nao marque README, .gitignore nem licenca)
echo =======================================================
echo.
set /p REPO_URL="Cole a URL do seu repositorio GitHub (ex: https://github.com/usuario/repo.git): "

if "%REPO_URL%"=="" (
    echo [INFO] URL nao informada. O commit local foi salvo com sucesso!
    echo Quando tiver a URL, execute:
    echo   git remote add origin SUA_URL
    echo   git push -u origin main
    echo.
    pause
    exit /b 0
)

git remote remove origin >nul 2>nul
git remote add origin %REPO_URL%

echo.
echo [4/4] Enviando codigo para o GitHub...
git push -u origin main

if %ERRORLEVEL% equ 0 (
    echo.
    echo =======================================================
    echo   SUCESSO! Projeto publicado no GitHub.
    echo   Agora acesse https://vercel.com/new e importe o projeto!
    echo =======================================================
) else (
    echo.
    echo [ERRO] Falha no push. Verifique se voce esta autenticado no GitHub.
)

echo.
pause
