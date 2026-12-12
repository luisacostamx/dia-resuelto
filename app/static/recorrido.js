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

  // Lugares: 0 casa (Santa Tere), 1 Hospital Civil, 2 Farmacia Carrey, 3 CFE Plaza Patria, 4 Mercado Corona (orden de viaje.json).
  const L = v.lugares.map((l) => l.xy);
  const CORTO = ["Casa", "Hospital Civil", "Farmacia", "CFE Plaza Patria", "Mercado Corona"];
  const lineas = (padre, pares, clase) => pares.map(([a, b]) => {
    const p = el(padre, "path", { class: clase, d: trazo([L[a], L[b]]) });
    const largo = p.getTotalLength();
    p.style.strokeDasharray = `${largo} ${largo}`;
    p.style.strokeDashoffset = largo;
    return { p, largo };
  });
  const matriz = lineas(gMatriz, [[0, 1], [0, 3], [0, 4], [1, 3], [1, 4], [2, 3], [2, 4], [3, 4]], "linea-matriz");
  // El orden del Planificador: la cita, la farmacia de junto, la CFE y el mercado de regreso.
  // (Si el Verificador lo regresara, aquí se dibujaría una segunda vuelta; en esta corrida cuadró a la primera.)
  const v1 = lineas(gV1, [[0, 1], [1, 2], [2, 3], [3, 4], [4, 0]], "linea-orden");
  const ORDEN_V1 = { 1: 1, 2: 2, 3: 3, 4: 4 };

  const radar = [1, 2, 3, 4].map((i) => el(svg, "circle", { class: "radar", cx: L[i][0], cy: L[i][1], r: "0" }));
  const lugares = v.lugares.map((l, i) => {
    const g = el(svg, "g", { class: `lugar ${i ? "" : "casa"}`, transform: `translate(${l.xy[0]} ${l.xy[1]})` });
    el(g, "circle", { r: "6" });
    const abajo = CORTO[i] === "Mercado Corona";
    const izquierda = CORTO[i] === "Farmacia"; // está a 154 m del hospital: su nombre va del otro lado
    const texto = el(g, "text", abajo ? { x: "-4", y: "22" } : izquierda ? { x: "-11", y: "16", "text-anchor": "end" } : { x: "11", y: "4" });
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
    { seg: [0, 1.7], modo: "✍️ Tu mensaje" },
    { seg: [1.7, 7.6], modo: "📍 Ubicar, buscar y planear" },
    { seg: [7.6, 8.3], modo: "✅ Verificador" },
    { seg: [8.3, 8.4], modo: "📲 Listo" },
  ];
  const DIA = [
    { t: [539.73, 556.72], tramos: [0, 1, 2], modo: "🚌 C123-V2", aviso: "<b>📍 Google Maps · Ir a la parada</b>José Clemente Orozco · en tu esquina" },
    { t: [630.0, 674.78], tramos: [3, 4, 5, 6], modo: "💊 Farmacia · 🚆 L3", aviso: "<b>📅 Calendario · 10:50</b>🚆 Tren Ligero → CFE Plaza Patria · Sube en Santuario" },
    { t: [737.98, 756.48], tramos: [7, 8, 9], modo: "🚆 Tren Ligero L3", aviso: "<b>🔔 Deska · Mi día</b>Siguiente: Tren Ligero 12:20 · Plaza Patria" },
    { t: [787.12, 796.33], tramos: [10, 11, 12], modo: "🏠 De vuelta", final: true },
  ];
  const NA = AGENTES.length;
  const INICIO = 539.73, FIN = 796.33, TOTAL_S = 8.4;
  // [escena del día, lugar] que queda marcado como visitado.
  const VISITA = [[0, 0], [0, 1], [1, 2], [1, 3], [2, 4]];

  // ---------- cámara ----------
  const todo = holgura(cajaDe(tramos.map((t) => t.linea)), 1.15, 200);
  const ciudad = holgura(todo, 1.6, 300);
  const pins = holgura({ x: Math.min(...L.map((p) => p[0])), y: Math.min(...L.map((p) => p[1])), w: 0, h: 0 }, 1, 0);
  pins.w = Math.max(...L.map((p) => p[0])) - pins.x; pins.h = Math.max(...L.map((p) => p[1])) - pins.y;
  const lugaresFoco = holgura(pins, 1.3, 220);
  const focosAgentes = [ciudad, lugaresFoco, lugaresFoco, lugaresFoco];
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
  const MARCAS_AGENTES = "<span>0 s</span><span>Entender</span><span>Ubicar</span><span>Planear</span><span>Verificar</span><span>8.4 s</span>";
  const MARCAS_DIA = "<span>8:59</span><span>Hospital</span><span>Farmacia</span><span>CFE</span><span>Mercado</span><span>1:16</span>";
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
    // 0 mensaje · 1 lugares, tiempos y orden · 2 el Verificador lo revisa · 3 entrega
    mostrar(burbuja, ventana(-0.3, 0.95));
    burbujaTexto.textContent = MENSAJE.slice(0, Math.round(MENSAJE.length * limitar(g / 0.45)));
    burbujaTexto.classList.toggle("escribiendo", g > 0 && g < 0.45);
    chips.forEach((c, i) => mostrar(c, ventana(0.4 + i * 0.12, 0.95)));
    clima.style.opacity = limitar((g - 1) / 0.3).toFixed(3);
    lugares.forEach(({ g: gr }, i) => {
      gr.style.opacity = (j >= NA ? 1 : limitar((g - 1 - i * 0.08) / 0.12)).toFixed(3);
    });
    radar.forEach((r) => {
      const k = limitar((g - 1.15) / 0.35);
      r.setAttribute("r", (8 + 60 * k).toFixed(1));
      r.style.opacity = (ventana(1.1, 1.5) * (1 - k * 0.7)).toFixed(3);
    });
    const revelar = (lista, desde, dur) => lista.forEach(({ p: pa, largo }, i) => {
      const k = limitar((g - desde - i * (dur / lista.length) * 0.6) / (dur / lista.length + 0.05));
      pa.style.strokeDashoffset = (largo * (1 - k)).toFixed(1);
    });
    revelar(matriz, 1.3, 0.25);
    gMatriz.style.opacity = (1 - limitar((g - 1.55) / 0.15)).toFixed(3);
    revelar(v1, 1.55, 0.3);
    gV1.style.opacity = ventana(1.55, 3.7).toFixed(3);
    gV2.style.opacity = "0";
    gFantasma.style.opacity = (g < NA ? 0.35 * limitar((g - 2.6) / 0.3) : 0.07).toFixed(3);
    lugares.forEach(({ num }, i) => {
      const n = g >= 1.55 && g < NA ? ORDEN_V1[i] : null;
      num.textContent = n || "";
    });
    lugares.forEach(({ g: gr }) => gr.classList.toggle("numerado", g >= 1.55 && g < NA));
    mostrar(selloNo, 0, 20);
    mostrar(selloSi, ventana(2.1, 3), 20);
    mostrar(entregables, ventana(3, 4), 30);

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
    const avisoHtml = jd >= 0 && DIA[jd].aviso ? DIA[jd].aviso : "";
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
      const visto = VISITA.some(([esc, lug]) => lug === i && esc <= jd);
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
