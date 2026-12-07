"""Entrada de medios: archivos locales y enlaces (YouTube, TikTok, Instagram, X… vía yt-dlp).

Estrategia para enlaces (tomada de video-transcript-ai-skills de LordVayron): primero los
subtítulos publicados (instantáneo y gratis); si no hay, se descarga solo el audio y se
transcribe con Whisper (como transcript-critic de jftuga y media-to-text de ci-yang).
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path
from typing import Callable

Progreso = Callable[[str, float | None], None]
CREATE_NO_WINDOW = 0x08000000
EXT_MEDIA = {".mp4", ".mkv", ".mov", ".avi", ".webm", ".m4v", ".wmv", ".flv", ".mpg", ".mpeg", ".3gp", ".ts",
             ".mp3", ".m4a", ".wav", ".ogg", ".opus", ".flac", ".aac", ".wma", ".amr"}


def ffmpeg() -> str:
    import imageio_ffmpeg
    return imageio_ffmpeg.get_ffmpeg_exe()


def _run(args: list[str], timeout: int = 7200) -> subprocess.CompletedProcess:
    return subprocess.run(args, capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, creationflags=CREATE_NO_WINDOW)


def duracion(ruta: Path) -> float:
    """Duración en segundos leyendo la cabecera que imprime ffmpeg."""
    p = _run([ffmpeg(), "-hide_banner", "-i", str(ruta)], timeout=60)
    m = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", p.stderr)
    return int(m[1]) * 3600 + int(m[2]) * 60 + float(m[3]) if m else 0.0


def extraer_audio(origen: Path, destino_dir: Path, trozo_seg: int = 1200) -> list[tuple[Path, float]]:
    """Convierte cualquier video/audio a MP3 mono 16 kHz 32 kbps, cortado en trozos de 20 min.
    Devuelve [(ruta, inicio_en_segundos)]. ~14 MB por hora: cabe holgado en el límite de 25 MB."""
    destino_dir.mkdir(parents=True, exist_ok=True)
    for viejo in destino_dir.glob("audio_*.mp3"):
        viejo.unlink()
    patron = destino_dir / "audio_%03d.mp3"
    p = _run([ffmpeg(), "-hide_banner", "-loglevel", "error", "-y", "-i", str(origen), "-vn", "-ac", "1",
              "-ar", "16000", "-c:a", "libmp3lame", "-b:a", "32k", "-f", "segment",
              "-segment_time", str(trozo_seg), "-reset_timestamps", "1", str(patron)])
    trozos = sorted(destino_dir.glob("audio_*.mp3"))
    if p.returncode != 0 or not trozos:
        raise RuntimeError("No pude extraer el audio del archivo (¿tiene pista de audio?). "
                           + (p.stderr.strip().splitlines() or [""])[-1][:300])
    return [(t, i * trozo_seg) for i, t in enumerate(trozos)]


# --------------------------------------------------------------------- enlaces

def _ydl_base(destino: Path) -> dict:
    return {"quiet": True, "no_warnings": True, "noprogress": True, "noplaylist": True, "restrictfilenames": True,
            "outtmpl": str(destino / "%(id)s.%(ext)s"), "ffmpeg_location": ffmpeg(),
            "socket_timeout": 30, "retries": 3}


def info_enlace(url: str) -> dict:
    import yt_dlp
    with yt_dlp.YoutubeDL({"quiet": True, "no_warnings": True, "noplaylist": True, "skip_download": True}) as y:
        info = y.extract_info(url, download=False)
    return {"titulo": info.get("title") or "video", "canal": info.get("channel") or info.get("uploader") or "",
            "duracion": info.get("duration") or 0, "miniatura": info.get("thumbnail") or "",
            "idioma": info.get("language") or "", "id": info.get("id") or "video",
            "subtitulos": info.get("subtitles") or {}, "automaticos": info.get("automatic_captions") or {},
            "url": info.get("webpage_url") or url}


def _elegir_idioma(disponibles: dict, preferido: str, original: str) -> str | None:
    claves = list(disponibles)
    if not claves:
        return None
    for objetivo in [preferido, original, "es", "en"]:
        if not objetivo or objetivo == "auto":
            continue
        for k in claves:
            if k == objetivo or k.startswith(objetivo + "-") or k == f"{objetivo}-orig":
                return k
    origs = [k for k in claves if k.endswith("-orig")]  # pista original de YouTube
    return origs[0] if origs else claves[0]


def subtitulos(url: str, info: dict, idioma: str, destino: Path) -> tuple[list[dict], str] | None:
    """Descarga subtítulos publicados (manuales antes que automáticos). None si no hay."""
    import yt_dlp
    for fuente, automatico in ((info["subtitulos"], False), (info["automaticos"], True)):
        fuente = {k: v for k, v in fuente.items() if k != "live_chat"}
        lang = _elegir_idioma(fuente, idioma, info.get("idioma", ""))
        if not lang:
            continue
        opts = _ydl_base(destino) | {"skip_download": True, "writesubtitles": not automatico,
                                     "writeautomaticsub": automatico, "subtitleslangs": [lang],
                                     "subtitlesformat": "vtt/best"}
        try:
            with yt_dlp.YoutubeDL(opts) as y:
                y.download([url])
        except Exception:  # noqa: BLE001 — se intenta la siguiente fuente
            continue
        archivos = sorted(destino.glob(f"{info['id']}*.vtt"))
        if archivos:
            segs = parse_vtt(archivos[0].read_text(encoding="utf-8", errors="replace"))
            if segs:
                return segs, lang.removesuffix("-orig")
    return None


def descargar_audio(url: str, destino: Path, progreso: Progreso) -> Path:
    import yt_dlp

    def gancho(d: dict) -> None:
        if d.get("status") == "downloading":
            total = d.get("total_bytes") or d.get("total_bytes_estimate") or 0
            if total:
                progreso(f"Descargando audio ({d.get('downloaded_bytes', 0) >> 20} de {total >> 20} MB)…",
                         d.get("downloaded_bytes", 0) / total)

    opts = _ydl_base(destino) | {"format": "bestaudio/best", "progress_hooks": [gancho]}
    with yt_dlp.YoutubeDL(opts) as y:
        info = y.extract_info(url, download=True)
        ruta = Path(y.prepare_filename(info))
    if not ruta.exists():
        candidatos = sorted(destino.glob(f"{info.get('id', '')}.*"), key=lambda p: p.stat().st_size, reverse=True)
        if not candidatos:
            raise RuntimeError("yt-dlp no dejó ningún archivo de audio.")
        ruta = candidatos[0]
    return ruta


# --------------------------------------------------------------------- formatos

_TS = re.compile(r"(?:(\d+):)?(\d{1,2}):(\d{2})[.,](\d{1,3})")


def _seg(t: str) -> float:
    m = _TS.match(t.strip())
    if not m:
        return 0.0
    return int(m[1] or 0) * 3600 + int(m[2]) * 60 + int(m[3]) + int(m[4].ljust(3, "0")) / 1000


def parse_vtt(texto: str) -> list[dict]:
    """VTT → segmentos sin duplicados (los automáticos de YouTube repiten cada línea dos veces)."""
    segs, vistos = [], set()
    bloques = re.split(r"\n\s*\n", texto.replace("\r", ""))
    for b in bloques:
        lineas = [l for l in b.split("\n") if l.strip()]
        idx = next((i for i, l in enumerate(lineas) if "-->" in l), None)
        if idx is None:
            continue
        ini, _, fin = lineas[idx].partition("-->")
        cuerpo = " ".join(re.sub(r"<[^>]+>", "", l).strip() for l in lineas[idx + 1:])
        cuerpo = re.sub(r"\s+", " ", cuerpo).strip()
        if not cuerpo or cuerpo in vistos:
            continue
        vistos.add(cuerpo)
        segs.append({"start": _seg(ini), "end": _seg(fin.split()[0] if fin.split() else ini), "text": cuerpo})
    return segs


def hms(s: float, sep: str = ".", ms: bool = True) -> str:
    s = max(0.0, s)
    h, r = divmod(int(s), 3600)
    m, sec = divmod(r, 60)
    base = f"{h:02d}:{m:02d}:{sec:02d}"
    return base + f"{sep}{int(round((s - int(s)) * 1000)) % 1000:03d}" if ms else base


def a_txt(segs: list[dict]) -> str:
    # Párrafos de ~6 segmentos para que el texto plano se lea bien
    parrafos, actual = [], []
    for i, s in enumerate(segs, 1):
        actual.append(s["text"].strip())
        if i % 6 == 0:
            parrafos.append(" ".join(actual))
            actual = []
    if actual:
        parrafos.append(" ".join(actual))
    return "\n\n".join(parrafos).strip() + "\n"


def a_srt(segs: list[dict]) -> str:
    return "\n".join(f"{i}\n{hms(s['start'], ',')} --> {hms(s['end'], ',')}\n{s['text'].strip()}\n"
                     for i, s in enumerate(segs, 1))


def a_vtt(segs: list[dict]) -> str:
    return "WEBVTT\n\n" + "\n".join(f"{hms(s['start'])} --> {hms(s['end'])}\n{s['text'].strip()}\n" for s in segs)


def a_lineas(segs: list[dict]) -> str:
    """Formato compacto para el LLM: una línea por segmento con [HH:MM:SS]."""
    return "\n".join(f"[{hms(s['start'], ms=False)}] {s['text'].strip()}" for s in segs)
