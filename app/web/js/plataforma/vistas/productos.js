// =====================================================================================
// productos.js · Pantalla «Productos y sectores» (#/productos)
//
// Botón     → ruta de la API                              → objeto de la base
// Nuevo     → POST   /api/productos  o  /api/sectores     → INSERT
// Editar    → PUT    /api/productos/{id}  o  sectores     → UPDATE
// Eliminar  → DELETE /api/productos/{id}  o  sectores     → DELETE; con historial, la FK lo impide (409)
// Todos pueden ver (nivel 1); solo ADMIN (nivel 3) puede cambiar.
// =====================================================================================
import { dinero, h, icono, numero } from "/js/nucleo/util.js";
import { api, puede } from "../api.js";
import { abrirCajon, avisar, avisarError, campo, casilla, confirmar, enLaBase, etiqueta, hoja, tabla } from "../ui.js";

export async function productos(ctx) {
  const [listaProductos, listaSectores] = await Promise.all([api("/productos"), api("/sectores")]);
  const admin = puede(3);

  function formularioProducto(producto = null) {
    const v = producto ?? {};
    abrirCajon({
      titulo: producto ? "Editar producto" : "Nuevo producto",
      descripcion: "Los límites los comprueba la base en cada solicitud (trigger trg_solicitud_validar).",
      textoGuardar: producto ? "Guardar cambios" : "Crear producto",
      contenido: [
        campo({ nombre: "nombre", etiqueta: "Nombre", valor: v.nombre, maxlength: 80 }),
        campo({ nombre: "descripcion", etiqueta: "Descripción", valor: v.descripcion, requerido: false, maxlength: 200 }),
        h("div", { class: "fila-2" },
          campo({ nombre: "tasa_mensual", etiqueta: "Tasa mensual (%)", tipo: "number", valor: v.tasa_mensual, min: 0.01, max: 5, step: "0.01", ayuda: "Mes vencido, entre 0,01 y 5." }),
          campo({ nombre: "plazo_max_meses", etiqueta: "Plazo máximo (meses)", tipo: "number", valor: v.plazo_max_meses, min: 1, max: 120, step: 1 })),
        h("div", { class: "fila-2" },
          campo({ nombre: "monto_min", etiqueta: "Monto mínimo", tipo: "number", valor: v.monto_min, min: 1, step: "any" }),
          campo({ nombre: "monto_max", etiqueta: "Monto máximo", tipo: "number", valor: v.monto_max, min: 1, step: "any" })),
        casilla({ nombre: "activo", etiqueta: "Producto activo (se puede solicitar)", valor: producto ? v.activo : true }),
      ],
      alGuardar: async (datos) => {
        const guardado = producto
          ? await api(`/productos/${producto.id_producto}`, { metodo: "PUT", cuerpo: datos })
          : await api("/productos", { metodo: "POST", cuerpo: datos });
        avisar(producto ? "Producto actualizado" : `Producto ${guardado.id_producto} creado`, { detalle: guardado.nombre, sql: `SELECT * FROM producto_credito WHERE id_producto = ${guardado.id_producto};` });
        ctx.recargar();
      },
    });
  }

  function formularioSector(sector = null) {
    const v = sector ?? {};
    abrirCajon({
      titulo: sector ? "Editar sector" : "Nuevo sector",
      descripcion: "El riesgo del sector lo usa la regla que mide RIESGO_SECTOR.",
      textoGuardar: sector ? "Guardar cambios" : "Crear sector",
      contenido: [
        campo({ nombre: "nombre", etiqueta: "Nombre", valor: v.nombre, maxlength: 80 }),
        campo({ nombre: "riesgo_sector", etiqueta: "Riesgo del sector", valor: v.riesgo_sector, opciones: [1, 2, 3, 4, 5].map((n) => ({ valor: n, texto: `${n}${n === 1 ? " (muy estable)" : n === 5 ? " (muy volátil)" : ""}` })) }),
        casilla({ nombre: "activo", etiqueta: "Sector activo", valor: sector ? v.activo : true }),
      ],
      alGuardar: async (datos) => {
        const cuerpo = { ...datos, riesgo_sector: Number(datos.riesgo_sector) };
        const guardado = sector
          ? await api(`/sectores/${sector.id_sector}`, { metodo: "PUT", cuerpo })
          : await api("/sectores", { metodo: "POST", cuerpo });
        avisar(sector ? "Sector actualizado" : `Sector ${guardado.id_sector} creado`, { detalle: guardado.nombre, sql: `SELECT * FROM sector_economico WHERE id_sector = ${guardado.id_sector};` });
        ctx.recargar();
      },
    });
  }

  async function eliminar(ruta, id, nombre, tablaBd, clave) {
    const seguro = await confirmar({ titulo: `¿Eliminar «${nombre}»?`, mensaje: "Si ya tiene registros asociados, la base de datos lo va a impedir: en ese caso se desactiva.", textoSi: "Eliminar", peligro: true });
    if (!seguro) return;
    try {
      await api(`/${ruta}/${id}`, { metodo: "DELETE" });
      avisar(`«${nombre}» eliminado`, { sql: `SELECT count(*) FROM ${tablaBd} WHERE ${clave} = ${id};` });
      ctx.recargar();
    } catch (error) {
      avisarError(error, "La base de datos no permitió eliminarlo");
    }
  }

  const botones = (editar, borrar, nombre) => [
    h("button", { class: "boton-icono", type: "button", "aria-label": `Editar ${nombre}`, title: "Editar", onclick: editar }, icono("editar")),
    h("button", { class: "boton-icono", type: "button", "aria-label": `Eliminar ${nombre}`, title: "Eliminar", onclick: borrar }, icono("borrar")),
  ];

  return {
    titulo: "Productos y sectores",
    acciones: [
      admin && h("button", { class: "boton", type: "button", onclick: () => formularioProducto() }, icono("mas"), "Nuevo producto"),
      admin && h("button", { class: "boton boton--linea", type: "button", onclick: () => formularioSector() }, icono("mas"), "Nuevo sector"),
    ],
    contenido: [
      hoja({ titulo: "Productos de crédito", descripcion: "Líneas que se pueden solicitar, con su tasa y sus límites.", sinMargen: true },
        tabla({
          filas: listaProductos,
          apagada: (p) => !p.activo,
          columnas: [
            { titulo: "Producto", valor: (p) => [h("span", { class: "fuerte" }, p.nombre), h("small", {}, p.descripcion ?? "")] },
            { titulo: "Tasa mensual", clase: "num", valor: (p) => `${numero(p.tasa_mensual, 2)} %` },
            { titulo: "Plazo máximo", clase: "num opcional", valor: (p) => `${p.plazo_max_meses} meses` },
            { titulo: "Monto", clase: "num opcional", valor: (p) => `${dinero(p.monto_min)} a ${dinero(p.monto_max)}` },
            { titulo: "Solicitudes", clase: "num opcional", valor: (p) => p.solicitudes },
            { titulo: "Estado", valor: (p) => (p.activo ? etiqueta("VIGENTE", "Activo") : etiqueta("CERRADA", "Inactivo")) },
            admin && { titulo: "", clase: "acciones", valor: (p) => botones(() => formularioProducto(p), () => eliminar("productos", p.id_producto, p.nombre, "producto_credito", "id_producto"), p.nombre) },
          ].filter(Boolean),
        })),
      hoja({ titulo: "Sectores económicos", descripcion: "Riesgo de 1 (muy estable) a 5 (muy volátil).", sinMargen: true },
        tabla({
          filas: listaSectores,
          apagada: (s) => !s.activo,
          columnas: [
            { titulo: "Sector", valor: (s) => h("span", { class: "fuerte" }, s.nombre) },
            { titulo: "Riesgo", valor: (s) => etiqueta(s.riesgo_sector >= 4 ? "ALTO" : s.riesgo_sector === 3 ? "MEDIO" : "BAJO", `${s.riesgo_sector} de 5`) },
            { titulo: "Clientes", clase: "num", valor: (s) => s.clientes },
            { titulo: "Estado", clase: "opcional", valor: (s) => (s.activo ? etiqueta("VIGENTE", "Activo") : etiqueta("CERRADA", "Inactivo")) },
            admin && { titulo: "", clase: "acciones", valor: (s) => botones(() => formularioSector(s), () => eliminar("sectores", s.id_sector, s.nombre, "sector_economico", "id_sector"), s.nombre) },
          ].filter(Boolean),
        })),
      h("section", { class: "hoja" }, enLaBase(["SELECT * FROM producto_credito ORDER BY id_producto;", "SELECT * FROM sector_economico ORDER BY id_sector;"])),
    ],
  };
}
