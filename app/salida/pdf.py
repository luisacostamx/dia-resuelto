"""PDF del día: hoja de resumen con línea de tiempo y una ficha por tramo con mapa y QR.

En el celular, cada parada, tramo y lugar es un enlace que se toca y abre Google Maps.
Impreso o sin internet sigue sirviendo: todo se dibuja localmente (sin descargar mapas ni
fuentes) y los QR llevan a la parada.
"""

import math
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from xml.sax.saxutils import escape

from reportlab.graphics import renderPDF
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    BaseDocTemplate,
    CondPageBreak,
    Flowable,
    Frame,
    KeepTogether,
    PageTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
)

# ---------- estilo ----------
NARANJA = colors.HexColor("#E4572E")
TINTA = colors.HexColor("#1D1F22")
SUAVE = colors.HexColor("#5D6168")
LINEA = colors.HexColor("#E4DDD1")
FONDO = colors.HexColor("#F6F2EA")
AMBAR = colors.HexColor("#FBEFD9")
ROJO_SUAVE = colors.HexColor("#FBE3DE")
BLANCO = colors.white

FUENTES = Path(__file__).parent / "fuentes"
_registradas = False


def _registrar_fuentes():
    global _registradas
    if _registradas:
        return
    pdfmetrics.registerFont(TTFont("Noto", str(FUENTES / "NotoSans-Regular.ttf")))
    pdfmetrics.registerFont(TTFont("Noto-Bold", str(FUENTES / "NotoSans-Bold.ttf")))
    pdfmetrics.registerFontFamily(
        "Noto", normal="Noto", bold="Noto-Bold", italic="Noto", boldItalic="Noto-Bold"
    )
    _registradas = True


def _estilo(nombre, **kw):
    base = {"fontName": "Noto", "fontSize": 10.5, "leading": 14, "textColor": TINTA}
    base.update(kw)
    return ParagraphStyle(nombre, **base)


E = {}


def _estilos():
    if E:
        return E
    E.update(
        normal=_estilo("normal"),
        chico=_estilo("chico", fontSize=9, leading=12, textColor=SUAVE),
        mini=_estilo("mini", fontSize=7.5, leading=9.5, textColor=SUAVE),
        etiqueta=_estilo("etiqueta", fontSize=10, leading=13, textColor=SUAVE),
        enorme=_estilo("enorme", fontName="Noto-Bold", fontSize=34, leading=38),
        h2=_estilo(
            "h2", fontName="Noto-Bold", fontSize=15, leading=19, spaceBefore=12, spaceAfter=6
        ),
        dato=_estilo("dato", fontName="Noto-Bold", fontSize=15, leading=18),
        titulo=_estilo("titulo", fontName="Noto-Bold", fontSize=11.5, leading=15),
        cita=_estilo("cita", fontSize=9.5, leading=13, textColor=SUAVE),
    )
    return E


# ---------- formato ----------
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]
MESES = [
    "enero",
    "febrero",
    "marzo",
    "abril",
    "mayo",
    "junio",
    "julio",
    "agosto",
    "septiembre",
    "octubre",
    "noviembre",
    "diciembre",
]
MODOS = {"camion": "Camión", "macro": "Mi Macro", "tren": "Tren", "electrico": "Trolebús"}


def hora(iso: str) -> str:
    """'2026-12-11T09:04:39-06:00' → '9:04 a. m.' (hora local tal como viene)."""
    if not iso or len(iso) < 16:
        return ""
    h, m = int(iso[11:13]), int(iso[14:16])
    sufijo = "p. m." if h >= 12 else "a. m."
    return f"{h % 12 or 12}:{m:02d} {sufijo}"


def hora_corta(iso: str) -> str:
    return hora(iso).split(" ")[0]


def fecha_larga(fecha: str) -> str:
    try:
        d = datetime.strptime(fecha[:10], "%Y-%m-%d")
    except ValueError:
        return fecha
    return f"{DIAS[d.weekday()]} {d.day} de {MESES[d.month - 1]}"


def duracion(minutos: float) -> str:
    m = round(minutos)
    if m < 60:
        return f"{m} min"
    h, r = divmod(m, 60)
    return f"{h} h {r} min" if r else f"{h} h"


