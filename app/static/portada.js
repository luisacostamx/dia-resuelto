// Portada: demo en bucle del héroe, aparición al hacer scroll, botón fijo e instalación como app.
(() => {
  const raiz = document.documentElement;
  const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ---------- enlaces internos: bajan suave sin dejar #… en la dirección (al recargar abre arriba) ----------
  document.addEventListener("click", (e) => {
    const a = e.target.closest('a[href^="#"]');
    if (!a || e.metaKey || e.ctrlKey || e.shiftKey) return;
    const destino = document.getElementById(a.getAttribute("href").slice(1));
    if (!destino) return;
    e.preventDefault();
    destino.scrollIntoView({ behavior: reducido ? "auto" : "smooth", block: "start" });
    if (destino.id === "herramienta" && matchMedia("(pointer: fine)").matches) setTimeout(() => document.getElementById("mensaje")?.focus({ preventScroll: true }), reducido ? 0 : 700);
  });

  // ---------- aparecer al entrar en pantalla ----------
  const revelar = document.querySelectorAll(".revelar");
  if ("IntersectionObserver" in window && !reducido) {
    const io = new IntersectionObserver((entradas) => {
      for (const e of entradas) if (e.isIntersecting) { e.target.classList.add("visto"); io.unobserve(e.target); }
    }, { rootMargin: "0px 0px -12% 0px" });
    revelar.forEach((el) => io.observe(el));
  } else revelar.forEach((el) => el.classList.add("visto"));

  // ---------- botón fijo «Resolver mi día» ----------
  const cta = document.getElementById("cta-fija");
  const heroe = document.getElementById("inicio");
  const herramienta = document.getElementById("herramienta");
  if (cta && heroe && herramienta && "IntersectionObserver" in window) {
    let pasoHeroe = false, enHerramienta = false;
    const pintar = () => cta.classList.toggle("visible", pasoHeroe && !enHerramienta);
    new IntersectionObserver(([e]) => { pasoHeroe = !e.isIntersecting; pintar(); }).observe(heroe);
    new IntersectionObserver(([e]) => { enHerramienta = e.isIntersecting; pintar(); }, { threshold: 0.15 }).observe(herramienta);
  }

  // ---------- instalar ----------
  const boton = document.getElementById("instalar-boton");
  const pasosIos = document.getElementById("pasos-ios");
  const qr = document.getElementById("instalar-qr");
  const esIos = /iPhone|iPad|iPod/.test(navigator.userAgent) || (navigator.platform === "MacIntel" && navigator.maxTouchPoints > 1);
  const esCelular = esIos || /Android/.test(navigator.userAgent);
  if (esIos && pasosIos) pasosIos.hidden = false;
  if (esCelular && qr) qr.hidden = true;
  let aviso = null;
  addEventListener("beforeinstallprompt", (e) => {
    e.preventDefault();
    aviso = e;
    if (boton) boton.hidden = false;
  });
  boton?.addEventListener("click", async () => {
    if (!aviso) return;
    aviso.prompt();
    await aviso.userChoice.catch(() => {});
    aviso = null;
    boton.hidden = true;
  });
  addEventListener("appinstalled", () => { if (boton) boton.hidden = true; });

  if (raiz.classList.contains("modo-app")) return;

  // ---------- demo en bucle del héroe ----------
  const texto = document.getElementById("heroe-texto");
  const resultado = document.getElementById("heroe-resultado");
  if (!texto || !resultado) return;
  const MENSAJE = "Mañana: cita a las 9:30 en el Hospital Civil, surtir la receta en una farmacia, pagar la luz en la CFE de Plaza Patria y comprar fruta en el Mercado Corona.";
  const CICLO = 11000;
  window.__heroe = { progreso: 0 }; // recorrido.js dibuja las rutas del héroe con este progreso
  if (reducido) {
    texto.textContent = MENSAJE;
    resultado.classList.add("visible");
    window.__heroe.progreso = 1;
    return;
  }
  let inicio = performance.now();
  let visible = true;
  new IntersectionObserver(([e]) => { visible = e.isIntersecting; }).observe(heroe);
  function cuadro(t) {
    if (visible) {
      const ms = (t - inicio) % CICLO;
      const escribir = Math.min(1, ms / 3200);
      texto.textContent = MENSAJE.slice(0, Math.round(MENSAJE.length * escribir));
      texto.classList.toggle("escribiendo", escribir < 1);
      resultado.classList.toggle("visible", ms > 3600 && ms < 10200);
      window.__heroe.progreso = ms < 3800 ? 0 : ms < 8300 ? (ms - 3800) / 4500 : ms < 10300 ? 1 : -1;
    } else inicio = t - ((t - inicio) % CICLO);
    requestAnimationFrame(cuadro);
  }
  requestAnimationFrame(cuadro);
})();
