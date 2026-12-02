<#
.SYNOPSIS
    Deja todo abierto antes de exponer: Docker, contenedores, navegador, documentos, editor y terminal.

.DESCRIPTION
    1. Abre Docker Desktop si no está encendido y espera a que responda.
    2. Levanta los contenedores (docker compose up -d) y comprueba /health.
    3. Abre en el navegador la portada, el ingreso y /docs.
    4. Abre en GitHub el repositorio, el diagrama ER y la carpeta sql/ (si el repositorio tiene remoto).
    5. Abre el diagrama ER, la presentación y el informe (los que existan en docs/).
    6. Abre VS Code con los archivos clave.
    7. Abre Windows Terminal con dos pestañas: una en la carpeta del proyecto y otra ya dentro de psql.

    No necesita internet, salvo el paso 4 (las páginas de GitHub).

.PARAMETER Puerto
    Puerto de la aplicación en este computador. Por defecto 8000 (o el de la variable APP_PORT).

.PARAMETER Simular
    No abre nada: solo comprueba Docker y muestra lo que abriría. Sirve para revisar antes de la sustentación.

.EXAMPLE
    .\scripts\abrir_todo.ps1
    .\scripts\abrir_todo.ps1 -Puerto 8010
    .\scripts\abrir_todo.ps1 -Simular
