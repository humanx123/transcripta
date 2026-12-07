"""Cola de trabajos: un trabajo a la vez (Whisper usa todos los núcleos), progreso consultable."""
from __future__ import annotations

import json
import queue
import re
import shutil
import threading
import time
import traceback
import uuid
from datetime import date, datetime
from pathlib import Path

from . import config, llm, media, prompts, skills, stt

TRABAJOS: dict[str, dict] = {}
_cola: "queue.Queue[str]" = queue.Queue()
_lock = threading.Lock()


def crear(entrada: dict) -> dict:
    """entrada: {tipo: archivo|enlace, ruta|url, nombre, acciones: [...], plantilla, instalar: [claude, codex], contexto}"""
    tid = uuid.uuid4().hex[:12]
    t = {"id": tid, "estado": "en cola", "fase": "En cola…", "progreso": 0.0, "creado": time.time(),
         "entrada": entrada, "titulo": entrada.get("nombre") or entrada.get("url") or "", "resultado": {},
         "error": "", "cancelar": False, "registro": []}
    with _lock:
        TRABAJOS[tid] = t
    _cola.put(tid)
    return publico(t)


def publico(t: dict) -> dict:
    return {k: v for k, v in t.items() if k not in ("cancelar",)}


def lista() -> list[dict]:
    return [publico(t) for t in sorted(TRABAJOS.values(), key=lambda x: x["creado"], reverse=True)]


def cancelar(tid: str) -> bool:
    t = TRABAJOS.get(tid)
    if t and t["estado"] in ("en cola", "procesando"):
        t["cancelar"] = True
        return True
    return False


def _carpeta_salida(cfg: dict, titulo: str) -> Path:
    base = Path(cfg.get("carpeta_salida") or config.DEFAULTS["carpeta_salida"])
    limpio = re.sub(r"[^\w\- ]+", "", titulo)[:60].strip() or "transcripcion"
    nombre = f"{datetime.now():%Y-%m-%d_%H%M} {limpio}"
    c = base / nombre
    c.mkdir(parents=True, exist_ok=True)
    return c


