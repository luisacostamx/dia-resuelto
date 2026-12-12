# Contrato del plan (v1, borrador para revisar entre Miguel y Luis)

Es la **frontera entre las dos mitades**:
- **El motor (Miguel)** produce un `plan.json` con este formato. Lo arman los agentes
  Intérprete, Ubicador, Meteorólogo, Planificador, Ruteador y Verificador.
- **Lo que se ve (Luis)** lo consume: el Armador genera el PDF y el .ics, y lo usan
  Telegram, la web y el panel de Deska.

Mientras el motor no esté listo, Luis trabaja con el ejemplo del final, que se guarda en
el repo como `ejemplos/plan-demo.json`.

## Reglas
- Horas en ISO 8601 con zona: `2026-12-11T09:12:00-06:00`.
- Dinero en pesos: `costo_mxn`, número decimal.
- Coordenadas: `lat`, `lon` decimales (WGS84).
- Cada dato que no salió de una fuente, sino de un supuesto, va en `supuestos`. El PDF
  los muestra.
- El orden de `itinerario` es el orden real del día: se alternan `tramo` y `parada`.
- Los campos nuevos se agregan; no se renombran sin avisar al otro.

## Estructura

```
Plan
├─ version: 1
├─ fecha: "2026-12-11"
├─ mensaje_original: str
├─ origen: Lugar
├─ regreso: Lugar | null         (null = no regresa a casa)
├─ tareas: [Tarea]               (lo que la persona pidió, ya interpretado)
├─ itinerario: [Tramo | Parada]  (el día ordenado)
├─ clima: [HoraClima]
├─ avisos: [str]                 («Lleva paraguas a partir de las 16:00»)
├─ resumen: Resumen
├─ verificacion: Verificacion
├─ plan_b: [PlanB]
├─ supuestos: [str]
└─ fuentes: [Fuente]
```

- **Lugar**:
  - `nombre`
  - `direccion`
  - `lat`, `lon`
  - `fuente`: `"nominatim"`, `"google"`, `"denue"`, `"gtfs"` o `"supuesto"`
  - `horario`: `{abre, cierra}` en formato `"HH:MM"`, o `null` si no se sabe
- **Tarea**:
  - `id`, por ejemplo `"t1"`
  - `descripcion`
  - `tipo`: `"fija"` o `"flexible"`
  - `hora_fija` (solo si es fija)
  - `duracion_min`
  - `despues_de`: id de la tarea que debe terminar antes, o `null`
  - `hora_limite`: hora ISO opcional; la tarea debe terminar a esa hora o antes
  - `lugar`: Lugar
  - `que_llevar`: lista de textos
- **Parada**:
  - `tipo: "parada"`
  - `tarea_id`
  - `llegada`, `salida`
  - `margen_min`: minutos de colchón antes de una cita fija
  - `lugar`: Lugar
- **Tramo**:
  - `tipo: "tramo"`
  - `desde`, `hasta`: nombres de lugar
  - `sale`, `llega`
  - `duracion_min`
  - `costo_mxn`
  - `transbordos`
  - `pasos`: lista de Paso
- **Paso**:
  - `modo`: `"caminar"`, `"camion"`, `"macro"`, `"tren"` o `"electrico"`
  - `letrero`: letrero del vehículo, por ejemplo `"Mi Macro Periférico"`, o `null`
  - `ruta`: `{corta, nombre, color}`, o `null` si es caminar
  - `sube_en`, `baja_en`: `{nombre, lat, lon, parada_id, codigo}`, o `null` si es caminar
  - `sale`, `llega`
  - `distancia_m`
  - `geometria`: polilínea codificada (tal como la da OTP), para dibujar el mapa
- **HoraClima**:
  - `hora`
  - `temp_c`
  - `prob_lluvia` (0 a 100)
  - `codigo`: código del clima según Open-Meteo
- **Resumen**:
  - `sale_de_casa`
  - `termina`
  - `minutos_transporte`
  - `minutos_caminando`
  - `costo_total_mxn`
  - `transbordos`
- **Verificacion**:
  - `ok`
  - `problemas`: lista de `{tipo, detalle}`, donde `tipo` es `"llega_tarde"`,
    `"cerrado"`, `"ruta_inexistente"`, `"sin_ruta"` o `"lugar_no_encontrado"`
- **PlanB**: `{si, entonces}`, por ejemplo: `{"si": "La cita del IMSS se alarga 30 min",
  "entonces": "Deja el tianguis para el sábado; los lentes siguen dando tiempo"}`
- **Fuente**: `{dato, fuente, corte}`, por ejemplo: `{"dato": "rutas y horarios",
  "fuente": "GTFS SETRAN vía Mobility Database", "corte": "2026-12-04"}`

## Archivos que salen (los genera el Armador)
- `dia.pdf`:
  - portada con el resumen y los avisos;
  - línea de tiempo;
  - una ficha por tramo, con el mapa y los pasos;
  - supuestos y fuentes al final.
- `dia.ics`:
  - un evento por cada **salida** de tramo, por ejemplo «Sal a la parada Periférico
    Belenes · Mi Macro Periférico», con alarma 10 min antes;
  - un evento por cada **parada**, con la duración de la tarea.

