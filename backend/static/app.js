// Transcripta — interfaz
const $ = (s) => document.querySelector(s);
const $$ = (s) => [...document.querySelectorAll(s)];
const S = { origen: "archivo", archivos: [], ajustes: {}, info: {}, seleccionado: null, trabajos: [], pestana: "texto" };

async function api(ruta, opts = {}) {
  const r = await fetch(ruta, { headers: opts.body && !(opts.body instanceof FormData) ? { "Content-Type": "application/json" } : {}, ...opts });
  const j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(typeof j.detail === "string" ? j.detail : (j.detail?.error?.message || `Error ${r.status}`));
  return j;
}
const post = (ruta, datos) => api(ruta, { method: "POST", body: datos instanceof FormData ? datos : JSON.stringify(datos || {}) });

function aviso(texto) {
  const a = $("#aviso");
  a.textContent = texto;
  a.classList.add("ver");
  clearTimeout(aviso.t);
  aviso.t = setTimeout(() => a.classList.remove("ver"), 2600);
}
async function copiar(texto, msg = "Copiado") {
  try { await navigator.clipboard.writeText(texto); } catch {
    const t = document.createElement("textarea"); t.value = texto; document.body.append(t); t.select(); document.execCommand("copy"); t.remove();
  }
  aviso(msg);
}
function descargar(nombre, texto, tipo = "text/plain") {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(new Blob([texto], { type: tipo + ";charset=utf-8" }));
  a.download = nombre;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 2000);
}
const dur = (s) => { s = Math.round(s || 0); const h = Math.floor(s / 3600), m = Math.floor((s % 3600) / 60), x = s % 60; return h ? `${h}:${String(m).padStart(2, "0")}:${String(x).padStart(2, "0")}` : `${m}:${String(x).padStart(2, "0")}`; };

// ------------------------------------------------------------------ ajustes
async function cargarAjustes() {
  S.info = await api("/api/ajustes");
  S.ajustes = S.info.ajustes;
  $("#version").textContent = "v" + S.info.version;
  $("#idioma").value = S.ajustes.idioma || "auto";
  $("#stt_motor").value = S.ajustes.stt_motor;
  $("#llm_motor").value = S.ajustes.llm_motor;
  $("#plantilla").innerHTML = Object.entries(S.info.plantillas).map(([k, v]) => `<option value="${k}">${MD.esc(v)}</option>`).join("");
  $("#lbl-claude").title = S.info.destinos_skill.claude;
  $("#lbl-codex").title = S.info.destinos_skill.codex;
  $("#btc").value = S.info.donacion_btc;
  $("#repo").textContent = $("#repo").href = S.info.repo;
  pintarChips();
}

function pintarChips(estado) {
  const a = S.ajustes;
  $("#chip-stt span").textContent = a.stt_motor === "local" ? `Whisper local · ${a.whisper_modelo}` : "Whisper · FreeLLMAPI";
  $("#chip-llm span").textContent = a.llm_motor === "ollama" ? `Ollama${a.ollama_modelo ? " · " + a.ollama_modelo : ""}` : "IA · FreeLLMAPI";
  const host = S.info.host_activo === "0.0.0.0" ? S.info.ip_lan : "127.0.0.1";
  $("#chip-api span").textContent = `API ${host}:${S.info.puerto_activo}`;
  if (!estado) return;
  const f = estado.freellmapi, o = estado.ollama;
  const okFree = f.corriendo && f.clave_valida;
  $("#chip-stt .punto").className = "punto " + (a.stt_motor === "local" ? "ok" : okFree ? "ok" : f.corriendo ? "medio" : "mal");
  $("#chip-llm .punto").className = "punto " + (a.llm_motor === "ollama" ? (o.modelos.length ? "ok" : "mal") : okFree ? "ok" : f.corriendo ? "medio" : "mal");
  $("#st-free").textContent = okFree ? "● conectado" : f.corriendo ? `● responde (${f.codigo || "sin clave"})` : f.detectado ? "● detectado en " + f.detectado : "● sin conexión";
  $("#st-free").className = "estado " + (okFree ? "ok" : "mal");
  $("#st-ollama").textContent = o.modelos.length ? `● ${o.modelos.length} modelos` : "● sin conexión";
  $("#st-ollama").className = "estado " + (o.modelos.length ? "ok" : "mal");
  const sel = $("#ollama-modelos");
  sel.innerHTML = `<option value="">Primero disponible</option>` + o.modelos.map((m) => `<option>${MD.esc(m)}</option>`).join("");
  sel.value = a.ollama_modelo || "";
  const desc = estado.whisper_descargados;
  $("#nota-whisper").textContent = `Dispositivo: ${estado.dispositivo === "cuda" ? "GPU NVIDIA" : "CPU"}. Descargados: ${desc.length ? desc.join(", ") : "ninguno (se descarga al primer uso)"}.`;
}

