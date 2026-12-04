/* Aurora — Mapa de calor: SINAN e SIPIA-CT lado a lado (UF) + matrizes UF × ano. */
(function () {
  "use strict";

  const GEOJSON_URL =
    "https://cdn.jsdelivr.net/gh/codeforgermany/click_that_hood@main/public/data/brazil-states.geojson";
  const NOME_SIGLA = {
    "Acre": "AC", "Alagoas": "AL", "Amapá": "AP", "Amazonas": "AM", "Bahia": "BA",
    "Ceará": "CE", "Distrito Federal": "DF", "Espírito Santo": "ES", "Goiás": "GO",
    "Maranhão": "MA", "Mato Grosso": "MT", "Mato Grosso do Sul": "MS",
    "Minas Gerais": "MG", "Pará": "PA", "Paraíba": "PB", "Paraná": "PR",
    "Pernambuco": "PE", "Piauí": "PI", "Rio de Janeiro": "RJ",
    "Rio Grande do Norte": "RN", "Rio Grande do Sul": "RS", "Rondônia": "RO",
    "Roraima": "RR", "Santa Catarina": "SC", "São Paulo": "SP", "Sergipe": "SE",
    "Tocantins": "TO"
  };
  const SIGLA_NOME = Object.fromEntries(Object.entries(NOME_SIGLA).map(([n, s]) => [s, n]));
  const UFS = Object.keys(SIGLA_NOME).sort();

  // Rampa "calor" (amarelo claro → vermelho escuro), 7 classes por quantil.
  const RAMP = ["#fff7d6", "#fee391", "#fec44f", "#fe9929", "#ec7014", "#cc4c02", "#8c2d04"];
  const SEM = "#e5e7eb";

  const fmt = n => Math.round(n || 0).toLocaleString("pt-BR");
  const fmtPct = v => (v || 0).toLocaleString("pt-BR", { minimumFractionDigits: 1, maximumFractionDigits: 1 }) + "%";

  let dados = null, geo = null;
  const mapas = {};

  function rotuloAno(fonte, ano) {
    const s = dados && dados.sipia;
    if (fonte === "sipia" && s && String(ano) === String(s.ano_acumulado)) return s.rotulo_acumulado;
    return String(ano);
  }

  /** Totais por UF para o ano escolhido ("" = todos). */
  function totaisPorUf(fonte, ano) {
    const linhas = (dados[fonte] && dados[fonte].linhas) || {};
    const out = {};
    for (const uf of UFS) {
      const l = linhas[uf] || {};
      out[uf] = ano ? (l[ano] || 0) : Object.values(l).reduce((a, b) => a + b, 0);
    }
    return out;
  }

  function quebras(vals) {
    const nz = vals.filter(v => v > 0).sort((a, b) => a - b);
    if (!nz.length) return [];
    const br = [];
    for (let i = 1; i < RAMP.length; i++) {
      const v = nz[Math.min(nz.length - 1, Math.floor((i / RAMP.length) * nz.length))];
      if (!br.length || v > br[br.length - 1]) br.push(v);
    }
    return br;
  }
  function cor(v, br) {
    if (!v) return SEM;
    let i = 0;
    while (i < br.length && v > br[i]) i++;
    return RAMP[Math.min(i, RAMP.length - 1)];
  }

  function criarMapa(id, fonte) {
    const map = L.map(id, { scrollWheelZoom: false, zoomSnap: 0.25 }).setView([-14.6, -53.0], 4);
    L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
      maxZoom: 10, attribution: "© OpenStreetMap"
    }).addTo(map);
    const info = L.control({ position: "topright" });
    info.onAdd = function () { this._div = L.DomUtil.create("div", "map-info"); this.update(); return this._div; };
    info.update = function (html) {
      this._div.innerHTML = html || "<h6>Brasil</h6><div class='small text-muted'>Passe o mouse sobre um estado.</div>";
    };
    info.addTo(map);
    mapas[fonte] = { map, info, layer: null, legend: null };
  }

  function desenhar(fonte, ano, metrica) {
    const m = mapas[fonte];
    const st = document.getElementById(fonte === "sinan" ? "st-sinan" : "st-sipia");
    const box = document.getElementById(fonte === "sinan" ? "map-sinan" : "map-sipia");
    const unid = fonte === "sinan" ? "notificações" : "registros";
    box.querySelectorAll(".calor-vazio").forEach(e => e.remove());

    const d = dados[fonte] || {};
    if (d.disponivel === false) {
      const v = document.createElement("div");
      v.className = "calor-vazio";
      v.textContent = d.mensagem || "Fonte indisponível.";
      box.appendChild(v);
      st.textContent = "";
      return;
    }
    const tot = totaisPorUf(fonte, ano);
    const grand = Object.values(tot).reduce((a, b) => a + b, 0);
    const valor = uf => metrica === "pct" ? (grand ? 100 * tot[uf] / grand : 0) : tot[uf];
    const br = quebras(UFS.map(valor));

    if (m.layer) m.map.removeLayer(m.layer);
    m.layer = L.geoJSON(geo, {
      style: f => {
        const uf = NOME_SIGLA[f.properties.name];
        return { fillColor: cor(valor(uf), br), weight: 1, color: "#334155", opacity: .7, fillOpacity: tot[uf] ? .88 : .5 };
      },
      onEachFeature: (f, layer) => {
        const uf = NOME_SIGLA[f.properties.name];
        const html = `<h6>${f.properties.name} (${uf})</h6>` +
          `<div class="v">${fmt(tot[uf])} ${unid}</div>` +
          `<div class="small text-muted">${fmtPct(grand ? 100 * tot[uf] / grand : 0)} do total nacional</div>`;
        layer.bindTooltip(html, { sticky: true });
        layer.on({
          mouseover: e => { e.target.setStyle({ weight: 2.5, color: "#0f172a" }); m.info.update(html); destacar(uf); },
          mouseout: e => { m.layer.resetStyle(e.target); m.info.update(); destacar(null); }
        });
      }
    }).addTo(m.map);

    if (m.legend) m.map.removeControl(m.legend);
    m.legend = L.control({ position: "bottomright" });
    m.legend.onAdd = function () {
      const div = L.DomUtil.create("div", "map-legend");
      const f = metrica === "pct" ? fmtPct : fmt;
      const itens = [`<i style="background:${SEM}"></i>Sem dados`];
      let ant = 0;
      br.forEach((b, i) => { itens.push(`<i style="background:${RAMP[i]}"></i>${i ? f(ant) + "–" : "até "}${f(b)}`); ant = b; });
      if (br.length) itens.push(`<i style="background:${RAMP[Math.min(br.length, RAMP.length - 1)]}"></i>acima de ${f(ant)}`);
      div.innerHTML = `<strong>${metrica === "pct" ? "% do total" : unid}</strong><br>` + itens.join("<br>");
      return div;
    };
    m.legend.addTo(m.map);

    if (!grand) {
      const v = document.createElement("div");
      v.className = "calor-vazio";
      v.textContent = `Sem ${unid} desta fonte para ${ano ? rotuloAno(fonte, ano) : "o período"}.`;
      box.appendChild(v);
    }
    const top = UFS.filter(u => tot[u]).sort((a, b) => tot[b] - tot[a]).slice(0, 3)
      .map(u => `${u} ${fmtPct(100 * tot[u] / grand)}`).join(", ");
    st.textContent = grand
      ? `${fmt(grand)} ${unid} em ${ano ? rotuloAno(fonte, ano) : "todos os anos"}. Maiores participações: ${top}.`
      : "";
  }

  function grade(fonte, anoSel) {
    const el = document.getElementById(fonte === "sinan" ? "grid-sinan" : "grid-sipia");
    const d = dados[fonte] || {};
    if (d.disponivel === false || !(d.anos || []).length) {
      el.innerHTML = `<p class="calor-nota p-3 mb-0">${d.mensagem || "Sem dados."}</p>`;
      return;
    }
    const anos = d.anos;
    const vals = [];
    UFS.forEach(u => anos.forEach(a => { const v = (d.linhas[u] || {})[a]; if (v) vals.push(v); }));
    // Escala logarítmica: SP/PR não apagam os estados menores.
    const lmin = Math.log10(Math.min(...vals, Infinity) || 1);
    const lmax = Math.log10(Math.max(...vals, 1));
    const corCel = v => {
      if (!v) return { bg: "#f3f4f6", fg: "#9ca3af" };
      const t = lmax > lmin ? (Math.log10(v) - lmin) / (lmax - lmin) : 1;
      const i = Math.min(RAMP.length - 1, Math.floor(t * RAMP.length));
      return { bg: RAMP[i], fg: i >= 4 ? "#fff" : "#1f2937" };
    };
    const linhas = UFS;
    let h = '<table class="calor-grid"><thead><tr><th class="uf" scope="col">UF</th>';
    anos.forEach(a => { h += `<th scope="col" class="${String(a) === anoSel ? "sel" : ""}">${rotuloAno(fonte, a)}</th>`; });
    h += "</tr></thead><tbody>";
    linhas.forEach(u => {
      h += `<tr data-uf="${u}"><td class="uf" title="${SIGLA_NOME[u]}">${u}</td>`;
      anos.forEach(a => {
        const v = (d.linhas[u] || {})[a] || 0;
        const c = corCel(v);
        h += `<td class="c${String(a) === anoSel ? " sel" : ""}" style="background:${c.bg};color:${c.fg}" ` +
             `title="${SIGLA_NOME[u]}, ${rotuloAno(fonte, a)}: ${fmt(v)}">${v ? fmt(v) : "—"}</td>`;
      });
      h += "</tr>";
    });
    el.innerHTML = h + "</tbody></table>";
  }

  function destacar(uf) {
    document.querySelectorAll("table.calor-grid tr[data-uf]").forEach(tr => {
      tr.style.opacity = uf && tr.dataset.uf !== uf ? ".45" : "";
    });
  }

  function atualizar() {
    const ano = document.getElementById("c_ano").value;
    const metrica = document.getElementById("c_metrica").value;
    desenhar("sinan", ano, metrica);
    desenhar("sipia", ano, metrica);
    grade("sinan", ano);
    grade("sipia", ano);
    const temS = (dados.sinan.anos || []).includes(ano), temC = (dados.sipia.anos || []).includes(ano);
    document.getElementById("c_periodo").textContent = !ano
      ? `SINAN: ${dados.periodo_sinan.replace("Período: ", "")}. SIPIA-CT: todos os períodos carregados.`
      : (!temS || !temC) ? `Só ${temS ? "o SINAN" : "o SIPIA-CT"} tem dados de ${ano}.` : "";
  }

  async function init() {
    if (typeof L === "undefined") {
      document.getElementById("st-sinan").textContent = "O mapa não carregou (Leaflet).";
      return;
    }
    try {
      [dados, geo] = await Promise.all([
        fetch(window.MAPA_CALOR.dataUrl, { headers: { Accept: "application/json" } }).then(r => r.json()),
        fetch(GEOJSON_URL).then(r => r.json())
      ]);
    } catch (e) {
      document.getElementById("st-sinan").textContent = "Erro ao carregar: " + e.message;
      document.getElementById("st-sipia").textContent = "";
      return;
    }
    const anos = Array.from(new Set([...(dados.sinan.anos || []), ...(dados.sipia.anos || [])])).sort();
    const sel = document.getElementById("c_ano");
    sel.innerHTML = '<option value="">Todos os anos</option>' + anos.map(a => {
      const r = String(a) === String(dados.sipia.ano_acumulado) && !(dados.sinan.anos || []).includes(a)
        ? dados.sipia.rotulo_acumulado + " — só SIPIA-CT" : a;
      return `<option value="${a}">${r}</option>`;
    }).join("");
    criarMapa("map-sinan", "sinan");
    criarMapa("map-sipia", "sipia");
    atualizar();
    const b = L.geoJSON(geo).getBounds();
    Object.values(mapas).forEach(m => m.map.fitBounds(b, { padding: [6, 6] }));
    sel.addEventListener("change", atualizar);
    document.getElementById("c_metrica").addEventListener("change", atualizar);
  }

  if (document.readyState === "loading") document.addEventListener("DOMContentLoaded", init);
  else init();
})();
