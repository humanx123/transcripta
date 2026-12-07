// Markdown mínimo y seguro: escapa todo el HTML y solo genera etiquetas propias.
(function () {
  const esc = (s) => s.replace(/&/g, "&amp;").replace(/</g, "&lt;").replace(/>/g, "&gt;").replace(/"/g, "&quot;");
  function inline(t) {
    t = esc(t);
    const codigos = [];
    t = t.replace(/`([^`]+)`/g, (_, c) => { codigos.push(c); return `\u0000${codigos.length - 1}\u0000`; });
    t = t.replace(/\*\*([^*]+)\*\*/g, "<strong>$1</strong>")
         .replace(/(^|[\s(])\*([^*\s][^*]*)\*/g, "$1<em>$2</em>")
         .replace(/\[([^\]]+)\]\((https?:\/\/[^)\s]+)\)/g, '<a href="$2" target="_blank" rel="noopener">$1</a>');
    return t.replace(/\u0000(\d+)\u0000/g, (_, i) => `<code>${codigos[+i]}</code>`);
  }
  function render(md) {
    const lineas = String(md || "").replace(/\r/g, "").split("\n");
    let html = "", lista = null, i = 0;
    const cerrarLista = () => { if (lista) { html += `</${lista}>`; lista = null; } };
    while (i < lineas.length) {
      const l = lineas[i];
      if (/^```/.test(l)) {
        cerrarLista();
        const buf = [];
        i++;
        while (i < lineas.length && !/^```/.test(lineas[i])) buf.push(lineas[i++]);
        html += `<pre><code>${esc(buf.join("\n"))}</code></pre>`;
        i++;
        continue;
      }
      if (/^\s*\|.*\|\s*$/.test(l) && i + 1 < lineas.length && /^\s*\|[\s:|-]+\|\s*$/.test(lineas[i + 1])) {
        cerrarLista();
        const celdas = (s) => s.trim().replace(/^\||\|$/g, "").split("|").map((c) => inline(c.trim()));
        html += "<table><thead><tr>" + celdas(l).map((c) => `<th>${c}</th>`).join("") + "</tr></thead><tbody>";
        i += 2;
        while (i < lineas.length && /^\s*\|.*\|\s*$/.test(lineas[i])) {
          html += "<tr>" + celdas(lineas[i]).map((c) => `<td>${c}</td>`).join("") + "</tr>";
          i++;
        }
        html += "</tbody></table>";
        continue;
      }
      let m;
      if ((m = l.match(/^(#{1,6})\s+(.*)$/))) { cerrarLista(); const n = Math.min(m[1].length, 3); html += `<h${n}>${inline(m[2])}</h${n}>`; }
      else if ((m = l.match(/^\s*[-*•]\s+(.*)$/))) { if (lista !== "ul") { cerrarLista(); html += "<ul>"; lista = "ul"; } html += `<li>${inline(m[1])}</li>`; }
      else if ((m = l.match(/^\s*\d+[.)]\s+(.*)$/))) { if (lista !== "ol") { cerrarLista(); html += "<ol>"; lista = "ol"; } html += `<li>${inline(m[1])}</li>`; }
      else if (/^\s*(---|\*\*\*)\s*$/.test(l)) { cerrarLista(); html += "<hr>"; }
      else if (!l.trim()) { cerrarLista(); }
      else { cerrarLista(); html += `<p>${inline(l)}</p>`; }
      i++;
    }
    cerrarLista();
    return html;
  }
  window.MD = { render, esc };
})();