def pesos(n: float) -> str:
    texto = f"${n:,.2f}"
    return texto[:-3] if texto.endswith(".00") else texto


def minutos_entre(a: str, b: str) -> float:
    try:
        return (datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds() / 60
    except ValueError:
        return 0


# Símbolos que la fuente no trae: se cambian por equivalentes que sí.
_SIMBOLOS = {"→": "›", "⇒": "›", "✓": "", "⚠️": "", "⚠": ""}


def e(texto) -> str:
    texto = str(texto or "")
    for viejo, nuevo in _SIMBOLOS.items():
        texto = texto.replace(viejo, nuevo)
    return escape(texto)


def chip(ruta) -> str:
    """Etiqueta de la ruta con su color oficial, para usar dentro de un Paragraph."""
    color = ruta.color if ruta and re.fullmatch(r"#[0-9A-Fa-f]{6}", ruta.color or "") else "#555555"
    corta = e(ruta.corta if ruta else "?")
    return f'<font backColor="{color}" color="#FFFFFF"><b>&nbsp;{corta}&nbsp;</b></font>'


def mapa_parada(parada) -> str:
    return "https://www.google.com/maps/dir/?api=1&travelmode=walking&destination=" + quote(
        f"{parada.lat},{parada.lon}"
    )


def mapa_tramo(de, a) -> str:
    """Google Maps en transporte público de un lugar a otro."""
    return (
        "https://www.google.com/maps/dir/?api=1&travelmode=transit"
        f"&origin={quote(f'{de.lat},{de.lon}')}&destination={quote(f'{a.lat},{a.lon}')}"
    )


def mapa_lugar(lugar) -> str:
    return "https://www.google.com/maps/search/?api=1&query=" + quote(f"{lugar.lat},{lugar.lon}")


def es_supuesto(lugar) -> bool:
    """Lugar que los agentes no encontraron: sus coordenadas son un relleno."""
    return getattr(lugar, "fuente", None) == "supuesto"


def buscar_lugar(lugar, cerca=None) -> str:
    """Búsqueda en Google Maps para un lugar sin ubicar, cerca de donde vienes."""
    junto = f" cerca de {cerca.nombre}" if cerca and not es_supuesto(cerca) else ""
    return "https://www.google.com/maps/search/?api=1&query=" + quote(
        f"{lugar.nombre}{junto}, Guadalajara"
    )


def tiene_coordenadas(x) -> bool:
    return bool(x) and getattr(x, "lat", None) is not None and getattr(x, "lon", None) is not None


def enlace(url: str, texto: str) -> str:
    """Enlace que se toca en el PDF (naranja y subrayado)."""
    return f'<a href="{e(url)}" color="#E4572E"><u>{texto}</u></a>'


def decodificar_polilinea(texto: str, precision: int = 5) -> list[tuple[float, float]]:
    """Polilínea codificada de Google/OTP → lista de (lat, lon)."""
    puntos, i, lat, lon, factor = [], 0, 0, 0, 10**precision
    while i < len(texto or ""):
        valores = []
        for _ in range(2):
            resultado, corrimiento = 0, 0
            while True:
                b = ord(texto[i]) - 63
                i += 1
                resultado |= (b & 0x1F) << corrimiento
                corrimiento += 5
                if b < 0x20:
                    break
            valores.append(~(resultado >> 1) if resultado & 1 else resultado >> 1)
        lat += valores[0]
        lon += valores[1]
        puntos.append((lat / factor, lon / factor))
    return puntos


def _sin_ids(texto: str, tareas: dict) -> str:
    """El motor a veces cita tareas por id (t1, t2): se cambian por su nombre."""
    texto = re.sub(r"\s*\(t\d+[^)]*\)", "", texto)
    return re.sub(
        r"\bt(\d+)\b",
        lambda m: (
            tareas[f"t{m.group(1)}"].descripcion.lower()
            if f"t{m.group(1)}" in tareas
            else m.group(0)
        ),
        texto,
    )


# ---------- piezas dibujadas ----------
class Punto(Flowable):
    """Punto de la línea de tiempo (lleno para paradas, hueco para trayectos)."""

    def __init__(self, lleno: bool):
        super().__init__()
        self.lleno = lleno

    def wrap(self, *_):
        return 0, 10

    def draw(self):
        c = self.canv
        c.setLineWidth(2)
        c.setStrokeColor(NARANJA if self.lleno else SUAVE)
        c.setFillColor(NARANJA if self.lleno else BLANCO)
        c.circle(0, 5, 4.2, stroke=1, fill=1)


class Mapa(Flowable):
    """Mapa esquemático del tramo (geometría de OTP): a pie punteado, transporte en su color."""

    def __init__(self, pasos, ancho, alto, url=None):
        super().__init__()
        self.pasos, self.ancho, self.alto, self.url = pasos, ancho, alto, url

    def wrap(self, *_):
        return self.ancho, self.alto

    def _trazos(self):
        trazos = []
        for p in self.pasos:
            pts = decodificar_polilinea(p.geometria) if p.geometria else []
            if not pts and p.sube_en and p.baja_en:
                pts = [(p.sube_en.lat, p.sube_en.lon), (p.baja_en.lat, p.baja_en.lon)]
            if pts:
                trazos.append((p, pts))
        return trazos

    def draw(self):
        c, w, h = self.canv, self.ancho, self.alto
        c.setFillColor(FONDO)
        c.setStrokeColor(LINEA)
        c.roundRect(0, 0, w, h, 8, stroke=1, fill=1)
        if self.url:
            c.linkURL(self.url, (0, 0, w, h), relative=1)
        trazos = self._trazos()
        if not trazos:
            c.setFillColor(SUAVE)
            c.setFont("Noto", 8)
            c.drawCentredString(w / 2, h / 2, "Mapa no disponible")
            return
        todos = [pt for _, pts in trazos for pt in pts]
        lat0 = sum(p[0] for p in todos) / len(todos)
        k = math.cos(math.radians(lat0))
        xs = [p[1] * k for p in todos]
        ys = [p[0] for p in todos]
        margen = 12
        dx, dy = max(max(xs) - min(xs), 1e-6), max(max(ys) - min(ys), 1e-6)
        escala = min((w - 2 * margen) / dx, (h - 2 * margen) / dy)
        ox = margen + (w - 2 * margen - dx * escala) / 2
        oy = margen + (h - 2 * margen - dy * escala) / 2

        def xy(pt):
            return ox + (pt[1] * k - min(xs)) * escala, oy + (pt[0] - min(ys)) * escala

        for p, pts in trazos:
            camino = c.beginPath()
            camino.moveTo(*xy(pts[0]))
            for pt in pts[1:]:
                camino.lineTo(*xy(pt))
            if p.modo == "caminar":
                c.setDash(2, 2.5)
                c.setLineWidth(1.6)
                c.setStrokeColor(SUAVE)
                c.drawPath(camino, stroke=1, fill=0)
                c.setDash()
            else:
                c.setLineCap(1)
                c.setLineWidth(6)
                c.setStrokeColor(BLANCO)
                c.drawPath(camino, stroke=1, fill=0)
                c.setLineWidth(3.6)
                c.setStrokeColor(colors.HexColor(p.ruta.color) if p.ruta else TINTA)
                c.drawPath(camino, stroke=1, fill=0)
        for p, pts in trazos:
            if p.modo != "caminar":
                c.setStrokeColor(TINTA)
                c.setFillColor(BLANCO)
                c.setLineWidth(1.4)
                c.circle(*xy(pts[0]), 3.2, stroke=1, fill=1)
        c.setFillColor(TINTA)
        c.setStrokeColor(BLANCO)
        c.setLineWidth(1.5)
        c.circle(*xy(trazos[0][1][0]), 4.5, stroke=1, fill=1)
        c.setFillColor(NARANJA)
        c.circle(*xy(trazos[-1][1][-1]), 5.5, stroke=1, fill=1)


class QrTocable(Flowable):
    """QR que también se toca: escaneado si está impreso, tocado si lo ves en el celular."""

    def __init__(self, url: str, lado: float):
        super().__init__()
        self.url, self.lado = url, lado
        self.dibujo = codigo_qr(url, lado)

    def wrap(self, *_):
        return self.lado, self.lado

    def draw(self):
        renderPDF.draw(self.dibujo, self.canv, 0, 0)
        self.canv.linkURL(self.url, (0, 0, self.lado, self.lado), relative=1)


def codigo_qr(url: str, lado: float) -> Drawing:
    qr = QrCodeWidget(url, barLevel="M")
    x0, y0, x1, y1 = qr.getBounds()
    d = Drawing(lado, lado, transform=[lado / (x1 - x0), 0, 0, lado / (y1 - y0), 0, 0])
    d.add(qr)
    return d


# ---------- secciones ----------
def _tabla(datos, anchos, estilo):
    t = Table(datos, colWidths=anchos)
    t.setStyle(TableStyle(estilo))
    return t


def _resumen(plan, ancho):
    s = _estilos()
    r = plan.resumen
    bloques = [
        Paragraph(f"Tu día del {e(fecha_larga(plan.fecha))}", s["etiqueta"]),
        Paragraph(f"Sal de casa a las {e(hora(r.sale_de_casa))}", s["enorme"]),
        Spacer(1, 4),
        Paragraph(f"«{e(plan.mensaje_original)}»", s["cita"]),
        Spacer(1, 10),
    ]
    transbordos = f"{r.transbordos} transbordo{'s' if r.transbordos != 1 else ''}"
    datos = [
        (hora(r.termina), "Terminas"),
        (pesos(r.costo_total_mxn), f"Pasajes · {transbordos}"),
        (duracion(r.minutos_transporte), "En transporte"),
        (duracion(r.minutos_caminando), "Caminando"),
    ]
    celdas = [[Paragraph(e(v), s["dato"]), Paragraph(e(t), s["chico"])] for v, t in datos]
    hueco = 6
    w = (ancho - 3 * hueco) / 4
    fila = []
    for i, celda in enumerate(celdas):
        fila.append(celda)
        if i < 3:
            fila.append("")
    estilo = [
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 8),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]
    for i in range(0, 7, 2):
        estilo.append(("BACKGROUND", (i, 0), (i, 0), FONDO))
    bloques.append(_tabla([fila], [w, hueco] * 3 + [w], estilo))

    avisos = [(a, AMBAR) for a in plan.avisos]
    if not plan.verificacion.ok:
        avisos += [(f"Ojo: {p.detalle}", ROJO_SUAVE) for p in plan.verificacion.problemas]
    for texto, fondo in avisos:
        bloques += [
            Spacer(1, 6),
            _tabla(
                [[Paragraph(e(texto), s["normal"])]],
                [ancho],
                [
                    ("BACKGROUND", (0, 0), (-1, -1), fondo),
                    ("LEFTPADDING", (0, 0), (-1, -1), 10),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
                ],
            ),
        ]
    return bloques


