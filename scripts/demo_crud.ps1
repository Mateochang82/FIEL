<#
.SYNOPSIS
    Recorrido «agregar -> ver en la base -> eliminar -> ver en la base», paso a paso.

.DESCRIPTION
    Hace por la API (Invoke-WebRequest) y comprueba en la base (psql) el ciclo completo de:
      A. un CLIENTE          crear, consultar, eliminar
      B. una REGLA de riesgo  crear, consultar, eliminar
      C. un USUARIO           crear, «eliminar» (queda desactivado: los usuarios no se borran)
      D. el caso en que LA BASE IMPIDE eliminar (clave foránea ON DELETE RESTRICT)
      E. sin sesión (401) y con un rol insuficiente (403)
    Después de cada paso muestra el SELECT en psql y la fila que quedó en la auditoría.

    Los usuarios de demostración se leen de sql\usuarios_demo.csv (único lugar donde están las claves).
    Todo lo que crea lo deja eliminado o desactivado: se puede repetir las veces que se quiera.

.PARAMETER Base
    Dirección de la aplicación. Por defecto http://127.0.0.1:8000

.PARAMETER Pausa
    Espera la tecla Enter antes de cada paso (útil para explicar en la sustentación).

.EXAMPLE
    .\scripts\demo_crud.ps1
    .\scripts\demo_crud.ps1 -Pausa
    .\scripts\demo_crud.ps1 -Base http://127.0.0.1:8010
#>
param(
    [string]$Base = "http://127.0.0.1:8000",
    [switch]$Pausa
)

$ErrorActionPreference = "Stop"
[Console]::OutputEncoding = [System.Text.Encoding]::UTF8
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

# ---------------------------------------------------------------------------------------
# Ayudas
# ---------------------------------------------------------------------------------------
function Paso([string]$titulo) {
    Write-Host ""
    Write-Host ("=" * 88) -ForegroundColor DarkGray
    Write-Host "  $titulo" -ForegroundColor Cyan
    Write-Host ("=" * 88) -ForegroundColor DarkGray
    if ($Pausa) { [void](Read-Host "  (Enter para continuar)") }
}

# Llama a la API y devuelve @{ Codigo = 200; Cuerpo = objeto }. No se detiene si la API responde un error:
# lo muestra, porque varios pasos de la demostración son errores esperados (401, 403, 409).
function Api([string]$Metodo, [string]$Ruta, $Cuerpo = $null, [string]$Token = $null) {
    $cabeceras = @{ Accept = "application/json" }
    if ($Token) { $cabeceras["Authorization"] = "Bearer $Token" }
    $parametros = @{ Method = $Metodo; Uri = "$Base$Ruta"; Headers = $cabeceras; UseBasicParsing = $true }
    if ($null -ne $Cuerpo) {
        $json = $Cuerpo | ConvertTo-Json -Compress
        $parametros["Body"] = [System.Text.Encoding]::UTF8.GetBytes($json)      # UTF-8 explícito: las tildes llegan bien
        $parametros["ContentType"] = "application/json; charset=utf-8"
    }
    $comando = "$Metodo $Ruta"
    if ($null -ne $Cuerpo) {
        $visible = ($Cuerpo | ConvertTo-Json -Compress) -replace '"clave":"[^"]*"', '"clave":"(oculta)"'
        $comando = "$comando   $($visible.Replace('\u003e', '>').Replace('\u003c', '<'))"
    }
    Write-Host "  API  > $comando" -ForegroundColor Yellow
    try {
        $r = Invoke-WebRequest @parametros
        $codigo = [int]$r.StatusCode
        $texto = [System.Text.Encoding]::UTF8.GetString($r.RawContentStream.ToArray())
    } catch [System.Net.WebException] {
        $respuesta = $_.Exception.Response
        if ($null -eq $respuesta) { throw "No hay conexión con $Base. ¿Están encendidos los contenedores?  docker compose up -d" }
        $codigo = [int]$respuesta.StatusCode
        # En un error HTTP, PowerShell deja el cuerpo de la respuesta en ErrorDetails.
        $texto = $null
        if ($_.ErrorDetails -and $_.ErrorDetails.Message) {
            $texto = $_.ErrorDetails.Message
        } else {
            $flujo = $respuesta.GetResponseStream()
            if ($flujo.CanSeek) { $flujo.Position = 0 }
            $lector = New-Object System.IO.StreamReader($flujo, [System.Text.Encoding]::UTF8)
            $texto = $lector.ReadToEnd()
            $lector.Close()
        }
    }
    $objeto = $null
    if ($texto) { $objeto = $texto | ConvertFrom-Json }
    $color = "Green"
    if ($codigo -ge 400) { $color = "Red" }
    Write-Host "  API  < $codigo" -ForegroundColor $color -NoNewline
    if ($codigo -ge 400 -and $objeto.detail) { Write-Host "  $($objeto.detail)" -ForegroundColor $color } else { Write-Host "" }
    return @{ Codigo = $codigo; Cuerpo = $objeto }
}