#>
param(
    [int]$Puerto = 0,
    [switch]$Simular
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz
if ($Puerto -eq 0) { if ($env:APP_PORT) { $Puerto = [int]$env:APP_PORT } else { $Puerto = 8000 } }
$env:APP_PORT = "$Puerto"
$base = "http://127.0.0.1:$Puerto"

function Titulo([string]$texto) { Write-Host ""; Write-Host "== $texto" -ForegroundColor Cyan }
function Bien([string]$texto) { Write-Host "   OK   $texto" -ForegroundColor Green }
function Aviso([string]$texto) { Write-Host "   OJO  $texto" -ForegroundColor Yellow }

# Abre un archivo, una dirección o un programa (o solo lo anuncia si se pidió -Simular).
function Abrir([string]$que, [string[]]$argumentos = @()) {
    if ($Simular) { Write-Host "   (simulado) abriría: $que $($argumentos -join ' ')"; return }
    try {
        if ($argumentos.Count -gt 0) { Start-Process -FilePath $que -ArgumentList $argumentos } else { Start-Process $que }
        Write-Host "   abierto: $que"
    } catch {
        Aviso "No se pudo abrir $que : $($_.Exception.Message)"
    }
}

function DockerResponde {
    $anterior = $ErrorActionPreference
    $ErrorActionPreference = "Continue"
    docker info --format "{{.ServerVersion}}" 2>$null | Out-Null
    $ok = ($LASTEXITCODE -eq 0)
    $ErrorActionPreference = $anterior
    return $ok
}

# ---------------------------------------------------------------------------------------
Titulo "1. Docker Desktop"
if (DockerResponde) {
    Bien "Docker ya responde."
} else {
    $ejecutable = Join-Path $env:ProgramFiles "Docker\Docker\Docker Desktop.exe"
    if (-not (Test-Path $ejecutable)) { throw "No se encontró Docker Desktop en $ejecutable" }
    if ($Simular) {
        Aviso "Docker no responde. (simulado) abriría: $ejecutable"
    } else {
        Write-Host "   Docker no responde: abriendo Docker Desktop y esperando (hasta 3 minutos)..."
        Start-Process $ejecutable
        $limite = (Get-Date).AddMinutes(3)
        while (-not (DockerResponde) -and (Get-Date) -lt $limite) { Start-Sleep -Seconds 3; Write-Host "." -NoNewline }
        Write-Host ""
        if (-not (DockerResponde)) {
            Aviso "Docker Desktop no arrancó. Si muestra «The file cannot be accessed by the system»:"
            Write-Host "        1) cierra Docker Desktop (clic derecho en el ícono de la ballena, Quit);"
            Write-Host "        2) RENOMBRA estas dos carpetas (no las borres):"
            Write-Host "             $env:LOCALAPPDATA\Docker\run"
            Write-Host "             $env:LOCALAPPDATA\docker-secrets-engine"
            Write-Host "        3) abre Docker Desktop otra vez."
            Write-Host "        NUNCA uses «Reset to factory defaults»: borra las imágenes y los volúmenes (los datos)."
            throw "Docker no está disponible."
        }
        Bien "Docker ya responde."
    }
}

# ---------------------------------------------------------------------------------------
Titulo "2. Contenedores (app y db) en el puerto $Puerto"
if ($Simular) {
    Write-Host "   (simulado) ejecutaría: docker compose up -d"
} else {
    docker compose up -d
    if ($LASTEXITCODE -ne 0) { throw "docker compose up -d falló. Revisa: docker compose logs" }
}
$sana = $false
$limite = (Get-Date).AddSeconds(90)
do {
    try {
        $r = Invoke-WebRequest -Uri "$base/health" -UseBasicParsing -TimeoutSec 3
        if ($r.StatusCode -eq 200) { $sana = $true }
    } catch { Start-Sleep -Seconds 2 }
} while (-not $sana -and (Get-Date) -lt $limite -and -not $Simular)
if ($sana) { Bien "$base/health responde 200: la API y la base están conectadas." } else { Aviso "$base/health no responde todavía. Revisa: docker compose ps   y   docker compose logs app" }
if (DockerResponde) { docker compose ps --format "table {{.Name}}\t{{.Status}}\t{{.Ports}}" }

# ---------------------------------------------------------------------------------------
Titulo "3. Navegador: portada, ingreso y documentación de la API"
Abrir "$base/"
Abrir "$base/ingresar"
Abrir "$base/docs"

# ---------------------------------------------------------------------------------------
Titulo "4. GitHub: repositorio, diagrama ER y carpeta sql/"
$ErrorActionPreference = "Continue"                  # git escribe en stderr si no hay remoto: no debe detener el script
$remoto = (git remote get-url origin 2>$null)
$ErrorActionPreference = "Stop"
if ($remoto) {
    $web = $remoto -replace '^git@github\.com:', 'https://github.com/' -replace '\.git$', ''
    $rama = (git rev-parse --abbrev-ref HEAD)
    Abrir $web
    Abrir "$web/blob/$rama/docs/diagrama_er.png"
    Abrir "$web/tree/$rama/sql"
} else {
    Aviso "El repositorio todavía no tiene remoto (git remote add origin <URL>). Se omite este paso."
}

# ---------------------------------------------------------------------------------------
Titulo "5. Documentos: diagrama ER, arquitectura, presentación e informe"
foreach ($archivo in @("docs\diagrama_er.png", "docs\arquitectura.png", "docs\presentacion.pptx", "docs\informe.pdf")) {
    $ruta = Join-Path $raiz $archivo
    if (Test-Path $ruta) { Abrir $ruta } else { Aviso "Todavía no existe $archivo" }
}

# ---------------------------------------------------------------------------------------
Titulo "6. VS Code con los archivos clave"
$code = Get-Command code -ErrorAction SilentlyContinue
if ($code) {
    $clave = @("docker-compose.yml", "sql\01_schema.sql", "sql\02_functions.sql", "sql\03_procedures.sql", "sql\05_triggers.sql",
               "app\src\main.py", "app\src\db.py", "app\src\rutas\solicitudes.py", "docs\CHULETA_TERMINAL.md") | Where-Object { Test-Path (Join-Path $raiz $_) }
    Abrir $code.Source (@("`"$raiz`"") + ($clave | ForEach-Object { "`"$(Join-Path $raiz $_)`"" }))
} else {
    Aviso "No se encontró el comando «code» (VS Code)."
}

# ---------------------------------------------------------------------------------------
Titulo "7. Terminal: una pestaña en el proyecto y otra dentro de psql"
$psql = "docker compose exec db psql -U creditos_owner -d creditos"
$wt = Get-Command wt -ErrorAction SilentlyContinue
if ($wt) {
    # Dos pestañas de Windows Terminal. El «;» suelto separa las órdenes de wt;
    # el «;» que es de PowerShell (dentro de -Command) se escribe «\;» para que wt no lo corte.
    Abrir $wt.Source @("-w", "new", "new-tab", "--title", "Proyecto", "-d", "`"$raiz`"", "powershell", "-NoExit", "-Command", "`$env:APP_PORT='$Puerto'\; docker compose ps",
                        ";", "new-tab", "--title", "psql", "-d", "`"$raiz`"", "powershell", "-NoExit", "-Command", "$psql")
} else {
    Abrir "powershell" @("-NoExit", "-Command", "Set-Location '$raiz'; `$env:APP_PORT='$Puerto'; docker compose ps")
    Abrir "powershell" @("-NoExit", "-Command", "Set-Location '$raiz'; $psql")
}

Write-Host ""
Write-Host "Listo. Los usuarios de demostración están en sql\usuarios_demo.csv y los comandos en docs\CHULETA_TERMINAL.md" -ForegroundColor Green
