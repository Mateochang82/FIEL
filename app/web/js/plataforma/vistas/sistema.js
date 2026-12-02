// =====================================================================================
// sistema.js · Pantalla «Sistema» (#/sistema)
//
// Muestra EN VIVO lo que hay dentro de la base: nada de esto está escrito en la página.
// API                          → base de datos
// GET /api/sistema/resumen     → conexión, vw_objetos_esquema (conteo) y vw_filas_por_tabla
// GET /api/sistema/objetos     → vw_objetos_esquema (catálogo pg_class, pg_proc, pg_trigger…)
// GET /api/sistema/diccionario → vw_diccionario_datos (cada columna con tipo, claves y descripción)
// =====================================================================================
import { fechaHora, h, numero } from "/js/nucleo/util.js";
import { api } from "../api.js";
import { bloqueSql, enLaBase, etiqueta, hoja, tabla, ficha } from "../ui.js";

// Cómo listar cada tipo de objeto en psql.
const TIPOS = {
  TABLA: ["Tablas", "\\dt"], VISTA: ["Vistas", "\\dv"], FUNCION: ["Funciones", "\\df"], PROCEDIMIENTO: ["Procedimientos", "\\df"],
  FUNCION_TRIGGER: ["Funciones de trigger", "\\df"], TRIGGER: ["Triggers", "pg_trigger"], INDICE: ["Índices", "\\di"],
  SECUENCIA: ["Secuencias", "\\ds"], ESQUEMA: ["Esquemas", "\\dn"], EXTENSION: ["Extensiones", "\\dx"], ROL_BD: ["Roles de la base", "\\du"],
  CLAVE_PRIMARIA: ["Claves primarias", "\\d tabla"], CLAVE_FORANEA: ["Claves foráneas", "\\d tabla"], UNICA: ["Restricciones únicas", "\\d tabla"], CHECK: ["Restricciones CHECK", "\\d tabla"],
};
const COMANDO = {
  TABLA: "\\dt public.*\n\\dt seguridad.*", VISTA: "\\dv public.*\n\\dv seguridad.*", FUNCION: "\\df public.fn_*\n\\df seguridad.fn_*",
  PROCEDIMIENTO: "\\df public.sp_*", FUNCION_TRIGGER: "\\df public.trg_fn_*\n\\df seguridad.trg_fn_*",
  TRIGGER: "SELECT tgname AS trigger, tgrelid::regclass AS tabla, tgfoid::regproc AS funcion\n  FROM pg_trigger WHERE NOT tgisinternal ORDER BY 2, 1;",
  INDICE: "\\di public.*\n\\di seguridad.*", SECUENCIA: "\\ds public.*\n\\ds seguridad.*", ESQUEMA: "\\dn", EXTENSION: "\\dx", ROL_BD: "\\du",
  CLAVE_PRIMARIA: "\\d cliente", CLAVE_FORANEA: "\\d solicitud_credito", UNICA: "\\d cliente", CHECK: "\\d regla_riesgo",
};

export async function sistema(ctx) {
  const tipo = ctx.consulta.get("tipo") ?? "TABLA";
  const tablaElegida = ctx.consulta.get("tabla") ?? "cliente";
  const [resumen, objetos, diccionario] = await Promise.all([api("/sistema/resumen"), api("/sistema/objetos"), api("/sistema/diccionario")]);
  const c = resumen.conexion;
  const delTipo = objetos.filter((o) => o.tipo === tipo);
  const filasDe = Object.fromEntries(resumen.filas.map((f) => [f.tabla, f.filas]));
  const tablas = [...new Set(diccionario.map((d) => d.tabla))];
  const columnas = diccionario.filter((d) => d.tabla === tablaElegida);
  const ir = (cambios) => ctx.ir(`#/sistema?${new URLSearchParams({ tipo, tabla: tablaElegida, ...cambios })}`);

  const conteo = h("div", { class: "conteo", role: "group", "aria-label": "Tipos de objeto" }, resumen.conteo.map((r, i) => {
    const [nombre, comando] = TIPOS[r.tipo] ?? [r.tipo, ""];
    const boton = h("button", { type: "button", "aria-pressed": String(r.tipo === tipo), onclick: () => ir({ tipo: r.tipo }) },
      h("b", {}, r.cantidad), h("span", {}, nombre), h("small", {}, comando));
    boton.style.setProperty("--i", i);
    return boton;
  }));

  const selector = h("select", { class: "entrada", "aria-label": "Tabla", onchange: () => ir({ tabla: selector.value }) },
    tablas.map((t) => h("option", { value: t, selected: t === tablaElegida }, `${t} (${filasDe[t] ?? 0} filas)`)));

  return {
    titulo: "Sistema",
    contenido: [
      hoja({ titulo: "Conexión", descripcion: "Con qué rol y a qué base está conectada la aplicación en este momento." },
        ficha([
          ["Motor", c.motor],
          ["Base de datos", c.base],
          ["Rol con el que se conecta la API", c.rol_de_la_api],
          ["¿Es superusuario?", c.es_superusuario ? etiqueta("ALTO", "Sí") : etiqueta("BAJO", "No")],
          ["Dirección del contenedor db", `${c.direccion_del_servidor}:${c.puerto_interno} (red interna de Docker)`],
          ["Zona horaria", c.zona_horaria],
          ["Codificación", c.codificacion],
          ["Hora de la base", fechaHora(c.hora_de_la_base)],
        ])),
      hoja({ titulo: "Objetos de la base", descripcion: "Elige un tipo para ver sus objetos. Debajo de cada número está el comando de psql que lista lo mismo." }, conteo),
      hoja({ titulo: `${(TIPOS[tipo] ?? [tipo])[0]}: ${delTipo.length}`, sinMargen: true },
        tabla({
          filas: delTipo,
          columnas: [
            { titulo: "Esquema", clase: "opcional", valor: (o) => o.esquema || "–" },
            { titulo: "Nombre", valor: (o) => [h("code", {}, o.nombre), tipo === "TABLA" && h("small", {}, `${numero(filasDe[o.nombre] ?? 0)} filas`)] },
            { titulo: "Detalle", valor: (o) => o.detalle },
            { titulo: "Para qué sirve", clase: "opcional", valor: (o) => o.descripcion },
          ],
        }),
        h("div", { class: "en-la-base__cuerpo" }, h("p", {}, "En psql:"), bloqueSql(COMANDO[tipo] ?? ""))),
      hoja({ titulo: "Diccionario de datos", descripcion: "Las descripciones son los COMMENT ON COLUMN guardados en la base.", acciones: h("div", { class: "buscador" }, selector), sinMargen: true },
        tabla({
          filas: columnas,
          columnas: [
            { titulo: "Columna", valor: (d) => h("code", {}, d.columna) },
            { titulo: "Tipo", valor: (d) => d.tipo },
            { titulo: "Claves", valor: (d) => d.claves || "–" },
            { titulo: "Obligatoria", clase: "opcional", valor: (d) => (d.obligatorio ? "Sí" : "No") },
            { titulo: "Descripción", valor: (d) => d.descripcion },
          ],
        })),
      h("section", { class: "hoja" }, enLaBase([
        "SELECT tipo, count(*) FROM vw_objetos_esquema GROUP BY tipo, orden ORDER BY orden;",
        `\\d ${tablaElegida}`,
        "SELECT * FROM vw_filas_por_tabla;",
      ], "El inventario completo también se imprime con: docker compose exec -T db psql -U creditos_owner -d creditos < scripts/objetos.sql")),
    ],
  };
}
