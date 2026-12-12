"""Agente Intérprete: convierte el mensaje en pendientes estructurados."""

import re
from datetime import date, datetime, time, timedelta
from zoneinfo import ZoneInfo

from app import config
from app.grafo.tipos import Interpretacion, Pendiente
from app.llm import llamar_estructurado
from app.plan import cargar_plan_demo
from app.textos import humanizar


class SinVueltas(ValueError):
    """El mensaje no trae nada que planear («hola»)."""


SYSTEM = """Interpreta vueltas para mañana en la ZMG. Devuelve JSON según el esquema.
Usa fecha indicada o mañana; hora_salida=null si no se dijo. Regresa al origen solo
si lo pide o si el origen es su casa. IDs t1..tn en orden del mensaje (máx. 6).
Fija solo las citas con hora; una hora límite no es cita. Convierte «luego»,
«después de», «al salir de» en despues_de. «Antes de las X» es hora_limite;
«antes de comer, ir al banco» implica banco antes de la comida. Copia nombre_lugar
corto y lugar_texto fiel, con dirección si existe. Una farmacia/el súper son
genericos=true. Duración por categoría: salud/gobierno 60, banco 30, tienda 20,
mercado 30, escuela 15, otro 30; hackatón/jornada 300, clase/curso 120, junta 60.
Si estimas duración para evento/clase/jornada agrega supuesto pidiendo confirmar.
Si dice cuándo sale de un evento, úsalo para su duración. No inventes datos.
Incluye notas como «Entendí 3 vueltas: clínica, lentes y tianguis».

Ejemplos breves:
Formal: «Cita en clínica a las 10; después banco. Curso a la 1, salgo a las 6» →
  {"hora_salida":null,"pendientes":[
    {"id":"t1","tipo":"fija","hora_fija":"10:00"},
    {"id":"t2","despues_de":"t1"},
    {"id":"t3","hora_fija":"13:00","duracion_min":300}]}
WhatsApp: «al salir de la cita, luego al super y ala farmacia antes d las 2
(Av. México)» → {"pendientes":[{"id":"t1"},
    {"id":"t2","despues_de":"t1","generico":true},
    {"id":"t3","despues_de":"t2","generico":true,
     "hora_limite":"14:00","nombre_lugar":"farmacia",
     "lugar_texto":"farmacia (Av. México)"}]}
Reenviado: «Mamá: al salir de tu casa, antes de comer ve al banco; luego come conmigo» →
  {"regresa_a_origen":true,"origen_texto":"tu casa",
   "pendientes":[{"id":"t1"},{"id":"t2","despues_de":"t1"}]}
"""

_DURACIONES = {
    "salud": 60,
    "gobierno": 60,
    "banco": 30,
    "tienda": 20,
    "mercado": 30,
    "escuela": 15,
    "trabajo": 60,
    "casa": 30,
    "evento": 300,
    "otro": 30,
}


# Vueltas rápidas: surtir una receta, sacar dinero, comprar algo en la tienda. Aunque la
# farmacia sea «salud», no es una cita de una hora.
_RAPIDAS = re.compile(
    r"\b(?:farmacia|receta|medicina|medicamento|cajero|oxxo|7-eleven|tortill\w*|abarrotes|"
    r"papeler\w*|tiendita|tienda de la esquina)\b",
    re.IGNORECASE,
)
_DURACION_RAPIDA = 15

# «un Oxxo», «una farmacia», «algún cajero»: cualquiera sirve, se busca cerca de la ruta
# (cercanos) en vez de geocodificar el nombre y caer en una sucursal al otro lado de la ciudad.
_CADENA = (
    r"(?:oxxo|7-?eleven|seven|farmacia|cajero(?: automático)?|tiendita|súper|super|"
    r"supermercado|abarrotes|gasolinera|papelería|papeleria)"
)


