"""Servidor de Transcripta.

- /api/*  → la interfaz (solo desde este equipo, 127.0.0.1).
- /v1/*   → API propia compatible con OpenAI, protegida con la clave de Ajustes
            (Authorization: Bearer tra-…). Accesible desde la red si el host es 0.0.0.0.
"""
from __future__ import annotations

import os
import shutil
import socket
import subprocess
import time
import uuid
from pathlib import Path

from fastapi import Depends, FastAPI, File, Form, HTTPException, Request, UploadFile
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse
from fastapi.staticfiles import StaticFiles

from transcripta import APP_NAME, DONACION_BTC, REPO_URL, __version__, config, freellmapi, jobs, llm, media, prompts, skills, stt

HERE = Path(__file__).resolve().parent
STATIC = HERE / "static"
WINDOW: dict = {"ventana": None}

app = FastAPI(title=APP_NAME, version=__version__, docs_url="/v1/docs", redoc_url=None,
              openapi_url="/v1/openapi.json")
jobs.iniciar()


# --------------------------------------------------------------------- seguridad

def solo_local(request: Request) -> None:
    if (request.client.host if request.client else "") not in ("127.0.0.1", "::1", "testclient"):
        raise HTTPException(403, "La interfaz solo está disponible desde este equipo. Usa /v1 con tu clave API.")


def con_clave(request: Request) -> None:
    clave = config.cargar()["api_key"]
    auth = request.headers.get("authorization", "")
    dada = auth[7:].strip() if auth.lower().startswith("bearer ") else request.headers.get("x-api-key", "")
    if not dada or dada != clave:
        raise HTTPException(401, {"error": {"message": "Clave API inválida o ausente.", "type": "invalid_api_key"}})


def ip_lan() -> str:
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(("10.255.255.255", 1))
            return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"


# --------------------------------------------------------------------- interfaz

@app.get("/api/instancia")
def instancia():
    return {"app": APP_NAME, "version": __version__, "carpeta": str(HERE)}


@app.get("/api/ajustes", dependencies=[Depends(solo_local)])
def ajustes():
    cfg = config.cargar()
    return {"ajustes": cfg, "version": __version__, "ip_lan": ip_lan(), "repo": REPO_URL,
            "donacion_btc": DONACION_BTC, "plantillas": {k: v["nombre"] for k, v in prompts.PLANTILLAS.items()},
            "modelos_whisper": stt.MODELOS, "destinos_skill": {k: str(v) for k, v in skills.destinos().items()},
            "puerto_activo": app.state.puerto if hasattr(app.state, "puerto") else cfg["port"],
            "host_activo": app.state.host if hasattr(app.state, "host") else cfg["host"]}


@app.post("/api/ajustes", dependencies=[Depends(solo_local)])
async def guardar_ajustes(request: Request):
    return {"ajustes": config.guardar(await request.json())}


@app.post("/api/clave/regenerar", dependencies=[Depends(solo_local)])
def regenerar_clave():
    return {"ajustes": config.guardar({"api_key": config.nueva_clave()})}


@app.get("/api/estado", dependencies=[Depends(solo_local)])
def estado():
    cfg = config.cargar()
    descargados = [m for m in stt.MODELOS if any(config.MODELS_DIR.glob(f"models--*whisper*{m}*"))]
    return {"freellmapi": freellmapi.estado(cfg), "ollama": {"url": cfg["ollama_url"], "modelos": llm.modelos_ollama(cfg["ollama_url"])},
            "whisper_descargados": descargados, "dispositivo": stt._dispositivo()[0]}


@app.post("/api/freellmapi/detectar", dependencies=[Depends(solo_local)])
def detectar_freellmapi():
    cfg = config.cargar()
    url = freellmapi.detectar() or cfg["freellmapi_url"]
    cambios = {"freellmapi_url": url}
    try:
        cambios["freellmapi_clave"] = freellmapi.leer_clave_local()
    except freellmapi.FreeLLMError as e:
        return JSONResponse({"ok": False, "error": str(e), "ajustes": config.guardar(cambios)})
    return {"ok": True, "ajustes": config.guardar(cambios), "estado": freellmapi.estado(config.cargar())}


