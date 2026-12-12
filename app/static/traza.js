// Pantalla de los agentes trabajando y del resultado.
// Lee /api/planes/{id} cada 700 ms; con id "demo" reproduce una corrida grabada (static/demo/).
const ID = window.PLAN_ID;
const DEMO = ID === "demo";
const $ = (s) => document.querySelector(s);

const AGENTES = [
  { nodo: "interpretar", icono: "🗣️", nombre: "Intérprete", rol: "Entiende tu mensaje y separa tus vueltas" },
  { nodo: "ubicar", icono: "📍", nombre: "Ubicador", rol: "Encuentra cada lugar en el mapa" },
  { nodo: "clima", icono: "🌦️", nombre: "Meteorólogo", rol: "Revisa el pronóstico de mañana" },
  { nodo: "cercanos", icono: "🔎", nombre: "Buscador", rol: "Encuentra la farmacia, el cajero o el súper más cerca de tu ruta" },
  { nodo: "matriz", icono: "🧮", nombre: "Calculista", rol: "Mide cuánto tardas entre cada lugar" },
  { nodo: "planificar", icono: "🧠", nombre: "Planificador", rol: "Decide el mejor orden para tu día" },
  { nodo: "rutear", icono: "🚌", nombre: "Ruteador", rol: "Busca camiones, Mi Macro y Tren reales (SETRAN)" },
  { nodo: "verificar", icono: "✅", nombre: "Verificador", rol: "Revisa que llegues a tiempo y que todo esté abierto" },
  { nodo: "armar", icono: "📲", nombre: "Armador", rol: "Arma tu día en el celular, tu calendario y tu PDF" },
];
const MODOS = { caminar: "🚶", camion: "🚌", macro: "🚍", tren: "🚆", electrico: "🚎" };

// ---------- formato ----------
function hora(iso) {
  if (!iso) return "";
  let [h, m] = iso.slice(11, 16).split(":").map(Number);
  const sufijo = h >= 12 ? "p. m." : "a. m.";
  h = h % 12 || 12;
  return `${h}:${String(m).padStart(2, "0")} ${sufijo}`;
}
function duracion(min) {
  min = Math.round(min);
  if (min < 60) return `${min} min`;
  const h = Math.floor(min / 60), r = min % 60;
  return r ? `${h} h ${r} min` : `${h} h`;
}
const minutosEntre = (a, b) => (new Date(b) - new Date(a)) / 60000;
const pesos = (n) => `$${Number(n || 0).toFixed(2).replace(/\.00$/, "")}`;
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

