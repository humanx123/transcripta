"""Prueba de enlaces: python tests/prueba_enlace.py <url>
Transcribe el enlace dos veces: con subtítulos publicados y forzando Whisper local."""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ["TRANSCRIPTA_DATA_DIR"] = tempfile.mkdtemp(prefix="transcripta-url-")
RAIZ = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
from transcripta import config  # noqa: E402

url = sys.argv[1]
config.guardar({"carpeta_salida": os.environ["TRANSCRIPTA_DATA_DIR"] + "/salida", "whisper_modelo": "base"})
c = TestClient(server.app)
for subs in (True, False):
    config.guardar({"subtitulos_primero": subs})
    j = c.post("/api/trabajos", json={"tipo": "enlace", "url": url, "acciones": []}).json()
    while (t := c.get(f"/api/trabajos/{j['id']}").json())["estado"] not in ("listo", "error", "cancelado"):
        time.sleep(1)
    r = t["resultado"]
    print(f"subtitulos_primero={subs}: {t['estado']} {t['error']} | {t['titulo']} | {r.get('origen')} | "
          + (r.get("texto") or "")[:160].replace("\n", " "))