@app.post("/api/dialogo", dependencies=[Depends(solo_local)])
def dialogo():
    """Selector de archivos nativo (sin copiar el video): solo en la ventana de la app."""
    v = WINDOW.get("ventana")
    if not v:
        return {"rutas": [], "sin_ventana": True}
    import webview
    tipos = ("Video y audio (" + ";".join(f"*{x}" for x in sorted(media.EXT_MEDIA)) + ")", "Todos (*.*)")
    rutas = v.create_file_dialog(webview.OPEN_DIALOG, allow_multiple=True, file_types=tipos) or []
    return {"rutas": [str(r) for r in rutas]}


@app.post("/api/subir", dependencies=[Depends(solo_local)])
async def subir(archivo: UploadFile = File(...)):
    destino = config.UPLOADS_DIR / f"{uuid.uuid4().hex[:8]}_{Path(archivo.filename or 'video').name}"
    with open(destino, "wb") as f:
        shutil.copyfileobj(archivo.file, f, 1 << 20)
    return {"ruta": str(destino), "nombre": Path(archivo.filename or "video").stem, "temporal": True}


@app.post("/api/trabajos", dependencies=[Depends(solo_local)])
async def nuevo_trabajo(request: Request):
    e = await request.json()
    if e.get("tipo") == "enlace":
        if not str(e.get("url", "")).startswith(("http://", "https://")):
            raise HTTPException(400, "El enlace debe empezar con http:// o https://")
    elif not e.get("ruta"):
        raise HTTPException(400, "Falta el archivo.")
    e["acciones"] = [a for a in e.get("acciones", []) if a in ("critico", "resumen", "skill")]
    e["instalar"] = [a for a in e.get("instalar", []) if a in ("claude", "codex")]
    return jobs.crear(e)


@app.get("/api/trabajos", dependencies=[Depends(solo_local)])
def trabajos():
    return {"trabajos": jobs.lista()}


@app.get("/api/trabajos/{tid}", dependencies=[Depends(solo_local)])
def trabajo(tid: str):
    t = jobs.TRABAJOS.get(tid)
    if not t:
        raise HTTPException(404, "No existe ese trabajo.")
    return jobs.publico(t)


@app.post("/api/trabajos/{tid}/cancelar", dependencies=[Depends(solo_local)])
def cancelar(tid: str):
    return {"ok": jobs.cancelar(tid)}


@app.post("/api/trabajos/{tid}/instalar", dependencies=[Depends(solo_local)])
async def instalar_skill(tid: str, request: Request):
    t = jobs.TRABAJOS.get(tid)
    sk = (t or {}).get("resultado", {}).get("skill")
    if not sk:
        raise HTTPException(404, "Este trabajo no tiene skill.")
    agentes = [a for a in (await request.json()).get("agentes", []) if a in ("claude", "codex")]
    hechas = skills.instalar(Path(sk["carpeta"]), sk["nombre"], agentes)
    sk["instalada_en"] = sorted(set(sk.get("instalada_en", []) + hechas))
    return {"instalada_en": sk["instalada_en"]}


@app.post("/api/abrir", dependencies=[Depends(solo_local)])
async def abrir(request: Request):
    ruta = Path((await request.json()).get("ruta", ""))
    permitidas = [Path(config.cargar()["carpeta_salida"]), *skills.destinos().values()]
    if not ruta.exists() or not any(ruta.resolve().is_relative_to(p.resolve()) for p in permitidas if p.exists()):
        raise HTTPException(400, "Ruta no permitida.")
    if os.name == "nt":
        os.startfile(str(ruta))  # noqa: S606
    else:
        subprocess.Popen(["xdg-open", str(ruta)])
    return {"ok": True}


@app.post("/api/ventana/mostrar")
def mostrar_ventana(request: Request):
    solo_local(request)
    v = WINDOW.get("ventana")
    if not v:
        return {"ok": False}
    try:
        v.restore()
        v.show()
        return {"ok": True}
    except Exception:  # noqa: BLE001
        return {"ok": False}


