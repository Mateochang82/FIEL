// =====================================================================================
// clientes.js · Pantallas «Clientes» (#/clientes) y «Cliente» (#/clientes/5)
//
// Botón            → ruta de la API              → objeto de la base
// Nuevo cliente    → POST   /api/clientes        → INSERT en cliente (+ auditoría)
// Editar           → PUT    /api/clientes/{id}   → UPDATE (+ trg_cliente_cambios puede crear alertas)
// Desactivar       → PUT    /api/clientes/{id}   → UPDATE activo = false
// Eliminar         → DELETE /api/clientes/{id}   → DELETE; si tiene historial, la FK lo impide (409)
// Listado y ficha  → GET    /api/clientes[/{id}] → cliente, fn_capacidad_pago, fn_endeudamiento
// =====================================================================================
import { dinero, fecha, fechaHora, h, icono, porcentaje } from "/js/nucleo/util.js";
import { api, consulta, puede } from "../api.js";
import { abrirCajon, avisar, avisarError, campo, casilla, confirmar, enLaBase, etiqueta, ficha, filtros, hoja, tabla } from "../ui.js";
import { nuevaSolicitud } from "./solicitudes.js";

async function formularioCliente(ctx, cliente = null) {
  const sectores = await api("/sectores");
  const v = cliente ?? {};
  abrirCajon({
    titulo: cliente ? "Editar cliente" : "Nuevo cliente",
    descripcion: cliente ? "Los cambios quedan en la auditoría con los datos de antes y de después." : "Persona natural o empresa que va a solicitar crédito.",
    textoGuardar: cliente ? "Guardar cambios" : "Crear cliente",
    contenido: [
      campo({ nombre: "nombre", etiqueta: "Nombre completo o razón social", valor: v.nombre, maxlength: 120 }),
      h("div", { class: "fila-2" },
        campo({ nombre: "tipo_persona", etiqueta: "Tipo de persona", valor: v.tipo_persona ?? "NATURAL", opciones: [{ valor: "NATURAL", texto: "Persona natural" }, { valor: "JURIDICA", texto: "Persona jurídica (empresa)" }] }),
        campo({ nombre: "id_sector", etiqueta: "Sector económico", valor: v.id_sector, opciones: sectores.filter((s) => s.activo || s.id_sector === v.id_sector).map((s) => ({ valor: s.id_sector, texto: `${s.nombre} (riesgo ${s.riesgo_sector} de 5)` })) })),
      h("div", { class: "fila-2" },
        campo({ nombre: "tipo_documento", etiqueta: "Tipo de documento", valor: v.tipo_documento ?? "CC", opciones: ["CC", "CE", "NIT", "PAS"].map((t) => ({ valor: t, texto: t })) }),
        campo({ nombre: "numero_documento", etiqueta: "Número de documento", valor: v.numero_documento, maxlength: 20 })),
      h("div", { class: "fila-2" },
        campo({ nombre: "ingresos_mensuales", etiqueta: "Ingresos mensuales", tipo: "number", valor: v.ingresos_mensuales, min: 1, step: "any" }),
        campo({ nombre: "gastos_mensuales", etiqueta: "Gastos mensuales", tipo: "number", valor: v.gastos_mensuales, min: 0, step: "any" })),
      h("div", { class: "fila-2" },
        campo({ nombre: "fecha_inicio_actividad", etiqueta: "Inicio de actividad", tipo: "date", valor: v.fecha_inicio_actividad, ayuda: "Desde cuándo trabaja o existe la empresa." }),
        campo({ nombre: "ciudad", etiqueta: "Ciudad", valor: v.ciudad, maxlength: 60 })),
      h("div", { class: "fila-2" },
        campo({ nombre: "correo", etiqueta: "Correo", tipo: "email", valor: v.correo, requerido: false, maxlength: 120 }),
        campo({ nombre: "telefono", etiqueta: "Teléfono", valor: v.telefono, requerido: false, maxlength: 20 })),
      cliente && casilla({ nombre: "activo", etiqueta: "Cliente activo (puede radicar solicitudes)", valor: v.activo }),
    ],
    alGuardar: async (datos) => {
      const cuerpo = { ...datos, id_sector: Number(datos.id_sector), activo: cliente ? datos.activo : true };
      if (cliente) {
        await api(`/clientes/${cliente.id_cliente}`, { metodo: "PUT", cuerpo });
        avisar("Cliente actualizado", { sql: `SELECT operacion, datos_antes, datos_despues FROM auditoria WHERE tabla = 'cliente' AND id_registro = '${cliente.id_cliente}' ORDER BY id_auditoria DESC LIMIT 1;` });
        ctx.recargar();
      } else {
        const creado = await api("/clientes", { metodo: "POST", cuerpo });
        avisar(`Cliente ${creado.id_cliente} creado`, { detalle: creado.nombre, sql: `SELECT * FROM cliente WHERE id_cliente = ${creado.id_cliente};` });
        ctx.ir(`#/clientes/${creado.id_cliente}`);
      }
    },
  });
}

