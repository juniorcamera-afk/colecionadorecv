"""Monta as páginas de Notícias / Minha coleção do site (lista com filtros por data e página de leitura).
Visual escuro, no mesmo padrão da página principal. Usado pelo noticias.py."""
import html
import json
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

DOCS = Path(__file__).resolve().parent.parent / "docs"
SITE = "https://colecionador1899.com.br"
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]
DIAS = ["segunda", "terça", "quarta", "quinta", "sexta", "sábado", "domingo"]
JUNK = re.compile(r"foto:|📸|📱|cupom|fullphone|https?://|cr[eé]dito", re.I)

ICO_CORACAO = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 21s-7.5-4.6-9.6-9.3C.9 8.3 3 4.5 6.7 4.5c2.1 0 '
               '3.6 1.2 5.3 3.1 1.7-1.9 3.2-3.1 5.3-3.1 3.7 0 5.8 3.8 4.3 7.2C19.5 16.4 12 21 12 21z"/></svg>')
ICO_ZAP = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 2a10 10 0 0 0-8.6 15.1L2 22l5-1.3A10 10 0 1 0 12 2zm0 '
           '18.2c-1.5 0-3-.4-4.3-1.2l-.3-.2-3 .8.8-2.9-.2-.3A8.2 8.2 0 1 1 12 20.2zm4.5-6.1c-.2-.1-1.5-.7-1.7-.8-.2-.1-.4-.1-.6.1l-.8 '
           '1c-.1.2-.3.2-.5.1-.7-.3-1.4-.7-2-1.3-.6-.5-1-1.2-1.3-1.8-.1-.2 0-.4.1-.5l.4-.5.3-.4v-.5l-.8-1.9c-.2-.5-.4-.4-.6-.4h-.5c-.2 '
           '0-.5.1-.7.3-.6.6-.9 1.4-.9 2.2.1 1 .5 1.9 1.1 2.7 1.1 1.6 2.5 2.9 4.2 3.7.5.2.9.4 1.4.5.6.2 1.1.1 1.6.1.5-.1 1.5-.6 '
           '1.7-1.2.2-.5.2-1 .1-1.2l-.5-.2z"/></svg>')
ICO_SHARE = ('<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M18 16a3 3 0 0 0-2.4 1.2l-6.8-3.4a3 3 0 0 0 0-1.6l6.8-3.4A3 '
             '3 0 1 0 15 7l-6.8 3.4a3 3 0 1 0 0 3.2L15 17a3 3 0 1 0 3-1z"/></svg>')
ICO_IG = ('<svg viewBox="0 0 24 24" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="2"><rect x="3" y="3" '
          'width="18" height="18" rx="5"/><circle cx="12" cy="12" r="4"/><circle cx="17.5" cy="6.5" r="1" fill="currentColor"/></svg>')


def esc(t):
    return html.escape(t or "", quote=True)


def data_br(iso):
    try:
        y, m, d = iso.split("-")
        return f"{int(d)} de {MESES[int(m) - 1]} de {y}"
    except Exception:
        return ""


def dia_br(iso):
    try:
        d = datetime.strptime(iso, "%Y-%m-%d")
        return f"{DIAS[d.weekday()].capitalize()}, {d.day} de {MESES[d.month - 1]}"
    except Exception:
        return ""


def link_zap(it):
    return "https://wa.me/?text=" + quote(f"{it['titulo']}\n\nLeia no Colecionador 1899: {SITE}{it['url']}")


def versao_css():
    import hashlib
    try:
        return hashlib.md5((DOCS / "noticias.css").read_bytes()).hexdigest()[:8]
    except OSError:
        return "1"


def topo(secao, titulo, desc, canon, og, tipo="website", extra=""):
    ativo = lambda s: ' aria-current="page"' if s == secao else ""
    return f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<!-- Google tag -->
