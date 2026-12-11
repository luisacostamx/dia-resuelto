"""Agente Intérprete: convierte el mensaje en pendientes estructurados."""

from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app import config
from app.grafo.tipos import Interpretacion, Pendiente
from app.llm import llamar_estructurado
from app.plan import cargar_plan_demo

SYSTEM = """Eres el Intérprete de un planeador de vueltas en transporte público de la
Zona Metropolitana de Guadalajara. Extrae fecha (por defecto mañana), hora_salida
(por defecto 08:00), origen_texto y regresa_a_origen (por defecto true). Extrae
pendientes con ids t1, t2…; usa tipo "fija" solo si la persona dio una hora.
Estima duracion_min por categoría: salud 60, gobierno 60, banco 30, tienda 20,
mercado 30, escuela 15, evento 300, otro 30, salvo que la persona indique otra duración.
Si una vuelta es evento, trabajo, clase o jornada (por ejemplo un hackatón, turno,
curso o junta larga) y no dice hasta qué hora, estima 300 min para hackatón o jornada,
120 para clase o curso y 60 para junta. Agrega el supuesto y pide que indique a qué
hora sale. Si dice hora de salida o fin («salgo a las 6»), calcula duracion_min como
esa hora menos hora_fija. Identifica dependencias con despues_de: id de la vuelta que
debe terminar antes cuando diga «después de», «al salir de», «luego de» o equivalente;
en otro caso usa null. Respeta que una dependencia apunte a otra vuelta.
Conserva lugar_texto LITERAL como lo dijo la persona; no inventes direcciones.
Incluye categoria, que_llevar útil y breve (INE para trámites y bancos, carnet
para el IMSS, receta para farmacia) y supuestos: cada cosa que diste por hecho."""


def _normalizar(inter: Interpretacion) -> Interpretacion:
    """Valida fechas, horas e ids, y limita las vueltas a seis."""
    try:
        fecha = date.fromisoformat(inter.fecha)
    except ValueError as exc:
        raise ValueError("La fecha interpretada no es válida") from exc
    if fecha.isoformat() != inter.fecha:
        raise ValueError("La fecha debe tener formato YYYY-MM-DD")
    try:
        time.fromisoformat(inter.hora_salida)
    except ValueError as exc:
        raise ValueError("La hora de salida no es válida") from exc
    if len(inter.hora_salida) != 5:
        raise ValueError("La hora de salida debe tener formato HH:MM")

    supuestos = list(inter.supuestos)
    pendientes = list(inter.pendientes)
    if len(pendientes) > 6:
        pendientes = pendientes[:6]
        supuestos.append("Se conservaron las primeras seis vueltas para poder planear el día.")

    vistos: set[str] = set()
    normalizados = []
    for indice, pendiente in enumerate(pendientes, start=1):
        esperado = f"t{indice}"
        if pendiente.id in vistos or pendiente.id != esperado:
            supuestos.append(
                f"El id de la vuelta {indice} se normalizó a {esperado} para mantener el orden."
            )
        vistos.add(esperado)
        if pendiente.tipo == "fija":
            try:
                hora = time.fromisoformat(pendiente.hora_fija or "")
            except ValueError as exc:
                raise ValueError(f"Hora inválida para la vuelta {esperado}") from exc
            if len(pendiente.hora_fija or "") != 5:
                raise ValueError(f"Hora inválida para la vuelta {esperado}")
            if hora.second or hora.microsecond:
                raise ValueError(f"Hora inválida para la vuelta {esperado}")
        normalizados.append(pendiente.model_copy(update={"id": esperado}))
    return inter.model_copy(update={"pendientes": normalizados, "supuestos": supuestos})


def nodo(estado: dict) -> dict:
    """Interpreta el mensaje y regresa los campos que consume el grafo."""
    if config.modo_demo():
        plan = cargar_plan_demo()
        pendientes = [
            Pendiente(
                id=t.id,
                descripcion=t.descripcion,
                tipo=t.tipo,
                hora_fija=t.hora_fija[11:16] if t.hora_fija else None,
                duracion_min=t.duracion_min,
                nombre_lugar=t.lugar.nombre,
                lugar_texto=t.lugar.nombre,
                generico=False,
                despues_de=None,
                hora_limite=None,
                categoria="otro",
                que_llevar=t.que_llevar,
                despues_de=None,
            )
            for t in plan.tareas
        ]
        return {
            "fecha": plan.fecha,
            "hora_salida": "08:30",
            "origen_texto": plan.origen.nombre,
            "regresa_a_origen": plan.regreso is not None,
            "pendientes": pendientes,
            "supuestos": plan.supuestos,
        }

    zona = ZoneInfo(config.ZONA_HORARIA)
    hoy = datetime.now(zona).date()
    manana = hoy + timedelta(days=1)
    usuario = (
        f"Fecha de hoy en Guadalajara: {hoy.isoformat()}. "
        f"Fecha de mañana en Guadalajara: {manana.isoformat()}.\n"
        f"Mensaje de la persona: {estado.get('mensaje', '')}"
    )
    interpretacion = llamar_estructurado(SYSTEM, usuario, Interpretacion)
    if not isinstance(interpretacion, Interpretacion):
        interpretacion = Interpretacion.model_validate(interpretacion)
    interpretacion = _normalizar(interpretacion)
    datos = interpretacion.model_dump(exclude={"pendientes"})
    # Los pendientes viajan como objetos Pendiente, igual que en la rama demo.
    return {**datos, "pendientes": interpretacion.pendientes}
