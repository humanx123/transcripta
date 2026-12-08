"""Prueba de integración: python tests/prueba_integracion.py <video> [--analisis] [--ollama <modelo>]

Usa una carpeta de datos temporal (TRANSCRIPTA_DATA_DIR) para no tocar la configuración real.
"""
import os
import sys
import tempfile
import time
from pathlib import Path

datos = Path(tempfile.mkdtemp(prefix="transcripta-prueba-"))
os.environ["TRANSCRIPTA_DATA_DIR"] = str(datos)
RAIZ = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)

from fastapi.testclient import TestClient  # noqa: E402

import server  # noqa: E402
from transcripta import config  # noqa: E402

video = sys.argv[1]
analisis = "--analisis" in sys.argv
config.guardar({"whisper_modelo": "base", "carpeta_salida": str(datos / "salida"), "skills_prueba": True})
if "--ollama" in sys.argv:  # --ollama <modelo>: análisis 100 % local
    config.guardar({"llm_motor": "ollama", "ollama_modelo": sys.argv[sys.argv.index("--ollama") + 1]})
c = TestClient(server.app)

assert c.get("/").status_code == 200
aj = c.get("/api/ajustes").json()
clave = aj["ajustes"]["api_key"]
assert clave.startswith("tra-"), clave
print("clave API propia:", clave[:8] + "…")

# /v1 sin clave → 401; con clave → transcripción SRT
assert c.post("/v1/audio/transcriptions", files={"file": ("x.mp4", b"0")}).status_code == 401
t0 = time.time()
r = c.post("/v1/audio/transcriptions", headers={"Authorization": f"Bearer {clave}"},
           files={"file": ("tutorial.mp4", open(video, "rb"), "video/mp4")},
           data={"response_format": "srt", "language": "es"})
print("API /v1 srt:", r.status_code, f"{time.time() - t0:.1f}s")
print(r.text[:400])
assert r.status_code == 200 and "-->" in r.text

if analisis:
    acciones = ["critico", "resumen", "skill"]
    j = c.post("/api/trabajos", json={"tipo": "archivo", "ruta": video, "nombre": "Tutorial Docker",
                                     "acciones": acciones, "plantilla": "tutorial", "instalar": []}).json()
    while True:
        t = c.get(f"/api/trabajos/{j['id']}").json()
        if t["estado"] in ("listo", "error", "cancelado"):
            break
        time.sleep(1)
    print("trabajo:", t["estado"], t.get("error"))
    print("\n".join(t["registro"]))
    res = t["resultado"]
    for k in ("critico", "resumen"):
        print(f"\n===== {k} =====\n", (res.get(k) or "")[:900])
    if res.get("skill"):
        sk = res["skill"]
        print("\n===== skill =====", sk["nombre"], sk["pasos"], sk["avisos"])
        print(sk["skill_md"][:1500])
    print("\narchivos:", sorted(p.name for p in Path(res["carpeta"]).rglob("*") if p.is_file()))
print("\nOK", datos)
