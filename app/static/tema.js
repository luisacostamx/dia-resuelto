// Botón claro/oscuro junto al logo. Sin elegir, sigue al sistema; la elección se guarda en el celular.
(() => {
  const CLAVE = "dia-resuelto.tema";
  const raiz = document.documentElement;
  const marcas = [...document.querySelectorAll(".marca")];
  if (!marcas.length) return;
  const sistemaOscuro = matchMedia("(prefers-color-scheme: dark)");
  // Sin elegir: la portada va de noche (el botón ofrece claro); la app instalada sigue al sistema.
  const base = () => (raiz.classList.contains("modo-app") ? sistemaOscuro.matches : true);
  const oscuro = () => (raiz.dataset.tema ? raiz.dataset.tema === "oscuro" : base());
  const meta = document.querySelector("meta[name=theme-color]");

  const botones = marcas.map((marca) => {
    const barra = document.createElement("div");
    barra.className = "barra " + [...marca.classList].filter((c) => c !== "marca").join(" ");
    marca.replaceWith(barra);
    const boton = document.createElement("button");
    boton.type = "button";
    boton.className = "tema";
    barra.append(marca, boton);
    boton.addEventListener("click", () => {
      const tema = oscuro() ? "claro" : "oscuro";
      raiz.dataset.tema = tema;
      try { localStorage.setItem(CLAVE, tema); } catch {}
      pintar();
    });
    return boton;
  });

  function pintar() {
    const o = oscuro();
    for (const b of botones) {
      b.textContent = o ? "☀︎" : "☾";
      b.title = o ? "Modo claro" : "Modo oscuro";
      b.setAttribute("aria-label", o ? "Cambiar a modo claro" : "Cambiar a modo oscuro");
    }
    if (meta) meta.content = o ? "#121315" : "#e4572e";
  }
  sistemaOscuro.addEventListener("change", pintar);
  pintar();
})();