def _clima_y_llevar(plan, ancho):
    s = _estilos()
    bloques = []
    inicio, fin = plan.resumen.sale_de_casa[:13], plan.resumen.termina[:13]
    horas = [c for c in plan.clima if inicio <= c.hora[:13] <= fin] or plan.clima
    if len(horas) > 7:
        paso = math.ceil(len(horas) / 7)
        horas = horas[::paso]
    izquierda = []
    if horas:
        celdas = [
            Paragraph(
                f"<b>{e(hora(c.hora).replace(':00', ''))}</b><br/>{round(c.temp_c)}°<br/>"
                f'<font size="7.5" color="#5D6168">lluvia {c.prob_lluvia} %</font>',
                _estilo("cl", fontSize=9.5, leading=12, alignment=1),
            )
            for c in horas
        ]
        izquierda = [
            Paragraph("Clima", s["h2"]),
            _tabla(
                [celdas],
                [ancho * 0.55 / len(celdas)] * len(celdas),
                [
                    ("BACKGROUND", (0, 0), (-1, -1), FONDO),
                    ("TOPPADDING", (0, 0), (-1, -1), 6),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ],
            ),
        ]
    llevar = list(dict.fromkeys(x for t in plan.tareas for x in t.que_llevar))
    derecha = []
    if llevar:
        derecha = [Paragraph("Qué llevar", s["h2"])] + [
            Paragraph(f"•&nbsp; {e(x[:1].upper() + x[1:])}", s["normal"]) for x in llevar
        ]
    if izquierda or derecha:
        bloques.append(
            _tabla(
                [[izquierda, derecha]],
                [ancho * 0.6, ancho * 0.4],
                [("VALIGN", (0, 0), (-1, -1), "TOP"), ("LEFTPADDING", (0, 0), (-1, -1), 0)],
            )
        )
    return bloques


