"""Prompts de análisis. Cada uno se basa en una skill de código abierto (ver CREDITOS.md):

- Análisis crítico  → transcript-critic (jftuga, MIT): ANALYSIS_PROMPT.md
- Resúmenes          → media-to-text-skill (ci-yang, MIT): templates/*.yaml
- Convertir a Skill  → video-to-skill (jalaalrd): skills/video-to-skill/SKILL.md
- Ideas de skill     → video-transcript-ai-skills (LordVayron): pestaña «AI Skills»
"""
from __future__ import annotations

IDIOMAS = {"es": "español", "en": "inglés (English)"}

# Whisper confunde nombres propios y comandos ("daacar" por "docker"): se pide corregir solo lo evidente.
NOTA_ASR = ("Nota: la transcripción es automática y puede traer errores fonéticos en nombres de herramientas, "
            "comandos o personas. Corrige solo los que sean evidentes por el contexto y márcalos una vez con "
            "«(corregido de: …)». No corrijas nada dudoso.")


def idioma_salida(cfg: dict, detectado: str) -> str:
    sal = cfg.get("idioma_salida", "es")
    if sal == "original":
        return f"el mismo idioma de la transcripción ({detectado or 'detectado automáticamente'})"
    return IDIOMAS.get(sal, "español")


# ------------------------------------------------------------------ análisis crítico (transcript-critic)

CRITICO_SISTEMA = "Eres un asistente de análisis de transcripciones: riguroso, neutral y descriptivo."

CRITICO = """Resume y analiza críticamente esta transcripción titulada: {titulo}

- Analízala solo por su contenido. No uses conocimiento previo sobre el canal, el orador ni sus posturas habituales.
- Si hay terminología especializada, defínela según el contexto de la propia transcripción.
- La transcripción trae marcas [HH:MM:SS]. Cítalas como `[HH:MM:SS]` o rangos `[HH:MM:SS--HH:MM:SS]` (doble guion). En los títulos (#, ##, ###) van sin comillas invertidas; en el resto del texto, entre comillas invertidas.
- Mantén un tono neutral y descriptivo; no respaldes ni critiques las opiniones del orador.
- Escribe todo en {idioma}.
- {nota_asr}

Entrega Markdown con estas secciones exactas:

## Panorama general
3 a 5 oraciones con la tesis y el alcance del contenido.

## Fuente
- **Fuente:** {fuente_md}

## Términos y conceptos clave
- **Término** `[HH:MM:SS]`: definición según lo que dijo el orador (marca de la primera mención).

## Resumen detallado
Resumen sección por sección con subtítulos y rango de tiempo: `### Título de sección [HH:MM:SS--HH:MM:SS]`. Prioriza la exhaustividad.

## Notas sobre la evidencia
- **Categoría** `[HH:MM:SS--HH:MM:SS]`: afirmación y tipo de respaldo.
Categorías: **Anecdótica** (experiencia personal), **Apelación a la autoridad** (opinión ajena sin fuente directa), **Argumento lógico** (razonamiento sin datos externos), **Fuente citada** (estudio, dato o referencia verificable).

## Falacias lógicas
Solo las que debiliten de verdad el argumento (no los recursos retóricos). Si no hay: «No se detectaron falacias lógicas significativas».
- **Tipo de falacia** `[HH:MM:SS--HH:MM:SS]`: dónde aparece y por qué debilita el razonamiento.
(Ad hominem, hombre de paja, falso dilema, apelación a la emoción, tu quoque, pendiente resbaladiza, generalización apresurada, falsa autoridad.)

## Preguntas y áreas poco desarrolladas
Puntos ambiguos o que merecen más exploración, con su marca de tiempo. Señala cuando una interpretación sea incierta.

TRANSCRIPCIÓN:
{transcripcion}
"""

# ------------------------------------------------------------------ resúmenes (media-to-text)