def _genericos(pendientes: list[Pendiente], mensaje: str) -> list[Pendiente]:
    resultado = []
    for pendiente in pendientes:
        nombre = pendiente.nombre_lugar.strip().casefold()
        if not pendiente.generico and re.fullmatch(_CADENA, nombre):
            indefinido = rf"\b(?:un|una|algún|alguna|cualquier|otro|otra)\s+{re.escape(nombre)}\b"
            texto = f"{pendiente.descripcion} {pendiente.lugar_texto} {mensaje}"
            if re.search(indefinido, texto, re.IGNORECASE):
                pendiente = pendiente.model_copy(update={"generico": True})
        resultado.append(pendiente)
    return resultado


def _duraciones_base(
    pendientes: list[Pendiente], mensaje: str
) -> tuple[list[Pendiente], list[str]]:
    """Aplica duraciones estándar y pide confirmar eventos estimados."""
    resultado = []
    supuestos = []
    for pendiente in pendientes:
        texto = f"{pendiente.descripcion} {pendiente.nombre_lugar}".casefold()
        duracion = _DURACIONES.get(pendiente.categoria, 30)
        if _RAPIDAS.search(f"{texto} {pendiente.lugar_texto}") and pendiente.tipo != "fija":
            duracion = _DURACION_RAPIDA
        evento = pendiente.categoria == "evento" or any(
            palabra in texto for palabra in ("hackatón", "jornada", "clase", "curso", "junta")
        )
        if "hackatón" in texto or "jornada" in texto:
            duracion = 300
        elif "clase" in texto or "curso" in texto:
            duracion = 120
        elif "junta" in texto:
            duracion = 60
        menciona_duracion = bool(
            re.search(r"\b\d+\s*(?:min(?:utos?)?|horas?)\b", mensaje, re.IGNORECASE)
        )
        if menciona_duracion:
            duracion = pendiente.duracion_min
        hay_hora_fin = bool(
            re.search(
                r"(?:salgo|termino|acabo).*?\ba las?\s+\d{1,2}|\bhasta\s+las?\s+\d{1,2}",
                mensaje,
                re.I,
            )
        )
        if evento and not menciona_duracion and not hay_hora_fin:
            lugar_visible = re.sub(
                r"\bt\d+\b",
                "esta vuelta",
                pendiente.nombre_lugar,
                flags=re.IGNORECASE,
            )
            supuestos.append(
                f"Estimé {duracion} minutos para {lugar_visible}; confirma cuánto dura."
            )
        resultado.append(pendiente.model_copy(update={"duracion_min": duracion}))
    return resultado, supuestos


def _hora_valida(valor: str | None, campo: str) -> None:
    """Comprueba que una hora use exactamente HH:MM y sea válida."""
    if valor is None:
        return
    try:
        parsed = time.fromisoformat(valor)
    except ValueError as exc:
        raise ValueError(f"{campo} inválida") from exc
    if len(valor) != 5 or parsed.second or parsed.microsecond:
        raise ValueError(f"{campo} inválida")