<script async src="https://www.googletagmanager.com/gtag/js?id=GTM-PNQKLF9S"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
</script>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">
<title>{esc(titulo)} · Colecionador 1899</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canon}">
<meta name="theme-color" content="#0b0b0b">
<link rel="icon" href="/img/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/img/icone-180.png">
<meta property="og:type" content="{tipo}">
<meta property="og:site_name" content="Colecionador 1899">
<meta property="og:locale" content="pt_BR">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{og}">
<meta property="og:image:secure_url" content="{og}">{'<meta property="og:image:type" content="image/jpeg">' if og.endswith(".jpg") else ""}
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/noticias.css?v={versao_css()}">
{extra}</head>
<body>
<nav class="topo"><div class="strip">
<a class="logo" href="/" aria-label="Colecionador 1899, início"><span class="ass"><b>COLECIONADOR</b><i>1899</i><small>camisas • história • memória</small></span></a>
<a class="cta prim" href="/#vitrine">Ver camisas</a>
<div class="menu"><a class="mc" href="/">Camisas</a><a href="/noticias/"{ativo("noticias")}>Notícias</a><a href="/colecao/"{ativo("colecao")}>Coleção</a><a href="/memorial/"{ativo("memorial")}>Memorial 1899</a><a class="hot" href="/achados/"{ativo("achados")}>Achados</a><a class="dv" href="/#duvidas">Dúvidas</a></div>
<div class="acoes"><a class="igb" href="https://www.instagram.com/colecionador_1899/" target="_blank" rel="noopener" aria-label="Instagram">{ICO_IG}</a></div>
</div></nav>
'''


RODAPE = '''<footer class="rod"><div class="w"><span class="ass mini"><b>COLECIONADOR</b><i>1899</i></span>
<p><a href="/">Camisas</a> · <a href="/noticias/">Notícias</a> · <a href="/achados/">Achados</a> · <a href="/memorial/">Memorial 1899</a> · <a href="/#duvidas">Dúvidas</a> · <a href="/termos.html">Termos e privacidade</a> · <a href="https://www.instagram.com/colecionador_1899/" target="_blank" rel="noopener">@colecionador_1899</a></p></div></footer>
</body></html>
'''

JS_CURTIR = r"""<script>
(function(){var K="c1899_curtidas",S;try{S=JSON.parse(localStorage.getItem(K)||"[]")}catch(e){S=[]}
function g(){try{localStorage.setItem(K,JSON.stringify(S))}catch(e){}}
window.c1899={tem:function(i){return S.indexOf(i)>-1},alt:function(i){var p=S.indexOf(i);p>-1?S.splice(p,1):S.push(i);g();return p<0}};
function marca(x,on){x.setAttribute("aria-pressed",on?"true":"false");var t=x.querySelector("span");if(t)t.textContent=on?"Curtiu":"Curtir"}
document.addEventListener("click",function(e){var b=e.target.closest(".lk");if(!b)return;e.preventDefault();var id=b.closest("[data-id]").dataset.id,on=c1899.alt(id);
document.querySelectorAll('[data-id="'+id+'"] .lk').forEach(function(x){marca(x,on);x.classList.remove("pop");void x.offsetWidth;if(on)x.classList.add("pop")});
document.dispatchEvent(new Event("curtidas"))});
document.querySelectorAll("[data-id] .lk").forEach(function(x){marca(x,c1899.tem(x.closest("[data-id]").dataset.id))})})();
</script>"""


def achados_bloco(n, semente, titulo="Achados do Leão", sub="Produtos rubro-negros em lojas parceiras"):
    """Bloco com n produtos dos Achados (escolha varia por página, mas é fixa pra mesma página)."""
    import hashlib
    try:
        itens = json.loads((DOCS / "achados.json").read_text(encoding="utf-8")).get("itens") or []
    except (OSError, ValueError):
        return ""
    if not itens:
        return ""
    import unicodedata

    def nrm(t):
        return "".join(c for c in unicodedata.normalize("NFD", t or "") if unicodedata.category(c) != "Mn").lower()
    do_leao = re.compile(r"vitoria|leao|rubro.?negr|ecv\b")
    fora = re.compile(r"libertadores|trofeu|medalha|campeonato brasileiro|copa do mundo")
    top = re.compile(r"caneca|copo|garrafa|squeeze|toalha|bone|chaveiro|almofada|manta|chinelo|meia|bandeira|cachecol|quadro|kit")
    itens = [i for i in itens if do_leao.search(nrm(i["nome"])) and not fora.search(nrm(i["nome"]))]
    itens = sorted(itens, key=lambda i: (not top.search(nrm(i["nome"])), hashlib.md5((semente + i["id"]).encode()).hexdigest()))
    vistos, escolha = set(), []
    for i in itens:  # um de cada tipo primeiro
        t = (top.search(nrm(i["nome"])) or [None])[0] if top.search(nrm(i["nome"])) else "outro"
        if t not in vistos:
            vistos.add(t); escolha.append(i)
    escolha += [i for i in itens if i not in escolha]
    itens = escolha[:n]
    cards = ""
    for i in itens:
        src = i["foto"] if i["foto"].startswith("http") else "/" + i["foto"]
        cls = "sh" if i["loja"] == "Shopee" else ("ml" if i["loja"] == "Mercado Livre" else "")
        botao = {"Shopee": "Ver na Shopee", "Mercado Livre": "Ver no Mercado Livre"}.get(i["loja"], "Ver na " + i["loja"])
        img = f'<img src="{esc(src)}" alt="" loading="lazy" referrerpolicy="no-referrer">' if i["foto"] else ""
        preco = f'<b class="ap">{esc(i["preco"])}</b>' if i.get("preco") else ""
        cards += (f'<article class="ac2"><a href="{esc(i["link"])}" target="_blank" rel="sponsored noopener">'
                  f'<div class="ai"><span class="ph">1899</span>{img}<span class="pc">Parceiro</span></div>'
                  f'<div class="at"><small class="lj {cls}">{esc(i["loja"])}</small><h3>{esc(i["nome"])}</h3>'
                  f'{preco}<span class="vb {cls}">{botao}</span></div></a></article>')
    return (f'<section class="achb"><div class="achh"><div><p class="kick"><i></i>{esc(sub)}</p><h2>{esc(titulo)}</h2></div>'
            f'<a class="vtodos" href="/achados/">Ver todos os achados</a></div><div class="ag">{cards}</div></section>')


def card(it, destaque=False, cfg=None):
    cfg = cfg or {}
    img = (f'<img src="/{esc(it["foto"])}" alt="" loading="{"eager" if destaque else "lazy"}" decoding="async">'
           if it.get("foto") else "")
    tag = f'<span class="tg">{cfg.get("tag", "Última notícia")}</span>' if destaque else ""
    play = '<span class="pl" aria-label="Vídeo"></span>' if it.get("tipo") == "video" else ""
    return (f'<article class="nc{" dq" if destaque else ""}" data-id="{esc(it["id"])}" data-dia="{esc(it["data"])}">'
            f'<a class="nl" href="{esc(it["url"])}"><div class="ni"><span class="ph">1899</span>{img}{play}</div>'
            f'<div class="nt">{tag}<time datetime="{esc(it["data"])}">{data_br(it["data"])}</time><h3>{esc(it["titulo"])}</h3>'
            f'<p>{esc(it.get("resumo", ""))}</p><span class="lr">{cfg.get("ler", "Ler notícia")}</span></div></a>'
            f'<div class="na"><button class="ac lk" type="button" aria-pressed="false" aria-label="Curtir">{ICO_CORACAO}</button>'
            f'<a class="ac zp" href="{esc(link_zap(it))}" target="_blank" rel="noopener" aria-label="Enviar no WhatsApp">{ICO_ZAP}</a></div>'
            f'</article>')


JS_SETAS = r"""<script>
(function(){document.querySelectorAll(".chs").forEach(function(c){if(c.parentNode.classList.contains("chw"))return;
var w=document.createElement("div");w.className="chw";c.parentNode.insertBefore(w,c);w.appendChild(c);
w.insertAdjacentHTML("beforeend",'<button class="seta e" type="button" aria-label="Ver filtros anteriores">‹</button><button class="seta d" type="button" aria-label="Ver mais filtros">›</button>');
function at(){w.classList.toggle("fe",c.scrollLeft>4);w.classList.toggle("fd",c.scrollLeft+c.clientWidth<c.scrollWidth-4)}
w.querySelector(".e").onclick=function(){c.scrollBy({left:-c.clientWidth*.7})};w.querySelector(".d").onclick=function(){c.scrollBy({left:c.clientWidth*.7})};
c.addEventListener("scroll",at,{passive:true});addEventListener("resize",at);new MutationObserver(at).observe(c,{childList:true});at();setTimeout(at,300)})})();
</script>"""


JS_LISTA = r"""<script>
(function(){var H=new Date(),off=H.getTimezoneOffset()*6e4;function iso(ms){return new Date(ms).toISOString().slice(0,10)}
var hoje=iso(H-off),ont=iso(H-off-864e5),lim=iso(H-off-6*864e5);
document.querySelectorAll("[data-rel]").forEach(function(s){var d=s.dataset.rel;if(d===hoje)s.textContent="Hoje";else if(d===ont)s.textContent="Ontem"});
var F="todas",vz=document.querySelector(".vz"),hero=document.querySelector(".nhero");
function ap(){var n=0;document.querySelectorAll(".dg .nc").forEach(function(c){var d=c.dataset.dia;
var v=F==="todas"||(F==="7"&&d>=lim)||(F==="curtidas"&&c1899.tem(c.dataset.id))||F===d;c.hidden=!v;if(v)n++});
document.querySelectorAll(".dg").forEach(function(g){g.hidden=!g.querySelector(".nc:not([hidden])")});vz.hidden=n>0;
document.querySelector(".cont b").textContent=n;var ct=document.querySelector(".cont");ct.querySelector("small").textContent=n===1?ct.dataset.um:ct.dataset.varios}
document.querySelectorAll(".ch").forEach(function(b){b.addEventListener("click",function(){F=b.dataset.f;
document.querySelectorAll(".ch").forEach(function(x){x.classList.toggle("on",x===b);x.setAttribute("aria-pressed",x===b?"true":"false")});ap();
var y=document.querySelector(".fbar").getBoundingClientRect().top+scrollY-70;if(scrollY>y)scrollTo({top:y,behavior:"smooth"})})});
document.addEventListener("curtidas",function(){if(F==="curtidas")ap()});ap()})();
</script>"""


def pagina_lista(secao, itens, cfg):
    s = topo(secao, cfg["nome"], cfg["sub"], f"{SITE}/{secao}/", f"{SITE}/img/og.jpg")
    if not itens:
        s += (f'<main class="nw"><section class="nhero"><div class="w"><p class="kick"><i></i>Leão da Barra</p>'
              f'<h1>{cfg["nome"]}<em>.</em></h1><p class="ns">Em breve, novidades por aqui.</p></div></section></main>\n' + RODAPE)
    else:
        dias = []
        for i in itens:
            if i["data"] not in dias:
                dias.append(i["data"])
        chips = "".join(f'<button class="ch dt" type="button" aria-pressed="false" data-f="{d}"><b>{int(d[8:])}</b>'
                        f'<small>{MESES[int(d[5:7]) - 1][:3]}</small></button>' for d in dias)
        grupos = ""
        for d in dias:
            do_dia = [i for i in itens if i["data"] == d]
            grupos += (f'<section class="dg"><h2 class="dh"><span data-rel="{d}">{dia_br(d)}</span><small>{len(do_dia)} '
                       f'{cfg["um"] if len(do_dia) == 1 else cfg["varios"]}</small></h2><div class="ng">'
                       + "".join(card(i, cfg=cfg) for i in do_dia) + "</div></section>")
        s += f'''<main class="nw">
