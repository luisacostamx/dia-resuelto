// Mi día: panel de Deska para Día resuelto.
// Guarda días planeados (desde un plan.json o desde un agente) y muestra la cuenta regresiva
// a la siguiente salida. Sin red: todo vive en deska.storage.

const $ = (s) => document.querySelector(s);
const CLAVE = "dias";
const MAXIMO_DIAS = 20;
let dias = [];
let elegido = null;

// ---------- utilidades ----------
function el(tag, props = {}, ...hijos) {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === "style") e.style.cssText = v;
    else if (k in e) e[k] = v;
    else e.setAttribute(k, v);
  }
  e.append(...hijos.filter((h) => h !== null && h !== undefined && h !== false));
  return e;
}
const corta = (texto, max) => String(texto ?? "").slice(0, max);
const HHMM = /^([01]?\d|2[0-3]):([0-5]\d)$/;
const FECHA = /^\d{4}-\d{2}-\d{2}$/;

// "2026-12-11T09:04" (hora local, sin zona) → Date local
function fechaLocal(texto) {
  const [f, h = "00:00"] = texto.split("T");
  const [a, m, d] = f.split("-").map(Number);
  const [hh, mm] = h.slice(0, 5).split(":").map(Number);
  return new Date(a, m - 1, d, hh, mm);
}
function hora12(texto) {
  let [h, m] = texto.slice(11, 16).split(":").map(Number);
  const sufijo = h >= 12 ? "p. m." : "a. m.";
  h = h % 12 || 12;
  return `${h}:${String(m).padStart(2, "0")} ${sufijo}`;
}
function falta(minutos) {
  if (minutos <= 0) return "¡Ya! Sal ahora";
  if (minutos < 60) return `en ${minutos} min`;
  const h = Math.floor(minutos / 60), r = minutos % 60;
  if (h >= 48) return `en ${Math.round(h / 24)} días`;
  return r ? `en ${h} h ${r} min` : `en ${h} h`;
}
const DIAS_SEMANA = ["domingo", "lunes", "martes", "miércoles", "jueves", "viernes", "sábado"];
const MESES = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "septiembre", "octubre", "noviembre", "diciembre"];
function fechaLarga(f) {
  const d = fechaLocal(f);
  return `${DIAS_SEMANA[d.getDay()]} ${d.getDate()} de ${MESES[d.getMonth()]}`;
}

// ---------- convertir a «día» ----------
// Desde el plan.json completo (contrato plan v1 de Día resuelto).
function desdePlan(plan) {
  if (!plan || plan.version !== 1 || !Array.isArray(plan.itinerario)) throw new Error("Ese archivo no es un plan de Día resuelto.");
  const tareas = Object.fromEntries((plan.tareas || []).map((t) => [t.id, t]));
  const salidas = [];
  const paradas = [];
  for (const i of plan.itinerario) {
    if (i.tipo === "tramo") {
      const camion = (i.pasos || []).find((p) => p.modo !== "caminar");
      salidas.push({
        sale: i.sale.slice(0, 16),
        llega: i.llega.slice(0, 16),
        hacia: i.hasta,
        ruta: camion?.ruta?.corta || "",
        color: camion?.ruta?.color || "",
        sube_en: camion?.sube_en?.nombre || "",
        baja_en: camion?.baja_en?.nombre || "",
      });
    } else if (i.tipo === "parada") {
      paradas.push({
        llegada: i.llegada.slice(0, 16),
        salida: i.salida.slice(0, 16),
        que: tareas[i.tarea_id]?.descripcion || i.lugar?.nombre || "Parada",
        lugar: i.lugar?.nombre || "",
      });
    }
  }
  const nombres = (plan.tareas || []).map((t) => t.descripcion);
  return nuevoDia({
    fecha: plan.fecha,
    titulo: nombres.slice(0, 3).join(" · ") || "Mi día",
    salidas,
    paradas,
    avisos: plan.avisos || [],
    que_llevar: [...new Set((plan.tareas || []).flatMap((t) => t.que_llevar || []))],
  });
}