def _duraciones_explicitas(pendientes: list[Pendiente], mensaje: str) -> list[Pendiente]:
    """Calcula la duración cuando el mensaje expresa a qué hora termina."""
    resultado = []
    for pendiente in pendientes:
        patron = (
            r"(?:(?:salgo|termino|acabo)\s+(?:del|de la|de)?\s*"
            r"(?P<referencia>.{0,95}?)\ba las?|hasta\s+las?)"
            r"\s+(?P<hora>\d{1,2})(?::(?P<minuto>\d{2}))?"
            r"\s*(?P<periodo>de la mañana|de la tarde|de la noche|am|pm)?"
        )
        encontrados = list(re.finditer(patron, mensaje, re.IGNORECASE))
        if not encontrados or not pendiente.hora_fija:
            resultado.append(pendiente)
            continue
        terminos = {
            palabra
            for palabra in re.findall(r"[a-záéíóúñ]+", pendiente.descripcion.casefold())
            if len(palabra) > 3
        }
        terminos.update(
            palabra
            for palabra in re.findall(r"[a-záéíóúñ]+", pendiente.nombre_lugar.casefold())
            if len(palabra) > 3
        )
        es_evento = any(
            palabra in f"{pendiente.descripcion} {pendiente.nombre_lugar}".casefold()
            for palabra in ("hackatón", "jornada", "clase", "curso", "junta", "evento")
        )
        eventos_fijos = [
            p
            for p in pendientes
            if p.tipo == "fija"
            and any(
                palabra in f"{p.descripcion} {p.nombre_lugar}".casefold()
                for palabra in ("hackatón", "jornada", "clase", "curso", "junta", "evento")
            )
        ]
        encontrado = next(
            (
                match
                for match in encontrados
                if not terminos
                or any(
                    palabra in (match.group("referencia") or "").casefold() for palabra in terminos
                )
                or (es_evento and len(eventos_fijos) == 1)
            ),
            None,
        )
        if encontrado is None or (
            terminos
            and not any(
                palabra in (encontrado.group("referencia") or "").casefold() for palabra in terminos
            )
            and not (es_evento and len(eventos_fijos) == 1)
        ):
            resultado.append(pendiente)
            continue
        hora_fin = int(encontrado.group("hora"))
        minuto_fin = int(encontrado.group("minuto") or 0)
        periodo = (encontrado.group("periodo") or "").casefold()
        if periodo in {"de la tarde", "de la noche", "pm"} and hora_fin < 12:
            hora_fin += 12
        hora_inicio, minuto_inicio = map(int, pendiente.hora_fija.split(":"))
        inicio = hora_inicio * 60 + minuto_inicio
        fin = hora_fin * 60 + minuto_fin
        if fin < inicio and not periodo:
            fin += 12 * 60
        duracion = max(1, fin - inicio)
        resultado.append(pendiente.model_copy(update={"duracion_min": duracion}))
    return resultado


def _hora_salida_explicita(mensaje: str) -> str | None:
    """Devuelve solo la hora de salida que el mensaje afirma expresamente."""
    patron = (
        r"\bsalgo(?:\s+de\s+([^,.;]+?))?\s+a las\s+(\d{1,2})"
        r"(?::(\d{2}))?\s*(de la mañana|de la tarde|de la noche|am|pm)?"
    )
    encontrado = re.search(patron, mensaje, re.IGNORECASE)
    if not encontrado:
        return None
    lugar = (encontrado.group(1) or "").casefold()
    evento = bool(re.search(r"\b(hackat[oó]n|jornada|curso|clase|junta|evento)\b", mensaje, re.I))
    if not lugar and evento:
        return None
    hora = int(encontrado.group(2))
    minuto = int(encontrado.group(3) or 0)
    periodo = (encontrado.group(4) or "").casefold()
    if periodo in {"de la tarde", "de la noche", "pm"} and hora < 12:
        hora += 12
    if periodo in {"de la mañana", "am"} and hora == 12:
        hora = 0
    return f"{hora:02d}:{minuto:02d}"


_DIAS = {
    "lunes": 0,
    "martes": 1,
    "miercoles": 2,
    "miércoles": 2,
    "jueves": 3,
    "viernes": 4,
    "sabado": 5,
    "sábado": 5,
    "domingo": 6,
}
_NOMBRES_DIA = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def fecha_del_mensaje(mensaje: str, hoy: date) -> date | None:
    """Resuelve «el lunes», «hoy», «mañana» o «pasado mañana» sin preguntarle a la IA.

    La IA a veces se equivoca un día al pasar de un nombre de día a una fecha
    (un sábado, «el lunes» salía martes). Si el mensaje nombra un solo día de la
    semana, se usa el próximo; «de la mañana» es una hora, no un día.
    """
    texto = mensaje.casefold()
    dias = {
        _DIAS[d]
        for d in re.findall(
            r"\b(lunes|martes|mi[eé]rcoles|jueves|viernes|s[aá]bado|domingo)\b", texto
        )
    }
    if len(dias) == 1:
        (dia,) = dias
        delta = (dia - hoy.weekday()) % 7
        if delta == 0 and not re.search(r"\bhoy\b", texto):
            delta = 7
        return hoy + timedelta(days=delta)
    if dias:
        return None
    if re.search(r"\bpasado\s+mañana\b", texto):
        return hoy + timedelta(days=2)
    if re.search(r"(?<!la )\bmañana\b", texto):
        return hoy + timedelta(days=1)
    if re.search(r"\bhoy\b", texto):
        return hoy
    return None