def _linea_tiempo(plan, ancho):
    s = _estilos()
    tareas = {t.id: t for t in plan.tareas}
    filas = []
    anterior = plan.origen
    for i in plan.itinerario:
        if i.tipo == "tramo":
            pasos = []
            for p in i.pasos:
                if p.modo == "caminar" and (p.distancia_m or 0) < 20:
                    continue
                if p.modo == "caminar":
                    pasos.append(f"a pie {round(minutos_entre(p.sale, p.llega))} min")
                else:
                    pasos.append(
                        f"{chip(p.ruta)} {hora(p.sale)} en "
                        f"{e(p.sube_en.nombre if p.sube_en else '')}"
                    )
            detalle = f"{duracion(i.duracion_min)} · {pesos(i.costo_mxn)}"
            texto = (
                f"<b>Hacia {e(i.hasta)}</b><br/>"
                f'<font size="9" color="#5D6168">{detalle}</font><br/>' + " · ".join(pasos)
            )
            filas.append(
                [
                    Paragraph(f"<b>{hora_corta(i.sale)}</b>", s["normal"]),
                    Punto(False),
                    Paragraph(texto, _estilo("tl", fontSize=10, leading=15)),
                ]
            )
        else:
            t = tareas.get(i.tarea_id)
            extra = f" · llegas {i.margen_min} min antes" if i.margen_min > 0 else ""
            nombre = e(i.lugar.nombre)
            if es_supuesto(i.lugar):
                nombre = enlace(buscar_lugar(i.lugar, anterior), f"Buscar {nombre} en Google Maps")
            elif tiene_coordenadas(i.lugar):
                nombre = enlace(mapa_lugar(i.lugar), nombre)
            anterior = i.lugar
            texto = (
                f"<b>{e(t.descripcion if t else i.lugar.nombre)}</b><br/>"
                f'<font size="9" color="#5D6168">{nombre} · '
                f"hasta las {hora(i.salida)}{extra}</font>"
            )
            filas.append(
                [
                    Paragraph(f"<b>{hora_corta(i.llegada)}</b>", s["normal"]),
                    Punto(True),
                    Paragraph(texto, s["normal"]),
                ]
            )
    if plan.regreso:
        filas.append(
            [
                Paragraph(f"<b>{hora_corta(plan.resumen.termina)}</b>", s["normal"]),
                Punto(False),
                Paragraph(f"<b>Llegas a {e(plan.regreso.nombre)}</b>", s["normal"]),
            ]
        )
    t = Table(filas, colWidths=[46, 16, ancho - 62])
    t.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("ALIGN", (0, 0), (0, -1), "RIGHT"),
                ("LINEBEFORE", (1, 0), (1, -1), 2, LINEA),
                ("LEFTPADDING", (1, 0), (1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
            ]
        )
    )
    return [Paragraph("Tu día", s["h2"]), t]