PLANTILLAS: dict[str, dict] = {
    "general": {"nombre": "Resumen general", "secciones": [
        ("Título", "Un título descriptivo de menos de 20 palabras."),
        ("En una frase", "Una sola oración con la idea central."),
        ("Puntos clave", "5 a 10 puntos ordenados por importancia, con su [HH:MM:SS]."),
        ("Resumen", "300 a 500 palabras: contexto, contenido principal y conclusión."),
        ("Participantes", "Si hay varias voces, la postura principal de cada una (omite si hay una sola)."),
        ("Etiquetas", "5 a 10 etiquetas: #etiqueta1 #etiqueta2")]},
    "clase": {"nombre": "Clase o conferencia", "secciones": [
        ("Resumen de la clase", "Tema, objetivo y público."),
        ("Esquema", "Estructura jerárquica del contenido con marcas de tiempo."),
        ("Conceptos clave", "Cada concepto con su definición y [HH:MM:SS]."),
        ("Ejemplos y casos", "Ejemplos usados para explicar."),
        ("Citas destacadas", "Frases textuales importantes con marca de tiempo."),
        ("Referencias", "Libros, autores, herramientas o enlaces mencionados."),
        ("Preguntas para estudiar", "5 preguntas de repaso con su respuesta breve."),
        ("Aprendizajes", "Lo esencial para recordar.")]},
    "reunion": {"nombre": "Acta de reunión", "secciones": [
        ("Asistentes", "Personas o roles identificables."),
        ("Agenda", "Temas tratados en orden."),
        ("Discusión", "Resumen por tema con marcas de tiempo."),
        ("Decisiones", "Lo que se acordó."),
        ("Tareas", "Tabla Markdown: tarea | responsable | fecha (si se menciona)."),
        ("Próxima reunión", "Fecha o temas pendientes, si se mencionan."),
        ("Temas abiertos", "Asuntos sin resolver.")]},
    "podcast": {"nombre": "Podcast o entrevista", "secciones": [
        ("Datos del programa", "Programa, anfitriones e invitados si se mencionan."),
        ("Invitado", "Breve perfil según lo dicho."),
        ("Temas", "Temas tratados con su rango de tiempo."),
        ("Ideas clave", "Las aportaciones más valiosas."),
        ("Momentos destacados", "Fragmentos imperdibles con [HH:MM:SS]."),
        ("Frases", "Citas textuales memorables."),
        ("Recursos mencionados", "Libros, sitios, herramientas."),
        ("En una frase", "Resumen de una oración.")]},
    "tutorial": {"nombre": "Tutorial paso a paso", "secciones": [
        ("Objetivo", "Qué se logra al terminar."),
        ("Requisitos", "Herramientas, versiones, cuentas o conocimientos previos."),
        ("Pasos", "Lista numerada y accionable, con comandos o ajustes exactos y su [HH:MM:SS]."),
        ("Errores comunes", "Problemas mencionados y su solución."),
        ("Recursos", "Enlaces o materiales citados.")]},
    "lluvia_ideas": {"nombre": "Lluvia de ideas", "secciones": [
        ("Tema", "De qué se trató."),
        ("Todas las ideas", "Lista completa."),
        ("Ideas por categoría", "Agrupadas."),
        ("Mejores ideas", "Las más prometedoras y por qué."),
        ("Siguientes pasos", "Acciones concretas."),
        ("Pendientes", "Ideas aparcadas para después.")]},
    "cliente": {"nombre": "Entrevista con cliente", "secciones": [
        ("Cliente", "Quién es y su contexto."),
        ("Situación actual", "Cómo trabaja hoy."),
        ("Problemas", "Dolores detectados con marca de tiempo."),
        ("Necesidades", "Requisitos expresados o implícitos."),
        ("Oportunidades", "Dónde aportar valor."),
        ("Siguientes acciones", "Compromisos y próximos pasos.")]},
}