// Desde lo que manda un agente con la acción guardar_plan.
function desdeAgente(input) {
  if (!FECHA.test(input.fecha || "")) throw new Error("fecha");
  const salidas = (input.salidas || []).map((s) => {
    if (!HHMM.test(s.hora || "")) throw new Error("hora");
    const dos = (h) => h.padStart(5, "0");
    return {
      sale: `${input.fecha}T${dos(s.hora)}`,
      llega: s.llega && HHMM.test(s.llega) ? `${input.fecha}T${dos(s.llega)}` : "",
      hacia: s.hacia,
      ruta: s.ruta || "",
      color: /^#[0-9a-fA-F]{6}$/.test(s.color || "") ? s.color : "",
      sube_en: s.sube_en || "",
      baja_en: s.baja_en || "",
    };
  });
  if (!salidas.length) throw new Error("salidas");
  return nuevoDia({
    fecha: input.fecha,
    titulo: input.titulo || "Mi día",
    salidas,
    paradas: [],
    avisos: input.avisos || [],
    que_llevar: input.que_llevar || [],
  });
}

function nuevoDia(datos) {
  datos.salidas.sort((a, b) => a.sale.localeCompare(b.sale));
  return { id: `${datos.fecha}-${Math.random().toString(36).slice(2, 7)}`, guardado: Date.now(), ...datos };
}

// ---------- guardar ----------
async function cargar() {
  try {
    dias = (await deska.storage.get(CLAVE)) || [];
  } catch {
    dias = [];
  }
}
async function guardar() {
  dias.sort((a, b) => b.fecha.localeCompare(a.fecha) || b.guardado - a.guardado);
  dias = dias.slice(0, MAXIMO_DIAS);
  await deska.storage.set(CLAVE, dias);
}
async function agregar(dia) {
  dias.push(dia);
  await guardar();
  elegido = dia.id;
  pintar();
  return dia;
}

// ---------- siguiente salida ----------
function salidasDe(lista) {
  return lista.flatMap((d) => d.salidas.map((s) => ({ ...s, dia: d })));
}
function siguiente(lista, ahora = new Date()) {
  const futuras = salidasDe(lista)
    .map((s) => ({ ...s, cuando: fechaLocal(s.sale) }))
    .filter((s) => s.cuando - ahora > -2 * 60000)
    .sort((a, b) => a.cuando - b.cuando);
  return futuras[0] || null;
}
const minutosHasta = (s, ahora = new Date()) => Math.round((fechaLocal(s.sale) - ahora) / 60000);

function comoTexto(s) {
  if (s.ruta) return `Toma el ${s.ruta}${s.sube_en ? ` en la parada ${s.sube_en}` : ""}${s.baja_en ? ` y baja en ${s.baja_en}` : ""}.`;
  return "Este tramo es a pie.";
}

// ---------- pintar ----------
function chip(s) {
  if (!s.ruta) return null;
  return el("span", { className: "ruta", style: `background:${s.color || "#555"}` }, s.ruta);
}

