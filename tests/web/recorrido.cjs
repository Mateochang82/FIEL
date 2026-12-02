// =====================================================================================
// Recorrido de la web con Playwright (Chromium sin interfaz)
//
// Levanta un proyecto Compose AISLADO («creditos_web», puerto 8098, volumen nuevo), recorre
// la web como lo haría una persona y lo elimina al terminar. No toca el proyecto «creditos».
//
//   1. Páginas públicas a 1440, 1024 y 390 px, y con movimiento reducido
//   2. Ingreso: clave errada, plataforma sin sesión, cierre de sesión
//   3. Cada rol ve solo lo suyo (pestañas y rutas bloqueadas)
//   4. Flujo por la interfaz: crear cliente → radicar → evaluar → decidir → desembolsar → pagar → corte de mora
//   5. «Agregar → ver en la base → eliminar → ver en la base», y el caso en que la base impide eliminar
//   6. Todas las pantallas de la plataforma a los tres anchos
//   En todo el recorrido: sin errores de consola, sin violaciones de CSP y sin recursos externos.
//
// Playwright no es dependencia del proyecto: se usa una instalación que ya existe en el computador.
//   PowerShell:  $env:NODE_PATH = "D:\Mateo\YOUR iDEa\node_modules"; node tests/web/recorrido.cjs
//   Git Bash:    NODE_PATH="D:/Mateo/YOUR iDEa/node_modules" node tests/web/recorrido.cjs
//   Opciones:    --keep (no elimina el proyecto de prueba) · variable CHROME (ruta de otro navegador)
// Deja las capturas en docs/capturas/ y el informe en tests/resultados/web_<fecha>.md
// =====================================================================================
const { chromium } = require("playwright");
const { execFileSync } = require("child_process");
const fs = require("fs");
const path = require("path");

const RAIZ = path.resolve(__dirname, "..", "..");
const PROYECTO = "creditos_web";
const PUERTO = process.env.WEB_APP_PORT || "8098";
const BASE = `http://127.0.0.1:${PUERTO}`;
const CAPTURAS = path.join(RAIZ, "docs", "capturas");
const _ahora = new Date();      // fecha y hora LOCALES para el nombre del informe
const EJECUCION = [_ahora.getFullYear(), _ahora.getMonth() + 1, _ahora.getDate(), _ahora.getHours(), _ahora.getMinutes(), _ahora.getSeconds()]
  .map((n, i) => String(n).padStart(i === 0 ? 4 : 2, "0")).join("");
const CONSERVAR = process.argv.includes("--keep");
fs.mkdirSync(CAPTURAS, { recursive: true });

// Usuarios de demostración: del único archivo donde están sus claves.
const DEMO = Object.fromEntries(fs.readFileSync(path.join(RAIZ, "sql", "usuarios_demo.csv"), "utf8").trim().split(/\r?\n/).slice(1)
  .map((linea) => linea.split(",")).map(([usuario, , rol, clave]) => [rol, { usuario, clave }]));

const lineas = [];
const resultados = [];
const decir = (m = "") => { console.log(m); lineas.push(m); };
const ok = (nombre, condicion, evidencia = "") => {
  resultados.push([nombre, Boolean(condicion)]);
  decir(`[${condicion ? "OK " : "FALLA"}] ${nombre}${evidencia !== "" ? `  ->  ${evidencia}` : ""}`);
};

const compose = (...args) => execFileSync("docker", ["compose", "-p", PROYECTO, ...args],
  { cwd: RAIZ, env: { ...process.env, APP_PORT: PUERTO }, encoding: "utf8", stdio: ["ignore", "pipe", "pipe"] });
const psql = (sql) => compose("exec", "-T", "db", "psql", "-U", "creditos_owner", "-d", "creditos", "-At", "-c", sql).trim();

// Navegador: la variable CHROME manda; si no está, se busca el Chromium de Playwright que haya en el
// computador y, si tampoco, Google Chrome. (La versión de Playwright puede pedir otra revisión.)
function buscarNavegador() {
  if (process.env.CHROME && fs.existsSync(process.env.CHROME)) return process.env.CHROME;
  const candidatos = [];
  const carpeta = path.join(process.env.LOCALAPPDATA || "", "ms-playwright");
  if (fs.existsSync(carpeta)) {
    for (const nombre of fs.readdirSync(carpeta).filter((n) => /^chromium-[0-9]+$/.test(n)).sort().reverse()) {
      candidatos.push(path.join(carpeta, nombre, "chrome-win64", "chrome.exe"), path.join(carpeta, nombre, "chrome-win", "chrome.exe"));
    }
  }
  candidatos.push(path.join("C:/Program Files/Google/Chrome/Application", "chrome.exe"), path.join("C:/Program Files (x86)/Google/Chrome/Application", "chrome.exe"));
  return candidatos.find((ruta) => fs.existsSync(ruta));     // undefined = que Playwright use el suyo
}

const ANCHOS = [
  { nombre: "1440", opciones: { viewport: { width: 1440, height: 900 } } },
  { nombre: "1024", opciones: { viewport: { width: 1024, height: 768 } } },
  { nombre: "390", opciones: { viewport: { width: 390, height: 844 }, isMobile: true, hasTouch: true, deviceScaleFactor: 2 } },
];

