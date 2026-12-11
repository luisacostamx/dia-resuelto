// Portada: el día de ejemplo recorrido sobre el mapa de Guadalajara, al ritmo del scroll.
// Datos: /static/portada/viaje.json (lo genera app/salida/portada.py desde el plan de la demo).
(async () => {
  const svg = document.getElementById("mapa");
  const seccion = document.getElementById("recorrido");
  if (!svg || !seccion) return;
  const NS = "http://www.w3.org/2000/svg";
  const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
  let v;
  try {
    v = await (await fetch("/static/portada/viaje.json")).json();
  } catch {
    return;
  }

  // ---------- escenas (mismo orden que los <article data-escena>) ----------
  const ESCENAS = [
    { t: [544.65, 544.65], tramos: [], lugar: 0, modo: "🏠 En casa" },
    { t: [544.65, 553.62], tramos: [0], modo: "🚶 A pie" },
    { t: [553.62, 574.08], tramos: [1], modo: "🚌 C123-V1" },
    { t: [577.0, 588.85], tramos: [2, 3], modo: "🚌 C21" },
    { t: [588.85, 648.85], tramos: [], lugar: 1, modo: "🏥 En tu cita" },
    { t: [649.0, 672.03], tramos: [4], modo: "🚶 A pie" },
    { t: [672.03, 702.03], tramos: [], lugar: 3, modo: "🛒 En el mercado" },
    { t: [704.38, 743.47], tramos: [5, 6, 7], modo: "🚌 C123-V1" },
    { t: [743.47, 763.47], tramos: [], lugar: 2, modo: "👓 Plaza del Sol" },
    { t: [764.0, 777.75], tramos: [8], modo: "🏠 De vuelta", final: true },
  ];
  const INICIO = 544.65, FIN = 777.75;
  const CORTO = ["Casa", "Hospital Civil", "Plaza del Sol", "Mercado Libertad"];

  // ---------- dibujo ----------
  const el = (tag, attrs = {}, padre = svg) => {
    const e = document.createElementNS(NS, tag);
    for (const [k, val] of Object.entries(attrs)) e.setAttribute(k, val);
    padre.append(e);
    return e;
  };
  const defs = el("defs");
  const brillo = el("filter", { id: "brillo", x: "-50%", y: "-50%", width: "200%", height: "200%" }, defs);
  el("feGaussianBlur", { stdDeviation: "2.2", result: "b" }, brillo);
  const mezcla = el("feMerge", {}, brillo);
  el("feMergeNode", { in: "b" }, mezcla);
  el("feMergeNode", { in: "SourceGraphic" }, mezcla);

  el("path", { class: "parque", d: v.parques });
  for (const c of ["chica", "media", "grande"]) el("path", { class: `calle ${c}`, d: v.calles[c] });
  for (const t of v.tren) el("path", { class: "tren", d: t.d, stroke: t.color });
  for (const t of v.tramos) el("path", { class: "fantasma", d: t.d });

  const tramos = v.tramos.map((t, i) => {
    const g = el("g");
    if (t.modo === "caminar") {
      // La caminata es punteada: se revela con una máscara que crece sobre el trazo.
      const mascara = el("mask", { id: `m${i}`, maskUnits: "userSpaceOnUse" }, defs);
      const revela = el("path", { d: t.d, fill: "none", stroke: "#fff", "stroke-width": "10", "stroke-linecap": "round" }, mascara);
      const linea = el("path", { class: "ruta caminar", d: t.d, mask: `url(#m${i})` }, g);
      return { ...t, linea, revela, largo: linea.getTotalLength() };
    }
    const linea = el("path", { class: "ruta camion", d: t.d, stroke: t.color || "#ff6a3d" }, g);
    return { ...t, linea, revela: linea, largo: linea.getTotalLength() };
  });
  for (const t of tramos) {
    t.revela.style.strokeDasharray = `${t.largo} ${t.largo}`;
    t.revela.style.strokeDashoffset = t.largo;
  }

  const lugares = v.lugares.map((l, i) => {
    const g = el("g", { class: "lugar", transform: `translate(${l.xy[0]} ${l.xy[1]})` });
    el("circle", { r: "6" }, g);
    // Casa y Plaza del Sol quedan juntas: la etiqueta de la plaza va abajo.
    const abajo = (CORTO[i] || "") === "Plaza del Sol";
    const texto = el("text", abajo ? { x: "-4", y: "22" } : { x: "11", y: "4" }, g);
    texto.textContent = CORTO[i] || l.nombre;
    return g;
  });
  const marcador = el("g", { class: "marcador" });
  el("circle", { class: "halo", r: "16" }, marcador);
  el("circle", { class: "punto", r: "6" }, marcador);

  // ---------- cámara ----------
  const caja = (paths) => {
    let x1 = Infinity, y1 = Infinity, x2 = -Infinity, y2 = -Infinity;
    for (const p of paths) {
      const b = p.getBBox();
      x1 = Math.min(x1, b.x); y1 = Math.min(y1, b.y);
      x2 = Math.max(x2, b.x + b.width); y2 = Math.max(y2, b.y + b.height);
    }
    return { x: x1, y: y1, w: x2 - x1, h: y2 - y1 };
  };
  const alrededor = (xy, r) => ({ x: xy[0] - r, y: xy[1] - r, w: 2 * r, h: 2 * r });
  const holgura = (b, f, min) => {
    const w = Math.max(b.w * f, min), h = Math.max(b.h * f, min);
    return { x: b.x + b.w / 2 - w / 2, y: b.y + b.h / 2 - h / 2, w, h };
  };
  const todo = holgura(caja(tramos.map((t) => t.linea)), 1.15, 200);
  const focos = ESCENAS.map((e) =>
    e.final ? todo
      : e.tramos.length ? holgura(caja(e.tramos.map((i) => tramos[i].linea)), 1.35, 120)
      : alrededor(v.lugares[e.lugar].xy, 150));

  // Zona de la pantalla donde debe quedar el foco: libre de la hora (arriba) y de la tarjeta.
  function zona() {
    const W = innerWidth, H = innerHeight;
    if (W >= 900) return { x: 0.04, y: 0.22, w: 0.52, h: 0.7 };
    return { x: 0.06, y: 0.2, w: 0.88, h: H > W ? 0.36 : 0.5 };
  }
  function vista(f) {
    const W = svg.clientWidth || innerWidth, H = svg.clientHeight || innerHeight, z = zona();
    const s = Math.min((z.w * W) / f.w, (z.h * H) / f.h);
    const cx = f.x + f.w / 2, cy = f.y + f.h / 2;
    return [cx - ((z.x + z.w / 2) * W) / s, cy - ((z.y + z.h / 2) * H) / s, W / s, H / s];
  }
  const mezclar = (a, b, k) => a.map((x, i) => x + (b[i] - x) * k);
  const suave = (k) => (k < 0.5 ? 4 * k * k * k : 1 - Math.pow(-2 * k + 2, 3) / 2);
  const limitar = (x) => Math.max(0, Math.min(1, x));

  // ---------- HUD ----------
  const hora = document.getElementById("hud-hora");
  const ampm = document.getElementById("hud-ampm");
  const modo = document.getElementById("hud-modo");
  const avance = document.getElementById("hud-avance");
  const articulos = [...seccion.querySelectorAll(".escena")];
  const vidrios = articulos.map((a) => a.querySelector(".vidrio"));
  const hud = document.querySelector(".hud-dia");
  function ponerHora(min) {
    let h = Math.floor(min / 60), m = Math.floor(min % 60);
    ampm.textContent = h >= 12 ? "p. m." : "a. m.";
    h = h % 12 || 12;
    hora.textContent = `${h}:${String(m).padStart(2, "0")}`;
    avance.style.width = `${limitar((min - INICIO) / (FIN - INICIO)) * 100}%`;
  }
  const VISITA = { 0: 0, 4: 1, 6: 3, 8: 2 };

  // ---------- render según el scroll ----------
  let pendiente = false;
  function pintar() {
    pendiente = false;
    const vh = innerHeight;
    const s = -seccion.getBoundingClientRect().top / vh; // 0 = tarjeta de intro en pantalla
    const activo = Math.max(0, Math.min(articulos.length - 1, Math.round(s)));
    articulos.forEach((a, i) => a.classList.toggle("activa", i === activo));
    // Cada tarjeta se desvanece al llegar a la hora de arriba, para no taparla.
    const techo = hud.getBoundingClientRect().bottom + 12;
    vidrios.forEach((c) => {
      const r = c.getBoundingClientRect();
      c.style.opacity = limitar((r.top - techo) / 90).toFixed(3);
    });

    // Escena j se anima mientras su tarjeta entra: p de 0 a 1.
    const j = Math.max(-1, Math.min(ESCENAS.length - 1, Math.floor(s - 0.25)));
    const p = j < 0 ? 0 : limitar((s - 0.25 - j) / 0.85);

    if (reducido) {
      svg.setAttribute("viewBox", vista(todo).join(" "));
      for (const t of tramos) t.revela.style.strokeDashoffset = 0;
      marcador.style.display = "none";
      const e = ESCENAS[Math.max(0, activo - 1)];
      ponerHora(e.t[1]);
      modo.textContent = e.modo;
      lugares.forEach((g) => g.classList.add("activo"));
      return;
    }

    // Cámara: del foco anterior al de esta escena en la primera mitad.
    const anterior = j <= 0 ? todo : focos[j - 1];
    const actual = j < 0 ? todo : focos[j];
    svg.setAttribute("viewBox", mezclar(vista(anterior), vista(actual), suave(limitar(p / 0.55))).join(" "));

    // Trazos: completos los de escenas pasadas; los de esta, según p.
    let punta = null;
    ESCENAS.forEach((e, k) => {
      const total = e.tramos.reduce((a, i) => a + tramos[i].largo, 0);
      let resto = k < j ? total : k > j ? 0 : total * limitar((p - 0.12) / 0.8);
      for (const i of e.tramos) {
        const t = tramos[i];
        const dibujado = Math.min(t.largo, resto);
        resto -= dibujado;
        t.revela.style.strokeDashoffset = t.largo - dibujado;
        if (k === j && dibujado > 0) punta = t.linea.getPointAtLength(dibujado);
      }
    });

    const e = ESCENAS[Math.max(0, j)];
    const k = e.tramos.length ? limitar((p - 0.12) / 0.8) : limitar(p);
    ponerHora(j < 0 ? INICIO : e.t[0] + (e.t[1] - e.t[0]) * k);
    modo.textContent = j < 0 ? "🗺️ Guadalajara" : e.modo;

    if (!punta) {
      const ref = j < 0 ? v.lugares[0].xy : e.lugar !== undefined ? v.lugares[e.lugar].xy
        : e.tramos.length ? null : v.lugares[0].xy;
      if (ref) punta = { x: ref[0], y: ref[1] };
      else {
        const t = tramos[e.tramos[0]];
        punta = t.linea.getPointAtLength(0);
      }
    }
    marcador.setAttribute("transform", `translate(${punta.x} ${punta.y})`);
    lugares.forEach((g, i) => {
      const visto = Object.entries(VISITA).some(([esc, lug]) => lug === i && Number(esc) <= j);
      g.classList.toggle("activo", visto);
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