def _ejecutar(t: dict) -> None:
    cfg = config.cargar()
    e = t["entrada"]
    for clave in ("idioma", "stt_motor", "llm_motor", "idioma_salida"):  # ajustes por trabajo
        if e.get(clave):
            cfg[clave] = e[clave]
    acciones = e.get("acciones") or []
    trabajo = config.WORK_DIR / t["id"]
    trabajo.mkdir(parents=True, exist_ok=True)

    def progreso(fase: str, p: float | None) -> None:
        if t["fase"] != fase:
            t["registro"].append(f"{datetime.now():%H:%M:%S} {fase}")
            t["registro"] = t["registro"][-40:]
        t["fase"] = fase
        if p is not None:
            t["progreso"] = round(max(0.0, min(1.0, p)), 3)

    def cancelado() -> bool:
        return t["cancelar"]

    res = t["resultado"]
    fuente = e.get("url") or e.get("nombre") or ""
    segs: list[dict] | None = None
    idioma = ""
    origen_texto = ""
    try:
        # 1. Origen
        if e["tipo"] == "enlace":
            progreso("Leyendo el enlace…", None)
            info = media.info_enlace(e["url"])
            t["titulo"] = info["titulo"]
            res.update(canal=info["canal"], miniatura=info["miniatura"], duracion=info["duracion"])
            if cfg.get("subtitulos_primero", True):
                progreso("Buscando subtítulos publicados…", None)
                r = media.subtitulos(e["url"], info, cfg.get("idioma", "auto"), trabajo)
                if r:
                    segs, idioma = r
                    origen_texto = f"subtítulos publicados ({idioma})"
            if segs is None:
                audio_origen = media.descargar_audio(e["url"], trabajo, progreso)
        else:
            audio_origen = Path(e["ruta"])
            if not audio_origen.exists():
                raise FileNotFoundError(f"No existe el archivo: {audio_origen}")
            t["titulo"] = e.get("nombre") or audio_origen.stem

        # 2. Audio → texto
        if segs is None:
            if cancelado():
                raise InterruptedError
            progreso("Extrayendo el audio…", None)
            total = media.duracion(audio_origen)
            res.setdefault("duracion", total)
            trozos = media.extraer_audio(audio_origen, trabajo / "audio")
            r = stt.transcribir(cfg, trozos, total, progreso, cancelado)
            segs, idioma = r["segments"], r["language"]
            origen_texto = f"Whisper ({r['motor']})"

        salida = _carpeta_salida(cfg, t["titulo"])
        texto_plano = media.a_txt(segs)
        lineas = media.a_lineas(segs)
        archivos = {"transcripcion.txt": texto_plano, "transcripcion.srt": media.a_srt(segs),
                    "transcripcion.vtt": media.a_vtt(segs), "transcripcion_marcas.md": f"# {t['titulo']}\n\n" + lineas.replace("\n", "  \n") + "\n"}
        for n, contenido in archivos.items():
            (salida / n).write_text(contenido, encoding="utf-8")
        res.update(carpeta=str(salida), idioma=idioma, origen=origen_texto, texto=texto_plano,
                   lineas=lineas, segmentos=len(segs), srt=archivos["transcripcion.srt"],
                   vtt=archivos["transcripcion.vtt"])
        progreso("Transcripción lista.", 1.0 if not acciones else 0.0)

        # 3. Análisis con IA
        if acciones:
            motor = "Ollama" if cfg.get("llm_motor") == "ollama" else "FreeLLMAPI"
            idioma_out = prompts.idioma_salida(cfg, idioma)
            base = llm.condensar(cfg, lineas, progreso)
            fuente_md = f"[{fuente}]({fuente})" if fuente.startswith("http") else f"`{fuente}`"
            pasos = len(acciones)
            for i, accion in enumerate(acciones):
                if cancelado():
                    raise InterruptedError
                if accion == "critico":
                    progreso(f"Análisis crítico con {motor}…", i / pasos)
                    md = llm.chat(cfg, prompts.CRITICO_SISTEMA, prompts.CRITICO.format(
                        titulo=t["titulo"], idioma=idioma_out, fuente_md=fuente_md, transcripcion=base, nota_asr=prompts.NOTA_ASR))
                    (salida / "analisis_critico.md").write_text(md + "\n", encoding="utf-8")
                    res["critico"] = md
                elif accion == "resumen":
                    pl = e.get("plantilla") or "general"
                    nombre_pl = prompts.PLANTILLAS.get(pl, prompts.PLANTILLAS["general"])["nombre"]
                    progreso(f"Resumen «{nombre_pl}» con {motor}…", i / pasos)
                    md = llm.chat(cfg, prompts.RESUMEN_SISTEMA, prompts.RESUMEN.format(
                        titulo=t["titulo"], plantilla=nombre_pl, idioma=idioma_out,
                        secciones=prompts.secciones(pl), fuente=fuente, transcripcion=base, nota_asr=prompts.NOTA_ASR))
                    (salida / f"resumen_{pl}.md").write_text(md + "\n", encoding="utf-8")
                    res["resumen"] = md
                elif accion == "skill":
                    progreso(f"Convirtiendo en Skill para Claude y Codex con {motor}…", i / pasos)
                    canal = res.get("canal", "")
                    contexto = e.get("contexto", "").strip()
                    respuesta = llm.chat(cfg, prompts.SKILL_SISTEMA, prompts.SKILL.format(
                        titulo=t["titulo"], canal=f" de {canal}" if canal else "",
                        canal_meta=f" by {canal}" if canal else "", fuente=fuente,
                        fecha=date.today().isoformat(), idioma=idioma_out,
                        contexto=f"Indicaciones del usuario: {contexto}\n" if contexto else "",
                        transcripcion=base, nota_asr=prompts.NOTA_ASR))
                    info = skills.interpretar(respuesta, t["titulo"])
                    raiz = skills.guardar(info, salida, t["titulo"], fuente)
                    instalada = skills.instalar(raiz, info["nombre"], e.get("instalar") or [])
                    res["skill"] = {**info, "carpeta": str(raiz), "instalada_en": instalada}
            progreso("Listo.", 1.0)
        (salida / "transcripta.json").write_text(json.dumps(
            {"titulo": t["titulo"], "fuente": fuente, "idioma": idioma, "origen": origen_texto,
             "acciones": acciones, "fecha": datetime.now().isoformat(timespec="seconds")},
            ensure_ascii=False, indent=2), encoding="utf-8")
        t["estado"] = "listo"
    except InterruptedError:
        t["estado"], t["fase"] = "cancelado", "Cancelado."
    except Exception as ex:  # noqa: BLE001 — se muestra al usuario
        traceback.print_exc()
        t["estado"] = "error"
        t["error"] = str(ex) or type(ex).__name__
        t["fase"] = "Error"
    finally:
        shutil.rmtree(trabajo, ignore_errors=True)
        if e.get("tipo") == "archivo" and e.get("temporal"):
            Path(e["ruta"]).unlink(missing_ok=True)


def _trabajador() -> None:
    while True:
        tid = _cola.get()
        t = TRABAJOS.get(tid)
        if not t or t["cancelar"]:
            if t:
                t["estado"], t["fase"] = "cancelado", "Cancelado."
            continue
        t["estado"] = "procesando"
        _ejecutar(t)


def iniciar() -> None:
    threading.Thread(target=_trabajador, daemon=True, name="trabajos").start()
