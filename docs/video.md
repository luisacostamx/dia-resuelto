# Video de 2 minutos: guion

Estructura recomendada por el hackatón: **0:00 quién y qué problema · 0:10 flujo de corrido en la URL pública · 1:10 los agentes por dentro · 1:35 un número medido y contra qué · 1:50 URL y repo en pantalla.**

Grabación: sábado 9:00. Pantalla de iPhone (o Chrome en modo móvil) + Mac. Voz en off, sin cortes en el flujo principal.
Pendientes antes de grabar: `{URL}` pública de Miguel, nombre final, y el número del bloque 1:35 (ver abajo).

---

## 0:00 – 0:10 · Para quién y qué problema (1 frase)

**Pantalla:** el WhatsApp/nota con los pendientes de mañana; luego la pantalla de inicio de Día resuelto.

> «Si mañana tienes cita en el hospital, surtir la receta, pagar la luz y pasar al mercado, armar el día en transporte público en Guadalajara es un rompecabezas: Día resuelto te lo resuelve con un mensaje.»

## 0:10 – 1:10 · El flujo principal, de corrido, en la URL pública

Una sola toma continua, sin cortar (si algo falla se repite completa).

| Tiempo | Pantalla | Voz |
|---|---|---|
| 0:10 | Compartir el mensaje desde Notas/WhatsApp → «Día resuelto» (share target), o pegarlo | «Escribo lo que tengo que hacer, como se lo diría a alguien.» |
| 0:18 | Botón ➤ → página de los agentes trabajando | «Nueve agentes se reparten el trabajo.» |
| 0:30 | Resultado: **Sal de casa a las 8:59**, 4 vueltas, $38, Tren Ligero incluido, y el mapa del día. Tocar **📍 Ir a la parada José Clemente Orozco** → Google Maps | «Me dice a qué hora salir, cuánto gasto, y con un toque Maps me lleva a la parada exacta.» |
| 0:38 | «Tu día, paso a paso»: cada tramo con **🗺️ Ver este tramo en Google Maps** y cada lugar con **📍 Abrir** | «Todo el día está en línea: cada tramo y cada lugar se abren en Maps.» |
| 0:44 | Barra **«¿Algo cambió? Ajusta tu día…»** → botón **❌ Quitar una vuelta** → «Ya no voy a la CFE» → ↑. Los agentes trabajan en la barra (~8 s) y aparece **✨ Ajusté tu día**: CFE tachada, terminas 11:46 (antes 1:16), $28.50 (antes $38), con **↩ Deshacer** | «¿Cambió algo? No empiezo de cero: le digo qué cambió, me reacomoda el día y me enseña qué se movió.» |
| 0:56 | **↩ Deshacer**, luego **Agregar a Google Calendar** (una salida) y **📤 Compartir mi día** → WhatsApp | «Cada salida va a mi calendario con su link, y lo comparto con quien me espera.» |
| 1:01 | Bajar a **📴 ¿Mañana sin datos?** y abrir el PDF un segundo | «Y si no voy a tener datos, me lo llevo en PDF.» |
| 1:05 | Deska: panel **Mi día** con «8:59 a. m., en 13 h» | «En Deska, el panel me cuenta cuánto falta para salir.» |

Mensaje de la demo (el mismo de la landing, el botón «Ejemplo» y `/traza/demo`; corrida real en mivuelta: 8.4 s, el Buscador encuentra una farmacia a 154 m del hospital y el Verificador lo aprueba a la primera):

```
Mañana salgo de la colonia Santa Tere a las 8. Tengo cita en el Hospital Civil a las 9:30, luego surtir la receta en una farmacia, pagar la luz en la CFE de Plaza Patria, comprar fruta en el Mercado Corona y regresar a casa.
```

## 1:10 – 1:35 · Qué hacen los agentes por dentro

**Pantalla:** `/traza/{id}` → «Ver qué hizo cada agente» con las 9 tarjetas; acercamiento al Verificador («Todo cuadra: llegas 13 min antes a tu cita»). Corte rápido al diagrama de `docs/arquitectura.md`.

> «Un agente entiende el mensaje, otro ubica cada lugar, otro consulta el clima. Con OpenTripPlanner y las rutas reales de SETRAN se arma la matriz de tiempos, se planifica el orden y se rutea cada tramo. Un verificador revisa horarios y citas; si algo no cuadra, regresa al planificador para una segunda vuelta. Al final, uno arma tu día en el celular con cada parada en Maps, el calendario, el panel y un PDF de respaldo. Y cualquier agente en Deska puede guardar y leer tu día con las acciones del panel.»

## 1:35 – 1:50 · Un número que medimos y contra qué

**Pantalla:** dos columnas grandes, número contra número.

> «Planear este mismo día a mano con Google Maps nos tomó **{X} minutos** y **{N} búsquedas**; con Día resuelto, **{Y} segundos**.»

Cómo medirlo (viernes, 15 min, cronómetro):
1. Una persona que no conozca el proyecto planea el día del mensaje de la demo con Google Maps / Moovit hasta tener horas de salida para las 3 paradas. Anotar minutos y número de búsquedas.
2. Correr el mismo mensaje en la URL pública 3 veces; anotar el tiempo de «Resolver» a «Sal de casa a las…» (promedio).
3. Extra si da tiempo: cuántas veces el verificador corrigió un plan en N corridas (ej. «en 10 días de prueba, el verificador corrigió 3»).

Solo poner números que de verdad midamos.

## 1:50 – 2:00 · La URL y el repo en pantalla

**Pantalla fija** (5–10 s, letras grandes, fondo naranja #E4572E):

```
Día resuelto
{URL pública}
github.com/{usuario}/dia-resuelto
```

> «Pruébalo en {URL}. El código está en GitHub.»

---

### Checklist de grabación
- [ ] URL pública funcionando y el mensaje de la demo probado esa mañana
- [ ] iPhone con la app instalada en inicio y modo no molestar
- [ ] Panel Mi día en Deska con el plan de la demo guardado
- [ ] Número del bloque 1:35 medido
- [ ] Duración final ≤ 2:00 (cortar narración antes que el flujo)