<section class="nhero"><div class="w"><div class="hcol">
<p class="kick"><i></i>Leão da Barra · {esc(cfg["nome"])}</p>
<h1>{esc(cfg["nome"])}<em>.</em></h1><p class="ns">{esc(cfg["sub"])}</p>
<p class="cont" data-um="{cfg["um"]}" data-varios="{cfg["varios"]}"><b>{len(itens)}</b> <small>{cfg["varios"]}</small></p></div>
{card(itens[0], destaque=True, cfg=cfg)}
</div><span class="marca" aria-hidden="true">1899</span></section>
<div class="fbar"><div class="w"><div class="chs" role="group" aria-label="Filtrar por data">
<button class="ch on" type="button" aria-pressed="true" data-f="todas"><b>Todas</b><small>{len(itens)}</small></button>
<button class="ch" type="button" aria-pressed="false" data-f="7"><b>7 dias</b><small>semana</small></button>
<button class="ch ck" type="button" aria-pressed="false" data-f="curtidas"><b>{ICO_CORACAO}</b><small>curtidas</small></button>
<span class="sep" aria-hidden="true"></span>{chips}</div></div></div>
<div class="lst"><div class="w"><p class="vz" hidden>Nada por aqui ainda. Toque no coração do que você curtir e fica guardado aqui.</p>
{grupos}</div></div></main>
{JS_CURTIR}
{JS_LISTA}
{JS_SETAS}
''' + RODAPE
    d = DOCS / secao
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(s, encoding="utf-8")


JS_LEITURA = r"""<script>
(function(){var b=document.querySelector(".lp i"),a=document.querySelector(".art2");function p(){var r=a.getBoundingClientRect(),t=Math.min(1,Math.max(0,-r.top/Math.max(1,r.height-innerHeight)));b.style.transform="scaleX("+t+")"}
addEventListener("scroll",p,{passive:true});p();
document.getElementById("cp").addEventListener("click",async function(){var u=location.href,s=this.querySelector("span");
try{if(navigator.share){await navigator.share({title:this.dataset.t,url:u})}else{await navigator.clipboard.writeText(u);s.textContent="Link copiado!";setTimeout(function(){s.textContent="Compartilhar"},2000)}}catch(e){}})})();
</script>"""


def pagina_item(secao, it, itens, cfg):
    canon = f"{SITE}{it['url']}"
    og = f"{SITE}/{it['foto']}" if it.get("foto") else f"{SITE}/img/og.jpg"
    desc = (it.get("resumo") or it["titulo"])[:160]
    ld = json.dumps({"@context": "https://schema.org", "@type": "NewsArticle" if secao == "noticias" else "Article", "headline": it["titulo"],
                     "datePublished": it["data"], "image": [og],
                     "author": {"@type": "Organization", "name": "Colecionador 1899"},
                     "publisher": {"@type": "Organization", "name": "Colecionador 1899"},
                     "mainEntityOfPage": canon}, ensure_ascii=False)
    s = topo(secao, it["titulo"], desc, canon, og, "article", f'<script type="application/ld+json">{ld}</script>\n')
    blocos = [b.strip() for b in it.get("texto", "").split("\n") if b.strip()]
    paras = "".join(f'<p{" class=\"jk\"" if JUNK.search(b) or b.strip().lower().startswith("siga @") else ""}>'
                    f'{esc(b).replace(chr(10), "<br>")}</p>' for b in blocos)
    minutos = max(1, round(len(re.findall(r"\w+", it.get("texto", ""))) / 200))
    img = (f'<figure class="rh"><img src="/{esc(it["foto"])}" alt="{esc(it["titulo"])}" decoding="async"></figure>'
           if it.get("foto") else "")
    if it.get("tipo") == "video" and it.get("link"):  # reel: toca aqui mesmo, pelo player oficial do Instagram
        capa = f'<img src="/{esc(it["foto"])}" alt="{esc(it["titulo"])}">' if it.get("foto") else ""
        img = (f'<figure class="rh rv"><blockquote class="instagram-media" data-instgrm-permalink="{esc(it["link"])}" '
               f'data-instgrm-version="14"><a href="{esc(it["link"])}" target="_blank" rel="noopener">{capa}'
               f'<span class="pl"></span></a></blockquote></figure>'
               '<script async src="https://www.instagram.com/embed.js"></script>')
    pos = next((n for n, i in enumerate(itens) if i["id"] == it["id"]), 0)
    prox = itens[pos + 1] if pos + 1 < len(itens) else None
    prox_html = (f'<a class="px" href="{esc(prox["url"])}"><small>{cfg["prox"]}</small><b>{esc(prox["titulo"])}</b>'
                 f'<span aria-hidden="true">→</span></a>' if prox else "")
    rel = [i for i in itens if i["id"] != it["id"]][:3]
    outras = (f'<section class="rel2"><h2>Veja também</h2><div class="ng">{"".join(card(i, cfg=cfg) for i in rel)}</div></section>'
              if rel else "")
    s += f'''<div class="lp" aria-hidden="true"><i></i></div>