# Ejecuta SQL en el contenedor db con psql, como dueño del esquema, y muestra el resultado.
function Sql([string]$Consulta) {
    Write-Host "  psql > $Consulta" -ForegroundColor Magenta
    $anterior = $ErrorActionPreference
    $ErrorActionPreference = "Continue"                      # un error de SQL esperado no debe detener el script
    $salida = docker compose exec -T db psql -U creditos_owner -d creditos -P pager=off -c $Consulta 2>&1
    $ErrorActionPreference = $anterior
    foreach ($linea in $salida) { Write-Host "         $linea" }
}

# ---------------------------------------------------------------------------------------
# 0. Preparación
# ---------------------------------------------------------------------------------------
$demo = @{}
foreach ($fila in (Import-Csv (Join-Path $raiz "sql\usuarios_demo.csv") -Encoding UTF8)) { $demo[$fila.rol] = $fila }
$marca = (Get-Date).ToString("HHmmss")

Paso "0. La aplicación responde y la base está conectada"
$salud = Api GET "/health"
if ($salud.Codigo -ne 200) { throw "La aplicación no está sana. Revisa: docker compose ps" }
Write-Host "       $($salud.Cuerpo | ConvertTo-Json -Compress)"

Paso "1. Sin sesión la API no entrega nada (401). Lo decide la base: seguridad.fn_usuario_de_sesion"
[void](Api GET "/api/clientes")

Paso "2. Iniciar sesión como ADMIN. La base compara la clave con su hash bcrypt y entrega un token"
$sesion = Api POST "/api/sesion" @{ usuario = $demo["ADMIN"].nombre_usuario; clave = $demo["ADMIN"].clave }
$admin = $sesion.Cuerpo.token
Write-Host "       usuario=$($sesion.Cuerpo.usuario.nombre_usuario)  rol=$($sesion.Cuerpo.usuario.rol)  nivel=$($sesion.Cuerpo.usuario.nivel)  token=$($admin.Substring(0, 12))... (64 caracteres)"
Write-Host "       En la base NO está el token: solo su huella SHA-256, con la hora de vencimiento."
Sql "SELECT left(token_hash, 16) || '...' AS token_hash, id_usuario, creada_en, expira_en FROM seguridad.sesion ORDER BY creada_en DESC LIMIT 1;"

# ---------------------------------------------------------------------------------------
# A. CLIENTE
# ---------------------------------------------------------------------------------------
Paso "A1. CLIENTE · Antes: cuántos clientes hay en la base"
Sql "SELECT count(*) AS clientes FROM cliente;"

Paso "A2. CLIENTE · AGREGAR por la API (INSERT en la tabla cliente)"
$sector = (Api GET "/api/sectores" $null $admin).Cuerpo | Select-Object -First 1
$nuevo = Api POST "/api/clientes" @{
    tipo_persona = "NATURAL"; tipo_documento = "CC"; numero_documento = "9$marca"; nombre = "Cliente de la Demostración $marca"
    id_sector = $sector.id_sector; ingresos_mensuales = 4500000; gastos_mensuales = 1800000
    fecha_inicio_actividad = "2019-05-20"; correo = "demo$marca@correo.example"; telefono = "300 000 0000"; ciudad = "Barranquilla"
} $admin
$idCliente = $nuevo.Cuerpo.id_cliente
Write-Host "       La API respondió id_cliente = $idCliente"

Paso "A3. CLIENTE · VER EN LA BASE la fila recién creada"
Sql "SELECT id_cliente, nombre, numero_documento, ingresos_mensuales, activo FROM cliente WHERE id_cliente = $idCliente;"

Paso "A4. CLIENTE · La auditoría ya tiene el INSERT: quién (usuario de la aplicación) y con qué rol de la base"
Sql "SELECT fecha, operacion, id_registro, usuario_app, usuario_bd FROM seguridad.vw_auditoria WHERE tabla = 'cliente' AND id_registro = '$idCliente';"

Paso "A5. CLIENTE · ELIMINAR por la API (DELETE). No tiene solicitudes: la base lo permite"
[void](Api DELETE "/api/clientes/$idCliente" $null $admin)

Paso "A6. CLIENTE · VER EN LA BASE que ya no está"
Sql "SELECT count(*) AS filas_con_ese_id FROM cliente WHERE id_cliente = $idCliente;"

Paso "A7. CLIENTE · La auditoría conserva el antes y el después de cada cambio"
Sql "SELECT operacion, datos_antes ->> 'nombre' AS antes, datos_despues ->> 'nombre' AS despues, usuario_app FROM seguridad.vw_auditoria WHERE tabla = 'cliente' AND id_registro = '$idCliente' ORDER BY id_auditoria;"

# ---------------------------------------------------------------------------------------
# B. REGLA
# ---------------------------------------------------------------------------------------
Paso "B1. REGLA · AGREGAR una regla de riesgo por la API"
$codigo = "D$marca".Substring(0, 7)
$regla = Api POST "/api/reglas" @{ codigo = $codigo; nombre = "Regla de la demostración: plazo mayor a 100 meses"; variable = "PLAZO_MESES"; operador = ">"; umbral = 100; puntos = 5; activa = $true } $admin
$idRegla = $regla.Cuerpo.id_regla