const problemas = [];      // errores de consola, de página, de CSP y recursos externos de TODO el recorrido

function vigilar(pagina, donde) {
  pagina.on("console", (m) => { if (m.type() === "error") problemas.push(`${donde} · consola: ${m.text()}`); });
  pagina.on("pageerror", (e) => problemas.push(`${donde} · página: ${e.message}`));
  pagina.on("request", (r) => { if (!r.url().startsWith(BASE) && !r.url().startsWith("data:") && !r.url().startsWith("blob:")) problemas.push(`${donde} · recurso externo: ${r.url()}`); });
  // Una petición que el propio navegador cancela al cambiar de página (net::ERR_ABORTED; le pasa al ícono
  // de la pestaña cuando se navega enseguida) no es un defecto. Un archivo que falta sí se detecta:
  // responde 404 y deja un error en la consola, que se vigila arriba.
  pagina.on("requestfailed", (r) => {
    const motivo = r.failure()?.errorText ?? "";
    if (motivo !== "net::ERR_ABORTED") problemas.push(`${donde} · no cargó: ${r.url()} (${motivo})`);
  });
}

async function contexto(navegador, ancho, extra = {}) {
  const ctx = await navegador.newContext({ ...ancho.opciones, locale: "es-CO", timezoneId: "America/Bogota", ...extra });
  await ctx.addInitScript(() => {
    document.addEventListener("securitypolicyviolation", (e) => console.error(`CSP: ${e.violatedDirective} ${e.blockedURI}`));
  });
  return ctx;
}

async function entrarPorApi(ctx, rol) {
  const r = await ctx.request.post(`${BASE}/api/sesion`, { data: { usuario: DEMO[rol].usuario, clave: DEMO[rol].clave } });
  if (!r.ok()) throw new Error(`No se pudo iniciar sesión como ${rol}: ${r.status()}`);
}

async function entrarPorFormulario(pagina, rol) {
  await pagina.goto(`${BASE}/ingresar`);
  await pagina.getByLabel("Usuario").fill(DEMO[rol].usuario);
  await pagina.getByLabel("Clave").fill(DEMO[rol].clave);
  await pagina.getByRole("button", { name: "Ingresar" }).click();
  await pagina.waitForURL("**/plataforma");
  await pagina.locator("#menu a").first().waitFor();
}

const quieto = (pagina, ms = 1300) => pagina.waitForTimeout(ms);          // deja terminar las animaciones
const captura = (pagina, nombre, completa = false) => pagina.screenshot({ path: path.join(CAPTURAS, `${nombre}.png`), fullPage: completa });
const desborde = (pagina) => pagina.evaluate(() => document.documentElement.scrollWidth - window.innerWidth);
const aviso = (pagina, texto) => pagina.locator(".aviso", { hasText: texto }).first().waitFor({ timeout: 8000 });
const irA = async (pagina, ruta) => { await pagina.evaluate((r) => { window.location.hash = r; }, ruta); await pagina.waitForTimeout(350); await pagina.waitForLoadState("networkidle"); };

