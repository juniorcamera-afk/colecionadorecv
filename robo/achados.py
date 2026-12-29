"""Achados do Leão: lê a planilha Google "Achados do Leão - site Colecionador 1899" e monta docs/achados/.
Colunas da planilha: link, nome, preco, foto, ativo, categoria.
- link: link do produto (Shopee ou Mercado Livre). Obrigatório.
- nome: nome do produto. Obrigatório.
- preco: ex. 129,90 (opcional).
- foto: link direto da imagem do produto (opcional; sem ela o robô tenta achar a foto na página do produto).
- ativo: "não" tira o produto do site sem apagar a linha (opcional; vazio = sim).
- categoria: ex. Camisas, Bonés, Canecas (opcional; vira filtro na página).
"""
import csv
import hashlib
import html
import io
import json
import re
import unicodedata
from datetime import datetime, timezone
from pathlib import Path

from urllib.parse import urlparse

import requests

import paginas_noticias as PG

SHEET_CSV = "https://docs.google.com/spreadsheets/d/1WJDcOkxPVGYNHG-WMzjbSBiU5DnQE1iLcCIQ-1OZTl8/export?format=csv"
DOCS = PG.DOCS
ARQ = DOCS / "achados.json"
ARQ_CHECAGEM = Path(__file__).resolve().parent / "achados_checagem.json"
SINAIS_FORA = re.compile(r"produto n[aã]o (encontrado|existe|est[aá] mais dispon)|p[aá]gina n[aã]o encontrada|"
                         r"an[uú]ncio (finalizado|pausado|n[aã]o existe)|product[- ]not[- ]found|esta p[aá]gina n[aã]o existe", re.I)


FORA = []
BLOQUEADOS = []  # links da planilha tirados de propósito (o site ao vivo também esconde)


VERSAO_CHECAGEM = 2  # subir este número zera as falhas antigas (a v1 escondia anúncios bons do Mercado Livre)


def e_mercadolivre(link):
    l = link.lower()
    return "meli.la" in l or "mercadolivre" in l or "mercadolibre" in l


def trecho_principal(html_txt):
    """Só o título e os metadados da página. O resto do HTML (menus, textos de ajuda e traduções embutidas)
    traz frases como "página não encontrada" mesmo em produto que está no ar, e isso escondia produto bom."""
    partes = re.findall(r"<title[^>]*>(.*?)</title>", html_txt[:300000], re.I | re.S)
    partes += re.findall(r'<meta[^>]+(?:property|name)=["\'](?:og:title|og:description|description)["\'][^>]+content=["\']([^"\']*)', html_txt[:300000], re.I)
    partes += re.findall(r"<h1[^>]*>(.*?)</h1>", html_txt[:300000], re.I | re.S)[:2]
    return " ".join(partes)


