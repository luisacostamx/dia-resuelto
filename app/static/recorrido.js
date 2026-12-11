// Portada: el mapa de Guadalajara del héroe y el recorrido con scroll (mensaje → 9 agentes → el día).
// Datos: /static/portada/viaje.json (lo genera app/salida/portada.py desde el plan de la demo).
(async () => {
  const NS = "http://www.w3.org/2000/svg";
  const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
  if (document.documentElement.classList.contains("modo-app")) return;
  let v;
  try {
    v = await (await fetch("/static/portada/viaje.json")).json();
  } catch {
    return;
  }

  const limitar = (x) => Math.max(0, Math.min(1, x));
  const suave = (k) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);
  const mezclar = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k);
  const el = (padre, tag, attrs = {}) => {
    const e = document.createElementNS(NS, tag);
    for (const [k, val] of Object.entries(attrs)) e.setAttribute(k, val);
    padre.append(e);
    return e;
  };
  const trazo = (puntos) => puntos.map(([x, y], i) => `${i ? "L" : "M"}${x} ${y}`).join("");
  const cajaDe = (paths) => {
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    for (const p of paths) {
      const b = p.getBBox();
      x1 = Math.min(x1, b.x); y1 = Math.min(y1, b.y);
      x2 = Math.max(x2, b.x + b.width); y2 = Math.max(y2, b.y + b.height);
    }
    return { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
  };
  const holgura = (b, f, min) => {
    const w = Math.max(b.w * f, min), h = Math.max(b.h * f, min);
    return { x: b.x + b.w / 2 - w / 2, y: b.y + b.h / 2 - h / 2, w, h };
  };
  const alrededor = (xy, r) => ({ x: xy[0] - r, y: xy[1] - r, w: 2 * r, h: 2 * r });
  // Encaja el foco f dentro de la zona z de la pantalla (fracciones del svg).
  function vista(svg, f, z) {
    const W = svg.clientWidth || innerWidth, H = svg.clientHeight || innerHeight;
    const s = Math.min((z.w * W) / f.w, (z.h * H) / f.h);
    const cx = f.x + f.w / 2, cy = f.y + f.h / 2;
    return [cx - ((z.x + z.w / 2) * W) / s, cy - ((z.y + z.h / 2) * H) / s, W / s, H / s];
  }
  function fondo(svg, conChicas) {
    const defs = el(svg, "defs");
    const brillo = el(defs, "filter", { id: `${svg.id}-brillo`, x: "-50%", y: "-50%", width: "200%", height: "200%" });
    el(brillo, "feGaussianBlur", { stdDeviation: "2.2", result: "b" });
    const m = el(brillo, "feMerge");
    el(m, "feMergeNode", { in: "b" });
    el(m, "feMergeNode", { in: "SourceGraphic" });
    el(svg, "path", { class: "parque", d: v.parques });
    for (const c of conChicas ? ["chica", "media", "grande"] : ["media", "grande"]) el(svg, "path", { class: `calle ${c}`, d: v.calles[c] });
    for (const t of v.tren) el(svg, "path", { class: "tren", d: t.d, stroke: t.color });
    return defs;
  }
  // Rutas del plan: el camión con su color y brillo, la caminata punteada revelada con máscara.
  function rutas(svg, defs, padre = svg) {
    return v.tramos.map((t, i) => {
      const g = el(padre, "g");
      if (t.modo === "caminar") {
        const mascara = el(defs, "mask", { id: `${svg.id}-m${i}`, maskUnits: "userSpaceOnUse" });
        const revela = el(mascara, "path", { d: t.d, fill: "none", stroke: "#fff", "stroke-width": "10", "stroke-linecap": "round" });
        const linea = el(g, "path", { class: "ruta caminar", d: t.d, mask: `url(#${svg.id}-m${i})` });
        return { ...t, linea, revela, largo: linea.getTotalLength() };
      }
      const linea = el(g, "path", { class: "ruta camion", d: t.d, stroke: t.color || "#ff6a3d", filter: `url(#${svg.id}-brillo)` });
      return { ...t, linea, revela: linea, largo: linea.getTotalLength() };
    }).map((t) => {
      t.revela.style.strokeDasharray = `${t.largo} ${t.largo}`;
      t.revela.style.strokeDashoffset = t.largo;
      return t;
    });
  }
  const pintarRuta = (t, dibujado) => { t.revela.style.strokeDashoffset = t.largo - dibujado; };

  // =====================================================================
  // Héroe: el día entero se dibuja en bucle detrás del titular.
  // =====================================================================
  const svgHeroe = document.getElementById("heroe-mapa");
  if (svgHeroe) {
    const defs = fondo(svgHeroe, false);
    const tr = rutas(svgHeroe, defs);
    const total = tr.reduce((a, t) => a + t.largo, 0);
    const todo = holgura(cajaDe(tr.map((t) => t.linea)), 1.1, 200);
    const casa = el(svgHeroe, "circle", { class: "heroe-casa", r: "5", cx: v.lugares[0].xy[0], cy: v.lugares[0].xy[1] });
    const zona = () => (innerWidth >= 900 ? { x: 0.5, y: 0.5, w: 0.46, h: 0.44 } : { x: 0.04, y: 0.62, w: 0.92, h: 0.32 });
    const encuadrar = () => svgHeroe.setAttribute("viewBox", vista(svgHeroe, todo, zona()).join(" "));
    encuadrar();
    addEventListener("resize", encuadrar);
    let antes = null;
    (function cuadro() {
      const p = window.__heroe ? window.__heroe.progreso : 1;
      if (p !== antes) {
        antes = p;
        let resto = p < 0 ? 0 : total * p;
        for (const t of tr) {
          const d = Math.min(t.largo, resto);
          resto -= d;
          pintarRuta(t, d);
        }
        svgHeroe.classList.toggle("apagando", p < 0);
        casa.classList.toggle("activo", p > 0);
      }
      requestAnimationFrame(cuadro);
    })();
  }

  // =====================================================================
  // Recorrido con scroll
  // =====================================================================
  const svg = document.getElementById("mapa");
  const seccion = document.getElementById("recorrido");
  if (!svg || !seccion) return;
  const defs = fondo(svg, true);

  // Capas de los agentes (debajo de las rutas del día).
  const gMatriz = el(svg, "g", { class: "matriz" });
  const gFantasma = el(svg, "g", { class: "fantasmas" });
  const gV1 = el(svg, "g", { class: "conector v1" });
  const gV2 = el(svg, "g", { class: "conector v2" });
  for (const t of v.tramos) el(gFantasma, "path", { class: "fantasma", d: t.d });
  const tramos = rutas(svg, defs);

  // Lugares: 0 casa, 1 Hospital Civil, 2 Plaza del Sol, 3 Mercado Libertad (orden de viaje.json).
  const L = v.lugares.map((l) => l.xy);
  const CORTO = ["Casa", "Hospital Civil", "Plaza del Sol", "Mercado Libertad"];
  const lineas = (padre, pares, clase) => pares.map(([a, b]) => {
    const p = el(padre, "path", { class: clase, d: trazo([L[a], L[b]]) });
    const largo = p.getTotalLength();
    p.style.strokeDasharray = `${largo} ${largo}`;
    p.style.strokeDashoffset = largo;
    return { p, largo };
  });
  const matriz = lineas(gMatriz, [[0, 1], [0, 2], [0, 3], [1, 2], [1, 3], [2, 3]], "linea-matriz");
  // Vuelta 1: los lentes antes de la cita (el Verificador lo regresa). Vuelta 2: los lentes al final.
  const v1 = lineas(gV1, [[0, 2], [2, 1], [1, 3], [3, 0]], "linea-orden");
  const v2 = lineas(gV2, [[0, 1], [1, 3], [3, 2], [2, 0]], "linea-orden");
  const ORDEN_V1 = { 2: 1, 1: 2, 3: 3 };
  const ORDEN_V2 = { 1: 1, 3: 2, 2: 3 };

  const radar = [1, 2, 3].map((i) => el(svg, "circle", { class: "radar", cx: L[i][0], cy: L[i][1], r: "0" }));
  const lugares = v.lugares.map((l, i) => {
    const g = el(svg, "g", { class: `lugar ${i ? "" : "casa"}`, transform: `translate(${l.xy[0]} ${l.xy[1]})` });
    el(g, "circle", { r: "6" });
    const abajo = CORTO[i] === "Plaza del Sol";
    const texto = el(g, "text", abajo ? { x: "-4", y: "22" } : { x: "11", y: "4" });
    texto.textContent = CORTO[i];
    const num = el(g, "text", { class: "orden", x: "0", y: "4", "text-anchor": "middle" });
    return { g, num };
  });
  const marcador = el(svg, "g", { class: "marcador" });
  el(marcador, "circle", { class: "halo", r: "16" });
  el(marcador, "circle", { class: "punto", r: "6" });

  // ---------- escenas ----------
  // Agentes (0–10): segundos reales de la corrida de la demo. Día (11–20): minutos del día.
  const AGENTES = [
    { seg: [0, 0], modo: "✍️ Tu mensaje" },
    { seg: [0, 4.1], modo: "🧠 Intérprete" },
    { seg: [4.1, 4.7], modo: "☀️ Clima" },
    { seg: [4.7, 10.2], modo: "📍 Ubicador" },
    { seg: [10.2, 10.3], modo: "🔎 Buscador" },
    { seg: [10.3, 12.6], modo: "🧮 Matriz" },
    { seg: [12.6, 21.2], modo: "🗺️ Planificador" },
    { seg: [21.2, 21.6], modo: "🛑 Verificador" },
    { seg: [21.6, 28.3], modo: "🔁 Vuelta 2" },
    { seg: [28.3, 28.6], modo: "✅ Verificador" },
    { seg: [28.6, 29.7], modo: "📦 Armador" },
  ];
  const DIA = [
    { t: [544.65, 544.65], tramos: [], lugar: 0, modo: "🏠 En casa", aviso: "<b>🔔 Deska · Mi día</b>Sales 9:04 a. m. · en 13 h 27 min" },
    { t: [544.65, 553.62], tramos: [0], modo: "🚶 A pie", aviso: "<b>📄 Tu PDF · QR del tramo</b>Cómo llegar caminando a la parada Plaza del Sol" },
    { t: [553.62, 574.08], tramos: [1], modo: "🚌 C123-V1", aviso: "<b>📅 Calendario · 9:04</b>🚌 C123-V1 → Hospital Civil · Sube en Plaza del Sol" },
    { t: [577.0, 588.85], tramos: [2, 3], modo: "🚌 C21" },
    { t: [588.85, 648.85], tramos: [], lugar: 1, modo: "🏥 En tu cita" },
    { t: [649.0, 672.03], tramos: [4], modo: "🚶 A pie" },
    { t: [672.03, 702.03], tramos: [], lugar: 3, modo: "🛒 En el mercado" },
    { t: [704.38, 743.47], tramos: [5, 6, 7], modo: "🚌 C123-V1" },
    { t: [743.47, 763.47], tramos: [], lugar: 2, modo: "👓 Plaza del Sol" },
    { t: [764.0, 777.75], tramos: [8], modo: "🏠 De vuelta", final: true },
  ];
  const NA = AGENTES.length;
  const INICIO = 544.65, FIN = 777.75, TOTAL_S = 29.7;
  const VISITA = { 0: 0, 4: 1, 6: 3, 8: 2 };

  // ---------- cámara ----------
  const todo = holgura(cajaDe(tramos.map((t) => t.linea)), 1.15, 200);
  const ciudad = holgura(todo, 1.6, 300);
  const pins = holgura({ x: Math.min(...L.map((p) => p[0])), y: Math.min(...L.map((p) => p[1])), w: 0, h: 0 }, 1, 0);
  pins.w = Math.max(...L.map((p) => p[0])) - pins.x; pins.h = Math.max(...L.map((p) => p[1])) - pins.y;
  const lugaresFoco = holgura(pins, 1.3, 220);
  const focosAgentes = [ciudad, ciudad, ciudad, lugaresFoco, lugaresFoco, lugaresFoco, lugaresFoco,
    alrededor(L[2], 170), lugaresFoco, lugaresFoco, lugaresFoco];
  const focosDia = DIA.map((e) =>
    e.final ? todo
      : e.tramos.length ? holgura(cajaDe(e.tramos.map((i) => tramos[i].linea)), 1.35, 220)
      : alrededor(L[e.lugar], 150));
  const focos = [...focosAgentes, ...focosDia];
  const zona = () => (innerWidth >= 900 ? { x: 0.04, y: 0.22, w: 0.52, h: 0.7 }
    : { x: 0.06, y: 0.2, w: 0.88, h: innerHeight > innerWidth ? 0.36 : 0.5 });

  // ---------- HUD y capas HTML ----------
  const $ = (id) => document.getElementById(id);
  const hora = $("hud-hora"), ampm = $("hud-ampm"), modo = $("hud-modo"), clima = $("hud-clima");
  const avance = $("hud-avance"), marcas = $("hud-marcas");
  const burbuja = $("burbuja"), burbujaTexto = $("burbuja-texto"), chips = [...$("tareas-chips").children];
  const selloNo = $("sello-no"), selloSi = $("sello-si"), entregables = $("entregables"), aviso = $("aviso");
  const MENSAJE = v.mensaje || "";
  const MARCAS_AGENTES = "<span>0 s</span><span>Entender</span><span>Ubicar</span><span>Planear</span><span>Verificar</span><span>29.7 s</span>";
  const MARCAS_DIA = "<span>9:04</span><span>Hospital</span><span>Mercado</span><span>Plaza del Sol</span><span>12:57</span>";
  let marcasActuales = "";
  const ponerMarcas = (html) => { if (html !== marcasActuales) { marcas.innerHTML = html; marcasActuales = html; } };
  const articulos = [...seccion.querySelectorAll(".escena")];
  const vidrios = articulos.map((a) => a.querySelector(".vidrio"));
  const hud = document.querySelector(".hud-dia");
  let avisoActual = "";

  const mostrar = (elem, o, y = 12) => {
    elem.style.opacity = o.toFixed(3);
    elem.style.transform = `translateY(${((1 - o) * y).toFixed(1)}px)`;
    elem.style.visibility = o > 0.01 ? "visible" : "hidden";
  };

  let pendiente = false;
  function pintar() {
    pendiente = false;
    const vh = innerHeight;
    const s = -seccion.getBoundingClientRect().top / vh; // 0 = tarjeta de intro en pantalla
    // Cada tarjeta se desvanece si sube hasta la hora de arriba (solo cuando quedan encimadas).
    const rh = hud.getBoundingClientRect();
    const techo = rh.bottom + 12;
    vidrios.forEach((c) => {
      const r = c.getBoundingClientRect();
      c.style.opacity = r.left < rh.right ? limitar((r.top - techo) / 90).toFixed(3) : "1";
    });

    const total = NA + DIA.length;
    const gReal = s - 0.25;
    const g = reducido ? Math.round(gReal) : gReal;
    const j = Math.max(-1, Math.min(total - 1, Math.floor(g)));
    const p = j < 0 ? 0 : reducido ? 1 : limitar((g - j) / 0.85);
    const ventana = (a, b) => limitar((g - a) / 0.3) * (1 - limitar((g - b) / 0.3));
    const enAgentes = j < NA;

    // Cámara
    const anterior = j <= 0 ? ciudad : focos[j - 1];
    const actual = j < 0 ? ciudad : focos[j];
    const z = zona();
    svg.setAttribute("viewBox", mezclar(vista(svg, anterior, z), vista(svg, actual, z), reducido ? 1 : suave(limitar(p / 0.55))).join(" "));

    // ---- agentes ----
    mostrar(burbuja, ventana(-0.3, 2.7));
    burbujaTexto.textContent = MENSAJE.slice(0, Math.round(MENSAJE.length * limitar(g / 0.7)));
    burbujaTexto.classList.toggle("escribiendo", g > 0 && g < 0.7);
    chips.forEach((c, i) => mostrar(c, ventana(1 + i * 0.15, 2.7)));
    clima.style.opacity = limitar((g - 2) / 0.3).toFixed(3);
    lugares.forEach(({ g: gr }, i) => {
      gr.style.opacity = (j >= NA ? 1 : limitar((g - 3 - i * 0.18) / 0.18)).toFixed(3);
    });
    radar.forEach((r) => {
      const k = limitar(g - 4);
      r.setAttribute("r", (8 + 70 * k).toFixed(1));
      r.style.opacity = (ventana(4, 4.9) * (1 - k * 0.7)).toFixed(3);
    });
    const revelar = (lista, desde, dur) => lista.forEach(({ p: pa, largo }, i) => {
      const k = limitar((g - desde - i * (dur / lista.length) * 0.6) / (dur / lista.length + 0.1));
      pa.style.strokeDashoffset = (largo * (1 - k)).toFixed(1);
    });
    revelar(matriz, 5, 0.6);
    gMatriz.style.opacity = (1 - limitar((g - 6) / 0.4)).toFixed(3);
    revelar(v1, 6, 0.6);
    gV1.style.opacity = ventana(6, 8).toFixed(3);
    gV1.classList.toggle("error", g >= 7 && g < 8);
    revelar(v2, 8, 0.5);
    gV2.style.opacity = ventana(8, 10.7).toFixed(3);
    gFantasma.style.opacity = (g < NA ? 0.35 * limitar((g - 8.4) / 0.4) : 0.07).toFixed(3);
    lugares[2].g.classList.toggle("error", g >= 7 && g < 8);
    lugares.forEach(({ num }, i) => {
      const n = g >= 6 && g < 8 ? ORDEN_V1[i] : g >= 8 && g < NA ? ORDEN_V2[i] : null;
      num.textContent = n || "";
    });
    lugares.forEach(({ g: gr }) => gr.classList.toggle("numerado", g >= 6 && g < NA));
    mostrar(selloNo, ventana(7, 8), 20);
    mostrar(selloSi, ventana(9, 10), 20);
    mostrar(entregables, ventana(10, 11), 30);

    // ---- día ----
    const jd = j - NA;
    const pd = jd < 0 ? 0 : p;
    let punta = null;
    DIA.forEach((e, k) => {
      const largoTotal = e.tramos.reduce((a, i) => a + tramos[i].largo, 0);
      let resto = k < jd ? largoTotal : k > jd ? 0 : largoTotal * (reducido ? 1 : limitar((pd - 0.12) / 0.8));
      for (const i of e.tramos) {
        const t = tramos[i];
        const d = Math.min(t.largo, resto);
        resto -= d;
        pintarRuta(t, d);
        if (k === jd && d > 0) punta = t.linea.getPointAtLength(d);
      }
    });
    const avisoHtml = jd >= 0 && jd < 3 ? DIA[jd].aviso : "";
    if (avisoHtml && avisoHtml !== avisoActual) { aviso.innerHTML = avisoHtml; avisoActual = avisoHtml; }
    mostrar(aviso, avisoHtml ? limitar(pd / 0.3) : 0, -10);

    if (enAgentes) {
      const a = AGENTES[Math.max(0, j)];
      const seg = j < 0 ? 0 : a.seg[0] + (a.seg[1] - a.seg[0]) * p;
      hora.textContent = seg.toFixed(1);
      ampm.textContent = "s";
      modo.textContent = j < 0 ? "🗺️ Guadalajara" : a.modo;
      avance.style.width = `${limitar(seg / TOTAL_S) * 100}%`;
      ponerMarcas(MARCAS_AGENTES);
      marcador.style.display = "none";
    } else {
      const e = DIA[jd];
      const k = e.tramos.length ? limitar((pd - 0.12) / 0.8) : pd;
      const min = e.t[0] + (e.t[1] - e.t[0]) * (reducido ? 1 : k);
      let h = Math.floor(min / 60);
      const m = Math.floor(min % 60);
      ampm.textContent = h >= 12 ? "p. m." : "a. m.";
      h = h % 12 || 12;
      hora.textContent = `${h}:${String(m).padStart(2, "0")}`;
      modo.textContent = e.modo;
      avance.style.width = `${limitar((min - INICIO) / (FIN - INICIO)) * 100}%`;
      ponerMarcas(MARCAS_DIA);
      if (!punta) {
        const ref = e.lugar !== undefined ? L[e.lugar] : null;
        punta = ref ? { x: ref[0], y: ref[1] } : tramos[e.tramos[0]].linea.getPointAtLength(0);
      }
      marcador.style.display = reducido ? "none" : "";
      marcador.setAttribute("transform", `translate(${punta.x} ${punta.y})`);
    }
    lugares.forEach(({ g: gr }, i) => {
      const visto = Object.entries(VISITA).some(([esc, lug]) => lug === i && Number(esc) <= jd);
      gr.classList.toggle("activo", visto);
    });
  }
  const pedir = () => {
    if (!pendiente) {
      pendiente = true;
      requestAnimationFrame(pintar);
    }
  };
  addEventListener("scroll", pedir, { passive: true });
  addEventListener("resize", pedir);
  pintar();
})();
