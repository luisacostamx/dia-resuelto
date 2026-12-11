// Pantalla de inicio: recibe el mensaje (escrito o compartido desde otra app) y arranca el plan.
const EJEMPLO =
  "Mañana salgo de Ciudad del Sol en Zapopan a las 8:30, sin carro. Tengo cita en el Hospital Civil Fray Antonio Alcalde a las 10, luego quiero recoger mis lentes en Plaza del Sol y comprar fruta en el Mercado de San Juan de Dios.";

const forma = document.querySelector("#forma");
const caja = document.querySelector("#mensaje");
const enviar = document.querySelector("#enviar");
const error = document.querySelector("#error");
const origen = document.querySelector("#origen");
const notaCasa = document.querySelector("#nota-casa");

// La dirección de casa se pide una vez y se queda en este celular (localStorage), nunca en el servidor.
const CLAVE_CASA = "dia-resuelto.casa";
const guardada = (() => { try { return localStorage.getItem(CLAVE_CASA) || ""; } catch { return ""; } })();
if (guardada) {
  origen.value = guardada;
  notaCasa.textContent = "Guardada en este celular. Cámbiala o bórrala cuando quieras.";
}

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
  const casa = origen.value.trim();
  try {
    if (casa) localStorage.setItem(CLAVE_CASA, casa);
    else localStorage.removeItem(CLAVE_CASA);
  } catch {}
  enviar.disabled = true;
  enviar.textContent = "Mandando a los agentes…";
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
    error.textContent = `No pudimos empezar: ${err.message}. Inténtalo otra vez.`;
    error.hidden = false;
    enviar.disabled = false;
    enviar.textContent = "Resolver mi día";
  }
});
