/* Achados do Leão ao vivo: o navegador lê a planilha do Google na hora (sem esperar o robô).
   O robô continua guardando as fotos e conferindo os links; se a planilha não abrir, usa a cópia salva (achados.json). */
(function () {
  var PLANILHA = "https://docs.google.com/spreadsheets/d/1WJDcOkxPVGYNHG-WMzjbSBiU5DnQE1iLcCIQ-1OZTl8/export?format=csv";
  var NAO = /^(n[aã]o|n|0|false|inativo|off)$/i;
  function csv(t) {
    var linhas = [], lin = [], campo = "", aspas = false;
    for (var i = 0; i < t.length; i++) {
      var c = t[i];
      if (aspas) { if (c === '"') { if (t[i + 1] === '"') { campo += '"'; i++; } else aspas = false; } else campo += c; }
      else if (c === '"') aspas = true;
      else if (c === ",") { lin.push(campo); campo = ""; }
      else if (c === "\n" || c === "\r") { if (c === "\r" && t[i + 1] === "\n") i++; lin.push(campo); linhas.push(lin); lin = []; campo = ""; }
      else campo += c;
    }
    if (campo || lin.length) { lin.push(campo); linhas.push(lin); }
    return linhas;
  }
  function loja(l) {
    l = l.toLowerCase();
    if (/shopee|shp\.ee/.test(l)) return "Shopee";
    if (/mercadolivre|mercadolibre|meli\.la|mlb/.test(l)) return "Mercado Livre";
    var h = ""; try { h = new URL(l).hostname.replace(/^www\./, ""); } catch (e) {}
    var k = { "fullphone.com.br": "Fullphone", "amazon.com.br": "Amazon", "magazineluiza.com.br": "Magalu", "magalu.com": "Magalu", "netshoes.com.br": "Netshoes", "centauro.com.br": "Centauro" };
    if (k[h]) return k[h];
    h = h.split(".")[0];
    return h ? h.charAt(0).toUpperCase() + h.slice(1) : "Loja parceira";
  }
  function preco(p) {
    p = (p || "").replace("R$", "").trim();
    if (!p) return "";
    var v = p.indexOf(",") > -1 ? parseFloat(p.replace(/\./g, "").replace(",", ".")) : parseFloat(p);
    return isNaN(v) ? p : v.toLocaleString("pt-BR", { style: "currency", currency: "BRL" }).replace(/ /g, " ");
  }
  // Cupom de 10% da Fullphone (vale só para produtos elegíveis). Vazio = não mostra nada.
  var CUPOM_FULLPHONE = "colecionadorecv";
  window.seloCupom = function (i) {
    if (!CUPOM_FULLPHONE || !i || i.loja !== "Fullphone") return "";
    var c = String(CUPOM_FULLPHONE).replace(/[&<>"']/g, "");
    return '<span class="cpm">Cupom <b>' + c + '</b>: 10% em produtos elegíveis</span>';
  };
  function cap(t) { t = (t || "").trim().toLowerCase(); return t ? t.charAt(0).toUpperCase() + t.slice(1) : ""; }
  window.carregarAchados = function () {
    var base = { itens: [], fora: [] };
    return fetch("/achados.json", { cache: "no-store" }).then(function (r) { return r.ok ? r.json() : base; }).catch(function () { return base; })
      .then(function (b) {
        base = b || base;
        var porLink = {}; (base.itens || []).forEach(function (i) { porLink[i.link] = i; });
        var fora = {}; (base.fora || []).forEach(function (l) { fora[l] = 1; });
        return fetch(PLANILHA, { cache: "no-store" }).then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (t) {
          var rows = csv(t), cab = (rows.shift() || []).map(function (h) { return h.trim().toLowerCase(); });
          var ix = function (n) { return cab.indexOf(n); }, out = [], visto = {};
          rows.forEach(function (row) {
            var g = function (n) { return ((row[ix(n)] || "") + "").trim(); };
            var link = g("link"), nome = g("nome");
            if (!/^https?:/.test(link) || !nome || NAO.test(g("ativo")) || visto[link] || fora[link]) return;
            visto[link] = 1;
            var b = porLink[link];
            out.push({ id: b ? b.id : link, link: link, nome: nome.slice(0, 120), preco: preco(g("preco")) || (b && b.preco) || "",
                       foto: (b && b.foto) || g("foto"), loja: loja(link), categoria: cap(g("categoria")) });
          });
          return out.length ? out : (base.itens || []);
        }).catch(function () { return base.itens || []; });
      });
  };
})();