function pintar() {
  $("#error").hidden = true;
  const hay = dias.length > 0;
  $("#vacio").hidden = hay;
  $("#dia").hidden = !hay;
  $("#elegir").hidden = dias.length < 2;
  if (!hay) {
    deska.setTitle?.("Mi día").catch(() => {});
    return;
  }
  if (!dias.some((d) => d.id === elegido)) {
    const proxima = siguiente(dias);
    elegido = proxima ? proxima.dia.id : dias[0].id;
  }
  const dia = dias.find((d) => d.id === elegido);

  $("#elegir").replaceChildren(...dias.map((d) => el("option", { value: d.id, selected: d.id === elegido }, `${fechaLarga(d.fecha)} · ${d.titulo}`)));

  // Cuenta regresiva
  const ahora = new Date();
  const prox = siguiente([dia], ahora);
  const tarjeta = $("#cuenta");
  if (prox) {
    const min = minutosHasta(prox, ahora);
    tarjeta.classList.remove("pasado");
    $("#cuenta-etiqueta").textContent = `Tu siguiente salida · ${fechaLarga(dia.fecha)}`;
    $("#cuenta-hora").textContent = hora12(prox.sale);
    $("#cuenta-falta").textContent = falta(min);
    $("#cuenta-como").replaceChildren(chip(prox) || "🚶 ", ` Hacia ${prox.hacia}. `, comoTexto(prox));
    deska.setTitle?.(`Mi día · sales ${hora12(prox.sale)}`).catch(() => {});
  } else {
    const primera = dia.salidas[0];
    tarjeta.classList.add("pasado");
    $("#cuenta-etiqueta").textContent = `Este día ya pasó · ${fechaLarga(dia.fecha)}`;
    $("#cuenta-hora").textContent = primera ? hora12(primera.sale) : "—";
    $("#cuenta-falta").textContent = "Saliste a esta hora";
    $("#cuenta-como").replaceChildren(primera ? `Hacia ${primera.hacia}.` : "");
    deska.setTitle?.("Mi día").catch(() => {});
  }

  $("#avisos").replaceChildren(...(dia.avisos || []).map((a) => el("li", {}, a)));

  // Lista del día: salidas y paradas en orden
  const elementos = [
    ...dia.salidas.map((s) => ({ tipo: "salida", t: s.sale, s })),
    ...(dia.paradas || []).map((p) => ({ tipo: "parada", t: p.llegada, p })),
  ].sort((a, b) => a.t.localeCompare(b.t));
  $("#lista").replaceChildren(...elementos.map((x) => {
    const hecho = fechaLocal(x.t) < ahora;
    if (x.tipo === "salida") {
      const esSiguiente = prox && x.s.sale === prox.sale;
      return el("li", { className: `salida${hecho && !esSiguiente ? " hecho" : ""}${esSiguiente ? " siguiente" : ""}` },
        el("span", { className: "t" }, hora12(x.t).replace(/ .*/, "")),
        el("div", { className: "titulo" }, chip(x.s), `Hacia ${x.s.hacia}`),
        el("div", { className: "detalle" }, x.s.sube_en ? `Sube en ${x.s.sube_en}${x.s.baja_en ? ` · baja en ${x.s.baja_en}` : ""}` : "A pie"));
    }
    return el("li", { className: `parada${hecho ? " hecho" : ""}` },
      el("span", { className: "t" }, hora12(x.t).replace(/ .*/, "")),
      el("div", { className: "titulo" }, x.p.que),
      el("div", { className: "detalle" }, `${x.p.lugar} · hasta las ${hora12(x.p.salida)}`));
  }));

  const llevar = dia.que_llevar || [];
  $("#llevar-caja").hidden = !llevar.length;
  $("#llevar").replaceChildren(...llevar.map((x) => el("li", {}, x.charAt(0).toUpperCase() + x.slice(1))));
}

function mostrarError(texto) {
  $("#error").textContent = texto;
  $("#error").hidden = false;
}

// ---------- importar archivos ----------
async function importar(archivo) {
  try {
    const plan = JSON.parse(await archivo.text());
    await agregar(desdePlan(plan));
  } catch (err) {
    mostrarError(err instanceof SyntaxError ? "Ese archivo no es un JSON válido." : err.message);
  }
}
for (const id of ["#archivo", "#archivo2"]) {
  $(id).addEventListener("change", (e) => {
    if (e.target.files[0]) importar(e.target.files[0]);
    e.target.value = "";
  });
}
let arrastres = 0;
addEventListener("dragenter", (e) => { e.preventDefault(); arrastres++; $("#soltar").hidden = false; });
addEventListener("dragleave", () => { if (--arrastres <= 0) { arrastres = 0; $("#soltar").hidden = true; } });
addEventListener("dragover", (e) => e.preventDefault());
addEventListener("drop", (e) => {
  e.preventDefault();
  arrastres = 0;
  $("#soltar").hidden = true;
  const archivo = e.dataTransfer?.files?.[0];
  if (archivo) importar(archivo);
});
addEventListener("paste", (e) => {
  const archivo = e.clipboardData?.files?.[0];
  const texto = e.clipboardData?.getData("text");
  if (archivo) importar(archivo);
  else if (texto && texto.trim().startsWith("{")) importar(new Blob([texto]));
});