export async function clientes(ctx) {
  const buscar = ctx.consulta.get("buscar") ?? "";
  const activo = ctx.consulta.get("activo") ?? "";
  const lista = await api(`/clientes${consulta({ buscar, activo })}`);
  const ir = (cambios) => ctx.ir(`#/clientes${consulta({ buscar, activo, ...cambios })}`);

  let reloj = null;
  const cuadro = h("input", { type: "search", value: buscar, placeholder: "Buscar por nombre o documento", "aria-label": "Buscar clientes",
    oninput: () => { clearTimeout(reloj); reloj = setTimeout(() => ir({ buscar: cuadro.value.trim() }), 320); } });
  if (buscar) requestAnimationFrame(() => { cuadro.focus(); cuadro.setSelectionRange(buscar.length, buscar.length); });

  return {
    titulo: "Clientes",
    acciones: [h("button", { class: "boton", type: "button", onclick: () => formularioCliente(ctx).catch(avisarError) }, icono("mas"), "Nuevo cliente")],
    contenido: [
      h("div", { class: "barra-filtros" },
        h("div", { class: "buscador" }, icono("buscar"), cuadro),
        filtros([{ valor: "", texto: "Todos" }, { valor: "true", texto: "Activos" }, { valor: "false", texto: "Desactivados" }], activo, (valor) => ir({ activo: valor }))),
      hoja({ sinMargen: true },
        tabla({
          filas: lista,
          vacio: buscar ? `Ningún cliente coincide con «${buscar}».` : "No hay clientes.",
          alPulsar: (c) => ctx.ir(`#/clientes/${c.id_cliente}`),
          apagada: (c) => !c.activo,
          columnas: [
            { titulo: "Cliente", valor: (c) => [h("span", { class: "fuerte" }, c.nombre), h("small", {}, `${c.tipo_documento} ${c.numero_documento}`)] },
            { titulo: "Sector", clase: "opcional", valor: (c) => [c.sector, h("small", {}, `Riesgo ${c.riesgo_sector} de 5`)] },
            { titulo: "Ingresos", clase: "num opcional", valor: (c) => dinero(c.ingresos_mensuales) },
            { titulo: "Capacidad de pago", clase: "num", valor: (c) => dinero(c.capacidad_pago) },
            { titulo: "Endeudamiento", clase: "num opcional", valor: (c) => porcentaje(c.endeudamiento_pct, 1) },
            { titulo: "Estado", valor: (c) => (c.activo ? etiqueta("VIGENTE", "Activo") : etiqueta("CERRADA", "Desactivado")) },
          ],
        })),
      h("section", { class: "hoja" }, enLaBase(["SELECT id_cliente, nombre, numero_documento, activo FROM cliente ORDER BY id_cliente;", "SELECT id_cliente, fn_capacidad_pago(id_cliente), fn_endeudamiento(id_cliente) FROM cliente ORDER BY id_cliente;"])),
    ],
  };
}