def checar_links(itens, por_rodada=15):
    """Abre cada link no máximo 1 vez por dia. Duas falhas seguidas (erro 404 ou "produto não encontrado"
    no título da página) escondem o produto; se voltar a abrir, ele reaparece. Bloqueio de robô (403/429) não conta.
    Mercado Livre não é conferido: o site deles mostra tela de segurança ao robô do GitHub e os links de
    afiliado (meli.la) são escolhidos a dedo na planilha; para tirar um, use a coluna "ativo"."""
    try:
        reg = json.loads(ARQ_CHECAGEM.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        reg = {}
    for k, v in list(reg.items()):
        if v.get("v") != VERSAO_CHECAGEM:
            reg[k] = {"falhas": 0, "v": VERSAO_CHECAGEM}
    hoje = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    for it in itens:
        if e_mercadolivre(it["link"]):
            reg[it["link"]] = {"falhas": 0, "v": VERSAO_CHECAGEM, "dia": hoje, "obs": "Mercado Livre não é conferido"}
    fila = [i for i in itens if reg.get(i["link"], {}).get("dia") != hoje][:por_rodada]
    for it in fila:
        r0 = reg.setdefault(it["link"], {"falhas": 0, "v": VERSAO_CHECAGEM})
        fora, motivo = None, ""
        try:
            r = requests.get(it["link"], headers=UA, timeout=20, allow_redirects=True)
            final = urlparse(r.url)
            if r.status_code in (404, 410):
                fora, motivo = True, f"HTTP {r.status_code}"
            elif r.status_code == 200:
                m = SINAIS_FORA.search(trecho_principal(r.text))
                volta_inicio = final.path in ("", "/") and "shopee" in final.netloc and "s.shopee" not in final.netloc
                fora = bool(m) or volta_inicio
                motivo = f'"{m.group(0)}" no título' if m else ("caiu na página inicial" if volta_inicio else "")
        except requests.RequestException:
            fora = None
        r0["dia"] = hoje
        if fora is True:
            r0["falhas"] = r0.get("falhas", 0) + 1
            print(f"   link fora do ar ({r0['falhas']}x, {motivo}): {it['nome'][:50]}")
        elif fora is False:
            r0["falhas"] = 0
    ativos = {i["link"] for i in itens}
    reg = {k: v for k, v in reg.items() if k in ativos}
    ARQ_CHECAGEM.write_text(json.dumps(reg, ensure_ascii=False, indent=1), encoding="utf-8")
    escondidos = [i for i in itens if reg.get(i["link"], {}).get("falhas", 0) >= 2]
    if escondidos:
        print(f"achados: {len(escondidos)} produtos fora do ar escondidos")
    global FORA
    FORA = [i["link"] for i in escondidos]
    return [i for i in itens if reg.get(i["link"], {}).get("falhas", 0) < 2]


PASTA_IMG = DOCS / "img" / "achados"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36"}
NAO = {"não", "nao", "n", "0", "false", "inativo", "off"}


def loja_de(link):
    l = link.lower()
    if "shopee" in l or "shp.ee" in l:
        return "Shopee"
    if "mercadolivre" in l or "mercadolibre" in l or "meli.la" in l or "mlb" in l:
        return "Mercado Livre"
    host = urlparse(link).netloc.lower().replace("www.", "")
    conhecidas = {"fullphone.com.br": "Fullphone", "amazon.com.br": "Amazon", "magazineluiza.com.br": "Magalu",
                  "magalu.com": "Magalu", "netshoes.com.br": "Netshoes", "centauro.com.br": "Centauro"}
    if host in conhecidas:
        return conhecidas[host]
    nome = host.split(".")[0] if host else ""
    return nome.capitalize() if nome else "Loja parceira"


def preco_br(p):
    p = (p or "").strip().replace("R$", "").strip()
    if not p:
        return ""
    try:
        v = float(p.replace(".", "").replace(",", ".")) if "," in p else float(p)
        return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    except ValueError:
        return p


def foto_da_pagina(link):
    try:
        r = requests.get(link, headers=UA, timeout=25, allow_redirects=True)
        m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', r.text) or \
            re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', r.text)
        foto = html.unescape(m.group(1)) if m else ""
        if foto and e_mercadolivre(link) and not re.search(r"mlstatic\.com/D_", foto):
            return ""  # tela de segurança do Mercado Livre: a imagem é o logo, não o produto
        if foto and re.search(r"shopee|shp\.ee", link, re.I) and not re.search(r"susercontent\.com/file/|/file/", foto):
            return ""  # página genérica da Shopee: a imagem é o logo da loja, não o produto
        return foto
    except requests.RequestException:
        return ""


def baixar_foto(url, chave):
    rel = f"img/achados/{chave}.jpg"
    dest = DOCS / rel
    if dest.exists() and dest.stat().st_size > 1000:
        return rel
    if not url:
        return ""
    try:
        r = requests.get(url, headers=UA, timeout=30)
        if r.status_code == 200 and len(r.content) > 1000 and r.headers.get("content-type", "image").startswith("image"):
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(r.content)
            return rel
    except requests.RequestException:
        pass
    return ""


