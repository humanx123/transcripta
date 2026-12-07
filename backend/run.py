"""Lanzador de Transcripta: servidor local + ventana nativa de Windows (WebView2)."""
from __future__ import annotations

import json
import os
import socket
import sys
import threading
import time
import traceback
import urllib.request
import webbrowser
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
os.chdir(HERE)

from transcripta import APP_NAME, __version__, config  # noqa: E402

_MUTEX = None


def _log_a_archivo() -> None:
    if sys.stdout is None or not sys.stdout.isatty():  # pythonw no tiene consola
        f = open(config.LOG_PATH, "a", encoding="utf-8", buffering=1)
        sys.stdout = f
        sys.stderr = f
    print(f"\n==== {APP_NAME} {__version__} · {time.strftime('%Y-%m-%d %H:%M:%S')} ====")


def _instancia(puerto: int) -> dict | None:
    try:
        with urllib.request.urlopen(f"http://127.0.0.1:{puerto}/api/instancia", timeout=1.5) as r:
            return json.loads(r.read().decode("utf-8"))
    except Exception:  # noqa: BLE001
        return None


def _libre(host: str, puerto: int) -> bool:
    with socket.socket() as s:
        try:
            s.bind((host, puerto))
            return True
        except OSError:
            return False


def elegir_puerto(host: str, base: int) -> int:
    for p in range(base, base + 20):
        if _libre(host, p):
            return p
    raise RuntimeError(f"No hay puertos libres entre {base} y {base + 19}.")


def iniciar_servidor(host: str, puerto: int) -> None:
    import uvicorn

    import server
    server.app.state.host, server.app.state.puerto = host, puerto
    cfg = uvicorn.Config(server.app, host=host, port=puerto, log_level="warning", access_log=False)
    threading.Thread(target=uvicorn.Server(cfg).run, daemon=True, name="servidor").start()
    for _ in range(300):
        if _instancia(puerto):
            return
        time.sleep(0.1)
    raise RuntimeError("El servidor local no respondió a tiempo.")


def mensaje_error(texto: str) -> None:
    try:
        import ctypes
        ctypes.windll.user32.MessageBoxW(0, texto, APP_NAME, 0x10)
    except Exception:  # noqa: BLE001
        pass


def ya_abierta() -> bool:
    global _MUTEX
    try:
        import ctypes
        import hashlib
        nombre = "Local\\Transcripta-" + hashlib.sha1(str(HERE).lower().encode()).hexdigest()[:16]
        _MUTEX = ctypes.windll.kernel32.CreateMutexW(None, False, nombre)
        return ctypes.windll.kernel32.GetLastError() == 183  # ERROR_ALREADY_EXISTS
    except Exception:  # noqa: BLE001
        return False


def activar_existente(base: int) -> None:
    for _ in range(40):
        for p in range(base, base + 20):
            info = _instancia(p)
            if info and info.get("carpeta") == str(HERE):
                try:
                    req = urllib.request.Request(f"http://127.0.0.1:{p}/api/ventana/mostrar", data=b"{}", method="POST")
                    with urllib.request.urlopen(req, timeout=5) as r:
                        if json.loads(r.read().decode()).get("ok"):
                            return
                except Exception:  # noqa: BLE001
                    pass
                webbrowser.open(f"http://127.0.0.1:{p}/")
                return
        time.sleep(0.5)


def main() -> None:
    _log_a_archivo()
    try:
        import ctypes
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("Transcripta.App")
    except Exception:  # noqa: BLE001
        pass
    cfg = config.cargar()
    navegador = "--navegador" in sys.argv
    if ya_abierta():
        activar_existente(cfg["port"])
        return
    host = cfg["host"]
    puerto = elegir_puerto(host, cfg["port"])
    iniciar_servidor(host, puerto)
    url = f"http://127.0.0.1:{puerto}/"
    print("Sirviendo en", f"http://{host}:{puerto}/")
    if navegador:
        webbrowser.open(url)
        while True:
            time.sleep(3600)
    try:
        import webview

        import server
        ventana = webview.create_window(APP_NAME, url, width=1280, height=840, min_size=(900, 620),
                                        background_color="#0E0F12", text_select=True)
        server.WINDOW["ventana"] = ventana
        webview.start(gui="edgechromium", private_mode=False,
                      storage_path=str(config.DATA_DIR / "webview"))
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        mensaje_error("No se pudo abrir la ventana (¿falta Microsoft Edge WebView2?).\nSe abrirá en tu navegador.")
        webbrowser.open(url)
        while True:
            time.sleep(3600)


if __name__ == "__main__":
    try:
        main()
    except Exception:  # noqa: BLE001
        traceback.print_exc()
        mensaje_error(f"{APP_NAME} no pudo iniciar:\n\n" + traceback.format_exc()[-800:])
