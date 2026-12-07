"""Motores de voz a texto: Local (faster-whisper, sin internet) y FreeLLMAPI (Whisper en la nube)."""
from __future__ import annotations

import threading
from pathlib import Path
from typing import Callable

from . import freellmapi
from .config import MODELS_DIR

Progreso = Callable[[str, float | None], None]
MODELOS = ["tiny", "base", "small", "medium", "large-v3-turbo"]
_cache: dict[str, object] = {}
_lock = threading.Lock()


def _dispositivo() -> tuple[str, str]:
    try:
        import ctranslate2
        if ctranslate2.get_cuda_device_count() > 0:
            return "cuda", "float16"
    except Exception:  # noqa: BLE001
        pass
    return "cpu", "int8"


def _modelo(nombre: str, progreso: Progreso):
    from faster_whisper import WhisperModel
    with _lock:
        if nombre in _cache:
            return _cache[nombre]
        progreso(f"Cargando el modelo Whisper «{nombre}» (la primera vez se descarga)…", None)
        device, compute = _dispositivo()
        try:
            m = WhisperModel(nombre, device=device, compute_type=compute, download_root=str(MODELS_DIR))
        except Exception:  # noqa: BLE001 — CUDA sin cuDNN, etc.: volver a CPU
            if device == "cpu":
                raise
            m = WhisperModel(nombre, device="cpu", compute_type="int8", download_root=str(MODELS_DIR))
        _cache.clear()  # solo un modelo en memoria
        _cache[nombre] = m
        return m


def transcribir(cfg: dict, trozos: list[tuple[Path, float]], total: float, progreso: Progreso,
                cancelado: Callable[[], bool]) -> dict:
    idioma = None if cfg.get("idioma", "auto") == "auto" else cfg["idioma"]
    segs: list[dict] = []
    detectado = idioma
    motor = cfg.get("stt_motor", "local")
    extra = ""
    if motor == "freellmapi":
        for i, (ruta, inicio) in enumerate(trozos):
            if cancelado():
                raise InterruptedError
            progreso(f"Transcribiendo con FreeLLMAPI (parte {i + 1} de {len(trozos)})…", i / len(trozos))
            r = freellmapi.transcribir(cfg, ruta, idioma)
            detectado = detectado or r.get("language")
            extra = f"{r.get('proveedor', '')} {r.get('modelo', '')}".strip()
            if r["segments"]:
                segs += [{**s, "start": s["start"] + inicio, "end": s["end"] + inicio} for s in r["segments"]]
            elif r["text"].strip():
                segs.append({"start": inicio, "end": inicio + 1200, "text": r["text"].strip()})
    else:
        modelo = _modelo(cfg.get("whisper_modelo", "small"), progreso)
        for i, (ruta, inicio) in enumerate(trozos):
            generador, info = modelo.transcribe(str(ruta), language=idioma, vad_filter=True,
                                                condition_on_previous_text=False, beam_size=5)
            detectado = detectado or info.language
            for s in generador:
                if cancelado():
                    raise InterruptedError
                segs.append({"start": s.start + inicio, "end": s.end + inicio, "text": s.text.strip()})
                hecho = s.end + inicio
                progreso(f"Transcribiendo en local ({_mmss(hecho)} de {_mmss(total)})…",
                         min(0.999, hecho / total) if total else None)
        extra = f"faster-whisper {cfg.get('whisper_modelo', 'small')}"
    segs = [s for s in segs if s["text"]]
    if not segs:
        raise RuntimeError("No se detectó voz en el audio.")
    return {"segments": segs, "language": detectado or "", "motor": extra}


def _mmss(s: float) -> str:
    m, s = divmod(int(s), 60)
    return f"{m}:{s:02d}"