<main class="nw rd" data-id="{esc(it["id"])}">
<header class="rtop"><div class="w estreito">
<a class="volta" href="/{secao}/">← {esc(cfg["todas"])}</a>
<p class="kick"><i></i><span><time datetime="{esc(it["data"])}">{data_br(it["data"])}</time>{f" · {minutos} min de leitura" if secao == "noticias" else (" · Reel" if it.get("tipo") == "video" else "")}</span></p>
<h1>{esc(it["titulo"])}</h1></div><span class="marca" aria-hidden="true">1899</span></header>
<article class="art2"><div class="w estreito">{img}<div class="corpo2">{paras}</div>
<a class="igl" href="{esc(it["link"])}" target="_blank" rel="noopener">{ICO_IG} {"Ver este reel" if it.get("tipo") == "video" else "Ver este post"} no Instagram</a>
{prox_html}</div></article>
<div class="w">{achados_bloco(3, it["id"], "Leve o Leão pra casa")}{outras}</div></main>
<nav class="dock" aria-label="Ações da notícia" data-id="{esc(it["id"])}">
<button class="db lk" type="button" aria-pressed="false">{ICO_CORACAO}<span>Curtir</span></button>
<a class="db zp" href="{esc(link_zap(it))}" target="_blank" rel="noopener">{ICO_ZAP}<span>WhatsApp</span></a>
<button class="db sh" id="cp" type="button" data-t="{esc(it["titulo"])}">{ICO_SHARE}<span>Compartilhar</span></button></nav>
{JS_CURTIR}
{JS_LEITURA}
''' + RODAPE.replace('class="rod"', 'class="rod com-dock"')
    (DOCS / secao).mkdir(parents=True, exist_ok=True)
    (DOCS / secao / f"{it['slug']}.html").write_text(s, encoding="utf-8")