def ler_planilha():
    r = requests.get(SHEET_CSV, timeout=40)
    if r.status_code != 200 or "<html" in r.text[:200].lower():
        raise RuntimeError(f"planilha não abriu (HTTP {r.status_code})")
    linhas = list(csv.DictReader(io.StringIO(r.content.decode("utf-8-sig"), newline="")))
    itens, vistos = [], set()
    for ln in linhas:
        ln = {(k or "").strip().lower(): (v or "").strip() for k, v in ln.items()}
        link, nome = ln.get("link", ""), ln.get("nome", "")
        if not link.startswith("http") or not nome or ln.get("ativo", "").lower() in NAO or link in vistos:
            continue
        vistos.add(link)
        chave = hashlib.md5(link.encode()).hexdigest()[:12]
        foto_planilha = ln.get("foto") or ""
        foto = baixar_foto(foto_planilha, chave) or baixar_foto(foto_da_pagina(link), chave)
        if not foto and foto_planilha.startswith("https://"):
            foto = foto_planilha  # não baixou: o site mostra a imagem direto da loja
        itens.append({"id": chave, "link": link, "nome": nome[:120], "preco": preco_br(ln.get("preco")),
                      "foto": foto, "loja": loja_de(link), "categoria": ln.get("categoria", "").strip().capitalize()})
    tirar_logos(itens)
    return tirar_bloqueados(itens)