RESUMEN_SISTEMA = "Eres un asistente profesional de resúmenes. Eres objetivo y conservas los términos técnicos en su idioma original."

RESUMEN = """Resume esta transcripción titulada «{titulo}» usando la plantilla «{plantilla}».
Escribe en {idioma}, en Markdown, con estas secciones (## por sección, en este orden). Cita marcas [HH:MM:SS] cuando aporten. No inventes datos que no estén en la transcripción.
{nota_asr}

{secciones}

Fuente: {fuente}

TRANSCRIPCIÓN:
{transcripcion}
"""


def secciones(plantilla: str) -> str:
    p = PLANTILLAS.get(plantilla, PLANTILLAS["general"])
    return "\n".join(f"## {t}\n{d}" for t, d in p["secciones"])


# ------------------------------------------------------------------ video → skill (video-to-skill)

SKILL_SISTEMA = """Eres un experto en convertir tutoriales en video en archivos SKILL.md de calidad de producción en MODO EJECUCIÓN: el agente (Claude Code o Codex) HACE el trabajo, no lo enseña.
Reglas de escritura (del método video-to-skill):
- Cada paso lleva una etiqueta visible: [EXECUTE] (el agente lo hace con terminal, código o API), [HAND OFF] (requiere manos del usuario: da la ruta exacta de clics y termina con «Wait for confirmation before continuing.») o [DECIDE] (presenta opciones con ventajas y ejecuta según la elección).
- Nunca escribas «ve a X y haz clic en Y» como EXECUTE. Nunca pidas al usuario escribir o generar algo que el agente puede producir.
- Prohibido «configura según necesites» o «ajusta a tu gusto»: especifica o presenta opciones.
- Bloques de código con lenguaje y sin texto de relleno. Verbos desde la perspectiva del agente.
- No inventes comandos, versiones ni acciones de herramientas que no estén en la transcripción o que no sean de conocimiento público verificable; si algo es incierto, márcalo como «(verificar)».
- name: solo minúsculas, números y guiones, máximo 64 caracteres. description: máximo 1024 caracteres, qué hace + cuándo activarla (frases disparadoras).
- Archivo completo de menos de 500 líneas."""

SKILL = """Convierte esta transcripción en una skill instalable para Claude Code y Codex.

Video: «{titulo}»{canal}
Fuente: {fuente}
Fecha: {fecha}
Entorno destino: Claude Code / Codex (terminal completa: bash, instalar paquetes, llamar APIs).
Idioma del texto de la skill: {idioma} (el campo name siempre en inglés con guiones).
{contexto}{nota_asr}
Primero evalúa en silencio la transcripción (completitud, especificidad, exactitud y ejecutabilidad). Luego responde EXACTAMENTE con dos bloques, sin nada más:

<<<SKILL.md
---
name: nombre-en-minusculas
description: qué hace y cuándo usarla, con frases disparadoras
---

# Nombre de la skill

Dos oraciones: qué ejecuta el agente y qué obtiene el usuario.

**Metadata:**
- Source: "{titulo}"{canal_meta} — {fuente}
- Generated: {fecha}
- Target environment: Claude Code / Codex
- Estimated time: X minutos — Y execute, Z hand-offs, W decisions
- Tool dependencies: CLIs o conectores necesarios

## Before Starting
(comprobación de dependencias; no seguir hasta confirmarlas)

## Step 1 — Verbo + resultado [EXECUTE]
...

(continúa hasta completar el proceso)

## When the user returns
(estrategia de persistencia: qué volver a pedir y un archivo de configuración sugerido)

## Common errors and fixes
(3 a 5 fallos con su solución exacta, solo de la transcripción o de documentación conocida)

## Go deeper
(2 o 3 enlaces de documentación oficial)
>>>

<<<IDEAS
Dos ideas alternativas de skill que también podrían salir de este video, una por línea con formato «nombre — descripción breve».
>>>

TRANSCRIPCIÓN:
{transcripcion}
"""
