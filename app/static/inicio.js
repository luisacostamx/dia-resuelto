// La herramienta: un chat para mandar tus vueltas (escritas o compartidas desde otra app) a los agentes.
const EJEMPLO =
  "Mañana salgo de la colonia Santa Tere a las 8. Tengo cita en el Hospital Civil a las 9:30, luego surtir la receta en una farmacia (son 15 minutos), pagar la luz en la CFE de Plaza Patria, comprar fruta en el Mercado Corona y regresar a casa.";

const forma = document.querySelector("#forma");
const caja = document.querySelector("#mensaje");
const entrada = document.querySelector("#entrada");
const enviar = document.querySelector("#enviar");
const estado = document.querySelector("#estado");
const error = document.querySelector("#error");
const origen = document.querySelector("#origen");
const casaBoton = document.querySelector("#casa-boton");
const casaCampo = document.querySelector("#casa-campo");
const casaTexto = document.querySelector("#casa-texto");
const reducido = matchMedia("(prefers-reduced-motion: reduce)").matches;
const tactil = matchMedia("(pointer: coarse)").matches;

// La caja crece con lo que escribes.
function crecer() {
  caja.style.height = "auto";
  caja.style.height = `${caja.scrollHeight}px`;
}
caja.addEventListener("input", crecer);

// ---------- tu casa: un chip que se abre; se guarda solo en este celular ----------
const CLAVE_CASA = "dia-resuelto.casa";
const guardada = (() => { try { return localStorage.getItem(CLAVE_CASA) || ""; } catch { return ""; } })();
const corto = (t) => (t.length > 34 ? `${t.slice(0, 32)}…` : t);
function pintarCasa() {
  casaTexto.textContent = origen.value.trim() ? corto(origen.value.trim()) : "el Centro";
}
origen.value = guardada;
pintarCasa();
origen.addEventListener("input", pintarCasa);
casaBoton.addEventListener("click", () => {
  const abrir = casaCampo.hidden;
  casaCampo.hidden = !abrir;
  casaBoton.setAttribute("aria-expanded", String(abrir));
  if (abrir) origen.focus();
});

// ---------- compartido desde WhatsApp (Android) o el Atajo de iOS: ?text=…&title=…&url=… ----------
const q = new URLSearchParams(location.search);
const compartido = [q.get("title"), q.get("text"), q.get("url")].filter(Boolean).join("\n").trim();
if (compartido) {
  caja.value = compartido;
  document.querySelector("#compartido").hidden = false;
  history.replaceState(null, "", "/");
}

// ---------- arranques: agregan una frase para completar ----------
function agregar(frase) {
  const actual = caja.value.replace(/\s+$/, "");
  caja.value = actual ? `${actual}${/[.,;:]$/.test(actual) ? " " : ". "}${frase}` : frase;
  caja.focus();
  caja.setSelectionRange(caja.value.length, caja.value.length);
  crecer();
}
document.querySelectorAll(".arranques [data-frase]").forEach((b) => {
  b.addEventListener("click", () => agregar(b.dataset.frase));
});
document.querySelector("#ejemplo").addEventListener("click", () => {
  caja.value = EJEMPLO;
  caja.focus();
  crecer();
});

// ---------- ejemplos que se escriben solos mientras la caja está vacía ----------
const IDEAS = [
  "Cita a las 10 en el Hospital Civil, luego la farmacia y el súper.",
  "Pagar la luz, recoger un paquete en Correos y comer con mi mamá a las 2.",
  "Entro a trabajar a las 9 en Chapultepec; saliendo paso al banco y al mercado.",
  "Trámite en el SAT a las 11 y comprar útiles en el Centro. Salgo de Tlaquepaque.",
];
if (!reducido) {
  let idea = 0, letra = 0, pausa = 0;
  setInterval(() => {
    if (caja.value || document.activeElement === caja) return;
    if (pausa > 0) { pausa -= 1; return; }
    const texto = IDEAS[idea];
    letra += 1;
    caja.placeholder = `Ej.: ${texto.slice(0, letra)}`;
    if (letra >= texto.length) {
      pausa = 40; // ~2.4 s leyendo
      letra = 0;
      idea = (idea + 1) % IDEAS.length;
    }
  }, 60);
}

// En computadora, Enter manda y Shift+Enter hace salto de línea. En el celular, Enter es salto de línea.
caja.addEventListener("keydown", (e) => {
  if (e.key === "Enter" && !e.shiftKey && !tactil && !e.isComposing) {
    e.preventDefault();
    forma.requestSubmit();
  }
});

forma.addEventListener("submit", async (e) => {
  e.preventDefault();
  const mensaje = caja.value.trim();
  if (!mensaje) {
    caja.focus();
    estado.textContent = "Escribe al menos una vuelta para mañana.";
    return;
  }
  const casa = origen.value.trim();
  try {
    if (casa) localStorage.setItem(CLAVE_CASA, casa);
    else localStorage.removeItem(CLAVE_CASA);
  } catch {}
  enviar.disabled = true;
  entrada.classList.add("enviando");
  estado.textContent = "Mandando a los agentes…";
  error.hidden = true;
  try {
    const r = await fetch("/api/planear", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(casa ? { mensaje, origen: casa } : { mensaje }),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "No pudimos empezar");
    sessionStorage.setItem(`mensaje-${d.id}`, mensaje);
    location.href = `/traza/${d.id}`;
  } catch (err) {
    entrada.classList.remove("enviando");
    estado.textContent = "";
    error.textContent = `No pudimos empezar: ${err.message}. Inténtalo otra vez.`;
    error.hidden = false;
    enviar.disabled = false;
  }
});

crecer();