Paso "B2. REGLA · VER EN LA BASE"
Sql "SELECT id_regla, codigo, variable, operador, umbral, puntos, activa FROM regla_riesgo WHERE id_regla = $idRegla;"

Paso "B3. REGLA · ELIMINAR por la API"
[void](Api DELETE "/api/reglas/$idRegla" $null $admin)

Paso "B4. REGLA · VER EN LA BASE que ya no está, y su rastro en la auditoría"
Sql "SELECT count(*) AS filas_con_ese_id FROM regla_riesgo WHERE id_regla = $idRegla;"
Sql "SELECT operacion, usuario_app, usuario_bd FROM seguridad.vw_auditoria WHERE tabla = 'regla_riesgo' AND id_registro = '$idRegla' ORDER BY id_auditoria;"

# ---------------------------------------------------------------------------------------
# C. USUARIO
# ---------------------------------------------------------------------------------------
Paso "C1. USUARIO · AGREGAR por la API. La base cifra la clave con bcrypt (seguridad.fn_crear_usuario)"
$usuario = Api POST "/api/usuarios" @{ nombre_usuario = "demo.$marca"; nombre_completo = "Usuario de la demostración"; rol = "ANALISTA"; clave = "Demostracion.2026" } $admin
$idUsuario = $usuario.Cuerpo.id_usuario

Paso "C2. USUARIO · VER EN LA BASE: la clave no está, solo su hash"
Sql "SELECT id_usuario, nombre_usuario, rol, activo, left(clave_hash, 29) || '...' AS clave_hash FROM seguridad.usuario WHERE id_usuario = $idUsuario;"

Paso "C3. USUARIO · ELIMINAR por la API. Los usuarios no se borran: quedan desactivados"
$r = Api DELETE "/api/usuarios/$idUsuario" $null $admin
Write-Host "       $($r.Cuerpo.mensaje)"

Paso "C4. USUARIO · VER EN LA BASE: la fila sigue, con activo = f"
Sql "SELECT id_usuario, nombre_usuario, activo FROM seguridad.usuario WHERE id_usuario = $idUsuario;"

Paso "C5. USUARIO · Ni siquiera el dueño de la base puede borrarlo por psql: un trigger lo impide"
Sql "DELETE FROM seguridad.usuario WHERE id_usuario = $idUsuario;"

# ---------------------------------------------------------------------------------------
# D. LA BASE IMPIDE ELIMINAR
# ---------------------------------------------------------------------------------------
Paso "D1. BORRADO IMPEDIDO · El cliente 1 tiene solicitudes y créditos"
Sql "SELECT c.id_cliente, c.nombre, count(s.id_solicitud) AS solicitudes FROM cliente c LEFT JOIN solicitud_credito s USING (id_cliente) WHERE c.id_cliente = 1 GROUP BY 1, 2;"

Paso "D2. BORRADO IMPEDIDO · Por la API: 409. La base lo impide con una clave foránea ON DELETE RESTRICT"
$r = Api DELETE "/api/clientes/1" $null $admin
Write-Host "       sqlstate=$($r.Cuerpo.sqlstate)  restricción=$($r.Cuerpo.restriccion)"

Paso "D3. BORRADO IMPEDIDO · El mismo DELETE por psql: el error lo da PostgreSQL"
Sql "DELETE FROM cliente WHERE id_cliente = 1;"

Paso "D4. BORRADO IMPEDIDO · El cliente sigue ahí"
Sql "SELECT id_cliente, nombre, activo FROM cliente WHERE id_cliente = 1;"

# ---------------------------------------------------------------------------------------
# E. ROLES
# ---------------------------------------------------------------------------------------
Paso "E1. ROLES · Iniciar sesión como ANALISTA (nivel 1)"
$sesion2 = Api POST "/api/sesion" @{ usuario = $demo["ANALISTA"].nombre_usuario; clave = $demo["ANALISTA"].clave }
$analista = $sesion2.Cuerpo.token

Paso "E2. ROLES · El analista puede consultar clientes (200) pero no ver usuarios ni la auditoría (403)"
[void](Api GET "/api/clientes?buscar=Jorge" $null $analista)
[void](Api GET "/api/usuarios" $null $analista)
[void](Api GET "/api/auditoria" $null $analista)

Paso "F. CERRAR SESIÓN · La base borra la sesión y el mismo token deja de servir (401)"
[void](Api DELETE "/api/sesion" $null $analista)
[void](Api GET "/api/sesion" $null $analista)
[void](Api DELETE "/api/sesion" $null $admin)
Sql "SELECT count(*) AS sesiones_abiertas FROM seguridad.sesion;"

Write-Host ""
Write-Host "Recorrido terminado. Todo lo creado quedó eliminado o desactivado." -ForegroundColor Green
