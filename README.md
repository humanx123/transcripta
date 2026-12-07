# Transcripta

App de escritorio para Windows, minimalista y local, que **convierte el audio de un video en texto**. Acepta un archivo (MP4, MKV, MOV, MP3, WAV…) o un **enlace** (YouTube, TikTok, Instagram, X, Vimeo…). Además puede generar un **análisis crítico**, un **resumen estructurado** y **convertir el video en una Skill para Claude Code y Codex**.

![Transcripta](docs/captura.png)

## Descarga

Descarga el instalador desde [Releases](https://github.com/humanx123/transcripta/releases/latest) → `Transcripta-Setup-x.y.z.exe`. Se instala para tu usuario, sin pedir permisos de administrador.

## Qué hace

- **Transcripción** en TXT, SRT, VTT y Markdown con marcas de tiempo.
- **Enlaces**: primero usa los subtítulos publicados (instantáneo); si no hay, descarga solo el audio y lo transcribe.
- **Análisis crítico**: panorama, términos clave, resumen por secciones, tipo de evidencia y falacias lógicas, todo con `[HH:MM:SS]`.
- **Resúmenes** con plantillas: general, clase, reunión, podcast, tutorial, lluvia de ideas, entrevista con cliente.
- **Video → Skill**: genera un `SKILL.md` en modo ejecución (`[EXECUTE]` / `[HAND OFF]` / `[DECIDE]`) y lo instala en `~/.claude/skills` y `~/.codex/skills`.
- Corrige errores fonéticos evidentes de Whisper en nombres de herramientas y comandos, y los marca.

## Motores (se eligen en la interfaz)

| Tarea | Motor | Notas |
|---|---|---|
| Voz → texto | **Local** (faster-whisper) | Sin internet. Modelos tiny → large-v3-turbo; usa GPU NVIDIA si existe. |
| Voz → texto | **FreeLLMAPI** | Whisper en la nube (Groq / Cloudflare) a través de tu proxy FreeLLMAPI. |
| Análisis | **FreeLLMAPI** | `model=auto` con conmutación entre proveedores gratuitos. Se arranca solo si está instalado en el equipo. |
| Análisis | **Ollama** | 100 % local. Con «Local + Ollama» todo funciona sin conexión. |

## API propia

Transcripta levanta su propio servidor con **su propia clave API** (`tra-…`, se genera al primer arranque; se puede regenerar). En Ajustes eliges si escucha solo en este equipo (`127.0.0.1`) o en toda la red local (`0.0.0.0`) y el puerto (8790 por defecto).

Es compatible con OpenAI:

```bash
curl http://127.0.0.1:8790/v1/audio/transcriptions \
  -H "Authorization: Bearer tra-TU_CLAVE" \
  -F file=@video.mp4 -F response_format=srt

# Extra: en vez de archivo, un enlace
curl http://127.0.0.1:8790/v1/audio/transcriptions \
  -H "Authorization: Bearer tra-TU_CLAVE" \
  -F url=https://youtu.be/VIDEO -F response_format=text
```

Trabajos asíncronos con análisis: `POST /v1/transcripta/jobs` `{"url": "...", "acciones": ["critico","resumen","skill"]}` y `GET /v1/transcripta/jobs/{id}`. Documentación interactiva en `/v1/docs`.

La interfaz (`/api/*`) solo responde a este equipo; desde la red solo se puede usar `/v1` con la clave.

## Datos

- Ajustes, log y modelos Whisper: `%APPDATA%\Transcripta`
- Resultados: `Documentos\Transcripta\<fecha> <título>\`

## Compilar

Requiere Windows 10/11, PowerShell e [Inno Setup 6](https://jrsoftware.org/isdl.php).

```powershell
powershell -ExecutionPolicy Bypass -File build\build.ps1
# -> build\dist\Transcripta-Setup-<versión>.exe
```

Para desarrollo: `pip install -r backend/requirements.txt` y `python backend/run.py`.

## Créditos

Basada en las skills [transcript-critic](https://github.com/jftuga/transcript-critic) (jftuga), [video-transcript-ai-skills](https://github.com/LordVayron/video-transcript-ai-skills) (LordVayron), [video-to-skill](https://github.com/jalaalrd/video-to-skill) (jalaalrd) y [media-to-text-skill](https://github.com/ci-yang/media-to-text-skill) (ci-yang). Detalle y licencias en [CREDITOS.md](CREDITOS.md).

## Donar

Transcripta es gratis y de código abierto. Si te ahorra tiempo, puedes apoyar el proyecto:

**Bitcoin (BTC):** `bc1qd9j45f4t0jwyhjhqh2kvz2cr7k8xye460rr2y7`

## Licencia

MIT. Revisa la licencia del contenido original antes de publicar skills derivadas de videos ajenos.
