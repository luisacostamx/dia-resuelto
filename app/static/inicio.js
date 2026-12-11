// Pantalla de inicio: recibe el mensaje (escrito o compartido desde otra app) y arranca el plan.
const EJEMPLO =
  "Mañana salgo de Ciudad del Sol en Zapopan a las 8:30, sin carro. Tengo cita en el Hospital Civil Fray Antonio Alcalde a las 10, luego quiero recoger mis lentes en Plaza del Sol y comprar fruta en el Mercado de San Juan de Dios.";

const forma = document.querySelector("#forma");
const caja = document.querySelector("#mensaje");
const enviar = document.querySelector("#enviar");
const error = document.querySelector("#error");

// Compartir desde WhatsApp (Android) o desde el Atajo de iOS llega como ?text=…&title=…&url=…
const q = new URLSearchParams(location.search);
const compartido = [q.get("title"), q.get("text"), q.get("url")].filter(Boolean).join("\n").trim();
if (compartido) {
  caja.value = compartido;
  document.querySelector("#compartido").hidden = false;
  history.replaceState(null, "", "/");
}

document.querySelector("#ejemplo").addEventListener("click", () => {
  caja.value = EJEMPLO;
  caja.focus();
});

forma.addEventListener("submit", async (e) => {
  e.preventDefault();
  const mensaje = caja.value.trim();
  if (!mensaje) return;
  enviar.disabled = true;
  enviar.textContent = "Mandando a los agentes…";
  error.hidden = true;
  try {
    const r = await fetch("/api/planear", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ mensaje }),
    });
    const d = await r.json();
    if (!r.ok) throw new Error(d.detail || "No pudimos empezar");
    sessionStorage.setItem(`mensaje-${d.id}`, mensaje);
    location.href = `/traza/${d.id}`;
  } catch (err) {
    error.textContent = `No pudimos empezar: ${err.message}. Inténtalo otra vez.`;
    error.hidden = false;
    enviar.disabled = false;
    enviar.textContent = "Resolver mi día";
  }
});