$("#ejemplo").addEventListener("click", async () => {
  try {
    const plan = await (await fetch("ejemplo.json")).json();
    await agregar(desdePlan(plan));
  } catch (err) {
    mostrarError(`No pude abrir el ejemplo: ${err.message}`);
  }
});

$("#elegir").addEventListener("change", (e) => { elegido = e.target.value; pintar(); });

let confirmando = null;
$("#borrar").addEventListener("click", async () => {
  const boton = $("#borrar");
  if (!confirmando) {
    boton.textContent = "¿Seguro? Toca otra vez";
    confirmando = setTimeout(() => { boton.textContent = "Borrar este día"; confirmando = null; }, 4000);
    return;
  }
  clearTimeout(confirmando);
  confirmando = null;
  boton.textContent = "Borrar este día";
  dias = dias.filter((d) => d.id !== elegido);
  elegido = null;
  await guardar();
  pintar();
});

// ---------- acciones para agentes (MCP del panel) ----------
function resumenSalida(s) {
  return { hora: s.sale.slice(11, 16), hacia: corta(s.hacia, 120), ruta: corta(s.ruta, 40), sube_en: corta(s.sube_en, 120) };
}

const ACCIONES = {
  async guardar_plan(input) {
    try {
      await agregar(desdeAgente(input));
      return { ok: true };
    } catch {
      return { ok: false, error: "invalid" };
    }
  },
  async listar_planes(input) {
    return {
      planes: dias.slice(0, input?.limite || 20).map((d) => ({
        id: corta(d.id, 64), fecha: d.fecha, titulo: corta(d.titulo, 120), primera_salida: d.salidas[0]?.sale.slice(11, 16) || "",
      })),
    };
  },
  async ver_plan(input) {
    const dia = input?.id ? dias.find((d) => d.id === input.id) : dias[0];
    if (!dia) return { encontrado: false };
    return {
      encontrado: true, id: corta(dia.id, 64), fecha: dia.fecha, titulo: corta(dia.titulo, 120),
      salidas: dia.salidas.slice(0, 12).map(resumenSalida),
      avisos: (dia.avisos || []).slice(0, 10).map((a) => corta(a, 300)),
      que_llevar: (dia.que_llevar || []).slice(0, 20).map((x) => corta(x, 80)),
    };
  },
  async siguiente_salida() {
    const s = siguiente(dias);
    if (!s) return { hay_salida: false, mensaje: "No hay salidas pendientes. Planea tu día en Día resuelto y guárdalo aquí." };
    const min = minutosHasta(s);
    const mensaje = `Sal a las ${hora12(s.sale)} del ${fechaLarga(s.dia.fecha)} (${falta(min)}) hacia ${s.hacia}. ${comoTexto(s)}`;
    return {
      hay_salida: true, fecha: s.dia.fecha, minutos_faltan: Math.max(-100000, Math.min(100000, min)),
      ...resumenSalida(s), mensaje: corta(mensaje, 400),
    };
  },
};

// Se escucha antes de deska.ready(), como pide la documentación.
deska.on("agent.action", async ({ callId, action, input }) => {
  const accion = ACCIONES[action];
  let resultado;
  try {
    resultado = accion ? await accion(input || {}) : { ok: false, error: "invalid" };
  } catch {
    resultado = { ok: false, error: "failed" };
  }
  try {
    await deska.agent.respond(callId, resultado);
  } catch (err) {
    console.error("[mi-dia] respond", err);
  }
});

// ---------- arranque ----------
await deska.ready();
await cargar();
pintar();
deska.on("storage", async ({ key }) => {
  if (key === CLAVE) { await cargar(); pintar(); }
});
// Refresca la cuenta regresiva cada 30 s, solo mientras el panel se ve.
setInterval(() => {
  const v = deska.visible;
  if (v === false || v?.visible === false) return;
  pintar();
}, 30000);
