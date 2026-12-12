"""API web y traza de trabajos."""

import json
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from threading import Lock
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel

from app.ejecutar import ROOT, planear

app = FastAPI(title="Día resuelto")
templates = Jinja2Templates(directory=str(Path(__file__).parent / "templates"))
STATIC = Path(__file__).parent / "static"
app.mount("/static", StaticFiles(directory=STATIC), name="static")
trabajos = {}
lock = Lock()
pool = ThreadPoolExecutor()


class Solicitud(BaseModel):
    mensaje: str
    origen: str | None = None  # dirección de casa guardada en la app (opcional)


def _ejecutar(id_, mensaje, origen=None):
    try:

        def evento(n, r, d, nota=""):
            with lock:
                trabajos[id_]["eventos"].append(
                    {
                        "nodo": n,
                        "resumen": r,
                        "duracion_s": round(d, 3),
                        "nota": nota,
                    }
                )

        _, carpeta = planear(mensaje, evento, origen=origen, id_=id_)
        with lock:
            eventos = list(trabajos[id_]["eventos"])
        (carpeta / "eventos.json").write_text(
            json.dumps(eventos, ensure_ascii=False), encoding="utf-8"
        )
        with lock:
            trabajos[id_].update(
                estado="listo",
                archivos={n: str(carpeta / n) for n in ("plan.json", "dia.pdf", "dia.ics")},
            )
    except Exception as exc:
        with lock:
            trabajos[id_].update(estado="error", error=str(exc))


@app.get("/", response_class=HTMLResponse)
def index(request: Request):
    return templates.TemplateResponse(request=request, name="index.html", context={})


@app.post("/api/planear")
def api_planear(solicitud: Solicitud):
    if not solicitud.mensaje.strip():
        raise HTTPException(422, "mensaje vacío")
    id_ = uuid4().hex[:12]
    with lock:
        trabajos[id_] = {"estado": "corriendo", "eventos": [], "archivos": {}}
    pool.submit(_ejecutar, id_, solicitud.mensaje, solicitud.origen)
    return {"id": id_}


_ARCHIVOS = ("plan.json", "dia.pdf", "dia.ics")


def _desde_disco(id_: str) -> dict | None:
    """Un plan terminado sigue disponible tras reiniciar: vive en salidas/<id>/."""
    if not re.fullmatch(r"[0-9a-f]{12}", id_):
        return None
    carpeta = ROOT / "salidas" / id_
    if not (carpeta / "plan.json").is_file():
        return None
    eventos_json = carpeta / "eventos.json"
    eventos = json.loads(eventos_json.read_text(encoding="utf-8")) if eventos_json.is_file() else []
    archivos = {n: str(carpeta / n) for n in _ARCHIVOS if (carpeta / n).is_file()}
    return {"estado": "listo", "eventos": eventos, "archivos": archivos}


@app.get("/api/planes/{id_}")
def estado(id_: str):
    with lock:
        if id_ not in trabajos:
            guardado = _desde_disco(id_)
            if guardado is None:
                raise HTTPException(404, "No encontrado")
            return guardado
        resultado = {k: trabajos[id_][k] for k in ("estado", "eventos", "archivos")}
        if resultado["estado"] == "error":
            resultado["error"] = _error_legible(trabajos[id_].get("error", ""))
        return resultado


def _error_legible(error: str) -> str:
    """Convierte errores técnicos comunes en un mensaje que pueda entender la persona."""
    if "SIN_VUELTAS" in error:
        return (
            "No encontré vueltas en tu mensaje. Escribe qué tienes que hacer, dónde y a qué "
            "hora; por ejemplo: «Mañana a las 10 tengo cita en el Hospital Civil y luego voy "
            "a Plaza del Sol»."
        )
    if "El servicio de IA gratuito llegó a su límite" in error:
        return "El servicio de IA está ocupado; intenta de nuevo más tarde."
    return "No pudimos preparar tu día. Intenta de nuevo más tarde."


@app.get("/api/planes/{id_}/{archivo}")
def archivo(id_: str, archivo: str):
    with lock:
        path = trabajos.get(id_, {}).get("archivos", {}).get(archivo)
    if not path:
        path = ((_desde_disco(id_) or {}).get("archivos") or {}).get(archivo)
    if not path:
        raise HTTPException(404, "Archivo no disponible")
    # Nombre único por plan: iOS reutilizaba un «dia.ics» viejo con el mismo nombre.
    nombre = archivo.replace("dia.", f"dia-resuelto-{id_}.", 1)
    if archivo == "dia.ics":
        # «inline» deja que el iPhone abra Calendario con «Agregar todo».
        return FileResponse(
            path,
            media_type="text/calendar; charset=utf-8",
            headers={
                "Content-Disposition": f'inline; filename="{nombre}"',
                "Cache-Control": "no-store",
            },
        )
    return FileResponse(path, filename=nombre, headers={"Cache-Control": "no-store"})


@app.get("/traza/{id_}", response_class=HTMLResponse)
def traza(request: Request, id_: str):
    return templates.TemplateResponse(request=request, name="traza.html", context={"id": id_})


@app.get("/manifest.webmanifest")
def manifest():
    """Hace la web instalable; incluye el «Compartir» de Android (share_target)."""
    return FileResponse(STATIC / "manifest.webmanifest", media_type="application/manifest+json")


@app.get("/sw.js")
def service_worker():
    """El service worker va en la raíz para que cubra toda la app."""
    return FileResponse(
        STATIC / "sw.js", media_type="text/javascript", headers={"Cache-Control": "no-cache"}
    )


@app.get("/health")
def health():
    return {"ok": True}