## Ejemplo (datos de demostración, NO reales todavía)

Las rutas, horas y costos de este ejemplo son ilustrativos. Se reemplazan cuando
OpenTripPlanner responda.

```json
{
  "version": 1,
  "fecha": "2026-12-11",
  "mensaje_original": "Mañana salgo de Ciudad del Sol a las 8:30, sin carro. Cita en el IMSS a las 10, recoger lentes en Plaza del Sol, fruta en un tianguis y a las 6 recoger a mi hija en la escuela.",
  "origen": {"nombre": "Casa (Ciudad del Sol)", "direccion": "Ciudad del Sol, Zapopan", "lat": 20.6497, "lon": -103.4093, "fuente": "supuesto", "horario": null},
  "regreso": {"nombre": "Casa (Ciudad del Sol)", "direccion": "Ciudad del Sol, Zapopan", "lat": 20.6497, "lon": -103.4093, "fuente": "supuesto", "horario": null},
  "tareas": [
    {"id": "t1", "descripcion": "Cita en el IMSS", "tipo": "fija", "hora_fija": "2026-12-11T10:00:00-06:00", "duracion_min": 60,
     "lugar": {"nombre": "IMSS (por definir)", "direccion": "", "lat": 20.67, "lon": -103.37, "fuente": "supuesto", "horario": {"abre": "07:00", "cierra": "20:00"}},
     "que_llevar": ["INE", "Carnet del IMSS"]},
    {"id": "t2", "descripcion": "Recoger lentes", "tipo": "flexible", "hora_fija": null, "duracion_min": 20,
     "lugar": {"nombre": "Plaza del Sol", "direccion": "Av. López Mateos Sur, Zapopan", "lat": 20.6502, "lon": -103.4018, "fuente": "nominatim", "horario": {"abre": "10:00", "cierra": "21:00"}},
     "que_llevar": ["Ticket de los lentes"]}
  ],
  "itinerario": [
    {"tipo": "tramo", "desde": "Casa (Ciudad del Sol)", "hasta": "IMSS (por definir)", "sale": "2026-12-11T09:05:00-06:00", "llega": "2026-12-11T09:48:00-06:00",
     "duracion_min": 43, "costo_mxn": 11.0, "transbordos": 1,
     "pasos": [
       {"modo": "caminar", "ruta": null, "sube_en": null, "baja_en": null, "sale": "2026-12-11T09:05:00-06:00", "llega": "2026-12-11T09:12:00-06:00", "distancia_m": 550, "geometria": ""},
       {"modo": "macro", "ruta": {"corta": "MP", "nombre": "Mi Macro Periférico", "color": "#E4002B"},
        "sube_en": {"nombre": "(parada ejemplo)", "lat": 20.65, "lon": -103.41, "parada_id": "X"}, "baja_en": {"nombre": "(parada ejemplo)", "lat": 20.66, "lon": -103.38, "parada_id": "Y"},
        "sale": "2026-12-11T09:12:00-06:00", "llega": "2026-12-11T09:40:00-06:00", "distancia_m": 7800, "geometria": ""}
     ]},
    {"tipo": "parada", "tarea_id": "t1", "llegada": "2026-12-11T09:48:00-06:00", "salida": "2026-12-11T11:00:00-06:00", "margen_min": 12,
     "lugar": {"nombre": "IMSS (por definir)", "direccion": "", "lat": 20.67, "lon": -103.37, "fuente": "supuesto", "horario": {"abre": "07:00", "cierra": "20:00"}}}
  ],
  "clima": [{"hora": "2026-12-11T16:00:00-06:00", "temp_c": 24.0, "prob_lluvia": 60, "codigo": 61}],
  "avisos": ["Lleva paraguas a partir de las 16:00 (60 % de lluvia)."],
  "resumen": {"sale_de_casa": "2026-12-11T09:05:00-06:00", "termina": "2026-12-11T18:40:00-06:00", "minutos_transporte": 120, "minutos_caminando": 35, "costo_total_mxn": 44.0, "transbordos": 3},
  "verificacion": {"ok": true, "problemas": []},
  "plan_b": [{"si": "La cita del IMSS se alarga 30 min", "entonces": "Deja el tianguis para el sábado; los lentes siguen dando tiempo."}],
  "supuestos": ["«IMSS» se tomó como la clínica más cercana a tu ruta: confírmalo.", "La salida se calculó para llegar 10 min antes de la cita."],
  "fuentes": [
    {"dato": "rutas y horarios", "fuente": "GTFS SETRAN vía Mobility Database", "corte": "2026-12-04"},
    {"dato": "clima", "fuente": "Open-Meteo", "corte": "pronóstico del día"},
    {"dato": "ubicaciones", "fuente": "OpenStreetMap / Nominatim", "corte": "consulta del día"}
  ]
}
```

## Pendiente de decidir juntos
- ¿Un PDF de una o dos hojas? Propuesta: una hoja de resumen más una ficha por tramo.
- ¿La web también muestra el plan en pantalla, o solo da los archivos? Propuesta: solo
  archivos más `/traza`.
- Colores por modo: hay que usar los colores oficiales de `routes.txt` (`route_color`).