def _ficha(numero, tramo, ancho, de=None, a=None):
    s = _estilos()
    reales = tiene_coordenadas(de) and tiene_coordenadas(a)
    url_tramo = mapa_tramo(de, a) if reales and not (es_supuesto(de) or es_supuesto(a)) else None
    ancho_mapa = ancho * 0.38
    ancho_pasos = ancho - ancho_mapa - 10
    filas = []
    for i, p in enumerate(tramo.pasos):
        minutos = round(minutos_entre(p.sale, p.llega))
        if p.modo == "caminar" and (p.distancia_m or 0) < 20:
            continue  # sales junto a la parada: no hay caminata que contar
        if p.modo == "caminar":
            siguiente = tramo.pasos[i + 1] if i + 1 < len(tramo.pasos) else None
            if siguiente and tiene_coordenadas(siguiente.sube_en):
                destino = "a la parada " + enlace(
                    mapa_parada(siguiente.sube_en), f"<b>{e(siguiente.sube_en.nombre)}</b>"
                )
            elif siguiente and siguiente.sube_en:
                destino = f"a la parada <b>{e(siguiente.sube_en.nombre)}</b>"
            elif a is not None and es_supuesto(a):
                texto_a = f"<b>{e(tramo.hasta)}</b> (búscala en Maps)"
                destino = "a " + enlace(buscar_lugar(a, de), texto_a)
            elif tiene_coordenadas(a):
                destino = "a " + enlace(mapa_lugar(a), f"<b>{e(tramo.hasta)}</b>")
            else:
                destino = f"a <b>{e(tramo.hasta)}</b>"
            texto = f"<b>A pie</b> {minutos} min ({round(p.distancia_m)} m) {destino}"
            filas.append([Paragraph(texto, s["normal"]), ""])
            continue
        modo = MODOS.get(p.modo, "Transporte")
        letrero = getattr(p, "letrero", None)
        partes = [
            f"{chip(p.ruta)} <b>{modo} {e(p.ruta.nombre if p.ruta else '')}</b>",
            f"<b>{hora(p.sale)}</b> sube en "
            f"<b>{e(p.sube_en.nombre if p.sube_en else 'la parada')}</b>",
        ]
        if letrero:
            partes.append(f"Súbete al que dice: <b>{e(letrero)}</b>")
        partes.append(
            f"<b>{hora(p.llega)}</b> baja en "
            f"<b>{e(p.baja_en.nombre if p.baja_en else 'tu parada')}</b> "
            f'<font color="#5D6168">({minutos} min)</font>'
        )
        if tiene_coordenadas(p.sube_en):
            ir = enlace(mapa_parada(p.sube_en), "Cómo llegar a la parada en Google Maps ›")
            partes.append(ir)
        texto = Paragraph("<br/>".join(partes), _estilo("paso", leading=15))
        qr = ""
        if tiene_coordenadas(p.sube_en):
            qr = [
                QrTocable(mapa_parada(p.sube_en), 21 * mm),
                Paragraph(
                    "Tócalo o escanéalo: te lleva a la parada",
                    _estilo("q", fontSize=6.5, leading=8, textColor=SUAVE, alignment=1),
                ),
            ]
        filas.append([texto, qr])
    pasos = Table(filas, colWidths=[ancho_pasos - 26 * mm, 26 * mm])
    pasos.setStyle(
        TableStyle(
            [
                ("VALIGN", (0, 0), (-1, -1), "TOP"),
                ("LINEBELOW", (0, 0), (-1, -2), 0.6, LINEA),
                ("LEFTPADDING", (0, 0), (-1, -1), 0),
                ("TOPPADDING", (0, 0), (-1, -1), 6),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
                ("ALIGN", (1, 0), (1, -1), "CENTER"),
            ]
        )
    )
    alto_mapa = max(55 * mm, min(85 * mm, pasos.wrap(ancho_pasos, 1000)[1]))
    transbordos = (
        f" · {tramo.transbordos} transbordo{'s' if tramo.transbordos != 1 else ''}"
        if tramo.transbordos
        else ""
    )
    encabezado = Paragraph(
        f'<font color="#E4572E"><b>TRAMO {numero}</b></font>&nbsp;&nbsp;'
        f"<b>{hora(tramo.sale)} – {hora(tramo.llega)}</b><br/>"
        f'<font size="15"><b>{e(tramo.desde)} a {e(tramo.hasta)}</b></font><br/>'
        f'<font color="#5D6168">{duracion(tramo.duracion_min)} · '
        f"{pesos(tramo.costo_mxn)}{transbordos}</font>"
        + (f"<br/>{enlace(url_tramo, 'Ver este tramo en Google Maps ›')}" if url_tramo else ""),
        _estilo("enc", leading=19),
    )
    cuerpo = _tabla(
        [[pasos, Mapa(tramo.pasos, ancho_mapa, alto_mapa, url_tramo)]],
        [ancho_pasos + 10, ancho_mapa],
        [
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 0),
            ("RIGHTPADDING", (0, 0), (-1, -1), 0),
        ],
    )
    return KeepTogether([CondPageBreak(70 * mm), encabezado, Spacer(1, 6), cuerpo, Spacer(1, 16)])


