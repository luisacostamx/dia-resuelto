// Botón claro/oscuro junto al logo. Sin elegir, sigue al sistema; la elección se guarda en el celular.
(() => {
  const CLAVE = "dia-resuelto.tema";
  const raiz = document.documentElement;
  const marca = document.querySelector(".marca");
  if (!marca) return;
  const sistemaOscuro = matchMedia("(prefers-color-scheme: dark)");
  const oscuro = () => (raiz.dataset.tema ? raiz.dataset.tema === "oscuro" : sistemaOscuro.matches);

  const barra = document.createElement("div");
  barra.className = "barra";
  marca.replaceWith(barra);
  const boton = document.createElement("button");
  boton.type = "button";
  boton.className = "tema";
  barra.append(marca, boton);

  const meta = document.querySelector("meta[name=theme-color]");
  function pintar() {
    const o = oscuro();
    boton.textContent = o ? "☀️ Claro" : "🌙 Oscuro";
    boton.setAttribute("aria-label", o ? "Cambiar a modo claro" : "Cambiar a modo oscuro");
    if (meta) meta.content = o ? "#121315" : "#e4572e";
  }
  boton.addEventListener("click", () => {
    const tema = oscuro() ? "claro" : "oscuro";
    raiz.dataset.tema = tema;
    try { localStorage.setItem(CLAVE, tema); } catch {}
    pintar();
  });
  sistemaOscuro.addEventListener("change", pintar);
  pintar();
})();
