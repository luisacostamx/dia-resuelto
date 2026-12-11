# Mi día · panel de Deska

Panel de **Día resuelto** para [Deska](https://deska.dev): guarda tus días planeados y muestra
una cuenta regresiva a tu siguiente salida, con la ruta, dónde subir y qué llevar.
Funciona sin internet: todo se guarda en el panel.

## Instalar (desarrollo)
1. Deska 2.9 o más nuevo.
2. Marketplace › Yours › My panels › **Create a panel** › **Load a folder**.
3. Elige esta carpeta (`deska-panel/`, la que tiene `panel.json`).
4. Al instalarlo, permite que los agentes usen el panel (MCP del panel).

## Cómo meter un día
- Arrastra el `plan.json` que entrega Día resuelto al panel, o usa «Abrir plan.json».
- O pídele a un agente de Deska: «Guarda mi día en Mi día» (acción `guardar_plan`).
- «Ver un ejemplo» carga un día real de muestra.

## Acciones para agentes
| Acción | Tipo | Qué hace |
|---|---|---|
| `guardar_plan` | escritura | Guarda un día: fecha, salidas (hora, destino, ruta, parada), avisos y qué llevar |
| `listar_planes` | lectura | Lista los días guardados |
| `ver_plan` | lectura | Muestra un día (el más reciente si no das `id`) |
| `siguiente_salida` | lectura | A qué hora salir, cuánto falta, qué ruta y dónde subirse |

Ejemplo: «¿A qué hora salgo mañana?» → el agente llama `mi_dia__siguiente_salida`.

## Capturas

Probado en Deska 2.10.0 (Mac).

| El panel con la cuenta regresiva | Un agente (Claude Code) guarda el día con `guardar_plan` y lo lee con `siguiente_salida` |
|---|---|
| ![Mi día: cuenta regresiva a la siguiente salida](screenshots/01-cuenta-regresiva.jpg) | ![Claude Code usando las acciones de Mi día](screenshots/02-agente-guarda-plan.jpg) |