export async function cliente(ctx) {
  const [id] = ctx.parametros;
  const c = await api(`/clientes/${id}`);

  async function cambiarEstado() {
    const activar = !c.activo;
    const seguro = await confirmar({
      titulo: activar ? "¿Reactivar el cliente?" : "¿Desactivar el cliente?",
      mensaje: activar ? "Podrá volver a radicar solicitudes." : "Conserva todo su historial, pero no podrá radicar solicitudes nuevas.",
      textoSi: activar ? "Reactivar" : "Desactivar",
    });
    if (!seguro) return;
    try {
      const cuerpo = Object.fromEntries(["tipo_persona", "tipo_documento", "numero_documento", "nombre", "id_sector", "ingresos_mensuales", "gastos_mensuales", "fecha_inicio_actividad", "correo", "telefono", "ciudad"].map((k) => [k, c[k]]));
      await api(`/clientes/${id}`, { metodo: "PUT", cuerpo: { ...cuerpo, activo: activar } });
      avisar(activar ? "Cliente reactivado" : "Cliente desactivado", { sql: `SELECT id_cliente, nombre, activo FROM cliente WHERE id_cliente = ${id};` });
      ctx.recargar();
    } catch (error) {
      avisarError(error);
    }
  }

  async function eliminar() {
    const seguro = await confirmar({
      titulo: `¿Eliminar a ${c.nombre}?`,
      mensaje: "Se borra la fila de la tabla cliente. Si el cliente tiene solicitudes, la base de datos lo va a impedir.",
      textoSi: "Eliminar", peligro: true,
    });
    if (!seguro) return;
    try {
      await api(`/clientes/${id}`, { metodo: "DELETE" });
      avisar("Cliente eliminado", { detalle: "La fila ya no existe y el borrado quedó en la auditoría.", sql: `SELECT operacion, datos_antes ->> 'nombre' AS nombre, usuario_bd FROM auditoria WHERE tabla = 'cliente' AND id_registro = '${id}' ORDER BY id_auditoria;` });
      ctx.ir("#/clientes");
    } catch (error) {
      // Aquí se ve en la web el caso «la base impide eliminar»: clave foránea ON DELETE RESTRICT.
      avisarError(error, "La base de datos no permitió eliminarlo");
    }
  }

  return {
    titulo: c.nombre,
    volver: ["#/clientes", "Clientes"],
    acciones: [
      c.activo && h("button", { class: "boton", type: "button", onclick: () => nuevaSolicitud(ctx, id).catch(avisarError) }, icono("mas"), "Nueva solicitud"),
      h("button", { class: "boton boton--linea", type: "button", onclick: () => formularioCliente(ctx, c).catch(avisarError) }, icono("editar"), "Editar"),
      h("button", { class: "boton boton--linea", type: "button", onclick: cambiarEstado }, c.activo ? "Desactivar" : "Reactivar"),
      puede(2) && h("button", { class: "boton boton--linea", type: "button", onclick: eliminar }, icono("borrar"), "Eliminar"),
    ],
    contenido: [
      hoja({},
        ficha([
          ["Documento", `${c.tipo_documento} ${c.numero_documento}`],
          ["Tipo", c.tipo_persona === "JURIDICA" ? "Persona jurídica" : "Persona natural"],
          ["Sector", `${c.sector} (riesgo ${c.riesgo_sector} de 5)`],
          ["Inicio de actividad", fecha(c.fecha_inicio_actividad)],
          ["Ciudad", c.ciudad],
          ["Correo", c.correo],
          ["Teléfono", c.telefono],
          ["Estado", c.activo ? etiqueta("VIGENTE", "Activo") : etiqueta("CERRADA", "Desactivado")],
          ["Registrado el", fechaHora(c.creado_en)],
        ])),
      hoja({ titulo: "Capacidad de pago", descripcion: "Calculada por la base con fn_capacidad_pago y fn_endeudamiento: no se guarda, se calcula cada vez." },
        ficha([
          ["Ingresos mensuales", dinero(c.ingresos_mensuales), true],
          ["Gastos mensuales", dinero(c.gastos_mensuales), true],
          ["Cuotas de créditos vigentes", dinero(c.compromiso_mensual), true],
          ["Capacidad de pago", dinero(c.capacidad_pago), true],
          ["Endeudamiento", porcentaje(c.endeudamiento_pct, 1), true],
        ])),
      h("div", { class: "rejilla" },
        h("div", { class: "a-7" }, hoja({ titulo: "Solicitudes", sinMargen: true },
          tabla({
            filas: c.historial_solicitudes, vacio: "Este cliente no tiene solicitudes: se puede eliminar.",
            alPulsar: (s) => ctx.ir(`#/solicitudes/${s.id_solicitud}`),
            columnas: [
              { titulo: "N.º", clase: "num", valor: (s) => s.id_solicitud },
              { titulo: "Producto", valor: (s) => [s.producto, h("small", {}, fecha(s.fecha_solicitud.slice(0, 10)))] },
              { titulo: "Monto", clase: "num", valor: (s) => dinero(s.monto_solicitado) },
              { titulo: "Riesgo", clase: "opcional", valor: (s) => (s.nivel ? etiqueta(s.nivel, `${s.puntaje} puntos`) : h("span", { class: "tenue" }, "Sin evaluar")) },
              { titulo: "Estado", valor: (s) => etiqueta(s.estado) },
            ],
          }))),
        h("div", { class: "a-5" }, hoja({ titulo: "Créditos", sinMargen: true },
          tabla({
            filas: c.creditos, vacio: "Sin créditos.",
            alPulsar: (k) => ctx.ir(`#/cartera/${k.id_credito}`),
            columnas: [
              { titulo: "N.º", clase: "num", valor: (k) => k.id_credito },
              { titulo: "Saldo", clase: "num", valor: (k) => dinero(k.saldo) },
              { titulo: "Situación", valor: (k) => etiqueta(k.situacion, k.situacion === "EN_MORA" ? `${k.dias_mora} días de mora` : null) },
            ],
          })))),
      c.alertas.length > 0 && hoja({ titulo: "Alertas del cliente", sinMargen: true },
        h("div", { class: "lista" }, c.alertas.map((a) => h("div", { class: "lista__fila" },
          h("div", {}, h("div", { class: "lista__meta" }, etiqueta(a.tipo), etiqueta(a.estado), h("small", {}, fechaHora(a.creada_en))), h("p", {}, a.mensaje)))))),
      h("section", { class: "hoja" }, enLaBase([
        `SELECT * FROM cliente WHERE id_cliente = ${id};`,
        `SELECT fecha, operacion, usuario_app, usuario_bd, datos_antes, datos_despues FROM seguridad.vw_auditoria WHERE tabla = 'cliente' AND id_registro = '${id}' ORDER BY fecha;`,
        `DELETE FROM cliente WHERE id_cliente = ${id};   -- con historial falla: clave foránea ON DELETE RESTRICT`,
      ])),
    ],
  };
}
