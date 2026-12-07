"""Conexión con FreeLLMAPI (https://github.com/tashfeenahmed/freellmapi).

Proxy autoalojado compatible con OpenAI que reúne capas gratuitas de varios proveedores.
Transcripta lo usa para dos cosas: Whisper en la nube (/v1/audio/transcriptions) y
análisis con LLM (/v1/chat/completions, model="auto").

Formas de tenerlo: app de escritorio (127.0.0.1:31415), código fuente (node, puerto 3001)
u otro equipo de la red (se indica su IP y su clave unificada).
"""
from __future__ import annotations

import json
import os
import sqlite3
import subprocess
import time
from pathlib import Path

import requests

SIN_PROXY = {"http": None, "https": None}
PUERTO_ESCRITORIO = 31415
RUTAS_PROBABLES = [Path.home() / "freellmapi", Path.home() / "Projects" / "freellmapi",
                   Path.home() / "Apps" / "freellmapi", Path.home() / "Documents" / "freellmapi"]


class FreeLLMError(RuntimeError):
    pass


def _datos_escritorio() -> Path:
    return Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming") / "FreeLLMAPI"


def _exe_escritorio() -> Path | None:
    base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    for c in (base / "Programs" / "FreeLLMAPI" / "FreeLLMAPI.exe",
              base / "Programs" / "freellmapi-desktop" / "FreeLLMAPI.exe"):
        if c.exists():
            return c
    return None


def _carpeta_fuente() -> Path | None:
    for c in RUTAS_PROBABLES:
        if (c / "server" / "dist" / "index.js").exists() or (c / "server" / "data" / "freeapi.db").exists():
            return c
    return None


def url_escritorio() -> str:
    try:
        p = int(json.loads((_datos_escritorio() / "config.json").read_text(encoding="utf-8")).get("port") or PUERTO_ESCRITORIO)
    except (OSError, ValueError, TypeError):
        p = PUERTO_ESCRITORIO
    return f"http://127.0.0.1:{p}/v1"


def responde(url: str, clave: str = "", timeout: float = 3) -> tuple[bool, int | None]:
    """(servidor vivo, código HTTP de /models). 401 = vivo pero la clave falta o no vale."""
    try:
        h = {"Authorization": f"Bearer {clave}"} if clave else {}
        r = requests.get(url.rstrip("/") + "/models", headers=h, timeout=timeout, proxies=SIN_PROXY)
        return True, r.status_code
    except requests.RequestException:
        return False, None


def detectar() -> str | None:
    for url in (url_escritorio(), "http://127.0.0.1:3001/v1"):
        if responde(url, timeout=1.5)[0]:
            return url
    return None


def leer_clave_local() -> str:
    """Lee la clave unificada de una instalación local (solo lectura de su base SQLite)."""
    dbs = []
    if os.environ.get("FREEAPI_DB_PATH"):
        dbs.append(Path(os.environ["FREEAPI_DB_PATH"]))
    c = _carpeta_fuente()
    if c:
        dbs.append(c / "server" / "data" / "freeapi.db")
    dbs.append(_datos_escritorio() / "freeapi.db")
    for db in dbs:
        if not db.exists():
            continue
        try:
            con = sqlite3.connect(f"file:{db}?mode=ro", uri=True, timeout=5)
            try:
                fila = con.execute("SELECT value FROM settings WHERE key='unified_api_key'").fetchone()
            finally:
                con.close()
        except sqlite3.Error:
            continue
        if fila and str(fila[0]).startswith("freellmapi-"):
            return str(fila[0])
    raise FreeLLMError("No encontré FreeLLMAPI instalado en este equipo. Escribe la URL y la clave a mano.")


