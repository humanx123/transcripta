"""Configuración persistente en %APPDATA%\\Transcripta\\config.json."""
from __future__ import annotations

import json
import os
import secrets
import threading
from pathlib import Path

DATA_DIR = Path(os.environ.get("TRANSCRIPTA_DATA_DIR")
                or Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "Transcripta")
DATA_DIR.mkdir(parents=True, exist_ok=True)
CONFIG_PATH = DATA_DIR / "config.json"
LOG_PATH = DATA_DIR / "transcripta.log"
MODELS_DIR = DATA_DIR / "modelos"
UPLOADS_DIR = DATA_DIR / "subidas"
WORK_DIR = DATA_DIR / "trabajo"
for _d in (MODELS_DIR, UPLOADS_DIR, WORK_DIR):
    _d.mkdir(parents=True, exist_ok=True)


def _documentos() -> Path:
    base = Path.home() / "Documents"
    return (base if base.exists() else Path.home()) / "Transcripta"


def nueva_clave() -> str:
    return "tra-" + secrets.token_urlsafe(24)


DEFAULTS: dict = {
    # Servidor propio (API compatible con OpenAI en /v1)
    "host": "127.0.0.1",          # 0.0.0.0 = accesible desde la red local
    "port": 8790,
    "api_key": "",                # se genera al primer arranque
    # Transcripción
    "stt_motor": "local",         # local | freellmapi
    "whisper_modelo": "small",    # tiny | base | small | medium | large-v3-turbo
    "idioma": "auto",
    "subtitulos_primero": True,   # en enlaces, usar los subtítulos publicados si existen
    # Análisis con IA
    "llm_motor": "freellmapi",    # freellmapi | ollama
    "freellmapi_url": "http://127.0.0.1:3001/v1",
    "freellmapi_clave": "",
    "freellmapi_modelo": "auto",
    "ollama_url": "http://127.0.0.1:11434",
    "ollama_modelo": "",
    "idioma_salida": "es",        # es | en | original
    # Salida
    "carpeta_salida": str(_documentos()),
}

_lock = threading.Lock()


def cargar() -> dict:
    with _lock:
        cfg = dict(DEFAULTS)
        try:
            cfg.update(json.loads(CONFIG_PATH.read_text(encoding="utf-8")))
        except (OSError, ValueError):
            pass
        if not cfg.get("api_key"):
            cfg["api_key"] = nueva_clave()
            _escribir(cfg)
        return cfg


def _escribir(cfg: dict) -> None:
    tmp = CONFIG_PATH.with_suffix(".tmp")
    tmp.write_text(json.dumps(cfg, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(CONFIG_PATH)


def guardar(cambios: dict) -> dict:
    cfg = cargar()
    with _lock:
        for k, v in cambios.items():
            if k in DEFAULTS:
                cfg[k] = v
        try:
            cfg["port"] = max(1024, min(65535, int(cfg["port"])))
        except (TypeError, ValueError):
            cfg["port"] = DEFAULTS["port"]
        if cfg.get("host") not in ("127.0.0.1", "0.0.0.0"):
            cfg["host"] = "127.0.0.1"
        _escribir(cfg)
        return cfg
