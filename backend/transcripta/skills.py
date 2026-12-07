"""Empaqueta e instala la skill generada para Claude Code (~/.claude/skills) y Codex (~/.codex/skills).

Ambos agentes leen el mismo formato: una carpeta con SKILL.md y frontmatter name/description.
La estructura de salida sigue la etapa 7 de video-to-skill (README.md + skills/<name>/SKILL.md).
"""
from __future__ import annotations

import re
import shutil
from datetime import date
from pathlib import Path

NOMBRE_OK = re.compile(r"^[a-z0-9]+(?:-[a-z0-9]+)*$")


def destinos() -> dict[str, Path]:
    home = Path.home()
    return {"claude": home / ".claude" / "skills", "codex": home / ".codex" / "skills"}


def _bloque(texto: str, nombre: str) -> str:
    m = re.search(rf"<<<{nombre}\s*\n(.*?)\n?>>>", texto, flags=re.S)
    return m.group(1).strip() if m else ""


def slug(texto: str) -> str:
    import unicodedata
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    t = re.sub(r"[^a-z0-9]+", "-", t).strip("-")
    return (t[:64].rstrip("-")) or "video-skill"


def interpretar(respuesta: str, titulo: str) -> dict:
    """Extrae SKILL.md e ideas de la respuesta del LLM y valida el frontmatter (Stage 5 de video-to-skill)."""
    skill = _bloque(respuesta, "SKILL.md")
    if not skill:  # el modelo ignoró los delimitadores: tomar desde el frontmatter
        i = respuesta.find("---")
        skill = respuesta[i:].strip() if i >= 0 else respuesta.strip()
    skill = re.sub(r"^```(?:markdown|md)?\s*\n|\n```\s*$", "", skill.strip())
    ideas = [l.strip("-• ").strip() for l in _bloque(respuesta, "IDEAS").splitlines() if l.strip()]
    avisos: list[str] = []

    fm = re.match(r"^---\s*\n(.*?)\n---\s*\n", skill, flags=re.S)
    campos = dict(re.findall(r"^(name|description):\s*(.+)$", fm.group(1), flags=re.M)) if fm else {}
    nombre = slug(campos.get("name", "").strip().strip("'\"") or titulo)
    if campos.get("name", "").strip().strip("'\"") != nombre:
        avisos.append(f"El nombre se normalizó a «{nombre}».")
    descripcion = campos.get("description", "").strip().strip("'\"")
    if not descripcion:
        descripcion = f"Ejecuta el proceso enseñado en el video «{titulo}». Úsala cuando el usuario pida repetir ese procedimiento."
        avisos.append("Faltaba la descripción; se generó una genérica.")
    if len(descripcion) > 1024:
        descripcion = descripcion[:1021] + "..."
        avisos.append("La descripción superaba 1024 caracteres y se recortó.")
    cuerpo = skill[fm.end():] if fm else skill
    descripcion_yaml = descripcion.replace('"', "'")
    skill = f'---\nname: {nombre}\ndescription: "{descripcion_yaml}"\n---\n\n{cuerpo.lstrip()}'
    pasos = re.findall(r"^##\s+.*\[(EXECUTE|HAND OFF|DECIDE)\]", skill, flags=re.M)
    if not pasos:
        avisos.append("Ningún paso lleva etiqueta [EXECUTE]/[HAND OFF]/[DECIDE]; revisa la skill.")
    if skill.count("\n") > 500:
        avisos.append("La skill supera 500 líneas.")
    conteo = {t: pasos.count(t) for t in ("EXECUTE", "HAND OFF", "DECIDE")}
    return {"nombre": nombre, "descripcion": descripcion, "skill_md": skill.rstrip() + "\n",
            "ideas": ideas, "avisos": avisos, "pasos": conteo}


def readme(info: dict, titulo: str, fuente: str) -> str:
    c = info["pasos"]
    return f"""# {info['nombre']}

{info['descripcion']}

## Skill Profile
- **Steps:** {c['EXECUTE']} execute, {c['HAND OFF']} hand-off, {c['DECIDE']} decide
- **Target environment:** Claude Code / Codex
- **Source video:** "{titulo}" — {fuente}
- **Generated:** {date.today().isoformat()} con [Transcripta](https://github.com/humanx123/transcripta)

## Installation
### Claude Code
```bash
cp -r skills/{info['nombre']} ~/.claude/skills/
```
### Codex
```bash
cp -r skills/{info['nombre']} ~/.codex/skills/
```
### Any AI chat
Paste the contents of SKILL.md at the start of a conversation.

## Licence
MIT. **Note:** check the original creator's content licence before publishing derivative works.

Método basado en [video-to-skill](https://github.com/jalaalrd/video-to-skill) de jalaalrd.
"""


def guardar(info: dict, carpeta: Path, titulo: str, fuente: str) -> Path:
    raiz = carpeta / "skill" / info["nombre"]
    destino = raiz / "skills" / info["nombre"]
    destino.mkdir(parents=True, exist_ok=True)
    (destino / "SKILL.md").write_text(info["skill_md"], encoding="utf-8")
    (raiz / "README.md").write_text(readme(info, titulo, fuente), encoding="utf-8")
    return raiz


def instalar(raiz: Path, nombre: str, agentes: list[str]) -> list[str]:
    origen = raiz / "skills" / nombre
    hechos = []
    for agente in agentes:
        base = destinos().get(agente)
        if not base:
            continue
        base.mkdir(parents=True, exist_ok=True)
        dest = base / nombre
        if dest.exists():
            shutil.rmtree(dest)
        shutil.copytree(origen, dest)
        hechos.append(str(dest))
    return hechos