# --------------------------------------------------------------------- API propia (/v1)

def _esperar(tid: str, limite: float = 6 * 3600) -> dict:
    fin = time.time() + limite
    while time.time() < fin:
        t = jobs.TRABAJOS[tid]
        if t["estado"] in ("listo", "error", "cancelado"):
            return t
        time.sleep(0.5)
    raise HTTPException(504, "La transcripción tardó demasiado.")


@app.get("/v1/models", dependencies=[Depends(con_clave)])
def v1_modelos():
    return {"object": "list", "data": [{"id": "whisper-1", "object": "model", "owned_by": "transcripta"}]
            + [{"id": m, "object": "model", "owned_by": "transcripta"} for m in stt.MODELOS]}


@app.post("/v1/audio/transcriptions", dependencies=[Depends(con_clave)])
def v1_transcribir(file: UploadFile | None = File(None), url: str = Form(""), model: str = Form("whisper-1"),
                   language: str = Form(""), response_format: str = Form("json")):
    """Compatible con OpenAI. Extra: en vez de `file` se puede mandar `url` (YouTube, TikTok…)."""
    if response_format not in ("json", "text", "srt", "vtt", "verbose_json"):
        raise HTTPException(400, "response_format debe ser json, text, srt, vtt o verbose_json.")
    if file is not None:
        destino = config.UPLOADS_DIR / f"{uuid.uuid4().hex[:8]}_{Path(file.filename or 'audio').name}"
        with open(destino, "wb") as f:
            shutil.copyfileobj(file.file, f, 1 << 20)
        entrada = {"tipo": "archivo", "ruta": str(destino), "nombre": Path(destino).stem, "temporal": True}
    elif url.startswith(("http://", "https://")):
        entrada = {"tipo": "enlace", "url": url}
    else:
        raise HTTPException(400, "Envía `file` (multipart) o `url`.")
    entrada["acciones"] = []
    if language:
        entrada["idioma"] = language
    t = _esperar(jobs.crear(entrada)["id"])
    if t["estado"] != "listo":
        raise HTTPException(500, {"error": {"message": t.get("error") or t["estado"], "type": "transcription_error"}})
    r = t["resultado"]
    if response_format == "text":
        return PlainTextResponse(r["texto"])
    if response_format == "srt":
        return PlainTextResponse(r["srt"], media_type="application/x-subrip")
    if response_format == "vtt":
        return PlainTextResponse(r["vtt"], media_type="text/vtt")
    if response_format == "verbose_json":
        return {"task": "transcribe", "language": r.get("idioma"), "duration": r.get("duracion"),
                "text": r["texto"], "source": r.get("origen")}
    return {"text": r["texto"]}


@app.post("/v1/transcripta/jobs", dependencies=[Depends(con_clave)])
async def v1_trabajo(request: Request):
    """Trabajo asíncrono: {"url": "...", "acciones": ["critico","resumen","skill"], "plantilla": "general"}."""
    e = await request.json()
    if not str(e.get("url", "")).startswith(("http://", "https://")):
        raise HTTPException(400, "Falta `url`.")
    return jobs.crear({"tipo": "enlace", "url": e["url"], "plantilla": e.get("plantilla", "general"),
                       "acciones": [a for a in e.get("acciones", []) if a in ("critico", "resumen", "skill")],
                       "instalar": [], "contexto": e.get("contexto", "")})


@app.get("/v1/transcripta/jobs/{tid}", dependencies=[Depends(con_clave)])
def v1_estado_trabajo(tid: str):
    t = jobs.TRABAJOS.get(tid)
    if not t:
        raise HTTPException(404, "No existe ese trabajo.")
    return jobs.publico(t)


# --------------------------------------------------------------------- estáticos

@app.get("/", dependencies=[Depends(solo_local)])
def inicio():
    return FileResponse(STATIC / "index.html", headers={"Cache-Control": "no-store"})


app.mount("/static", StaticFiles(directory=STATIC), name="static")
