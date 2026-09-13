# Túnel SSH → Postgres lab en el VPS (puerto local 5433)
# Uso: .\open_tunnel.ps1
# Luego DBeaver: 127.0.0.1:5433 / tesis_lab / tesis_ro (o tesis)

$ErrorActionPreference = "Stop"
$key = Join-Path $env:USERPROFILE ".ssh\id_ed25519_isaac"
if (-not (Test-Path $key)) {
  $key = Join-Path $env:USERPROFILE ".ssh\id_ed25519_amigo"
}
Write-Host "Túnel 5433 -> 127.0.0.1:5433 en VPS (Ctrl+C para cerrar)"
Write-Host "Clave: $key"
ssh -i $key -N -L 5433:127.0.0.1:5433 isaac@72.61.47.236
