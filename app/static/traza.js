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

function pintarAgentes(eventos, terminado) {
  const trabajando = terminado ? [] : siguientes(eventos);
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

function pintarResultado(plan, archivos) {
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
  $("#pdf").href = archivos["dia.pdf"];
  $("#ics").href = archivos["dia.ics"];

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
  const destinos = plan.itinerario.filter((x) => x.tipo === "parada").map((x) => x.lugar);
  for (const i of plan.itinerario) {
    if (i.tipo === "tramo") {
      const hacia = destinos.shift() || plan.regreso || plan.origen;
      const verTramo = tieneCoordenadas(aqui) && tieneCoordenadas(hacia)
        ? el("a", { className: "ver-mapa", href: mapaTramo(aqui, hacia), target: "_blank", rel: "noopener" }, "🗺️ Ver este tramo en Google Maps")
        : null;
      aqui = hacia;
      linea.append(el("li", { className: "evento" },
        el("div", { className: "t" }, hora(i.sale).replace(/ .*/, "")), el("div", { className: "punto" }),
        el("div", {},
          el("div", { className: "titulo" }, `Hacia ${i.hasta}`),
          el("div", { className: "detalle" }, `${duracion(i.duracion_min)} · ${pesos(i.costo_mxn)}${i.transbordos ? ` · ${i.transbordos} transbordo${i.transbordos > 1 ? "s" : ""}` : ""}`),
          el("ul", { className: "pasos" }, ...i.pasos.map(pintarPaso)),
          verTramo)));
    } else {
      const t = tareas[i.tarea_id];
      linea.append(el("li", { className: "evento parada" },
        el("div", { className: "t" }, hora(i.llegada).replace(/ .*/, "")), el("div", { className: "punto" }),
        el("div", {},
          el("div", { className: "titulo" }, t?.descripcion || i.lugar.nombre),
          el("div", { className: "detalle" }, `${i.lugar.nombre} · hasta las ${hora(i.salida)}${i.margen_min > 0 ? ` · llegas ${i.margen_min} min antes` : ""}`),
          tieneCoordenadas(i.lugar)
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

  $("#titulo").textContent = "¡Listo! Tu día está resuelto";
  $("#resultado").hidden = false;
  setTimeout(() => $("#resultado").scrollIntoView({ behavior: "smooth", block: "start" }), 600);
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
    const camina = t.pasos.slice(0, i).reduce((m, x) => m + minutosEntre(x.sale, x.llega), 0);
    boton.href = mapaParada(p.sube_en);
    boton.textContent = `📍 Ir a la parada ${p.sube_en.nombre}`;
    detalle.textContent = `${camina ? `Caminas ${Math.round(camina)} min y ` : ""}tomas la ${p.ruta?.corta || "ruta"} a las ${hora(p.sale)}`;
    return;
  }
  const primero = plan.itinerario.find((i) => i.tipo === "parada");
  if (primero && tieneCoordenadas(primero.lugar)) {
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
  $("#titulo").textContent = "No pudimos armar tu día";
  $("#error").replaceChildren(texto, " ", el("a", { className: "enlace", href: "/" }, "Intentar de nuevo"));
  $("#error").hidden = false;
}

function mostrarOriginal(texto) {
  if (!texto) return;
  $("#original").textContent = `«${texto}»`;
  $("#original").hidden = false;
}

// ---------- arranque ----------
async function seguirReal() {
  mostrarOriginal(sessionStorage.getItem(`mensaje-${ID}`));
  try {
    const r = await fetch(`/api/planes/${ID}`);
    if (!r.ok) return mostrarError("Este plan ya no existe.");
    const d = await r.json();
    pintarAgentes(d.eventos, d.estado !== "corriendo");
    if (d.estado === "corriendo") return setTimeout(seguirReal, 700);
    if (d.estado === "error") return mostrarError("Algo falló con los agentes.");
    const plan = await (await fetch(`/api/planes/${ID}/plan.json`)).json();
    mostrarOriginal(plan.mensaje_original);
    pintarResultado(plan, { "dia.pdf": `/api/planes/${ID}/dia.pdf`, "dia.ics": `/api/planes/${ID}/dia.ics` });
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
  const vistos = [];
  pintarAgentes(vistos, false);
  for (const ev of eventos) {
    await new Promise((ok) => setTimeout(ok, (ev.espera_s ?? 1) * 1000));
    vistos.push(ev);
    pintarAgentes(vistos, false);
  }
  pintarAgentes(vistos, true);
  pintarResultado(plan, { "dia.pdf": "/static/demo/dia.pdf", "dia.ics": "/static/demo/dia.ics" });
}

DEMO ? seguirDemo() : seguirReal();