// ---------- notas de cada agente ----------
// Si el motor manda `nota` (texto para personas), se usa; si no, se saca del resumen técnico.
function nota(ev, vez) {
  if (ev.nota) return ev.nota;
  const r = ev.resumen || "";
  const todos = (re) => [...r.matchAll(re)].map((m) => m[1]);
  switch (ev.nodo) {
    case "interpretar": {
      const n = (r.match(/Pendiente\(/g) || []).length;
      return n ? `Entendí ${n} ${n === 1 ? "vuelta" : "vueltas"} para tu día` : "Entendí tu mensaje";
    }
    case "ubicar": {
      const nombre = todos(/nombre='([^']+)'/g)[0];
      if (!nombre) return "Busqué un lugar";
      return /fuente='supuesto'/.test(r) ? `${nombre} (ubicación aproximada)` : `Encontré ${nombre}`;
    }
    case "clima": {
      const aviso = todos(/avisos': \['([^']+)'/g)[0];
      return aviso || "Sin lluvia a la vista ☀️";
    }
    case "cercanos": {
      if (/lugares: \{\}/.test(r)) return "No hizo falta buscar nada cerca";
      const n = (r.match(/Lugar\(/g) || []).length;
      return n ? `Encontré ${n} ${n === 1 ? "lugar" : "lugares"} cerca de tu ruta` : "Busqué lo que necesitas cerca de tu ruta";
    }
    case "matriz":
      return "Calculé los tiempos entre todos tus lugares";
    case "planificar": {
      const orden = r.match(/'orden': \[([^\]]*)\]/);
      const n = orden ? orden[1].split(",").filter((x) => x.trim()).length : 0;
      if (vez > 1) return "Reacomodé el orden con lo que pidió el Verificador";
      return n ? `Ordené tus ${n} vueltas para no dar vueltas de más` : "Ordené tu día";
    }
    case "rutear": {
      const n = (r.match(/Tramo\(/g) || []).length;
      return n ? `Encontré ${n} trayectos en transporte público` : "Busqué tus rutas";
    }
    case "verificar": {
      if (/ok=True/.test(r)) return "Todo cuadra: llegas a tiempo";
      const tipos = todos(/tipo='([a-z_]+)'/g);
      const legible = { llega_tarde: "llegarías tarde", cerrado: "un lugar estaría cerrado", ruta_inexistente: "una ruta no existe", sin_ruta: "falta una ruta", lugar_no_encontrado: "no encontré un lugar" };
      return tipos.length ? `Ojo: ${legible[tipos[0]] || tipos[0]}. Lo regreso al Planificador` : "Revisé el plan";
    }
    case "armar":
      return "Listo: cada parada en Google Maps, tu calendario y tu PDF";
  }
  return "";
}

// ---------- tarjetas de los agentes ----------
const lista = $("#agentes");
const tarjetas = {};
for (const a of AGENTES) {
  const notas = el("ul", { className: "notas" });
  const estado = el("div", { className: "estado" }, "En espera");
  const nombre = el("div", { className: "nombre" }, a.nombre);
  const li = el("li", { className: "tarjeta agente" },
    el("div", { className: "icono", "aria-hidden": "true" }, a.icono),
    el("div", {}, nombre, el("div", { className: "rol" }, a.rol), notas),
    estado);
  li.dataset.estado = "esperando";
  tarjetas[a.nodo] = { li, notas, estado, nombre };
  lista.append(li);
}

function siguientes(eventos) {
  if (!eventos.length) return ["interpretar"];
  const ultimo = eventos[eventos.length - 1];
  const hubo = (n) => eventos.some((e) => e.nodo === n);
  switch (ultimo.nodo) {
    case "interpretar": return ["ubicar", "clima"];
    case "ubicar":
    case "clima": return hubo("ubicar") && hubo("clima") ? ["cercanos"] : ["ubicar", "clima"].filter((n) => !hubo(n));
    case "cercanos": return ["matriz"];
    case "matriz": return ["planificar"];
    case "planificar": return ["rutear"];
    case "rutear": return ["verificar"];
    case "verificar": return /ok=True/.test(ultimo.resumen || "") || ultimo.ok ? ["armar"] : ["planificar", "armar"];
    default: return [];
  }
}

// Reloj y barra de fases, como el HUD de la portada.
const FASE = { interpretar: 0, ubicar: 1, clima: 1, cercanos: 1, matriz: 2, planificar: 2, rutear: 2, verificar: 3, armar: 4 };
const reloj = { inicio: performance.now(), ritmo: 1, fin: null };
function tic() {
  const s = reloj.fin ?? ((performance.now() - reloj.inicio) / 1000) * reloj.ritmo;
  $("#segundos").textContent = s.toFixed(1);
  if (reloj.fin === null) requestAnimationFrame(tic);
}
requestAnimationFrame(tic);

function pintarFases(eventos, trabajando, terminado) {
  const hechas = eventos.map((e) => FASE[e.nodo] ?? 0);
  const ahora = trabajando.map((n) => FASE[n] ?? 0);
  const fase = terminado ? 5 : Math.max(0, ...hechas.map((f) => f + 0.5), ...ahora.map((f) => f + 0.5));
  $("#avance").style.width = `${Math.min(100, (fase / 5) * 100)}%`;
  [...$("#fases").children].forEach((s, i) => {
    s.className = i < Math.floor(fase) || terminado ? "hecha" : i === Math.floor(fase) ? "ahora" : "";
  });
}

let eventosVistos = [];
function pintarAgentes(eventos, terminado) {
  eventosVistos = eventos;
  const trabajando = terminado ? [] : siguientes(eventos);
  pintarFases(eventos, trabajando, terminado);
  for (const a of AGENTES) {
    const t = tarjetas[a.nodo];
    const suyos = eventos.filter((e) => e.nodo === a.nodo);
    const segundos = suyos.reduce((s, e) => s + (e.duracion_s || 0), 0);
    let vez = 0;
    t.notas.replaceChildren(...suyos.map((e) => el("li", {}, nota(e, ++vez))));
    const vueltas = a.nodo === "planificar" ? suyos.length + (trabajando.includes("planificar") && suyos.length ? 1 : 0) : 0;
    t.nombre.replaceChildren(a.nombre, ...(vueltas > 1 ? [el("span", { className: "vuelta" }, `vuelta ${vueltas}`)] : []));
    if (trabajando.includes(a.nodo)) {
      t.li.dataset.estado = "trabajando";
      t.estado.textContent = "Trabajando…";
    } else if (suyos.length) {
      t.li.dataset.estado = "listo";
      t.estado.textContent = `✓ ${segundos < 1 ? "<1" : Math.round(segundos)} s`;
    } else {
      t.li.dataset.estado = "esperando";
      t.estado.textContent = "En espera";
    }
  }
}

// ---------- resultado ----------
function enlaceGoogle(tramo, plan) {
  const compacto = (iso) => iso.slice(0, 19).replace(/[-:]/g, "");
  const principal = tramo.pasos.find((p) => p.modo !== "caminar");
  const titulo = `${MODOS[principal?.modo] || "🚶"} Sal hacia ${tramo.hasta}`;
  const detalle = tramo.pasos.map(textoPaso).join("\n") +
    `\n\nCosto: ${pesos(tramo.costo_mxn)} · Llegas a las ${hora(tramo.llega)}\nPlaneado con Día resuelto`;
  const q = new URLSearchParams({
    action: "TEMPLATE",
    text: titulo,
    dates: `${compacto(tramo.sale)}/${compacto(tramo.llega)}`,
    details: detalle,
    location: tramo.desde,
    ctz: "America/Mexico_City",
  });
  return { titulo, url: `https://calendar.google.com/calendar/render?${q}` };
}

function textoPaso(p) {
  const min = Math.round(minutosEntre(p.sale, p.llega));
  if (p.modo === "caminar") return `🚶 Camina ${min} min (${Math.round(p.distancia_m)} m)`;
  const ruta = p.ruta?.corta || p.ruta?.nombre || "";
  const letrero = p.letrero ? ` (el que dice «${p.letrero}»)` : "";
  const mapa = tieneCoordenadas(p.sube_en) ? `\n   📍 Parada: ${mapaParada(p.sube_en)}` : "";
  return `${MODOS[p.modo] || "🚌"} ${hora(p.sale)} toma ${ruta}${letrero} en ${p.sube_en?.nombre || "la parada"} y baja en ${p.baja_en?.nombre || "tu parada"} (${min} min)${mapa}`;
}

// Google Maps con la ruta caminando desde donde estés hasta el punto exacto de la parada.
const mapaParada = (parada) =>
  `https://www.google.com/maps/dir/?api=1&destination=${parada.lat},${parada.lon}&travelmode=walking`;
const mapaTramo = (de, a) =>
  `https://www.google.com/maps/dir/?api=1&origin=${de.lat},${de.lon}&destination=${a.lat},${a.lon}&travelmode=transit`;
const mapaLugar = (l) => `https://www.google.com/maps/search/?api=1&query=${l.lat},${l.lon}`;
// Lugar que los agentes no encontraron (fuente «supuesto»): sus coordenadas son un relleno,
// así que en vez de mandar a un punto falso se busca en Google Maps cerca de donde vienes.
const esSupuesto = (l) => l?.fuente === "supuesto";
const buscarLugar = (l, cerca) =>
  "https://www.google.com/maps/search/?api=1&query=" +
  encodeURIComponent(`${l.nombre}${cerca && !esSupuesto(cerca) ? ` cerca de ${cerca.nombre}` : ""}, Guadalajara`);
const tieneCoordenadas = (parada) => parada && Number.isFinite(parada.lat) && Number.isFinite(parada.lon) && (parada.lat || parada.lon);

function pintarPaso(p) {
  const min = Math.round(minutosEntre(p.sale, p.llega));
  if (p.modo === "caminar") {
    return el("li", { className: "paso" }, `🚶 Camina ${min} min`, el("span", { className: "sub" }, `· ${Math.round(p.distancia_m)} m`));
  }
  const color = p.ruta?.color || "#555";
  const sube = p.sube_en || {};
  // `letrero` y `codigo` llegan cuando el motor los mande (headsign y código de parada de OTP).
  const letrero = p.letrero ? el("div", { className: "letrero" }, "Súbete al que dice: ", el("b", {}, p.letrero)) : null;
  const codigo = sube.codigo ? el("span", { className: "sub" }, ` · parada ${sube.codigo}`) : null;
  return el("li", { className: "paso transporte" },
    el("div", { className: "paso-linea" },
      MODOS[p.modo] || "🚌",
      el("span", { className: "ruta", style: `background:${color}` }, p.ruta?.corta || "?"),
      el("span", {}, `${hora(p.sale)} · sube en `, el("b", {}, sube.nombre || "la parada"), codigo, " · baja en ", el("b", {}, p.baja_en?.nombre || "tu parada"))),
    letrero,
    tieneCoordenadas(sube)
      ? el("a", { className: "ir-parada", href: mapaParada(sube), target: "_blank", rel: "noopener" }, "📍 Cómo llegar a la parada")
      : null);
}

function pintarResultado(plan, archivos, ajuste = false) {
  const r = plan.resumen;
  $("#sale").textContent = hora(r.sale_de_casa);
  $("#datos").replaceChildren(
    el("div", { className: "dato" }, el("b", {}, hora(r.termina)), el("span", {}, "Terminas")),
    el("div", { className: "dato" }, el("b", {}, pesos(r.costo_total_mxn)), el("span", {}, `Pasajes · ${r.transbordos} ${r.transbordos === 1 ? "transbordo" : "transbordos"}`)),
    el("div", { className: "dato" }, el("b", {}, duracion(r.minutos_transporte)), el("span", {}, "En transporte")),
    el("div", { className: "dato" }, el("b", {}, duracion(r.minutos_caminando)), el("span", {}, "Caminando")));

  const avisos = [...(plan.avisos || [])];
  if (plan.verificacion && !plan.verificacion.ok) {
    for (const p of plan.verificacion.problemas) avisos.push(`⚠️ ${p.detalle}`);
  }
  $("#avisos").replaceChildren(...avisos.map((a) => el("li", {}, a)));

  pintarPrimeraParada(plan);
  prepararCompartir(plan);
  const sufijo = `${plan.fecha || "dia"}-${(archivos["dia.ics"].match(/planes\/([0-9a-f]+)\//) || ["", "demo"])[1]}`;
  $("#pdf").href = archivos["dia.pdf"];
  $("#pdf").download = `dia-resuelto-${sufijo}.pdf`;
  $("#ics").href = archivos["dia.ics"];
  // En iPhone, sin «download» Safari abre Calendario con «Agregar todo» en vez de un archivo viejo.
  if (/iPhone|iPad|iPod/.test(navigator.userAgent)) $("#ics").removeAttribute("download");
  else $("#ics").download = `dia-resuelto-${sufijo}.ics`;

  const tramos = plan.itinerario.filter((i) => i.tipo === "tramo");
  $("#calendario").replaceChildren(...tramos.map((t) => {
    const g = enlaceGoogle(t, plan);
    const a = el("a", { href: g.url, target: "_blank", rel: "noopener" },
      el("span", {}, el("b", {}, hora(t.sale)), ` · ${g.titulo}`), el("span", { className: "mas" }, "+ Agregar"));
    a.addEventListener("click", () => { a.classList.add("hecho"); a.querySelector(".mas").textContent = "✓ Abierto"; });
    return el("li", {}, a);
  }));

  const tareas = Object.fromEntries((plan.tareas || []).map((t) => [t.id, t]));
  const linea = $("#linea");
  linea.replaceChildren(el("li", { className: "evento" },
    el("div", { className: "t" }, hora(r.sale_de_casa).replace(/ .*/, "")), el("div", { className: "punto" }),
    el("div", {}, el("div", { className: "titulo" }, `Sales de ${plan.origen?.nombre || "casa"}`))));
  let aqui = plan.origen;
  let anterior = plan.origen;
  const destinos = plan.itinerario.filter((x) => x.tipo === "parada").map((x) => x.lugar);
  for (const i of plan.itinerario) {
    if (i.tipo === "tramo") {
      const hacia = destinos.shift() || plan.regreso || plan.origen;
      const verTramo = tieneCoordenadas(aqui) && tieneCoordenadas(hacia) && !esSupuesto(aqui) && !esSupuesto(hacia)
        ? el("a", { className: "ver-mapa", href: mapaTramo(aqui, hacia), target: "_blank", rel: "noopener" }, "🗺️ Ver este tramo en Google Maps")
        : null;
      anterior = aqui;
      aqui = hacia;
      linea.append(el("li", { className: "evento" },
        el("div", { className: "t" }, hora(i.sale).replace(/ .*/, "")), el("div", { className: "punto" }),
        el("div", {},
          el("div", { className: "titulo" }, `Hacia ${i.hasta}`),
          el("div", { className: "detalle" }, `${duracion(i.duracion_min)} · ${pesos(i.costo_mxn)}${i.transbordos ? ` · ${i.transbordos} transbordo${i.transbordos > 1 ? "s" : ""}` : ""}`),
          el("ul", { className: "pasos" }, ...i.pasos.filter((x) => !(x.modo === "caminar" && (x.distancia_m || 0) < 20)).map(pintarPaso)),
          verTramo)));
    } else {
      const t = tareas[i.tarea_id];
      linea.append(el("li", { className: "evento parada", "data-lugar": clave(i.lugar) },
        el("div", { className: "t" }, hora(i.llegada).replace(/ .*/, "")), el("div", { className: "punto" }),
        el("div", {},
          el("div", { className: "titulo" }, t?.descripcion || i.lugar.nombre),
          el("div", { className: "detalle" }, `${i.lugar.nombre} · hasta las ${hora(i.salida)}${i.margen_min > 0 ? ` · llegas ${i.margen_min} min antes` : ""}`),
          esSupuesto(i.lugar)
            ? el("a", { className: "ver-mapa buscar", href: buscarLugar(i.lugar, anterior), target: "_blank", rel: "noopener" },
                `🔎 Buscar ${i.lugar.nombre}${anterior && !esSupuesto(anterior) ? ` cerca de ${corto(anterior.nombre)}` : ""} en Google Maps`)
            : tieneCoordenadas(i.lugar)
              ? el("a", { className: "ver-mapa", href: mapaLugar(i.lugar), target: "_blank", rel: "noopener" }, "📍 Abrir en Google Maps")
              : null)));
    }
  }

  const llevar = [...new Set((plan.tareas || []).flatMap((t) => t.que_llevar || []))];
  $("#llevar-caja").hidden = !llevar.length;
  $("#llevar").replaceChildren(...llevar.map((x) => el("li", {}, x[0].toUpperCase() + x.slice(1))));

  $("#planb-caja").hidden = !(plan.plan_b || []).length;
  // El motor a veces cita tareas por id (t1, t2): se cambian por su nombre.
  const sinIds = (s) => s
    .replace(/\s*\(t\d+[^)]*\)/g, "")
    .replace(/\bt(\d+)\b/g, (m, n) => (tareas[`t${n}`] ? tareas[`t${n}`].descripcion.toLowerCase() : m));
  const limpio = (s) => sinIds(s).trim().replace(/[.:]+$/, "");
  $("#planb").replaceChildren(...(plan.plan_b || []).map((b) => {
    const si = limpio(b.si).replace(/^si /i, "");
    return el("p", {}, el("b", {}, `Si ${si.charAt(0).toLowerCase()}${si.slice(1)}: `), sinIds(b.entonces));
  }));

  $("#fuentes").textContent = "Fuentes: " + (plan.fuentes || []).map((f) => `${f.dato}, ${f.fuente} (${f.corte})`).join(" · ");

  terminar(plan, ajuste);
}

function terminar(plan, ajuste = false) {
  reloj.fin = reloj.fin ?? ((performance.now() - reloj.inicio) / 1000) * reloj.ritmo;
  $("#segundos").textContent = reloj.fin.toFixed(1);
  const vueltas = eventosVistos.filter((e) => e.nodo === "planificar").length;
  $("#antetitulo").textContent = `9 agentes · ${reloj.fin.toFixed(1)} s${vueltas > 1 ? ` · ${vueltas} vueltas del Planificador` : ""}`;
  $("#titulo").replaceChildren("¡Listo! ", el("span", {}, ajuste ? "Tu día está ajustado." : "Tu día está resuelto."));
  const trabajo = $("#trabajo");
  const boton = $("#ver-agentes");
  trabajo.classList.add("terminado");
  boton.hidden = false;
  boton.onclick = () => {
    const abierto = trabajo.classList.toggle("abierto");
    boton.setAttribute("aria-expanded", abierto);
    boton.textContent = abierto ? "Ocultar a los agentes" : "Ver qué hizo cada agente";
  };
  pintarMapa(plan);
  $("#resultado").hidden = false;
  requestAnimationFrame(() => $("#resultado").classList.add("visible"));
  if (ajuste) return;
  setTimeout(() => {
    const destino = matchMedia("(min-width: 900px)").matches ? $("#trabajo") : $("#resultado");
    destino.scrollIntoView({ behavior: "smooth", block: "start" });
  }, 500);
}

// ---------- mapa del día: las calles de la portada (OSM) y tus rutas reales ----------
// Misma proyección que app/salida/portada.py, para dibujar encima de viaje.json.
const CAJA = { sur: 20.645, oeste: -103.425, norte: 20.728, este: -103.315 };
const LAT0 = ((CAJA.sur + CAJA.norte) / 2) * Math.PI / 180;
const ESCALA = 1000 / ((CAJA.este - CAJA.oeste) * Math.cos(LAT0));
const proyectar = (lat, lon) => [(lon - CAJA.oeste) * Math.cos(LAT0) * ESCALA, (CAJA.norte - lat) * ESCALA];
const SVG = "http://www.w3.org/2000/svg";
function s(tag, attrs = {}, padre) {
  const e = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) e.setAttribute(k, v);
  if (padre) padre.append(e);
  return e;
}
function decodificar(texto) {
  const pts = [];
  let i = 0, lat = 0, lon = 0;
  while (i < texto.length) {
    for (const eje of [0, 1]) {
      let r = 0, d = 0, b;
      do { b = texto.charCodeAt(i++) - 63; r |= (b & 31) << d; d += 5; } while (b >= 32);
      const v = r & 1 ? ~(r >> 1) : r >> 1;
      if (eje === 0) lat += v; else lon += v;
    }
    pts.push([lat / 1e5, lon / 1e5]);
  }
  return pts;
}
const corto = (n) => n.replace(/\s*\(.*\)/, "").replace(/^(Hospital Civil) .*/, "$1").split(",")[0];

async function pintarMapa(plan) {
  const svg = $("#mapa-dia");
  const trazos = [];
  for (const i of plan.itinerario.filter((x) => x.tipo === "tramo")) {
    for (const p of i.pasos) {
      let pts = p.geometria ? decodificar(p.geometria) : [];
      if (!pts.length && tieneCoordenadas(p.sube_en) && tieneCoordenadas(p.baja_en)) pts = [[p.sube_en.lat, p.sube_en.lon], [p.baja_en.lat, p.baja_en.lon]];
      if (pts.length > 1) trazos.push({ p, xy: pts.map(([a, b]) => proyectar(a, b)) });
    }
  }
  const lugares = [];
  if (tieneCoordenadas(plan.origen)) lugares.push({ l: plan.origen, casa: true });
  plan.itinerario.filter((x) => x.tipo === "parada" && tieneCoordenadas(x.lugar)).forEach((x, n) => lugares.push({ l: x.lugar, n: n + 1, supuesto: esSupuesto(x.lugar) }));
  if (!trazos.length && lugares.length < 2) return;
  for (const x of lugares) x.xy = proyectar(x.l.lat, x.l.lon);

  // Encuadre: todo el día con margen, en proporción 4:3.
  const todos = [...trazos.flatMap((t) => t.xy), ...lugares.map((x) => x.xy)];
  let [x0, y0, x1, y1] = [Math.min(...todos.map((p) => p[0])), Math.min(...todos.map((p) => p[1])), Math.max(...todos.map((p) => p[0])), Math.max(...todos.map((p) => p[1]))];
  x1 += (x1 - x0) * 0.3; // espacio para los nombres a la derecha
  let w = Math.max(x1 - x0, 60) * 1.25, h = Math.max(y1 - y0, 45) * 1.3;
  if (w / h > 4 / 3) h = w * 3 / 4; else w = h * 4 / 3;
  const cx = (x0 + x1) / 2, cy = (y0 + y1) / 2;
  svg.setAttribute("viewBox", `${(cx - w / 2).toFixed(1)} ${(cy - h / 2).toFixed(1)} ${w.toFixed(1)} ${h.toFixed(1)}`);
  const k = w / 420; // unidades por píxel a ~420 px de ancho
  svg.replaceChildren();
  const defs = s("defs", {}, svg);
  const brillo = s("filter", { id: "dia-brillo", x: "-50%", y: "-50%", width: "200%", height: "200%" }, defs);
  s("feGaussianBlur", { stdDeviation: (2.2 * k).toFixed(2), result: "b" }, brillo);
  const mezcla = s("feMerge", {}, brillo);
  s("feMergeNode", { in: "b" }, mezcla);
  s("feMergeNode", { in: "SourceGraphic" }, mezcla);

  try {
    const v = await fetch("/static/portada/viaje.json").then((r) => r.json());
    const base = s("g", { class: "base" }, svg);
    for (const d of v.parques || []) s("path", { class: "parque", d }, base);
    for (const c of w < 380 ? ["chica", "media", "grande"] : ["media", "grande"]) s("path", { class: `calle ${c}`, d: v.calles[c] }, base);
    for (const tr of v.tren || []) s("path", { class: "tren", d: tr.d, stroke: tr.color }, base);
  } catch {}

  const rutas = s("g", { class: "rutas" }, svg);
  let retraso = 0;
  for (const { p, xy } of trazos) {
    const d = "M" + xy.map((q) => q.map((n) => n.toFixed(1)).join(" ")).join("L");
    const camina = p.modo === "caminar";
    const linea = s("path", { d, class: camina ? "ruta caminar" : "ruta transporte", "vector-effect": "non-scaling-stroke" }, rutas);
    if (!camina) {
      linea.setAttribute("stroke", p.ruta?.color || "#ff6a3d");
      linea.setAttribute("filter", "url(#dia-brillo)");
      linea.style.animationDelay = `${retraso}s`;
      retraso += 0.35;
    }
  }
  for (const x of lugares) {
    const g = s("g", { class: `lugar${x.casa ? " casa" : ""}${x.supuesto ? " supuesto" : ""}`, transform: `translate(${x.xy[0].toFixed(1)} ${x.xy[1].toFixed(1)})` }, svg);
    s("circle", { r: ((x.casa ? 5 : 9) * k).toFixed(2), "stroke-width": (2 * k).toFixed(2) }, g);
    if (!x.casa) s("text", { class: "num", "font-size": (10 * k).toFixed(2), dy: (3.5 * k).toFixed(2) }, g).textContent = x.n;
    const etiqueta = s("text", { class: "nombre", "font-size": (11 * k).toFixed(2), x: (12 * k).toFixed(2), dy: (4 * k).toFixed(2), "stroke-width": (3.5 * k).toFixed(2) }, g);
    etiqueta.textContent = x.casa ? "Casa" : corto(x.l.nombre) + (x.supuesto ? " ?" : "");
    // «Casa» se calla si queda encima de otro lugar.
    if (x.casa && lugares.some((o) => !o.casa && Math.hypot(o.xy[0] - x.xy[0], o.xy[1] - x.xy[1]) < 26 * k)) etiqueta.remove();
  }
  const rutasUsadas = [...new Map(trazos.filter((t) => t.p.modo !== "caminar" && t.p.ruta).map((t) => [t.p.ruta.corta, t.p.ruta])).values()];
  $("#mapa-pie").replaceChildren(
    ...rutasUsadas.map((r) => el("span", { className: "ruta", style: `background:${r.color || "#555"}` }, r.corta)),
    el("span", { className: "pie-camina" }, "··· a pie"),
    el("span", { className: "pie-osm" }, "Mapa © OpenStreetMap"));
  $("#mapa-caja").hidden = false;
}

// El botón grande: Google Maps te lleva caminando a la primera parada donde te subes.
function pintarPrimeraParada(plan) {
  const boton = $("#ir-primera");
  const detalle = $("#ir-detalle");
  const tramos = plan.itinerario.filter((i) => i.tipo === "tramo");
  for (const t of tramos) {
    const i = t.pasos.findIndex((p) => p.modo !== "caminar");
    if (i < 0) continue;
    const p = t.pasos[i];
    if (!tieneCoordenadas(p.sube_en)) break;
    const camina = Math.round(t.pasos.slice(0, i).reduce((m, x) => m + minutosEntre(x.sale, x.llega), 0));
    boton.href = mapaParada(p.sube_en);
    boton.textContent = `📍 Ir a la parada ${p.sube_en.nombre}`;
    detalle.textContent = `${camina >= 1 ? `Caminas ${camina} min y ` : ""}tomas la ${p.ruta?.corta || "ruta"} a las ${hora(p.sale)}`;
    return;
  }
  const primero = plan.itinerario.find((i) => i.tipo === "parada");
  if (primero && esSupuesto(primero.lugar)) {
    boton.href = buscarLugar(primero.lugar, plan.origen);
    boton.textContent = `🔎 Buscar ${primero.lugar.nombre} en Google Maps`;
    detalle.textContent = "";
  } else if (primero && tieneCoordenadas(primero.lugar)) {
    boton.href = mapaLugar(primero.lugar);
    boton.textContent = `📍 Ir a ${primero.lugar.nombre}`;
    detalle.textContent = "";
  } else {
    boton.hidden = true;
  }
}

// Compartir el día: el menú del celular (WhatsApp, Telegram…) o WhatsApp directo en la computadora.
function prepararCompartir(plan) {
  const lineas = [`Mi día resuelto 🚌`, `Salgo de casa a las ${hora(plan.resumen.sale_de_casa)}.`];
  for (const t of plan.itinerario.filter((i) => i.tipo === "tramo")) {
    const p = t.pasos.find((x) => x.modo !== "caminar");
    lineas.push(`• ${hora(t.sale)} ${p ? `${MODOS[p.modo] || "🚌"} ${p.ruta?.corta || ""}` : "🚶"} → ${t.hasta}`);
  }
  const url = location.href;
  const texto = `${lineas.join("\n")}\n\nMi plan con cada parada en Google Maps:`;
  $("#compartir").onclick = async () => {
    if (navigator.share) {
      try { await navigator.share({ title: "Mi día resuelto", text: texto, url }); } catch {}
      return;
    }
    open(`https://wa.me/?text=${encodeURIComponent(`${texto} ${url}`)}`, "_blank", "noopener");
  };
}

function mostrarError(texto) {
  pintarAgentes([], true);
  reloj.fin = reloj.fin ?? 0;
  $("#titulo").replaceChildren("No pudimos ", el("span", {}, "armar tu día."));
  $("#error").replaceChildren(texto, " ", el("a", { className: "enlace", href: "/" }, "Intentar de nuevo"));
  $("#error").hidden = false;
}

function mostrarOriginal(texto) {
  if (!texto) return;
  $("#original").textContent = texto;
  $("#original-caja").hidden = false;
}

// ---------- arranque ----------
async function seguirReal() {
  mostrarOriginal(partes(sessionStorage.getItem(`mensaje-${ID}`)).base);
  try {
    const r = await fetch(`/api/planes/${ID}`);
    if (!r.ok) return mostrarError("Este plan ya no existe.");
    const d = await r.json();
    pintarAgentes(d.eventos, d.estado !== "corriendo");
    if (d.estado === "corriendo") return setTimeout(seguirReal, 700);
    if (d.estado === "error") return mostrarError("Algo falló con los agentes.");
    const plan = await (await fetch(`/api/planes/${ID}/plan.json`)).json();
    mostrarOriginal(partes(plan.mensaje_original).base);
    pintarResultado(plan, archivosDe(ID));
    prepararAjuste({ id: ID, plan, archivos: archivosDe(ID), eventos: d.eventos, segundos: reloj.fin });
  } catch {
    setTimeout(seguirReal, 1500);
  }
}

async function seguirDemo() {
  const [eventos, plan] = await Promise.all([
    fetch("/static/demo/eventos.json").then((r) => r.json()),
    fetch("/static/demo/plan.json").then((r) => r.json()),
  ]);
  mostrarOriginal(plan.mensaje_original);
  const real = eventos.reduce((a, e) => a + (e.duracion_s || 0), 0);
  const repeticion = eventos.reduce((a, e) => a + (e.espera_s ?? 1), 0);
  reloj.inicio = performance.now();
  reloj.ritmo = real / repeticion;
  const vistos = [];
  pintarAgentes(vistos, false);
  for (const ev of eventos) {
    await new Promise((ok) => setTimeout(ok, (ev.espera_s ?? 1) * 1000));
    vistos.push(ev);
    pintarAgentes(vistos, false);
  }
  reloj.fin = real;
  pintarAgentes(vistos, true);
  const archivos = { "dia.pdf": "/static/demo/dia.pdf", "dia.ics": "/static/demo/dia.ics" };
  pintarResultado(plan, archivos);
  prepararAjuste({ id: "demo", plan, archivos, eventos: vistos, segundos: reloj.fin });
}

// ---------- Ajustar mi día: un cambio sobre el plan, sin empezar de cero ----------
// Se manda al mismo motor tu mensaje original más el cambio; luego se compara el plan
// nuevo con el anterior para mostrar qué cambió. «Deshacer» regresa al anterior.
const SEPARADOR = "\n\nCambio de última hora: ";
const CLAVE_CASA = "dia-resuelto.casa";
const historial = [];
let actual = null;

function clave(l) { return (l?.nombre || "").toLowerCase().trim(); }
function partes(mensaje) {
  const [base, ...cambios] = (mensaje || "").split(SEPARADOR);
  return { base, cambios };
}
function archivosDe(id) { return { "dia.pdf": `/api/planes/${id}/dia.pdf`, "dia.ics": `/api/planes/${id}/dia.ics` }; }
const pausa = (ms) => new Promise((ok) => setTimeout(ok, ms));

function prepararAjuste(estado) {
  actual = estado;
  const form = $("#ajustar");
  form.hidden = false;
  document.body.classList.add("con-ajuste");
  if (form.dataset.listo) return;
  form.dataset.listo = "1";
  $("#ajustar-chips").addEventListener("click", (e) => {
    const b = e.target.closest("button[data-texto]");
    if (!b) return;
    const caja = $("#ajuste");
    caja.value = b.dataset.texto;
    caja.focus();
    caja.setSelectionRange(caja.value.length, caja.value.length);
  });
  form.addEventListener("submit", (e) => { e.preventDefault(); ajustar(); });
}

function pintarAvance(eventos, inicio) {
  const siguiente = siguientes(eventos)[0] || "armar";
  const a = AGENTES.find((x) => x.nodo === siguiente) || AGENTES[0];
  $("#ajustar-icono").textContent = a.icono;
  $("#ajustar-texto").textContent = `${a.nombre} · ${a.rol}`;
  const fase = Math.max(0.3, ...eventos.map((e) => (FASE[e.nodo] ?? 0) + 1));
  $("#ajustar-avance").style.width = `${Math.min(96, (fase / 5) * 100)}%`;
  $("#ajustar-seg").textContent = `${((performance.now() - inicio) / 1000).toFixed(1)} s`;
}

async function esperar(id, inicio) {
  let fallos = 0;
  for (;;) {
    await pausa(700);
    let d;
    try {
      const r = await fetch(`/api/planes/${id}`);
      if (!r.ok) throw new Error();
      d = await r.json();
    } catch {
      if (++fallos > 8) throw new Error("se perdió la conexión");
      continue;
    }
    pintarAgentes(d.eventos, d.estado !== "corriendo");
    pintarAvance(d.eventos, inicio);
    if (d.estado === "listo") return d.eventos;
    if (d.estado === "error") throw new Error("algo falló con los agentes");
  }
}

async function ajustar() {
  const caja = $("#ajuste");
  const cambio = caja.value.trim();
  const form = $("#ajustar");
  if (cambio.length < 4 || form.classList.contains("trabajando")) return caja.focus();
  const anterior = actual;
  const mensaje = anterior.plan.mensaje_original + SEPARADOR + cambio.replace(/([^.!?])$/, "$1.");
  // La casa guardada se manda, salvo que el cambio diga desde dónde empiezas.
  let casa = null;
  try { casa = localStorage.getItem(CLAVE_CASA); } catch {}
  if (/empiez|salgo de|parto de|estoy en|dej[oa] (el|mi) (carro|coche|auto)/i.test(cambio)) casa = null;

  form.classList.add("trabajando");
  $("#ajustar-error").hidden = true;
  $("#ajustar-progreso").hidden = false;
  $("#ajustar-avance").style.width = "6%";
  const inicio = performance.now();
  const contador = setInterval(() => { $("#ajustar-seg").textContent = `${((performance.now() - inicio) / 1000).toFixed(1)} s`; }, 100);
  try {
    const r = await fetch("/api/planear", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(casa ? { mensaje, origen: casa } : { mensaje }),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "no pudimos empezar");
    sessionStorage.setItem(`mensaje-${d.id}`, mensaje);
    pintarAvance([], inicio);
    const eventos = await esperar(d.id, inicio);
    const pr = await fetch(`/api/planes/${d.id}/plan.json`);
    if (!pr.ok) throw new Error("no encontré el plan nuevo");
    const plan = await pr.json();
    const segundos = (performance.now() - inicio) / 1000;
    historial.push(anterior);
    caja.value = "";
    mostrar({ id: d.id, plan, archivos: archivosDe(d.id), eventos, segundos }, anterior, cambio);
  } catch (err) {
    pintarAgentes(anterior.eventos, true);
    $("#ajustar-error").textContent = `No pude ajustar tu día: ${err.message}. Tu plan sigue igual.`;
    $("#ajustar-error").hidden = false;
  } finally {
    clearInterval(contador);
    form.classList.remove("trabajando");
    $("#ajustar-progreso").hidden = true;
  }
}

// Pinta un plan (nuevo o anterior) sin repetir la pantalla de los agentes.
function mostrar(estado, previo, cambio) {
  history.replaceState(null, "", `/traza/${estado.id}`);
  reloj.fin = estado.segundos;
  pintarAgentes(estado.eventos, true);
  pintarResultado(estado.plan, estado.archivos, true);
  prepararAjuste(estado);
  const hero = $("#hero");
  hero.classList.remove("recien");
  void hero.offsetWidth;
  hero.classList.add("recien");
  pintarCambios(previo, estado, cambio);
  $("#cambios").scrollIntoView({ behavior: "smooth", block: "center" });
}

function deshacer() {
  const previo = historial.pop();
  if (!previo) return;
  mostrar(previo, null, null);
}

function paradas(plan) {
  const tareas = Object.fromEntries((plan.tareas || []).map((t) => [t.id, t]));
  return new Map(plan.itinerario.filter((i) => i.tipo === "parada")
    .map((i) => [clave(i.lugar), { ...i, texto: tareas[i.tarea_id]?.descripcion || i.lugar.nombre }]));
}

function diferencias(a, b) {
  const pa = paradas(a), pb = paradas(b);
  const lista = [];
  for (const [k, i] of pb) if (!pa.has(k)) lista.push({ clase: "c-mas", signo: "+", texto: i.texto, nota: `${i.lugar.nombre} · ${hora(i.llegada)}` });
  for (const [k, i] of pa) if (!pb.has(k)) lista.push({ clase: "c-menos", signo: "−", texto: i.texto, nota: "ya no va" });
  let horas = 0;
  for (const [k, i] of pb) {
    const j = pa.get(k);
    if (j && Math.abs(minutosEntre(j.llegada, i.llegada)) >= 10 && horas++ < 2) {
      lista.push({ clase: "c-hora", signo: "🕘", texto: `${i.texto}: ${hora(i.llegada)}`, nota: `antes ${hora(j.llegada)}` });
    }
  }
  const ra = a.resumen, rb = b.resumen;
  if (Math.abs(minutosEntre(ra.sale_de_casa, rb.sale_de_casa)) >= 1) lista.push({ clase: "c-dato", signo: "🚪", texto: `Sales a las ${hora(rb.sale_de_casa)}`, nota: `antes ${hora(ra.sale_de_casa)}` });
  if (Math.abs(minutosEntre(ra.termina, rb.termina)) >= 1) lista.push({ clase: "c-dato", signo: "🏁", texto: `Terminas a las ${hora(rb.termina)}`, nota: `antes ${hora(ra.termina)}` });
  if (Math.abs((ra.costo_total_mxn || 0) - (rb.costo_total_mxn || 0)) >= 0.5) lista.push({ clase: "c-dato", signo: "💵", texto: `Pasajes ${pesos(rb.costo_total_mxn)}`, nota: `antes ${pesos(ra.costo_total_mxn)}` });
  return { lista, nuevos: [...pb.keys()].filter((k) => !pa.has(k)) };
}

function pintarCambios(previo, estado, cambio) {
  const caja = $("#cambios");
  if (!previo) {
    caja.replaceChildren(el("h3", {}, "↩ Volviste a tu plan anterior"),
      ...(historial.length ? [el("div", { className: "cambios-botones" }, botonDeshacer())] : []));
    caja.hidden = false;
    return;
  }
  const { lista, nuevos } = diferencias(previo.plan, estado.plan);
  for (const k of nuevos) document.querySelector(`.evento.parada[data-lugar="${CSS.escape(k)}"]`)?.classList.add("nuevo");
  caja.replaceChildren(
    el("h3", {}, "✨ Ajusté tu día"),
    el("p", { className: "cambio-dicho" }, `«${cambio}»`),
    lista.length
      ? el("ul", {}, ...lista.map((x) => el("li", { className: x.clase },
          el("span", { className: "s", "aria-hidden": "true" }, x.signo),
          el("span", {}, el("span", { className: "t" }, x.texto), " ", el("small", {}, x.nota)))))
      : el("p", { className: "cambio-dicho" }, "Lo revisé y tu día queda igual: así ya funcionaba."),
    el("div", { className: "cambios-botones" }, botonDeshacer()));
  caja.hidden = false;
}

function botonDeshacer() {
  const b = el("button", { type: "button", className: "ver-agentes deshacer" }, "↩ Deshacer");
  b.addEventListener("click", deshacer);
  return b;
}

DEMO ? seguirDemo() : seguirReal();