def tirar_bloqueados(itens):
    """Tira os links que estão em links_bloqueados (robo/bloqueios.json) e camisas do Vitória SC de Portugal."""
    try:
        b = json.loads((Path(__file__).parent / "bloqueios.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        b = {}
    fora = {u.strip() for u in b.get("links_bloqueados", []) if u}
    ficam = []
    for it in itens:
        n = " " + re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", it["nome"].lower()).encode("ascii", "ignore").decode()) + " "
        if it["link"] in fora or " vitoria sc " in n or " sc vitoria " in n or " guimaraes " in n:
            print("achados: escondido:", it["nome"][:60])
            BLOQUEADOS.append(it["link"])
            continue
        ficam.append(it)
    return ficam


def tirar_logos(itens, minimo=3):
    """A mesma imagem em vários produtos diferentes é o logo da loja, não a foto do produto: apaga e deixa sem foto."""
    grupos = {}
    for it in itens:
        f = it["foto"]
        if f and not f.startswith("http") and (DOCS / f).exists():
            grupos.setdefault(hashlib.md5((DOCS / f).read_bytes()).hexdigest(), []).append(it)
    for grupo in grupos.values():
        if len(grupo) >= minimo:
            print(f"achados: mesma imagem em {len(grupo)} produtos (logo da loja), tirada")
            for it in grupo:
                (DOCS / it["foto"]).unlink(missing_ok=True)
                it["foto"] = ""


# Cupom de 10% da Fullphone (vale só para produtos elegíveis). Vazio = não mostra nada.
# Se mudar aqui, mude também em docs/achados-vivo.js (CUPOM_FULLPHONE).
CUPOM_FULLPHONE = "colecionadorecv"


def selo_cupom(it):
    if not CUPOM_FULLPHONE or it["loja"] != "Fullphone":
        return ""
    return f'<span class="cpm">Cupom <b>{PG.esc(CUPOM_FULLPHONE)}</b>: 10% em produtos elegíveis</span>'


def card(it):
    src = it["foto"] if it["foto"].startswith("http") else f'/{it["foto"]}'
    img = f'<img src="{PG.esc(src)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">' if it["foto"] else ""
    preco = f'<b class="ap">{PG.esc(it["preco"])}</b>' if it["preco"] else ""
    cls = "sh" if it["loja"] == "Shopee" else ("ml" if it["loja"] == "Mercado Livre" else "")
    return (f'<article class="ac2" data-cat="{PG.esc(it["categoria"])}" data-loja="{PG.esc(it["loja"])}">'
            f'<a href="{PG.esc(it["link"])}" target="_blank" rel="sponsored noopener">'
            f'<div class="ai"><span class="ph">1899</span>{img}<span class="pc">Parceiro</span></div>'
            f'<div class="at"><small class="lj {cls}">{PG.esc(it["loja"])}</small><h3>{PG.esc(it["nome"])}</h3>{preco}{selo_cupom(it)}'
            f'<span class="vb {cls}">{ {"Shopee": "Ver na Shopee", "Mercado Livre": "Ver no Mercado Livre", "Loja parceira": "Ver na loja"}.get(it["loja"], "Ver na " + it["loja"])}</span></div></a></article>')


JS = r"""<script src="/achados-vivo.js"></script>
<script>
(function(){var F={cat:"",loja:""};
function esc(t){return String(t||"").replace(/[&<>"']/g,function(c){return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]})}
function card(i){var src=/^https?:/.test(i.foto)?i.foto:"/"+i.foto,cls=i.loja==="Shopee"?"sh":(i.loja==="Mercado Livre"?"ml":""),
 bt={"Shopee":"Ver na Shopee","Mercado Livre":"Ver no Mercado Livre","Loja parceira":"Ver na loja"}[i.loja]||("Ver na "+i.loja);
 return '<article class="ac2" data-cat="'+esc(i.categoria)+'" data-loja="'+esc(i.loja)+'"><a href="'+esc(i.link)+'" target="_blank" rel="sponsored noopener"><div class="ai"><span class="ph">1899</span>'+
 (i.foto?'<img src="'+esc(src)+'" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">':"")+'<span class="pc">Parceiro</span></div><div class="at"><small class="lj '+cls+'">'+esc(i.loja)+'</small><h3>'+esc(i.nome)+'</h3>'+
 (i.preco?'<b class="ap">'+esc(i.preco)+'</b>':"")+(window.seloCupom?seloCupom(i):"")+'<span class="vb '+cls+'">'+esc(bt)+'</span></div></a></article>'}
function chips(L){var cats={},lojas={};L.forEach(function(i){if(i.categoria)cats[i.categoria]=(cats[i.categoria]||0)+1;lojas[i.loja]=1});
 var h='<button class="ch on" type="button" aria-pressed="true" data-g="cat" data-f=""><b>Tudo</b><small>'+L.length+'</small></button>';
 Object.keys(cats).sort().forEach(function(c){h+='<button class="ch" type="button" aria-pressed="false" data-g="cat" data-f="'+esc(c)+'"><b>'+esc(c)+'</b><small>'+cats[c]+'</small></button>'});
 var lj=Object.keys(lojas).sort(function(a,b){return ((["Shopee","Mercado Livre"].indexOf(a)<0)-(["Shopee","Mercado Livre"].indexOf(b)<0))||a.localeCompare(b)});
 var sel=document.querySelector(".slj");
 if(lj.length>1){var o='<option value="">Loja: Todas</option>';lj.forEach(function(l){o+='<option value="'+esc(l)+'">'+esc(l)+'</option>'});
  if(!sel){document.querySelector(".fbar .w").insertAdjacentHTML("beforeend",'<select class="slj" aria-label="Filtrar por loja"></select>');sel=document.querySelector(".slj");ligaSel()}
  sel.innerHTML=o}
 return h}
function ligaSel(){var s=document.querySelector(".slj");if(s&&!s.dataset.ok){s.dataset.ok=1;s.addEventListener("change",function(){F.loja=s.value;ap()})}}
function liga(){document.querySelectorAll(".ch").forEach(function(b){b.addEventListener("click",function(){var g=b.dataset.g;F[g]=b.dataset.f;
document.querySelectorAll('.ch[data-g="'+g+'"]').forEach(function(x){x.classList.toggle("on",x===b);x.setAttribute("aria-pressed",x===b?"true":"false")});ap()})})}
window.carregarAchados&&carregarAchados().then(function(L){if(!L||!L.length)return;F={cat:"",loja:""};
 document.querySelector(".ag").innerHTML=L.map(card).join("");document.querySelector(".chs").innerHTML=chips(L);liga();ap()});function ap(){var n=0;document.querySelectorAll(".ac2").forEach(function(c){var v=(!F.cat||c.dataset.cat===F.cat)&&(!F.loja||c.dataset.loja===F.loja);c.hidden=!v;if(v)n++});
document.querySelector(".cont b").textContent=n;document.querySelector(".vz").hidden=n>0}
liga();ligaSel()})();
</script>"""


def pagina(itens):
    cfg = {"nome": "Achados do Leão", "sub": "Canecas, bonés, garrafas, toalhas e presentes rubro-negros garimpados em lojas parceiras."}
    s = PG.topo("achados", cfg["nome"], cfg["sub"], f"{PG.SITE}/achados/", f"{PG.SITE}/img/og.jpg")
    cats = sorted({i["categoria"] for i in itens if i["categoria"]})
    lojas = sorted({i["loja"] for i in itens}, key=lambda l: (l not in ("Shopee", "Mercado Livre"), l))
    chips = '<button class="ch on" type="button" aria-pressed="true" data-g="cat" data-f=""><b>Tudo</b><small>' + str(len(itens)) + '</small></button>'
    chips += "".join(f'<button class="ch" type="button" aria-pressed="false" data-g="cat" data-f="{PG.esc(c)}"><b>{PG.esc(c)}</b>'
                     f'<small>{sum(1 for i in itens if i["categoria"] == c)}</small></button>' for c in cats)
    seletor = ('<select class="slj" aria-label="Filtrar por loja"><option value="">Loja: Todas</option>'
               + "".join(f'<option value="{PG.esc(l)}">{PG.esc(l)}</option>' for l in lojas) + '</select>') if len(lojas) > 1 else ""
    s += f'''<main class="nw">
<section class="nhero ach"><img class="hfoto" src="/img/slide-achados.jpg" alt="Torcedor do Leão em casa com caneca, boné, garrafa e toalha rubro-negros" fetchpriority="high"><div class="w"><div class="hcol">
<p class="kick"><i></i>Leão da Barra · Lojas parceiras</p>
<h1>Achados<em>.</em></h1><p class="ns">{cfg["sub"]}</p>
<p class="cont"><b>{len(itens)}</b> <small>achados</small></p></div></div><span class="marca" aria-hidden="true">1899</span></section>
<div class="fbar"><div class="w"><div class="chs" role="group" aria-label="Filtrar por categoria">{chips}</div>{seletor}</div></div>
<div class="lst"><div class="w"><p class="vz"{" hidden" if itens else ""}>Novos achados chegando em breve.</p>
<div class="ag">{"".join(card(i) for i in itens)}</div>
<p class="avp">Os produtos são vendidos e entregues pelas lojas parceiras. Preços e estoque podem mudar na loja. <a href="/termos.html#s2">Termos</a></p>
</div></div></main>
{JS}
{PG.JS_SETAS}
''' + PG.RODAPE
    d = DOCS / "achados"
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(s, encoding="utf-8")


def main():
    try:
        itens = ler_planilha()
    except Exception as e:
        print("achados: não mexo em nada:", e)
        return
    itens = checar_links(itens)
    try:
        antes = json.loads(ARQ.read_text(encoding="utf-8")).get("itens")
    except (OSError, ValueError):
        antes = None
    if antes == itens and (DOCS / "achados" / "index.html").exists():
        print("achados: planilha sem mudança, nada a salvar")
        return
    usadas = {Path(i["foto"]).name for i in itens if i["foto"] and not i["foto"].startswith("http")}
    if PASTA_IMG.exists():
        for f in PASTA_IMG.iterdir():
            if f.name not in usadas:
                f.unlink()
    ARQ.write_text(json.dumps({"atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "fora": FORA + [l for l in BLOQUEADOS if l not in FORA], "itens": itens},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    pagina(itens)
    print("achados:", len(itens), "produtos")


if __name__ == "__main__":
    main()
