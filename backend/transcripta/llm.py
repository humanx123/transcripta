"""Motores de análisis: FreeLLMAPI (proveedores gratuitos con conmutación) u Ollama (100 % local)."""
from __future__ import annotations

import json
from typing import Callable

import requests

from . import freellmapi

Progreso = Callable[[str, float | None], None]
SIN_PROXY = {"http": None, "https": None}
# Las transcripciones largas se condensan por partes para no rebasar el contexto ni el límite
# de tokens por minuto de las capas gratuitas.
LIMITE_CARACTERES = 36000


class LLMError(RuntimeError):
    pass


def modelos_ollama(url: str) -> list[str]:
    try:
        r = requests.get(url.rstrip("/") + "/api/tags", timeout=3, proxies=SIN_PROXY)
        r.raise_for_status()
        return [m["name"] for m in r.json().get("models", [])]
    except (requests.RequestException, ValueError, KeyError):
        return []


def _ollama(cfg: dict, mensajes: list[dict]) -> str:
    url = cfg.get("ollama_url", "http://127.0.0.1:11434").rstrip("/")
    modelo = cfg.get("ollama_modelo") or next(iter(modelos_ollama(url)), "")
    if not modelo:
        raise LLMError(f"Ollama no responde en {url} o no tiene modelos. Instala uno con «ollama pull llama3.2».")
    # Contexto a la medida de la entrada (≈3 caracteres por token) + espacio para la respuesta.
    # Un contexto fijo enorme hace mucho más lenta la inferencia en CPU.
    entrada = sum(len(m["content"]) for m in mensajes) // 3
    num_ctx = min(32768, max(8192, -(-(entrada + MAX_SALIDA + 512) // 2048) * 2048))
    opciones = {"temperature": 0.3, "num_ctx": num_ctx, "num_predict": MAX_SALIDA, "repeat_penalty": 1.1}
    partes: list[str] = []
    try:
        # En streaming el timeout cuenta por inactividad, no por la respuesta completa.
        with requests.post(url + "/api/chat", json={"model": modelo, "messages": mensajes, "stream": True,
                                                    "options": opciones},
                           timeout=(10, 300), proxies=SIN_PROXY, stream=True) as r:
            if not r.ok:
                raise LLMError(f"Ollama respondió {r.status_code}: {r.text[:300]}")
            for linea in r.iter_lines():
                if not linea:
                    continue
                d = json.loads(linea)
                if d.get("error"):
                    raise LLMError(f"Ollama: {d['error']}")
                partes.append(d.get("message", {}).get("content", ""))
                if len(partes) % 40 == 0 and _en_bucle("".join(partes)):
                    break  # el modelo se repite: se corta y se conserva lo útil
                if d.get("done"):
                    break
    except requests.RequestException as e:
        raise LLMError(f"No pude conectar con Ollama en {url}: {e}") from e
    return _quitar_bucle("".join(partes))


MAX_SALIDA = 4096  # tokens de respuesta como máximo (evita generaciones sin fin)


def _en_bucle(texto: str, cola: int = 120, veces: int = 3) -> bool:
    """True si el final del texto ya apareció varias veces seguidas (modelo pequeño atascado)."""
    if len(texto) < cola * (veces + 2):
        return False
    return texto[-cola * 12:].count(texto[-cola:]) >= veces


def _quitar_bucle(texto: str, cola: int = 120) -> str:
    if not _en_bucle(texto, cola):
        return texto
    primera = texto.find(texto[-cola:])
    return texto[:primera + cola].rstrip() + "\n\n_(Respuesta recortada: el modelo empezó a repetirse.)_"


def chat(cfg: dict, sistema: str, usuario: str) -> str:
    mensajes = [{"role": "system", "content": sistema}, {"role": "user", "content": usuario}]
    if cfg.get("llm_motor") == "ollama":
        texto = _ollama(cfg, mensajes)
    else:
        try:
            texto = freellmapi.chat(cfg, mensajes)
        except freellmapi.FreeLLMError as e:
            raise LLMError(str(e)) from e
    return _sin_cerco(_sin_pensamiento(texto).strip())


def _sin_cerco(t: str) -> str:
    """Quita un ```markdown … ``` que envuelva toda la respuesta (frecuente en modelos pequeños)."""
    import re
    m = re.fullmatch(r"```(?:markdown|md)?\s*\n(.*?)\n?```", t, flags=re.S | re.I)
    return m.group(1).strip() if m else t


def _sin_pensamiento(t: str) -> str:
    """Quita bloques <think>…</think> que devuelven algunos modelos de razonamiento."""
    import re
    return re.sub(r"<think>.*?</think>", "", t, flags=re.S)


def condensar(cfg: dict, transcripcion: str, progreso: Progreso) -> str:
    """Si la transcripción es muy larga, la resume por bloques conservando los [HH:MM:SS]."""
    if len(transcripcion) <= LIMITE_CARACTERES:
        return transcripcion
    lineas, bloques, actual, tam = transcripcion.splitlines(), [], [], 0
    for l in lineas:
        if tam + len(l) > LIMITE_CARACTERES * 0.6 and actual:
            bloques.append("\n".join(actual))
            actual, tam = [], 0
        actual.append(l)
        tam += len(l) + 1
    if actual:
        bloques.append("\n".join(actual))
    notas = []
    for i, b in enumerate(bloques, 1):
        progreso(f"Condensando la transcripción larga (bloque {i} de {len(bloques)})…", i / len(bloques))
        notas.append(chat(cfg,
                          "Eres un asistente que toma notas fieles y detalladas de transcripciones. "
                          "No inventes nada. Conserva nombres, cifras, comandos, pasos y términos técnicos.",
                          "Convierte este fragmento de transcripción en notas detalladas en el idioma original. "
                          "Cada nota empieza con la marca de tiempo [HH:MM:SS] del momento al que se refiere.\n\n" + b))
    return "\n\n".join(notas)