def _cierre(plan, ancho):
    s = _estilos()
    tareas = {t.id: t for t in plan.tareas}
    bloques = []
    if plan.plan_b:
        bloques.append(Paragraph("Si algo se mueve", s["h2"]))
        for b in plan.plan_b:
            si = _sin_ids(b.si, tareas).strip().rstrip(".:")
            si = re.sub(r"^si\s+", "", si, flags=re.I)
            si = si[:1].lower() + si[1:]
            bloques.append(
                Paragraph(f"<b>Si {e(si)}:</b> {e(_sin_ids(b.entonces, tareas))}", s["normal"])
            )
            bloques.append(Spacer(1, 4))
    if plan.supuestos:
        bloques.append(Paragraph("Lo que supusimos (revísalo)", s["h2"]))
        # «Tomé X como Y» es detalle interno del Ubicador: no le sirve a la persona.
        utiles = [x for x in plan.supuestos if not x.startswith("Tomé ")]
        bloques += [Paragraph(f"•&nbsp; {e(x)}", s["chico"]) for x in utiles]
    if plan.fuentes:
        bloques.append(Paragraph("Fuentes", s["h2"]))
        bloques += [
            Paragraph(f"•&nbsp; {e(f.dato)}: {e(f.fuente)} ({e(f.corte)})", s["chico"])
            for f in plan.fuentes
        ]
    return bloques