def arrancar(url: str, espera: float = 45) -> str | None:
    """Arranca FreeLLMAPI local (app de escritorio o código fuente). Devuelve la URL que respondió."""
    exe, carpeta = _exe_escritorio(), _carpeta_fuente()
    fuente = bool(carpeta and (carpeta / "server" / "dist" / "index.js").exists())
    usar_exe = bool(exe) and (not fuente or url.rstrip("/") == url_escritorio())
    try:
        if usar_exe:
            subprocess.Popen([str(exe)], cwd=str(exe.parent), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        elif fuente:
            subprocess.Popen(["node", "server/dist/index.js"], cwd=str(carpeta), stdin=subprocess.DEVNULL,
                             stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
                             creationflags=0x08000000 if os.name == "nt" else 0)
        else:
            return None
    except OSError:
        return None
    fin = time.time() + espera
    while time.time() < fin:
        u = url_escritorio() if usar_exe else url
        if responde(u, timeout=1.5)[0]:
            return u
        time.sleep(0.8)
    return None


def asegurar(cfg: dict) -> tuple[str, str]:
    """Devuelve (url, clave) listos para usar; arranca FreeLLMAPI local si está apagado."""
    url, clave = cfg["freellmapi_url"].rstrip("/"), cfg.get("freellmapi_clave", "")
    vivo, _ = responde(url, clave, timeout=2)
    if not vivo:
        url = detectar() or (arrancar(url) if any(h in url for h in ("127.0.0.1", "localhost")) else None) or ""
        if not url:
            raise FreeLLMError(f"FreeLLMAPI no responde en {cfg['freellmapi_url']}. Enciéndelo o revisa la IP y el puerto en Ajustes.")
    if not clave:
        clave = leer_clave_local()
    return url.rstrip("/"), clave


def _error(r: requests.Response) -> str:
    try:
        return (r.json().get("error") or {}).get("message") or f"HTTP {r.status_code}"
    except ValueError:
        return f"HTTP {r.status_code}: {r.text[:200]}"


def transcribir(cfg: dict, ruta_audio: Path, idioma: str | None) -> dict:
    """Whisper en la nube vía FreeLLMAPI. Devuelve {"text", "segments", "language"}."""
    url, clave = asegurar(cfg)
    datos = {"model": "auto", "response_format": "verbose_json"}
    if idioma:
        datos["language"] = idioma
    for intento in range(3):
        with open(ruta_audio, "rb") as f:
            r = requests.post(url + "/audio/transcriptions", headers={"Authorization": f"Bearer {clave}"},
                              data=datos, files={"file": (ruta_audio.name, f, "audio/mpeg")},
                              timeout=900, proxies=SIN_PROXY)
        if r.status_code == 429 or r.status_code >= 500:
            time.sleep(4 * (intento + 1))
            continue
        break
    if not r.ok:
        raise FreeLLMError(f"FreeLLMAPI no pudo transcribir: {_error(r)}")
    j = r.json()
    segs = [{"start": float(s.get("start", 0)), "end": float(s.get("end", 0)), "text": str(s.get("text", "")).strip()}
            for s in (j.get("segments") or [])]
    return {"text": j.get("text", ""), "segments": segs, "language": j.get("language"),
            "proveedor": r.headers.get("X-Provider", ""), "modelo": r.headers.get("X-Model", "")}


def chat(cfg: dict, mensajes: list[dict]) -> str:
    """Chat con model=auto. Sin max_tokens ni response_format: algunos proveedores los rechazan."""
    url, clave = asegurar(cfg)
    cuerpo = {"model": cfg.get("freellmapi_modelo") or "auto", "messages": mensajes, "temperature": 0.3}
    ultimo = ""
    for intento in range(3):
        try:
            r = requests.post(url + "/chat/completions", headers={"Authorization": f"Bearer {clave}"},
                              json=cuerpo, timeout=600, proxies=SIN_PROXY)
        except requests.RequestException as e:
            ultimo = str(e)
            time.sleep(3)
            continue
        if r.ok:
            texto = (r.json().get("choices") or [{}])[0].get("message", {}).get("content") or ""
            if texto.strip():
                return texto
            ultimo = "respuesta vacía"
        else:
            ultimo = _error(r)
        time.sleep(4 * (intento + 1))
    raise FreeLLMError(f"FreeLLMAPI no respondió al análisis: {ultimo}")


def estado(cfg: dict) -> dict:
    url, clave = cfg["freellmapi_url"], cfg.get("freellmapi_clave", "")
    vivo, codigo = responde(url, clave or _clave_silenciosa())
    return {"url": url, "corriendo": vivo, "clave_valida": codigo == 200, "codigo": codigo,
            "instalado_local": bool(_exe_escritorio() or _carpeta_fuente()),
            "detectado": None if vivo else detectar()}


def _clave_silenciosa() -> str:
    try:
        return leer_clave_local()
    except FreeLLMError:
        return ""
