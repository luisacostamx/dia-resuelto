# Día resuelto

**Tu día entero en transporte público de Guadalajara, con un mensaje.**

Escribes lo que tienes que hacer, como se lo dirías a alguien:

> El lunes salgo de la colonia Oblatos a las 8. Tengo entrevista de trabajo a las 10 en
> Plaza Galerías, llevo mi CV impreso. Después imprimir unas copias en una papelería,
> comer en el Mercado Corona y regresar a casa.

En menos de 10 segundos, nueve agentes de IA te regresan el día resuelto: a qué hora
salir, qué camión tomar y dónde subirte, cuánto vas a gastar y qué llevar. Google Maps
te lleva de un punto a otro; Día resuelto planea el día completo.

- **Pruébalo:** https://mivuelta.aiautomatorsmx.com (en el celular se instala como app)
- **Proyecto del Deskathon 2026**, tema «Agentes para todos»

| | |
|---|---|
| ![Resumen del PDF](app/static/portada/pdf-resumen.jpg) | ![Panel Mi día en Deska](deska-panel/screenshots/01-cuenta-regresiva.jpg) |

## Qué te entrega

- **Tu día, listo para salir:** la hora de salida, el costo, el tiempo en camión y
  caminando, el mapa del día y cada tramo paso a paso («súbete al que dice…», dónde
  bajarte). Cada parada y cada lugar se abre en Google Maps con un toque.
- **Ajustar mi día:** «también quiero pasar a una farmacia», «ya no voy a la CFE», «la
  cita ahora es a las 11». Los agentes rehacen el día, te enseñan qué cambió y lo
  puedes deshacer.
- **Una alarma por salida en Google Calendar,** con el link a la parada.
- **Un PDF para llevar sin datos,** con mapas, QR y plan B, y un `.ics` con todo el día.
- **Qué llevar y qué hacer si algo se mueve:** por ejemplo, el CV impreso o qué dejar si
  la entrevista se alarga.
- **El panel «Mi día» en Deska:** cuenta regresiva a tu siguiente salida, y acciones para
  que cualquier agente de Deska consulte o guarde tu plan.

## Los agentes

[LangGraph](https://www.langchain.com/langgraph) orquesta nueve agentes. Cada uno usa
herramientas reales y deja escrito lo que hizo, y eso se ve en vivo mientras trabajan.

```mermaid
flowchart TD
    START --> interpretar
    interpretar --> ubicar
    interpretar --> clima
    ubicar --> cercanos
    clima --> cercanos
    cercanos --> matriz --> planificar
    planificar --> rutear --> verificar
    planificar -->|sin cambios| armar
    verificar -->|todo cuadra| armar --> END
    verificar -->|hay un problema| planificar
```

| Agente | Qué hace | Con qué |
|---|---|---|
| Intérprete | Entiende el mensaje: vueltas, citas con hora, el orden y qué llevar | IA |
| Ubicador | Encuentra cada lugar en el mapa | Nominatim (OpenStreetMap), Google Places opcional |
| Meteorólogo | Revisa el pronóstico del día y avisa si hay lluvia | Open-Meteo |
| Buscador | Resuelve lo genérico («una papelería», «una farmacia») cerca de tu camino | DENUE del INEGI, OpenStreetMap |
| Calculista | Mide cuánto tardas entre cada par de lugares | OpenTripPlanner con el GTFS oficial |
| Planificador | Decide el mejor orden respetando citas y horas límite | código + IA |
| Ruteador | Arma cada tramo: camión, Mi Macro o tren, dónde subir y bajar | OpenTripPlanner (SETRAN) |
| Verificador | Revisa que llegues a tiempo; si no, regresa al Planificador | código |
| Armador | Arma el resultado, el PDF y el calendario | código |

La IA decide y el código verifica: las horas, las rutas y los costos salen de datos
reales, no de lo que el modelo imagina.

## Datos reales de Guadalajara

- **Rutas y horarios:** GTFS oficial de SETRAN (vía Mobility Database) en OpenTripPlanner.
- **Lugares:** OpenStreetMap (Nominatim) y el directorio de negocios DENUE del INEGI.
- **Clima:** Open-Meteo.

## Correr en tu máquina

Requisitos: Python 3.12, [uv](https://docs.astral.sh/uv/) y un OpenTripPlanner con el
GTFS de la ZMG. Para ver la app sin nada de eso, usa el modo demo.

```bash
cp .env.example .env       # MODO_DEMO=1 usa una corrida grabada
uv sync
make dev                   # http://localhost:8400
make plan MSG="Mañana voy al banco a las 10 y luego al súper"
make check                 # ruff + pytest
make evaluar               # casos de evals/casos.json
```

La configuración está en `.env.example`: el motor de lenguaje (`LLM_BACKEND`), la URL de
OpenTripPlanner (`OTP_URL`) y la zona horaria. La llave de Google Maps es opcional; sin
ella se usa Nominatim. Las llaves nunca se guardan en el repo.

## Cómo está hecho

| Carpeta | Qué hay |
|---|---|
| `app/grafo`, `app/nodos` | El grafo de LangGraph y los nueve agentes |
| `app/herramientas` | OpenTripPlanner, Nominatim, DENUE, Open-Meteo, Google Places |
| `app/salida` | El PDF y el `.ics` |
| `app/templates`, `app/static` | La web para celular (PWA): escribir, ver a los agentes, el resultado y Ajustar mi día |
| `deska-panel/` | El panel «Mi día» para Deska ([instrucciones](deska-panel/README.md)) |
| `docs/` | Arquitectura, formato del plan (`contrato-plan.md`), plan de trabajo y guion del video |
| `tests/`, `evals/` | Pruebas automáticas y casos de evaluación |

El motor y la interfaz se comunican con un solo formato, `plan.json`, descrito en
`docs/contrato-plan.md`.

## Límites

- Funciona en la Zona Metropolitana de Guadalajara, un día a la vez, con hasta 6 vueltas.
- Transporte público y caminata; todavía sin MiBici, coche ni tráfico en vivo.
- Los horarios son los programados del GTFS, no la posición de los camiones en vivo.

## Equipo

Miguel (motor y agentes) y Luis (interfaz, PDF, calendario, panel de Deska y video).
Hecho del 10 al 12 de diciembre de 2026 durante el Deskathon.