async function refrescarEstado() {
  try { pintarChips(await api("/api/estado")); } catch { /* sin servidor */ }
}

function abrirAjustes() {
  const a = S.ajustes;
  $$("#ajustes [data-k]").forEach((el) => {
    const v = a[el.dataset.k];
    if (el.type === "checkbox") el.checked = !!v; else el.value = v ?? "";
  });
  $("#api-key").value = a.api_key;
  pintarApi();
  $("#aviso-reinicio").textContent = "";
  $("#ajustes").showModal();
  refrescarEstado();
}
function pintarApi() {
  const a = S.ajustes, host = (S.info.host_activo === "0.0.0.0" ? S.info.ip_lan : "127.0.0.1"), base = `http://${host}:${S.info.puerto_activo}`;
  $("#api-dir").innerHTML = `Compatible con OpenAI en <code>${base}/v1</code> · documentación en <a href="${base}/v1/docs" target="_blank">/v1/docs</a>`;
  $("#api-ejemplo").textContent =
`curl ${base}/v1/audio/transcriptions \\
  -H "Authorization: Bearer ${a.api_key}" \\
  -F file=@video.mp4 -F response_format=srt

curl ${base}/v1/audio/transcriptions \\
  -H "Authorization: Bearer ${a.api_key}" \\
  -F url=https://youtu.be/VIDEO -F response_format=text`;
}
async function guardarAjustes() {
  const cambios = {};
  $$("#ajustes [data-k]").forEach((el) => { cambios[el.dataset.k] = el.type === "checkbox" ? el.checked : el.type === "number" ? +el.value : el.value.trim(); });
  const antes = { host: S.ajustes.host, port: S.ajustes.port };
  S.ajustes = (await post("/api/ajustes", cambios)).ajustes;
  $("#stt_motor").value = S.ajustes.stt_motor;
  $("#llm_motor").value = S.ajustes.llm_motor;
  pintarChips();
  refrescarEstado();
  if (antes.host !== S.ajustes.host || antes.port !== S.ajustes.port) {
    $("#aviso-reinicio").textContent = "Reinicia Transcripta para aplicar la nueva IP o puerto.";
    aviso("Guardado. Reinicia para aplicar IP/puerto.");
  } else { $("#ajustes").close(); aviso("Ajustes guardados"); }
}

// ------------------------------------------------------------------ entrada
function pintarArchivos() {
  $("#archivos").innerHTML = S.archivos.map((f, i) => `<li><span title="${MD.esc(f.ruta || f.nombre)}">${MD.esc(f.nombre)}</span><button data-i="${i}" aria-label="Quitar">✕</button></li>`).join("");
}
async function elegirArchivos() {
  try {
    const r = await post("/api/dialogo");
    if (r.sin_ventana) return $("#selector").click();
    r.rutas.forEach((ruta) => S.archivos.push({ ruta, nombre: ruta.split(/[\\/]/).pop() }));
    pintarArchivos();
  } catch { $("#selector").click(); }
}
async function subirArchivos(lista) {
  for (const f of lista) {
    const item = { nombre: f.name + " (subiendo…)" };
    S.archivos.push(item);
    pintarArchivos();
    const fd = new FormData();
    fd.append("archivo", f);
    try {
      const r = await post("/api/subir", fd);
      Object.assign(item, { ruta: r.ruta, nombre: f.name, temporal: true });
    } catch (e) { S.archivos.splice(S.archivos.indexOf(item), 1); aviso("No se pudo cargar " + f.name); }
    pintarArchivos();
  }
}