def _normalizar(inter: Interpretacion, mensaje: str) -> Interpretacion:
    """Valida ids y horas, limita vueltas y repara dependencias omitidas."""
    try:
        fecha = date.fromisoformat(inter.fecha)
    except ValueError as exc:
        raise ValueError("La fecha interpretada no es válida") from exc
    if fecha.isoformat() != inter.fecha:
        raise ValueError("La fecha debe tener formato YYYY-MM-DD")
    _hora_valida(inter.hora_salida, "La hora de salida")

    pendientes, estimaciones = _duraciones_base(list(inter.pendientes), mensaje)
    pendientes = _duraciones_explicitas(pendientes, mensaje)
    pendientes = _genericos(pendientes, mensaje)
    supuestos = [*inter.supuestos, *estimaciones]
    if len(pendientes) > 6:
        pendientes = pendientes[:6]
        supuestos.append("Se conservaron las primeras seis vueltas para poder planear el día.")

    normalizados = []
    id_map = {}
    for indice, pendiente in enumerate(pendientes, start=1):
        esperado = f"t{indice}"
        id_map.setdefault(pendiente.id, esperado)
        # Renumerar ids es interno: no se le cuenta a la persona.
        hora_fija = pendiente.hora_fija if pendiente.tipo == "fija" else None
        if pendiente.tipo == "fija" and hora_fija is None:
            raise ValueError(f"Falta hora fija para la vuelta {esperado}")
        _hora_valida(hora_fija, f"Hora de la vuelta {esperado}")
        _hora_valida(pendiente.hora_limite, f"Límite de la vuelta {esperado}")
        normalizados.append(pendiente.model_copy(update={"id": esperado, "hora_fija": hora_fija}))

    ids = {pendiente.id for pendiente in normalizados}
    reparados = []
    for indice, pendiente in enumerate(normalizados):
        dependencia = id_map.get(pendiente.despues_de, pendiente.despues_de)
        if dependencia not in ids or dependencia == pendiente.id:
            dependencia = None
        if dependencia is None and indice:
            texto_modelo = pendiente.descripcion.casefold()
            texto_supuestos = " ".join(supuestos).casefold()
            referencia_en_texto = bool(re.search(r"\bdespu[eé]s de t\d+\b|\bluego\b", texto_modelo))
            referencia_en_supuestos = bool(re.search(r"\bdespu[eé]s de t\d+\b", texto_supuestos))
            fuente = mensaje.casefold()
            anclas = [pendiente.nombre_lugar.casefold(), pendiente.lugar_texto.casefold()]
            posiciones = [fuente.rfind(ancla) for ancla in anclas if ancla]
            posiciones = [pos for pos in posiciones if pos >= 0]
            hay_conector = False
            if posiciones:
                inicio = min(posiciones)
                previo = normalizados[indice - 1]
                anclas_previas = [previo.nombre_lugar.casefold(), previo.lugar_texto.casefold()]
                finales_previos = [
                    fuente.rfind(ancla, 0, inicio) + len(ancla)
                    for ancla in anclas_previas
                    if ancla and fuente.rfind(ancla, 0, inicio) >= 0
                ]
                inicio_segmento = max(finales_previos, default=max(0, inicio - 80))
                segmento = fuente[inicio_segmento:inicio]
                hay_conector = bool(re.search(r"\b(luego|despu[eé]s|al salir de)\b", segmento))
            if referencia_en_texto or referencia_en_supuestos or hay_conector:
                dependencia = f"t{indice}"
        reparados.append(pendiente.model_copy(update={"despues_de": dependencia}))

    # Rompe un ciclo retirando la primera dependencia que lo cierra.
    por_id = {pendiente.id: pendiente for pendiente in reparados}
    for pendiente in reparados:
        vistos = {pendiente.id}
        actual = pendiente.despues_de
        while actual is not None:
            if actual in vistos:
                por_id[pendiente.id] = pendiente.model_copy(update={"despues_de": None})
                break
            vistos.add(actual)
            actual = por_id[actual].despues_de

    datos = inter.model_copy(
        update={
            "pendientes": [por_id[p.id] for p in reparados],
            "supuestos": [
                re.sub(r"\bt\d+\b", "la vuelta anterior", texto, flags=re.IGNORECASE)
                for texto in supuestos
            ],
        }
    )
    origen_es_casa = bool(
        re.search(
            r"\b(?:salgo|salir|parto|salida) de (?:mi )?(?:casa|domicilio)\b",
            mensaje,
            re.IGNORECASE,
        )
    )
    regreso_explicito = bool(
        re.search(
            r"\b(?:regreso|regresar|vuelvo|volver|de vuelta)\s+(?:a|para)\s+"
            r"(?:mi )?casa\b(?!\s+de\b)",
            mensaje,
            re.IGNORECASE,
        )
    )
    datos = datos.model_copy(
        update={
            "regresa_a_origen": origen_es_casa or regreso_explicito,
            "hora_salida": _hora_salida_explicita(mensaje),
        }
    )
    return datos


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
            "notas": ["Entendí tus vueltas del ejemplo."],
        }

    zona = ZoneInfo(config.ZONA_HORARIA)
    hoy = datetime.now(zona).date()
    manana = hoy + timedelta(days=1)
    mensaje = estado.get("mensaje", "")
    semana = ", ".join(
        f"{_NOMBRES_DIA[d.weekday()]} {d.isoformat()}"
        for d in (hoy + timedelta(days=n) for n in range(1, 8))
    )
    usuario = (
        f"Fecha de hoy en Guadalajara: {_NOMBRES_DIA[hoy.weekday()]} {hoy.isoformat()}. "
        f"Fecha de mañana en Guadalajara: {manana.isoformat()}. "
        f"Próximos días: {semana}.\n"
        f"Mensaje de la persona: {mensaje}"
    )
    interpretacion = llamar_estructurado(SYSTEM, usuario, Interpretacion)
    if not isinstance(interpretacion, Interpretacion):
        interpretacion = Interpretacion.model_validate(interpretacion)
    fecha = fecha_del_mensaje(mensaje, hoy)
    if fecha is not None and fecha.isoformat() != interpretacion.fecha:
        interpretacion = interpretacion.model_copy(update={"fecha": fecha.isoformat()})
    interpretacion = _normalizar(interpretacion, mensaje)
    if not interpretacion.pendientes:
        raise SinVueltas("SIN_VUELTAS")
    datos = interpretacion.model_dump(exclude={"pendientes"})
    # Los supuestos los escribe la IA y a veces cita ids («después de t1»): se humanizan aquí,
    # en el origen, para que ni las notas ni la pantalla los muestren.
    datos["supuestos"] = [
        humanizar(texto, interpretacion.pendientes) for texto in datos["supuestos"]
    ]
    datos["notas"] = [
        f"Entendí {len(interpretacion.pendientes)} vueltas: "
        + ", ".join(
            re.sub(r"\bt\d+\b", "esta vuelta", p.nombre_lugar, flags=re.IGNORECASE)
            for p in interpretacion.pendientes
        )
        + "."
    ]
    return {**datos, "pendientes": interpretacion.pendientes}