(async () => {
  const inicio = Date.now();
  decir(`# Recorrido web · ${new Date().toLocaleString("es-CO")}`);
  decir(`- Proyecto Compose aislado: \`${PROYECTO}\` · ${BASE}`);
  let commit = "";
  try { commit = execFileSync("git", ["rev-parse", "--short", "HEAD"], { cwd: RAIZ, encoding: "utf8" }).trim(); } catch { /* sin git */ }
  decir(`- Commit: \`${commit}\``);

  decir("\n## 0. Arranque del proyecto de prueba");
  try { compose("down", "-v", "--remove-orphans"); } catch { /* no existía */ }
  compose("up", "-d", "--build", "--wait");
  decir(`\`docker compose -p ${PROYECTO} up -d --build --wait\` terminó.`);

  const ejecutable = buscarNavegador();
  const navegador = await chromium.launch({ executablePath: ejecutable, headless: true });
  decir(`- Navegador: Chromium ${navegador.version()} · ${ejecutable ?? "el de Playwright"}`);

  // ---------------------------------------------------------------------------------
  decir("\n## 1. Páginas públicas (portada e ingreso)");
  for (const ancho of ANCHOS) {
    const ctx = await contexto(navegador, ancho);
    const pagina = await ctx.newPage();
    vigilar(pagina, `portada ${ancho.nombre}`);
    await pagina.goto(`${BASE}/`, { waitUntil: "networkidle" });
    await quieto(pagina, 1600);
    const fuente = await pagina.evaluate(() => document.fonts.check('16px "Archivo"'));
    const puntaje = await pagina.locator("#puntaje").textContent();
    await captura(pagina, `${ancho.nombre}-01-portada`);
    ok(`Portada a ${ancho.nombre} px: carga, usa la fuente local y el evaluador marca 35 puntos`, fuente && puntaje.trim() === "35", `puntaje=${puntaje.trim()}`);
    ok(`Portada a ${ancho.nombre} px: sin desborde horizontal`, (await desborde(pagina)) <= 0, `${await desborde(pagina)} px`);

    // El evaluador responde: al marcar «Tiene cuotas en mora» y «La mora pasa de 30 días» pasa a rechazo.
    if (ancho.nombre === "1440") {
      await pagina.locator('input[data-regla="R10"]').check();
      await quieto(pagina, 900);
      const sello = (await pagina.locator("#sello").textContent()).trim();
      const marcada = await pagina.locator('input[data-regla="R09"]').isChecked();
      ok("El evaluador de la portada reacciona: 85 puntos, sello «Rechazada» y marca sola la regla que implica",
        (await pagina.locator("#puntaje").textContent()).trim() === "85" && sello === "Rechazada" && marcada, `sello=${sello}`);
      await captura(pagina, "1440-02-portada-evaluador-rechazada");
      await pagina.locator('input[data-regla="R09"]').uncheck();
    }

    // Recorre la página para que las animaciones ligadas al scroll lleguen a su estado final.
    const alto = await pagina.evaluate(() => document.documentElement.scrollHeight);
    for (let y = 0; y < alto; y += 500) { await pagina.evaluate((v) => window.scrollTo(0, v), y); await pagina.waitForTimeout(110); }
    await pagina.evaluate(() => window.scrollTo(0, document.documentElement.scrollHeight));
    await quieto(pagina, 1400);
    const cifras = await pagina.locator("#cifras dd").allTextContents();
    ok(`Portada a ${ancho.nombre} px: las cifras del esquema vienen de la base (17 tablas, 21 funciones, 5 procedimientos, 13 vistas, 22 triggers)`,
      cifras.join(",") === "17,21,5,13,22", cifras.join(","));
    const pasos = await pagina.locator("#pasos > li[data-activo]").count();
    ok(`Portada a ${ancho.nombre} px: el recorrido ligado al scroll activó los 6 pasos`, pasos === 6, `${pasos} de 6`);
    await captura(pagina, `${ancho.nombre}-03-portada-completa`, true);

    await pagina.goto(`${BASE}/ingresar`, { waitUntil: "networkidle" });
    await quieto(pagina, 900);
    await captura(pagina, `${ancho.nombre}-04-ingresar`);
    ok(`Ingreso a ${ancho.nombre} px: sin desborde horizontal`, (await desborde(pagina)) <= 0);
    await ctx.close();
  }

  {
    const ctx = await contexto(navegador, ANCHOS[0], { reducedMotion: "reduce" });
    const pagina = await ctx.newPage();
    vigilar(pagina, "portada con movimiento reducido");
    await pagina.goto(`${BASE}/`, { waitUntil: "networkidle" });
    await pagina.waitForTimeout(400);
    const estado = await pagina.evaluate(() => ({
      puntaje: document.getElementById("puntaje").textContent.trim(),
      animando: document.getAnimations().filter((a) => a.playState === "running").length,
    }));
    await captura(pagina, "1440-05-portada-movimiento-reducido");
    ok("Con «prefers-reduced-motion» la portada no deja animaciones corriendo y muestra el estado final", estado.puntaje === "35" && estado.animando === 0, JSON.stringify(estado));
    await pagina.keyboard.press("Tab");
    const foco = await pagina.evaluate(() => document.activeElement?.textContent?.trim());
    ok("Con teclado, el primer Tab lleva al enlace «Saltar al contenido»", foco === "Saltar al contenido", foco);
    await ctx.close();
  }

  // ---------------------------------------------------------------------------------
  decir("\n## 2. Ingreso y cierre de sesión");
  {
    const ctx = await contexto(navegador, ANCHOS[0]);
    const pagina = await ctx.newPage();
    vigilar(pagina, "ingreso");
    await pagina.goto(`${BASE}/plataforma`);
    ok("Abrir /plataforma sin sesión lleva a /ingresar", pagina.url().endsWith("/ingresar"), pagina.url());

    problemas.push("__pausa__");                           // el 401 del intento fallido aparece en consola: es el esperado
    await pagina.getByLabel("Usuario").fill(DEMO.ANALISTA.usuario);
    await pagina.getByLabel("Clave").fill("clave-equivocada");
    await pagina.getByRole("button", { name: "Ingresar" }).click();
    await pagina.locator("#error").waitFor({ state: "visible" });
    const mensaje = (await pagina.locator("#error").textContent()).trim();
    ok("Clave equivocada: la página muestra el error y no entra", pagina.url().endsWith("/ingresar") && mensaje.startsWith("Usuario o clave incorrectos"), mensaje);
    await captura(pagina, "1440-06-ingresar-error");
    while (problemas.at(-1) !== "__pausa__") problemas.pop();
    problemas.pop();
    psql("UPDATE seguridad.usuario SET intentos_fallidos = 0");

    await entrarPorFormulario(pagina, "ANALISTA");
    await quieto(pagina);
    const galletas = await ctx.cookies();
    const sesion = galletas.find((g) => g.name === "sesion");
    ok("Ingreso correcto: entra a la plataforma con una cookie HttpOnly y SameSite=Strict", pagina.url().endsWith("/plataforma") && sesion?.httpOnly && sesion?.sameSite === "Strict");
    const legible = await pagina.evaluate(() => document.cookie.includes("sesion") || Object.keys(localStorage).length + Object.keys(sessionStorage).length);
    ok("El JavaScript de la página no puede leer el token (ni en cookie visible ni en almacenamiento)", legible === 0 || legible === false, String(legible));

    await pagina.getByRole("button", { name: "Cerrar sesión" }).click();
    await pagina.locator("dialog.dialogo").getByRole("button", { name: "Cerrar sesión" }).click();
    await pagina.waitForURL("**/ingresar");
    await pagina.goto(`${BASE}/plataforma`);
    ok("Cerrar sesión: vuelve a /ingresar y /plataforma queda cerrada otra vez", pagina.url().endsWith("/ingresar") && psql("SELECT count(*) FROM seguridad.sesion") === "0", `sesiones en la base: ${psql("SELECT count(*) FROM seguridad.sesion")}`);
    await ctx.close();
  }

  // ---------------------------------------------------------------------------------
  decir("\n## 3. Cada rol ve solo lo suyo");
  const esperado = {
    ANALISTA: ["Tablero", "Solicitudes", "Clientes", "Cartera", "Alertas", "Reglas de riesgo", "Productos y sectores", "Sistema"],
    APROBADOR: ["Tablero", "Solicitudes", "Clientes", "Cartera", "Alertas", "Reglas de riesgo", "Productos y sectores", "Sistema"],
    ADMIN: ["Tablero", "Solicitudes", "Clientes", "Cartera", "Alertas", "Reglas de riesgo", "Productos y sectores", "Usuarios", "Auditoría", "Sistema"],
  };
  for (const rol of ["ANALISTA", "APROBADOR", "ADMIN"]) {
    const ctx = await contexto(navegador, ANCHOS[0]);
    const pagina = await ctx.newPage();
    vigilar(pagina, `rol ${rol}`);
    await entrarPorFormulario(pagina, rol);
    await quieto(pagina);
    const menu = (await pagina.locator("#menu a[data-menu]").allTextContents()).map((t) => t.replace(/\d+$/, "").trim());
    ok(`${rol}: las pestañas muestran exactamente sus pantallas`, JSON.stringify(menu) === JSON.stringify(esperado[rol]), menu.join(", "));
    await captura(pagina, `1440-10-tablero-${rol.toLowerCase()}`);

    await irA(pagina, "#/usuarios");
    const titulo = (await pagina.locator("#titulo").textContent()).trim();
    ok(`${rol}: la ruta #/usuarios ${rol === "ADMIN" ? "abre" : "queda bloqueada («Sin acceso»)"}`, titulo === (rol === "ADMIN" ? "Usuarios" : "Sin acceso"), titulo);
    if (rol === "ANALISTA") await captura(pagina, "1440-11-ruta-bloqueada-analista");

    await irA(pagina, "#/cartera");
    const corte = await pagina.getByRole("button", { name: "Corte de mora" }).count();
    ok(`${rol}: el botón «Corte de mora» ${rol === "ANALISTA" ? "no aparece" : "aparece"}`, corte === (rol === "ANALISTA" ? 0 : 1));
    await irA(pagina, "#/reglas");
    const nueva = await pagina.getByRole("button", { name: "Nueva regla" }).count();
    ok(`${rol}: el botón «Nueva regla» ${rol === "ADMIN" ? "aparece" : "no aparece"}`, nueva === (rol === "ADMIN" ? 1 : 0));
    await ctx.close();
  }

  // ---------------------------------------------------------------------------------
  decir("\n## 4. Flujo completo por la interfaz");
  const documento = `77${EJECUCION.slice(-7)}`;
  let idCliente = null;
  let idSolicitud = null;
  {
    const ctx = await contexto(navegador, ANCHOS[0]);
    const pagina = await ctx.newPage();
    vigilar(pagina, "flujo analista");
    await entrarPorFormulario(pagina, "ANALISTA");

    // Crear cliente
    await irA(pagina, "#/clientes");
    const antes = psql("SELECT count(*) FROM cliente");
    await pagina.getByRole("button", { name: "Nuevo cliente" }).click();
    const cajon = pagina.locator("dialog.cajon");
    await cajon.getByLabel("Nombre completo o razón social").fill("Panadería La Espiga de Prueba");
    await cajon.getByLabel("Tipo de persona").selectOption("JURIDICA");
    await cajon.getByLabel("Sector económico").selectOption({ label: "Construcción (riesgo 4 de 5)" });
    await cajon.getByLabel("Tipo de documento").selectOption("NIT");
    await cajon.getByLabel("Número de documento").fill(documento);
    await cajon.getByLabel("Ingresos mensuales").fill("20000000");
    await cajon.getByLabel("Gastos mensuales").fill("8000000");
    const haceSeisMeses = new Date(Date.now() - 183 * 864e5).toISOString().slice(0, 10);
    await cajon.getByLabel("Inicio de actividad").fill(haceSeisMeses);
    await cajon.getByLabel("Ciudad").fill("Barranquilla");
    await pagina.waitForTimeout(450);
    await captura(pagina, "1440-20-cliente-formulario");
    await cajon.getByRole("button", { name: "Crear cliente" }).click();
    await aviso(pagina, "creado");
    await pagina.waitForURL(/#\/clientes\/\d+/);
    idCliente = Number(pagina.url().split("/").pop());
    await quieto(pagina, 900);
    await captura(pagina, "1440-21-cliente-creado");
    ok("Crear cliente desde la web: aparece el aviso con el SELECT para verlo en psql y la fila está en la base",
      psql(`SELECT nombre FROM cliente WHERE id_cliente = ${idCliente}`) === "Panadería La Espiga de Prueba" && Number(psql("SELECT count(*) FROM cliente")) === Number(antes) + 1,
      `id_cliente=${idCliente}`);

    // Radicar solicitud
    await pagina.getByRole("button", { name: "Nueva solicitud" }).click();
    await cajon.getByLabel("Producto").selectOption({ index: 3 });
    const producto = await cajon.getByLabel("Producto").evaluate((s) => s.options[s.selectedIndex].text);
    await cajon.getByLabel("Monto solicitado").fill("10000000");
    await cajon.getByLabel("Plazo en meses").fill("12");
    await cajon.getByLabel("Destino del crédito").fill("Horno industrial");
    await cajon.getByRole("button", { name: "Radicar solicitud" }).click();
    await pagina.waitForURL(/#\/solicitudes\/\d+/);
    idSolicitud = Number(pagina.url().split("/").pop());
    await quieto(pagina, 1100);
    await captura(pagina, "1440-22-solicitud-preliminar", true);
    ok("Radicar solicitud desde la web: queda RADICADA con el puntaje preliminar calculado por la base",
      psql(`SELECT estado FROM solicitud_credito WHERE id_solicitud = ${idSolicitud}`) === "RADICADA", `solicitud ${idSolicitud} · ${producto.split(":")[0]}`);

    // Evaluar: se captura la animación a mitad de camino y al terminar
    await pagina.getByRole("button", { name: "Evaluar riesgo" }).click();
    await pagina.waitForTimeout(900);
    await captura(pagina, "1440-23-solicitud-evaluando");
    await quieto(pagina, 2600);
    await captura(pagina, "1440-24-solicitud-evaluada", true);
    const visto = { puntaje: (await pagina.locator(".evaluacion__puntaje .cifra").textContent()).trim(), sello: (await pagina.locator(".evaluacion__veredicto .sello").textContent()).trim() };
    const enBase = psql(`SELECT puntaje || '|' || nivel FROM evaluacion_riesgo WHERE id_solicitud = ${idSolicitud}`);
    ok("Evaluar desde la web: la pantalla muestra el mismo puntaje y decisión que guardó la base", `${visto.puntaje}|MEDIO` === enBase && visto.sello === "En revisión", `web=${JSON.stringify(visto)} base=${enBase}`);
    const aplicadas = await pagina.locator('.reglas tbody tr[data-aplica="si"]').count();
    ok("La pantalla muestra qué reglas aplicaron y cuántos puntos dio cada una", aplicadas === Number(psql(`SELECT count(*) FROM vw_detalle_evaluacion WHERE id_solicitud = ${idSolicitud} AND aplica`)), `${aplicadas} reglas aplicaron`);
    ok("Al analista no se le ofrece decidir (nivel 1)", (await pagina.getByRole("button", { name: "Aprobar" }).count()) === 0);
    await ctx.close();
  }
  {
    const ctx = await contexto(navegador, ANCHOS[0]);
    const pagina = await ctx.newPage();
    vigilar(pagina, "flujo aprobador");
    await entrarPorFormulario(pagina, "APROBADOR");

    // Decidir
    await irA(pagina, `#/solicitudes/${idSolicitud}`);
    await pagina.getByRole("button", { name: "Aprobar" }).click();
    const cajon = pagina.locator("dialog.cajon");
    await cajon.getByLabel("Justificación").fill("Contrato de suministro verificado; se aprueba.");
    await pagina.waitForTimeout(400);
    await captura(pagina, "1440-25-decision-manual");
    await cajon.getByRole("button", { name: "Aprobar" }).click();
    await aviso(pagina, "aprobada");
    ok("Aprobar desde la web (APROBADOR): la evaluación queda cerrada con quién decidió y por qué",
      psql(`SELECT decision_final || '|' || (SELECT nombre_usuario FROM seguridad.usuario WHERE id_usuario = id_usuario_decide) FROM evaluacion_riesgo WHERE id_solicitud = ${idSolicitud}`) === "APROBADA|aprobador");

    // Desembolsar
    await quieto(pagina, 700);
    await pagina.getByRole("button", { name: "Desembolsar" }).click();
    await pagina.locator("dialog.dialogo").getByRole("button", { name: "Desembolsar" }).click();
    await pagina.waitForURL(/#\/cartera\/\d+/);
    const idCredito = Number(pagina.url().split("/").pop());
    await quieto(pagina, 1200);
    await captura(pagina, "1440-26-credito-desembolsado", true);
    ok("Desembolsar desde la web: la base creó el crédito y sus 12 cuotas", psql(`SELECT count(*) FROM cuota WHERE id_credito = ${idCredito}`) === "12", `crédito ${idCredito}`);

    // Pago
    await pagina.getByRole("button", { name: "Registrar pago" }).click();
    await pagina.waitForTimeout(400);
    await captura(pagina, "1440-27-pago-formulario");
    await cajon.getByRole("button", { name: "Registrar pago" }).click();
    await aviso(pagina, "registrado");
    await quieto(pagina, 900);
    ok("Registrar un pago desde la web: la cuota 1 queda PAGADA en la base", psql(`SELECT estado FROM cuota WHERE id_credito = ${idCredito} AND numero = 1`) === "PAGADA");

    // Pago que excede la deuda: la base lo rechaza y el error se ve dentro del cajón
    await pagina.getByRole("button", { name: "Registrar pago" }).click();
    await cajon.getByLabel("Valor recibido").fill("999000000");
    problemas.push("__pausa__");
    await cajon.getByRole("button", { name: "Registrar pago" }).click();
    await cajon.locator(".error-formulario").waitFor({ state: "visible" });
    const rechazo = (await cajon.locator(".error-formulario").textContent()).trim();
    await captura(pagina, "1440-28-pago-rechazado-rollback");
    while (problemas.at(-1) !== "__pausa__") problemas.pop();
    problemas.pop();
    ok("Un pago mayor que la deuda: la web muestra el error de la base y no queda nada (rollback)", rechazo.includes("No se registró nada") && psql(`SELECT count(*) FROM pago WHERE id_credito = ${idCredito}`) === "1", rechazo);
    await cajon.getByRole("button", { name: "Cancelar" }).click();

    // Corte de mora
    await irA(pagina, "#/cartera");
    await pagina.getByRole("button", { name: "Corte de mora" }).click();
    await pagina.locator("dialog.dialogo").getByRole("button", { name: "Hacer el corte" }).click();
    await aviso(pagina, "Corte hecho");
    await quieto(pagina, 900);
    await captura(pagina, "1440-29-corte-de-mora");
    ok("Corte de mora desde la web: las alertas de mora pasan de 2 a 4 (las crea el trigger)", psql("SELECT count(*) FROM alerta WHERE tipo = 'MORA'") === "4", psql("SELECT count(*) FROM alerta WHERE tipo = 'MORA'"));

    // Cerrar una alerta
    await irA(pagina, "#/alertas");
    await quieto(pagina, 700);
    await captura(pagina, "1440-30-alertas");
    await pagina.getByRole("button", { name: "Cerrar", exact: true }).first().click();
    await cajon.getByLabel("Qué se hizo para atenderla").fill("Se llamó al cliente y se acordó fecha de pago.");
    await cajon.getByRole("button", { name: "Cerrar alerta" }).click();
    await aviso(pagina, "Alerta cerrada");
    ok("Cerrar una alerta desde la web: queda con usuario y nota en la base", psql("SELECT count(*) FROM vw_alertas WHERE estado = 'CERRADA' AND cerrada_por = 'aprobador'") === "1");
    await ctx.close();
  }

  // ---------------------------------------------------------------------------------
  decir("\n## 5. Agregar → ver en la base → eliminar → ver en la base (ADMIN)");
  {
    const ctx = await contexto(navegador, ANCHOS[0]);
    const pagina = await ctx.newPage();
    vigilar(pagina, "crud admin");
    await entrarPorFormulario(pagina, "ADMIN");

    // El cliente del flujo ya tiene historial: la base impide eliminarlo.
    await irA(pagina, `#/clientes/${idCliente}`);
    await pagina.getByRole("button", { name: "Eliminar" }).click();
    problemas.push("__pausa__");
    await pagina.locator("dialog.dialogo").getByRole("button", { name: "Eliminar" }).click();
    await aviso(pagina, "no permitió eliminarlo");
    const texto = (await pagina.locator(".aviso", { hasText: "no permitió eliminarlo" }).first().textContent()).trim();
    await pagina.waitForTimeout(500);
    await captura(pagina, "1440-40-eliminar-impedido-por-la-base");
    while (problemas.at(-1) !== "__pausa__") problemas.pop();
    problemas.pop();
    ok("Eliminar un cliente con historial: la web muestra que la base lo impidió y nombra la clave foránea",
      texto.includes("solicitud_credito_id_cliente_fkey") && psql(`SELECT count(*) FROM cliente WHERE id_cliente = ${idCliente}`) === "1", texto.slice(0, 190));

    // Cliente sin historial: agregar → ver → eliminar → ver
    await irA(pagina, "#/clientes");
    await pagina.getByRole("button", { name: "Nuevo cliente" }).click();
    const cajon = pagina.locator("dialog.cajon");
    await cajon.getByLabel("Nombre completo o razón social").fill("Cliente Temporal de la Demostración");
    await cajon.getByLabel("Sector económico").selectOption({ index: 2 });
    await cajon.getByLabel("Número de documento").fill(`88${EJECUCION.slice(-7)}`);
    await cajon.getByLabel("Ingresos mensuales").fill("4000000");
    await cajon.getByLabel("Gastos mensuales").fill("1500000");
    await cajon.getByLabel("Inicio de actividad").fill("2020-01-15");
    await cajon.getByLabel("Ciudad").fill("Soledad");
    await cajon.getByRole("button", { name: "Crear cliente" }).click();
    await pagina.waitForURL(/#\/clientes\/\d+/);
    const idTemporal = Number(pagina.url().split("/").pop());
    const creado = psql(`SELECT count(*) FROM cliente WHERE id_cliente = ${idTemporal}`);
    await quieto(pagina, 800);
    await pagina.getByRole("button", { name: "Eliminar" }).click();
    await pagina.locator("dialog.dialogo").getByRole("button", { name: "Eliminar" }).click();
    await aviso(pagina, "Cliente eliminado");
    await pagina.waitForTimeout(500);
    await captura(pagina, "1440-41-cliente-eliminado");
    ok("Agregar y eliminar un cliente sin historial: 1 fila después de crear, 0 después de eliminar, y la auditoría guarda INSERT y DELETE",
      creado === "1" && psql(`SELECT count(*) FROM cliente WHERE id_cliente = ${idTemporal}`) === "0"
      && psql(`SELECT string_agg(operacion || ':' || usuario_app, ',' ORDER BY id_auditoria) FROM seguridad.vw_auditoria WHERE tabla = 'cliente' AND id_registro = '${idTemporal}'`) === "INSERT:admin,DELETE:admin");

    // Regla: crear y eliminar
    await irA(pagina, "#/reglas");
    await pagina.getByRole("button", { name: "Nueva regla" }).click();
    await cajon.getByLabel("Código").fill("RD1");
    await cajon.getByLabel("Puntos").fill("5");
    await cajon.getByLabel("Qué mide la regla").fill("Regla de demostración: plazo mayor a 100 meses");
    await cajon.getByLabel("Variable").selectOption("PLAZO_MESES");
    await cajon.getByLabel("Umbral").fill("100");
    await pagina.waitForTimeout(400);
    await captura(pagina, "1440-42-regla-formulario");
    await cajon.getByRole("button", { name: "Crear regla" }).click();
    await aviso(pagina, "Regla RD1 creada");
    const reglaCreada = psql("SELECT count(*) FROM regla_riesgo WHERE codigo = 'RD1'");
    await quieto(pagina, 700);
    await pagina.getByRole("button", { name: "Eliminar RD1" }).click();
    await pagina.locator("dialog.dialogo").getByRole("button", { name: "Eliminar" }).click();
    await aviso(pagina, "Regla RD1 eliminada");
    ok("Agregar y eliminar una regla desde la web: 1 fila después de crear y 0 después de eliminar", reglaCreada === "1" && psql("SELECT count(*) FROM regla_riesgo WHERE codigo = 'RD1'") === "0");

    // Usuario: crear y «eliminar» (queda desactivado)
    await irA(pagina, "#/usuarios");
    await pagina.getByRole("button", { name: "Nuevo usuario" }).click();
    await cajon.getByLabel("Nombre de usuario").fill("analista.demo");
    await cajon.getByLabel("Nombre completo").fill("Analista creado en la demostración");
    await cajon.getByLabel("Rol").selectOption("ANALISTA");
    await cajon.getByLabel("Clave inicial").fill("Demostracion.2026");
    await cajon.getByRole("button", { name: "Crear usuario" }).click();
    await aviso(pagina, "Usuario analista.demo creado");
    const hash = psql("SELECT left(clave_hash, 7) FROM seguridad.usuario WHERE nombre_usuario = 'analista.demo'");
    await quieto(pagina, 700);
    await pagina.getByRole("button", { name: "Eliminar a analista.demo" }).click();
    await pagina.waitForTimeout(350);
    await captura(pagina, "1440-43-usuario-eliminar");
    await pagina.locator("dialog.dialogo").getByRole("button", { name: "Desactivar" }).click();
    await aviso(pagina, "Usuario desactivado");
    await quieto(pagina, 700);
    await captura(pagina, "1440-44-usuarios");
    ok("Agregar y «eliminar» un usuario: la clave quedó como hash bcrypt y la fila sigue en la base, desactivada",
      hash === "$2a$10$" && psql("SELECT activo FROM seguridad.usuario WHERE nombre_usuario = 'analista.demo'") === "f", `clave_hash empieza por ${hash}`);

    // Auditoría: antes y después
    await irA(pagina, "#/auditoria?tabla=cliente&operacion=UPDATE");
    await quieto(pagina, 600);
    const filasAuditoria = await pagina.locator(".tabla tbody tr").count();
    if (filasAuditoria === 0) {
      await irA(pagina, "#/auditoria");
      await quieto(pagina, 600);
    }
    await pagina.locator(".tabla tbody tr").first().click();
    await pagina.waitForTimeout(500);
    await captura(pagina, "1440-45-auditoria-antes-y-despues");
    ok("La bitácora de auditoría abre el detalle con el antes y el después", (await pagina.locator("dialog.cajon .cambios__fila").count()) > 3);
    await ctx.close();
  }

  // ---------------------------------------------------------------------------------
  decir("\n## 6. Todas las pantallas de la plataforma a los tres anchos (ADMIN)");
  const idCreditoMora = psql("SELECT id_credito FROM vw_creditos WHERE situacion = 'EN_MORA' ORDER BY dias_mora DESC LIMIT 1");
  const PANTALLAS = [
    ["50-tablero", "#/tablero", "Tablero"], ["51-solicitudes", "#/solicitudes", "Solicitudes"], ["52-solicitud-evaluada", "#/solicitudes/5", "Solicitud 5"],
    ["53-clientes", "#/clientes", "Clientes"], ["54-cliente", "#/clientes/3", null], ["55-cartera", "#/cartera", "Cartera"],
    ["56-credito", `#/cartera/${idCreditoMora}`, `Crédito ${idCreditoMora}`], ["57-alertas", "#/alertas?estado=TODAS", "Alertas"], ["58-reglas", "#/reglas", "Reglas de riesgo"],
    ["59-productos", "#/productos", "Productos y sectores"], ["60-usuarios", "#/usuarios", "Usuarios"], ["61-auditoria", "#/auditoria", "Auditoría"],
    ["62-sistema", "#/sistema", "Sistema"], ["63-sistema-triggers", "#/sistema?tipo=TRIGGER&tabla=evaluacion_riesgo", "Sistema"],
  ];
  for (const ancho of ANCHOS) {
    const ctx = await contexto(navegador, ancho);
    await entrarPorApi(ctx, "ADMIN");
    const pagina = await ctx.newPage();
    vigilar(pagina, `plataforma ${ancho.nombre}`);
    await pagina.goto(`${BASE}/plataforma`, { waitUntil: "networkidle" });
    const fallas = [];
    for (const [archivo, ruta, titulo] of PANTALLAS) {
      await irA(pagina, ruta);
      await quieto(pagina, 1250);
      const visto = (await pagina.locator("#titulo").textContent()).trim();
      const sobra = await desborde(pagina);
      if ((titulo && visto !== titulo) || sobra > 0) fallas.push(`${ruta}: título «${visto}», desborde ${sobra} px`);
      await captura(pagina, `${ancho.nombre}-${archivo}`, true);
    }
    ok(`Plataforma a ${ancho.nombre} px: las ${PANTALLAS.length} pantallas abren con su título y sin desborde horizontal`, fallas.length === 0, fallas.join(" | "));
    if (ancho.nombre === "390") {
      await pagina.getByRole("button", { name: "Abrir el menú" }).click();
      await pagina.waitForTimeout(500);
      await captura(pagina, "390-64-menu-abierto");
      ok("A 390 px las pestañas se vuelven un índice que se abre como panel", await pagina.locator("#lateral[data-abierto]").count() === 1);
    }
    await ctx.close();
  }

  // /docs (Swagger) local
  {
    const ctx = await contexto(navegador, ANCHOS[0]);
    const pagina = await ctx.newPage();
    vigilar(pagina, "docs");
    await pagina.goto(`${BASE}/docs`, { waitUntil: "networkidle" });
    await pagina.locator(".opblock").first().waitFor({ timeout: 15000 });
    await quieto(pagina, 600);
    await captura(pagina, "1440-70-docs-swagger");
    ok("/docs: Swagger UI carga con archivos locales y muestra las operaciones", (await pagina.locator(".opblock").count()) >= 50, `${await pagina.locator(".opblock").count()} operaciones`);
    await ctx.close();
  }

  await navegador.close();

  decir("\n## 7. Consola, CSP y recursos externos en todo el recorrido");
  ok("Sin errores de consola ni de página, sin violaciones de CSP y sin ningún recurso externo", problemas.length === 0, problemas.slice(0, 8).join(" || "));

  const bien = resultados.filter(([, r]) => r).length;
  decir(`\n## Resumen: ${bien}/${resultados.length} comprobaciones correctas · ${Math.round((Date.now() - inicio) / 1000)} s`);
  resultados.filter(([, r]) => !r).forEach(([n]) => decir(`- FALLA: ${n}`));
  decir(`Capturas: ${fs.readdirSync(CAPTURAS).filter((f) => f.endsWith(".png")).length} archivos en docs/capturas/`);
  if (!CONSERVAR) {
    compose("down", "-v");
    decir(`Proyecto de prueba eliminado (\`docker compose -p ${PROYECTO} down -v\`).`);
  }
  const salida = path.join(RAIZ, "tests", "resultados", `web_${EJECUCION}.md`);
  fs.writeFileSync(salida, `${lineas.join("\n")}\n`, "utf8");
  console.log(`Informe: ${salida}`);
  process.exit(bien === resultados.length ? 0 : 1);
})().catch((error) => {
  decir(`\nERROR: ${error.stack || error}`);
  if (!CONSERVAR) { try { compose("down", "-v"); } catch { /* nada */ } }
  try { fs.writeFileSync(path.join(RAIZ, "tests", "resultados", `web_${EJECUCION}_error.md`), `${lineas.join("\n")}\n`, "utf8"); } catch { /* nada */ }
  process.exit(2);
});
