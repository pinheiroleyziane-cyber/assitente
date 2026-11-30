# Script PowerShell para publicar o Assistente Inteligente de Atividades no GitHub
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8

Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host "  ASSISTENTE INTELIGENTE DE ATIVIDADES" -ForegroundColor White
Write-Host "  Publicação no GitHub & Vercel" -ForegroundColor Yellow
Write-Host "=======================================================" -ForegroundColor Cyan
Write-Host ""

$gitCmd = Get-Command git -ErrorAction SilentlyContinue

if (-not $gitCmd) {
    Write-Host "[AVISO] O Git não está instalado ou não está no PATH." -ForegroundColor Yellow
    Write-Host "Para publicar no GitHub, você pode:" -ForegroundColor White
    Write-Host "1. Baixar e instalar o Git em: https://git-scm.com/download/win" -ForegroundColor Cyan
    Write-Host "2. Ou compactar esta pasta em .ZIP e fazer upload direto no GitHub: https://github.com/new" -ForegroundColor Cyan
    Write-Host ""
    Read-Host "Pressione Enter para continuar..."
    exit
}

Write-Host "[1/4] Inicializando repositório Git local..." -ForegroundColor Green
if (-not (Test-Path ".git")) {
    git init
}

Write-Host "[2/4] Adicionando arquivos e criando commit..." -ForegroundColor Green
git add .
git commit -m "feat: Assistente Inteligente de Atividades pronto para Vercel"

Write-Host "[3/4] Configurando branch 'main'..." -ForegroundColor Green
git branch -M main

Write-Host ""
Write-Host "Crie um repositório vazio em https://github.com/new (sem README nem .gitignore)" -ForegroundColor Yellow
$repoUrl = Read-Host "Cole a URL do repositório no GitHub (ex: https://github.com/seu-usuario/seu-repo.git)"

if ([string]::IsNullOrWhiteSpace($repoUrl)) {
    Write-Host "[INFO] Commit local registrado. Para enviar mais tarde, execute:" -ForegroundColor Cyan
    Write-Host "  git remote add origin SUA_URL" -ForegroundColor White
    Write-Host "  git push -u origin main" -ForegroundColor White
    exit
}

git remote remove origin 2>$null
git remote add origin $repoUrl.Trim()

Write-Host "[4/4] Enviando código para o GitHub..." -ForegroundColor Green
git push -u origin main

if ($LASTEXITCODE -eq 0) {
    Write-Host ""
    Write-Host "=======================================================" -ForegroundColor Green
    Write-Host "  SUCESSO! Código enviado para o GitHub!" -ForegroundColor White
    Write-Host "  Agora acesse: https://vercel.com/new e importe o repositório!" -ForegroundColor Yellow
    Write-Host "=======================================================" -ForegroundColor Green
} else {
    Write-Host ""
    Write-Host "[ERRO] Não foi possível fazer push. Verifique se o repositório existe e se suas credenciais do GitHub estão configuradas." -ForegroundColor Red
}
