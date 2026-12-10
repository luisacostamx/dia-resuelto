# Arquitectura

```mermaid
flowchart TD
    START --> interpretar
    interpretar --> ubicar
    interpretar --> clima
    ubicar --> matriz
    clima --> matriz
    matriz --> planificar --> rutear --> verificar
    verificar -->|ok o intentos >= 2| armar --> END
    verificar -->|reintentar| planificar
```

| Nodo | Agente | Herramienta real | Archivo |
|---|---|---|---|
| interpretar | Intérprete | IA | app/nodos/interpretar.py |
| ubicar | Ubicador | Nominatim + IA | app/nodos/ubicar.py |
| clima | Meteorólogo | Open-Meteo + IA para avisos | app/nodos/clima.py |
| matriz | Matriz | OpenTripPlanner | app/nodos/matriz.py |
| planificar | Planificador | código de órdenes + IA | app/nodos/planificar.py |
| rutear | Ruteador | OpenTripPlanner | app/nodos/rutear.py |
| verificar | Verificador | código | app/nodos/verificar.py |
| armar | Armador | código | app/nodos/armar.py |

| Dueño | Archivos |
|---|---|
| Miguel | app/grafo, app/nodos, app/llm.py |
| Luis | app/salida, app/templates, app/canales (futuro), deska-panel/ (futuro) |
| Compartido (acuerdo entre ambos) | app/plan.py, docs/contrato-plan.md, ejemplos/ |