async function iniciar() {
  const acciones = $$(".acciones input[type=checkbox][value]").filter((c) => c.checked).map((c) => c.value);
  const comun = {
    acciones, plantilla: $("#plantilla").value, idioma: $("#idioma").value, stt_motor: $("#stt_motor").value,
    llm_motor: $("#llm_motor").value, contexto: $("#contexto").value,
    instalar: [["claude", "#inst-claude"], ["codex", "#inst-codex"]].filter(([, s]) => $(s).checked).map(([k]) => k),
  };
  const entradas = [];
  if (S.origen === "enlace") {
    const url = $("#url").value.trim();
    if (!/^https?:\/\//.test(url)) return aviso("Pega un enlace que empiece con https://");
    entradas.push({ tipo: "enlace", url });
  } else {
    const listos = S.archivos.filter((f) => f.ruta);
    if (!listos.length) return aviso("Elige al menos un archivo");
    listos.forEach((f) => entradas.push({ tipo: "archivo", ruta: f.ruta, nombre: f.nombre.replace(/\.[^.]+$/, ""), temporal: !!f.temporal }));
  }
  $("#btn-iniciar").disabled = true;
  try {
    let ultimo;
    for (const e of entradas) ultimo = await post("/api/trabajos", { ...comun, ...e });
    S.archivos = []; pintarArchivos(); $("#url").value = "";
    S.seleccionado = ultimo.id; S.pestana = "texto";
    await sondear();
  } catch (e) { aviso(e.message); }
  $("#btn-iniciar").disabled = false;
}

// ------------------------------------------------------------------ resultados
async function sondear() {
  try { S.trabajos = (await api("/api/trabajos")).trabajos; } catch { return; }
  pintarCola();
  pintarDetalle();
}
function pintarCola() {
  $("#cola").innerHTML = S.trabajos.map((t) => {
    const color = t.estado === "listo" ? "ok" : t.estado === "error" ? "mal" : t.estado === "cancelado" ? "" : "medio";
    return `<div class="tarjeta ${t.id === S.seleccionado ? "activa" : ""}" data-id="${t.id}">
      <b title="${MD.esc(t.titulo)}">${MD.esc(t.titulo || "…")}</b>
      <small><i class="punto ${color}"></i>${MD.esc(t.estado)}</small>
      <div class="barrita"><div style="width:${(t.estado === "listo" ? 1 : t.progreso) * 100}%"></div></div></div>`;
  }).join("");
}

function pestanasDe(r) {
  const p = [];
  if (r.texto) p.push(["texto", "Texto"], ["marcas", "Con marcas de tiempo"]);
  if (r.critico) p.push(["critico", "Análisis crítico"]);
  if (r.resumen) p.push(["resumen", "Resumen"]);
  if (r.skill) p.push(["skill", "Skill"]);
  return p;
}

function pintarDetalle() {
  const t = S.trabajos.find((x) => x.id === S.seleccionado) || S.trabajos[0];
  $("#vacio").hidden = !!t;
  $("#detalle").hidden = !t;
  if (!t) return;
  S.seleccionado = t.id;
  const r = t.resultado || {};
  $("#d-titulo").textContent = t.titulo || "…";
  const meta = [r.duracion ? dur(r.duracion) : "", r.idioma ? "idioma: " + r.idioma : "", r.origen || "", r.segmentos ? r.segmentos + " segmentos" : ""].filter(Boolean);
  $("#d-meta").textContent = meta.join(" · ");
  const activo = t.estado === "procesando" || t.estado === "en cola";
  $("#btn-cancelar").hidden = !activo;
  const barra = $("#d-progreso");
  barra.classList.toggle("indef", activo && !t.progreso);
  barra.firstElementChild.style.width = (t.estado === "listo" ? 100 : t.progreso * 100) + "%";
  const fase = $("#d-fase");
  fase.textContent = t.estado === "error" ? "" : t.fase;
  fase.classList.remove("error");

  const pes = pestanasDe(r);
  if (!pes.find(([k]) => k === S.pestana)) S.pestana = pes[0]?.[0] || "texto";
  const firma = t.id + t.estado + pes.map((x) => x[0]).join() + S.pestana;
  if (pintarDetalle.firma === firma && activo) return; // evita repintar el contenido mientras corre
  pintarDetalle.firma = firma;
  $("#pestanas").innerHTML = pes.map(([k, n]) => `<button data-p="${k}" class="${k === S.pestana ? "activo" : ""}">${n}</button>`).join("");
  const c = $("#contenido"), h = $("#herramientas");
  h.innerHTML = ""; c.innerHTML = "";
  if (t.estado === "error") c.innerHTML = `<div class="error-caja">${MD.esc(t.error)}</div>`;
  if (!pes.length) return;
  const base = (t.titulo || "transcripcion").replace(/[\\/:*?"<>|]+/g, "").slice(0, 60);
  const btn = (txt, fn) => { const b = document.createElement("button"); b.className = "sec"; b.textContent = txt; b.onclick = fn; h.append(b); };
  const carpeta = () => r.carpeta && post("/api/abrir", { ruta: r.carpeta }).catch((e) => aviso(e.message));
  if (S.pestana === "texto" || S.pestana === "marcas") {
    const txt = S.pestana === "texto" ? r.texto : r.lineas;
    c.innerHTML = `<pre class="${S.pestana === "texto" ? "texto" : "lineas"}">${MD.esc(txt)}</pre>`;
    btn("Copiar", () => copiar(txt));
    btn("TXT", () => descargar(base + ".txt", r.texto));
    btn("SRT", () => descargar(base + ".srt", r.srt));
    btn("VTT", () => descargar(base + ".vtt", r.vtt, "text/vtt"));
    btn("Abrir carpeta", carpeta);
  } else if (S.pestana === "critico" || S.pestana === "resumen") {
    const md = r[S.pestana];
    c.innerHTML = `<div class="md">${MD.render(md)}</div>`;
    btn("Copiar Markdown", () => copiar(md));
    btn("Descargar .md", () => descargar(`${base} - ${S.pestana === "critico" ? "analisis" : "resumen"}.md`, md, "text/markdown"));
    btn("Abrir carpeta", carpeta);
  } else if (S.pestana === "skill") {
    const sk = r.skill;
    const p = sk.pasos;
    let cab = `<div class="caja"><h4>${MD.esc(sk.nombre)}</h4><div>${MD.esc(sk.descripcion)}</div>
      <p class="nota">Pasos: ${p.EXECUTE} execute · ${p["HAND OFF"]} hand-off · ${p.DECIDE} decide</p>
      ${sk.instalada_en.length ? `<p class="nota">Instalada en: ${sk.instalada_en.map((x) => `<code>${MD.esc(x)}</code>`).join(" · ")}</p>` : `<p class="nota">Aún no instalada.</p>`}</div>`;
    if (sk.avisos.length) cab += `<div class="caja alerta">${sk.avisos.map((a) => "• " + MD.esc(a)).join("<br>")}</div>`;
    if (sk.ideas.length) cab += `<div class="caja"><h4>Otras skills posibles de este video</h4>${sk.ideas.map((a) => "• " + MD.esc(a)).join("<br>")}</div>`;
    c.innerHTML = cab + `<div class="md">${MD.render(sk.skill_md.replace(/^---[\s\S]*?---\n/, ""))}</div>`;
    btn("Instalar en Claude Code", () => instalarSkill(t.id, ["claude"]));
    btn("Instalar en Codex", () => instalarSkill(t.id, ["codex"]));
    btn("Copiar SKILL.md", () => copiar(sk.skill_md));
    btn("Descargar SKILL.md", () => descargar("SKILL.md", sk.skill_md, "text/markdown"));
    btn("Abrir carpeta", () => post("/api/abrir", { ruta: sk.carpeta }).catch((e) => aviso(e.message)));
  }
}
async function instalarSkill(id, agentes) {
  try { await post(`/api/trabajos/${id}/instalar`, { agentes }); aviso("Skill instalada"); pintarDetalle.firma = ""; sondear(); }
  catch (e) { aviso(e.message); }
}

// ------------------------------------------------------------------ eventos
$$(".segmentado button").forEach((b) => b.onclick = () => {
  S.origen = b.dataset.origen;
  $$(".segmentado button").forEach((x) => x.classList.toggle("activo", x === b));
  $("#origen-archivo").hidden = S.origen !== "archivo";
  $("#origen-enlace").hidden = S.origen !== "enlace";
});
const zona = $("#zona");
zona.onclick = elegirArchivos;
zona.onkeydown = (e) => { if (e.key === "Enter" || e.key === " ") elegirArchivos(); };
zona.ondragover = (e) => { e.preventDefault(); zona.classList.add("sobre"); };
zona.ondragleave = () => zona.classList.remove("sobre");
zona.ondrop = (e) => { e.preventDefault(); zona.classList.remove("sobre"); subirArchivos([...e.dataTransfer.files]); };
document.addEventListener("dragover", (e) => e.preventDefault());
document.addEventListener("drop", (e) => e.preventDefault());
$("#selector").onchange = (e) => { subirArchivos([...e.target.files]); e.target.value = ""; };
$("#archivos").onclick = (e) => { const b = e.target.closest("button"); if (b) { S.archivos.splice(+b.dataset.i, 1); pintarArchivos(); } };
$("#url").onkeydown = (e) => { if (e.key === "Enter") iniciar(); };
const actualizarAcciones = () => {
  $("#skill-opts").hidden = !$("#chk-skill").checked;
  const alguna = $$(".acciones input[type=checkbox][value]").some((c) => c.checked);
  $("#campo-llm").style.opacity = alguna ? 1 : .45;
  const n = $$(".acciones input[type=checkbox][value]").filter((c) => c.checked).length;
  $("#btn-iniciar").textContent = n ? `Transcribir y analizar (${n})` : "Transcribir";
};
$$(".acciones input[type=checkbox][value]").forEach((c) => c.onchange = actualizarAcciones);
$("#btn-iniciar").onclick = iniciar;
$("#cola").onclick = (e) => { const t = e.target.closest(".tarjeta"); if (t) { S.seleccionado = t.dataset.id; pintarDetalle.firma = ""; pintarCola(); pintarDetalle(); } };
$("#pestanas").onclick = (e) => { const b = e.target.closest("button"); if (b) { S.pestana = b.dataset.p; pintarDetalle.firma = ""; pintarDetalle(); } };
$("#btn-cancelar").onclick = () => post(`/api/trabajos/${S.seleccionado}/cancelar`).then(sondear);
$("#btn-ajustes").onclick = abrirAjustes;
$("#btn-guardar").onclick = () => guardarAjustes().catch((e) => aviso(e.message));
$("#btn-detectar").onclick = async () => {
  const r = await post("/api/freellmapi/detectar").catch((e) => ({ ok: false, error: e.message }));
  if (r.ajustes) { S.ajustes = r.ajustes; abrirAjustes(); }
  aviso(r.ok ? "FreeLLMAPI configurado" : r.error);
};
$("#btn-copiar-clave").onclick = () => copiar($("#api-key").value, "Clave copiada");
$("#btn-regenerar").onclick = async () => { S.ajustes = (await post("/api/clave/regenerar")).ajustes; $("#api-key").value = S.ajustes.api_key; pintarApi(); aviso("Nueva clave generada"); };
$("#btn-donar").onclick = () => $("#donar").showModal();
$("#btn-copiar-btc").onclick = () => copiar($("#btc").value, "Dirección copiada");
$("#stt_motor").onchange = $("#llm_motor").onchange = async (e) => {
  S.ajustes = (await post("/api/ajustes", { [e.target.id]: e.target.value })).ajustes; pintarChips(); refrescarEstado();
};

(async function () {
  await cargarAjustes();
  if (location.hash) S.pestana = location.hash.slice(1);
  actualizarAcciones();
  refrescarEstado();
  sondear();
  setInterval(sondear, 1000);
  setInterval(refrescarEstado, 20000);
})();
