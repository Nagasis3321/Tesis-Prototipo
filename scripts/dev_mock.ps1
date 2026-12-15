<#
.SYNOPSIS
Levanta el entorno local de frontend (prototipo/web) con el backend mockeado en el puerto 8000.

.DESCRIPTION
- Si Node/npm está disponible en el equipo (o con -Mode local), inicia `py -3 -m prototipo.mock_api`
  en el puerto 8000 y `npm start` en prototipo/web (:4300).
- Si no hay Node/npm en el host (o con -Mode docker), levanta `prototipo/deploy/docker-compose.mock.yml`
  con `python:3.12-slim` (:8000) + `node:22-bookworm-slim` (:4300).

.EXAMPLE
.\scripts\dev_mock.ps1
.\scripts\dev_mock.ps1 -DelayMs 250
.\scripts\dev_mock.ps1 -Down
#>
param(
  [ValidateSet("auto", "local", "docker")]
  [string]$Mode = "auto",
  [int]$DelayMs = 0,
  [switch]$Detach,
  [switch]$Down
)

$ErrorActionPreference = "Stop"
$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$ComposeFile = Join-Path $RepoRoot "prototipo\deploy\docker-compose.mock.yml"
$WebDir = Join-Path $RepoRoot "prototipo\web"

if ($Down) {
  Write-Host "[dev-mock] Bajando contenedores mock..."
  docker compose -f $ComposeFile down
  exit $LASTEXITCODE
}

if (-not $PSBoundParameters.ContainsKey("DelayMs")) {
  Write-Host ""
  Write-Host "=================================================="
  Write-Host "  Entorno local con backend mockeado (:8000)"
  Write-Host "=================================================="
  Write-Host "Ingresa el tiempo de carga simulado en ms para ver las animaciones:"
  Write-Host "  - 0   = sin tiempo de carga (instantaneo)"
  Write-Host "  - Ej. 400, 1000, 2000"
  while ($true) {
    $rawDelay = (Read-Host "Tiempo de carga (ms) [0]").Trim()
    if ([string]::IsNullOrEmpty($rawDelay)) {
      $DelayMs = 0
      break
    }
    $parsed = 0
    if ([int]::TryParse($rawDelay, [ref]$parsed) -and $parsed -ge 0) {
      $DelayMs = $parsed
      break
    }
    Write-Host "Valor invalido. Ingresa un numero entero mayor o igual a 0." -ForegroundColor Yellow
  }
}

if ($DelayMs -lt 0) {
  $DelayMs = 0
}

$env:MOCK_DELAY_MS = "$DelayMs"
if ($DelayMs -eq 0) {
  Write-Host "[dev-mock] Tiempo de carga: 0 ms (sin espera)"
} else {
  Write-Host "[dev-mock] Tiempo de carga simulado: $DelayMs ms"
}

$HasNpm = $null -ne (Get-Command npm -ErrorAction SilentlyContinue)
$HasPy = $null -ne (Get-Command py -ErrorAction SilentlyContinue)
$HasDocker = $null -ne (Get-Command docker -ErrorAction SilentlyContinue)

if ($Mode -eq "auto") {
  if ($HasNpm -and $HasPy) {
    $Mode = "local"
  } elseif ($HasDocker) {
    $Mode = "docker"
  } else {
    Write-Error "No se encontró npm+py ni docker en el PATH."
  }
}

Write-Host "[dev-mock] Modo seleccionado: $Mode"
Write-Host "[dev-mock] Mock API : http://localhost:8000/v1/health"
Write-Host "[dev-mock] Frontend : http://localhost:4300"

if ($Mode -eq "docker") {
  if (-not $HasDocker) {
    Write-Error "Docker no está disponible en el PATH."
  }
  if ($Detach) {
    docker compose -f $ComposeFile up -d
  } else {
    docker compose -f $ComposeFile up
  }
  exit $LASTEXITCODE
}

# Modo local nativo: py -3 (puerto 8000) + npm start (puerto 4300)
if (-not $HasPy -or -not $HasNpm) {
  Write-Error "Modo 'local' requiere 'py' y 'npm' en el PATH."
}

$ApiProc = $null
try {
  Write-Host "[dev-mock] Iniciando mock_api en :8000..."
  $ApiProc = Start-Process -FilePath "py" -ArgumentList "-3", "-m", "prototipo.mock_api" -WorkingDirectory $RepoRoot -PassThru -NoNewWindow

  $NodeModules = Join-Path $WebDir "node_modules"
  if (-not (Test-Path $NodeModules)) {
    Write-Host "[dev-mock] Instalando dependencias en prototipo/web..."
    Push-Location $WebDir
    npm install
    Pop-Location
  }

  Write-Host "[dev-mock] Iniciando ng serve en :4300 (Ctrl+C para detener todo)..."
  Push-Location $WebDir
  npm start
  Pop-Location
} finally {
  if ($ApiProc -and -not $ApiProc.HasExited) {
    Write-Host "[dev-mock] Deteniendo mock_api (PID $($ApiProc.Id))..."
    Stop-Process -Id $ApiProc.Id -Force -ErrorAction SilentlyContinue
  }
}
