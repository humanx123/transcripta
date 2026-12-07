# Créditos

Transcripta existe gracias a estas skills y proyectos de código abierto. Gracias a sus autores.

## Skills en las que se basa

| Skill | Autor | Licencia | Qué aporta a Transcripta |
|---|---|---|---|
| [transcript-critic](https://github.com/jftuga/transcript-critic) | John Taylor ([@jftuga](https://github.com/jftuga)) | MIT | Flujo archivo/URL → audio → Whisper → VTT y el prompt de **análisis crítico** (panorama, términos clave, notas sobre la evidencia, falacias lógicas, marcas `[HH:MM:SS]`), traducido y adaptado en `backend/transcripta/prompts.py`. |
| [video-transcript-ai-skills](https://github.com/LordVayron/video-transcript-ai-skills) | [@LordVayron](https://github.com/LordVayron) | Sin licencia publicada (solo se tomaron ideas, no código) | Enlaces de **redes sociales** (YouTube, TikTok, Instagram Reels) con **subtítulos primero** y Whisper como respaldo; sugerir ideas alternativas de skill a partir de un video. |
| [video-to-skill](https://github.com/jalaalrd/video-to-skill) | [@jalaalrd](https://github.com/jalaalrd) | Sin licencia publicada (método reescrito, con atribución) | Método de **conversión de video a SKILL.md en modo ejecución**: pasos `[EXECUTE]` / `[HAND OFF]` / `[DECIDE]`, metadatos, autocomprobación de formato, empaquetado README + `skills/<name>/SKILL.md`. |
| [media-to-text-skill](https://github.com/ci-yang/media-to-text-skill) | [@ci-yang](https://github.com/ci-yang) | MIT | Backend **faster-whisper** con VAD, detección automática de idioma y **plantillas de resumen** (general, clase, reunión, podcast, lluvia de ideas, cliente), adaptadas al español. |

### Avisos de licencia MIT

```
transcript-critic — MIT License — Copyright (c) 2026 John Taylor
media-to-text-skill — MIT License — Copyright (c) 2026 ci-yang

Permission is hereby granted, free of charge, to any person obtaining a copy of this
software and associated documentation files (the "Software"), to deal in the Software
without restriction [...] The above copyright notice and this permission notice shall be
included in all copies or substantial portions of the Software.
```

## Motores y bibliotecas

- [FreeLLMAPI](https://github.com/tashfeenahmed/freellmapi) — proxy compatible con OpenAI que reúne capas gratuitas (Whisper y LLM).
- [Ollama](https://ollama.com) — modelos locales para el análisis.
- [faster-whisper](https://github.com/SYSTRAN/faster-whisper) (MIT) y modelos [Whisper](https://github.com/openai/whisper) de OpenAI (MIT).
- [yt-dlp](https://github.com/yt-dlp/yt-dlp) (Unlicense), [FFmpeg](https://ffmpeg.org) vía [imageio-ffmpeg](https://github.com/imageio/imageio-ffmpeg) (BSD; binario FFmpeg LGPL/GPL).
- [FastAPI](https://fastapi.tiangolo.com), [Uvicorn](https://www.uvicorn.org), [pywebview](https://pywebview.flowrl.com).
