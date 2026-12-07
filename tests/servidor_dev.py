"""Servidor de desarrollo sin ventana, con datos aislados: python tests/servidor_dev.py <puerto> [trabajo_demo.mp4]"""
import os
import sys
import tempfile
import time
from pathlib import Path

os.environ.setdefault("TRANSCRIPTA_DATA_DIR", tempfile.mkdtemp(prefix="transcripta-dev-"))
RAIZ = Path(__file__).resolve().parents[1] / "backend"
sys.path.insert(0, str(RAIZ))
os.chdir(RAIZ)

import uvicorn  # noqa: E402

import server  # noqa: E402
from transcripta import config, jobs  # noqa: E402

puerto = int(sys.argv[1])
config.guardar({"carpeta_salida": os.environ["TRANSCRIPTA_DATA_DIR"] + "/salida", "whisper_modelo": "small"})
server.app.state.host, server.app.state.puerto = "127.0.0.1", puerto
if len(sys.argv) > 2:  # trabajo de demostración para ver la interfaz con resultados
    jobs.crear({"tipo": "archivo", "ruta": sys.argv[2], "nombre": "Tutorial: instalar Docker en Ubuntu",
                "acciones": ["critico", "skill"], "instalar": []})
uvicorn.run(server.app, host="127.0.0.1", port=puerto, log_level="warning")
time.sleep(1)