# ---------- página ----------
def _pagina(plan):
    fecha = fecha_larga(plan.fecha)

    def dibujar(c, doc):
        w, h = letter
        c.saveState()
        c.setFillColor(NARANJA)
        c.rect(0, h - 15 * mm, w, 15 * mm, stroke=0, fill=1)
        c.setFillColor(BLANCO)
        c.setFont("Noto-Bold", 13)
        c.drawString(16 * mm, h - 9.6 * mm, "Día resuelto")
        c.setFont("Noto", 10)
        c.drawRightString(w - 16 * mm, h - 9.6 * mm, fecha[:1].upper() + fecha[1:])
        c.setFillColor(SUAVE)
        c.setFont("Noto", 7.5)
        c.drawString(
            16 * mm,
            9 * mm,
            "Rutas y horarios: SETRAN (GTFS) · Clima: Open-Meteo · Lugares: OpenStreetMap",
        )
        c.drawRightString(w - 16 * mm, 9 * mm, f"Página {doc.page}")
        c.restoreState()

    return dibujar


def generar_pdf(plan, ruta):
    _registrar_fuentes()
    margen = 16 * mm
    doc = BaseDocTemplate(
        str(ruta),
        pagesize=letter,
        title="Mi día · Día resuelto",
        author="Día resuelto",
        leftMargin=margen,
        rightMargin=margen,
        topMargin=22 * mm,
        bottomMargin=16 * mm,
    )
    marco = Frame(doc.leftMargin, doc.bottomMargin, doc.width, doc.height, id="marco")
    doc.addPageTemplates([PageTemplate(id="dia", frames=[marco], onPage=_pagina(plan))])
    ancho = doc.width
    historia = []
    historia += _resumen(plan, ancho)
    historia += _clima_y_llevar(plan, ancho)
    historia += _linea_tiempo(plan, ancho)
    tramos = [i for i in plan.itinerario if i.tipo == "tramo"]
    if tramos:
        historia += [
            CondPageBreak(120 * mm),
            Paragraph("Paso a paso", _estilos()["h2"]),
            Paragraph(
                "En el celular, toca lo naranja, el mapa o el QR: se abre Google Maps. "
                "Impreso, escanea el QR.",
                _estilos()["chico"],
            ),
            Spacer(1, 8),
        ]
        # De dónde a dónde va cada tramo, para abrirlo en Google Maps.
        destinos = [i.lugar for i in plan.itinerario if i.tipo == "parada"]
        aqui = plan.origen
        for n, t in enumerate(tramos, 1):
            hacia = destinos.pop(0) if destinos else (plan.regreso or plan.origen)
            historia.append(_ficha(n, t, ancho, aqui, hacia))
            aqui = hacia
    historia += _cierre(plan, ancho)
    doc.build(historia)
