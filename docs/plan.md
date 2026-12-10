# Plan de trabajo: Miguel y Luis (Deskathon 2026)

Una sola página. Si algo cambia, se cambia aquí primero.

## 1. Qué vamos a entregar
**Día resuelto** (nombre provisional): mandas un mensaje con tus vueltas de mañana y
recibes tu día planeado en transporte público de Guadalajara, como un PDF con rutas,
horarios, clima y qué llevar, más un `.ics` para tu calendario.

Para la entrega del **sábado 12 a las 11:00** (el cierre oficial es a las 12:00) hacen
falta: el repo público, un video de ≤2 min, la descripción y el panel de Deska.

**Criterios del jurado:**

| Criterio | Puntos |
|---|---|
| Resultado de punta a punta | 30 |
| Los agentes hacen el trabajo | 25 |
| Para el consumidor | 20 |
| Originalidad | 15 |
| Video | 10 |
| Panel de Deska (extra) | +10 |

## 2. La demo del video (definir juntos HOY, todo se construye para esto)
- **Persona:** ________ (propuesta: mamá sin carro que vive en Zapopan).
- **Mensaje exacto**, con lugares reales: ________
- **Lo que se ve:**
  1. Compartes un WhatsApp hacia la app.
  2. Los agentes trabajan en vivo.
  3. Sale el PDF.
  4. El `.ics` entra al calendario.
  5. En Deska: «¿a qué hora salgo?».

## 3. Alcance
- **Sí:** la ZMG, un día, máximo 6 vueltas, transporte público más caminata, clima, PDF,
  `.ics`, la web para celular (PWA) y el panel de Deska.
- **No (solo si sobra tiempo):** MiBici, notas de voz, tráfico en vivo, coche, Telegram,
  correo.

## 4. Cómo funciona (más detalle en `docs/arquitectura.md`)
- **LangGraph** orquesta 8 agentes: interpretar → ubicar ×N y clima en paralelo →
  matriz → planificar → rutear → verificar (si falla, regresa a planificar) → armar.
- **Herramientas reales:** OpenTripPlanner (rutas y horarios del GTFS oficial, ya corre
  en ghost), Nominatim (ubicar lugares) y Open-Meteo (clima).
- **La IA** usa modelos gratis (opencode). La IA decide y el código verifica.
- **La frontera entre los dos** es `plan.json`, definido en `docs/contrato-plan.md`. El
  ejemplo está en `ejemplos/plan-demo.json`.

## 5. División

### Miguel: el motor (con Claude orquestando a Codex)
1. Los agentes reales: ubicar, clima, matriz, rutear, interpretar, planificar y armar.
   *En curso.*
2. OpenTripPlanner en ghost. *Listo.*
3. Desplegar en ghost con una URL pública (túnel de Cloudflare); la web pública usa solo
   modelos gratis.
4. La bitácora de agentes y el README / la descripción de la entrega.

### Luis: lo que se ve, Deska y el video
1. **Arranque:** pasar su usuario de GitHub (para agregarlo al repo), clonar, correr
   `uv sync`, `make dev` (puerto 8400) y `make plan MSG="..."` para ver el flujo.
2. **Web para celular (PWA)** en `app/templates/` y `app/static/`:
   - pantalla «¿Qué tienes que hacer mañana?»;
   - `/traza` bonita, mostrando a los agentes trabajando;
   - botones grandes «Agregar a mi calendario» y «Descargar PDF»;
   - `manifest.json`, ícono y service worker mínimo;
   - **share target**, para que aparezca en «Compartir» de Android.
3. **PDF bonito** en `app/salida/pdf.py`: resumen, línea de tiempo, una ficha por tramo
   con el color de la ruta, avisos, supuestos y fuentes. Si da tiempo, un mapa dibujado
   con la `geometria` de cada paso.
4. **El `.ics`** en `app/salida/ics.py`: probar que se importe bien en Google Calendar
   de Android.
5. **Panel de Deska** en `deska-panel/`. Lleva `panel.json`, `index.html` y `app.js`.
   Muestra los planes guardados y la siguiente salida. Las acciones para agentes son
   `guardar_plan` (escritura), `listar_planes`, `ver_plan` y `siguiente_salida`. Sin
   red, para ganar los +10. Se instala Deska ≥1.26 en la laptop de Luis. Docs:
   deska.dev/docs/tutorial-first-panel y deska.dev/docs/panel-mcp.
6. **Guion del video** (≤2 min) y grabación.

Luis puede trabajar desde ya con `ejemplos/plan-demo.json`, sin esperar al motor.

### Archivos de cada quien (para no pisarnos)
- **Miguel:** `app/grafo/`, `app/nodos/`, `app/herramientas/`, `app/llm.py`,
  `app/ejecutar.py`.
- **Luis:** `app/salida/`, `app/templates/`, `app/static/`, `deska-panel/`,
  `docs/video.md`.
- **Compartidos** (se avisan antes de cambiarlos): `app/plan.py`, `app/main.py`,
  `docs/contrato-plan.md`, `ejemplos/`, `pyproject.toml`.

## 6. Horarios de control

| Cuándo | Qué debe estar |
|---|---|
| Jue 10, 9 p.m. | La demo y el mensaje definidos. Agentes reales dando una ruta real. Luis con la PWA básica. |
| Vie 11, 2 p.m. | Flujo completo real de punta a punta (aunque se vea feo), desplegado con URL pública. |
| Vie 11, 8 p.m. | PDF bonito y PWA con «Compartir». Panel de Deska funcionando. |
| Vie 11, 10 p.m. | **Congelado:** ya no entran funciones nuevas, solo arreglos. |
| Sáb 12, 9 a.m. | Video grabado. |
| Sáb 12, 11 a.m. | Entregado: repo público, video, descripción y panel. |

## 7. Cómo trabajamos
- Una rama por persona (`miguel/...`, `luis/...`), merges chicos a `main`, y
  `make check` en verde antes de cada merge.
- Cada quien usa su cuenta de Claude: en ghost, `claude-miguel` y `claude-luis`; en la
  laptop, la suya. Las cuentas de Deska también son separadas.
- Nunca subir `.env` ni tokens.
- Dudas de reglas: #deskathon-dudas en Discord.

## 8. Pendientes de decidir
- [ ] Mensaje y persona de la demo.
- [ ] Nombre definitivo.
- [ ] Confirmar la PWA en lugar de Telegram (propuesta: sí).
- [ ] Usuario de GitHub de Luis.
- [ ] Mandar la duda sobre la plantilla previa a #deskathon-dudas.
