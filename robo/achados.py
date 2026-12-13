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
import io
import json
import re
from datetime import datetime, timezone
from pathlib import Path

import requests

import paginas_noticias as PG

SHEET_CSV = "https://docs.google.com/spreadsheets/d/1WJDcOkxPVGYNHG-WMzjbSBiU5DnQE1iLcCIQ-1OZTl8/export?format=csv"
DOCS = PG.DOCS
ARQ = DOCS / "achados.json"
PASTA_IMG = DOCS / "img" / "achados"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36"}
NAO = {"não", "nao", "n", "0", "false", "inativo", "off"}


def loja_de(link):
    l = link.lower()
    if "shopee" in l or "shp.ee" in l:
        return "Shopee"
    if "mercadolivre" in l or "mercadolibre" in l or "meli.la" in l or "mlb" in l:
        return "Mercado Livre"
    return "Loja parceira"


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
        return m.group(1) if m else ""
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
    return itens


def card(it):
    src = it["foto"] if it["foto"].startswith("http") else f'/{it["foto"]}'
    img = f'<img src="{PG.esc(src)}" alt="" loading="lazy" decoding="async" referrerpolicy="no-referrer">' if it["foto"] else ""
    preco = f'<b class="ap">{PG.esc(it["preco"])}</b>' if it["preco"] else ""
    cls = "sh" if it["loja"] == "Shopee" else ("ml" if it["loja"] == "Mercado Livre" else "")
    return (f'<article class="ac2" data-cat="{PG.esc(it["categoria"])}" data-loja="{PG.esc(it["loja"])}">'
            f'<a href="{PG.esc(it["link"])}" target="_blank" rel="sponsored noopener">'
            f'<div class="ai"><span class="ph">1899</span>{img}<span class="pc">Parceiro</span></div>'
            f'<div class="at"><small class="lj {cls}">{PG.esc(it["loja"])}</small><h3>{PG.esc(it["nome"])}</h3>{preco}'
            f'<span class="vb {cls}">{ {"Shopee": "Ver na Shopee", "Mercado Livre": "Ver no Mercado Livre"}.get(it["loja"], "Ver na loja")}</span></div></a></article>')


JS = r"""<script>
(function(){var F={cat:"",loja:""};function ap(){var n=0;document.querySelectorAll(".ac2").forEach(function(c){var v=(!F.cat||c.dataset.cat===F.cat)&&(!F.loja||c.dataset.loja===F.loja);c.hidden=!v;if(v)n++});
document.querySelector(".cont b").textContent=n;document.querySelector(".vz").hidden=n>0}
document.querySelectorAll(".ch").forEach(function(b){b.addEventListener("click",function(){var g=b.dataset.g;F[g]=b.dataset.f;
document.querySelectorAll('.ch[data-g="'+g+'"]').forEach(function(x){x.classList.toggle("on",x===b);x.setAttribute("aria-pressed",x===b?"true":"false")});ap()})})})();
</script>"""


def pagina(itens):
    cfg = {"nome": "Achados do Leão", "sub": "Produtos rubro-negros garimpados em lojas parceiras da Shopee e do Mercado Livre."}
    s = PG.topo("achados", cfg["nome"], cfg["sub"], f"{PG.SITE}/achados/", f"{PG.SITE}/img/og.jpg")
    cats = sorted({i["categoria"] for i in itens if i["categoria"]})
    lojas = [l for l in ("Shopee", "Mercado Livre", "Loja parceira") if any(i["loja"] == l for i in itens)]
    chips = '<button class="ch on" type="button" aria-pressed="true" data-g="cat" data-f=""><b>Tudo</b><small>' + str(len(itens)) + '</small></button>'
    chips += "".join(f'<button class="ch" type="button" aria-pressed="false" data-g="cat" data-f="{PG.esc(c)}"><b>{PG.esc(c)}</b>'
                     f'<small>{sum(1 for i in itens if i["categoria"] == c)}</small></button>' for c in cats)
    if len(lojas) > 1:
        chips += '<span class="sep" aria-hidden="true"></span><button class="ch on" type="button" aria-pressed="true" data-g="loja" data-f=""><b>Todas</b><small>lojas</small></button>'
        chips += "".join(f'<button class="ch" type="button" aria-pressed="false" data-g="loja" data-f="{l}"><b>{l}</b><small>loja</small></button>' for l in lojas)
    s += f'''<main class="nw">
<section class="nhero"><div class="w"><div class="hcol">
<p class="kick"><i></i>Leão da Barra · Lojas parceiras</p>
<h1>Achados<em>.</em></h1><p class="ns">{cfg["sub"]}</p>
<p class="cont"><b>{len(itens)}</b> <small>achados</small></p></div></div><span class="marca" aria-hidden="true">1899</span></section>
<div class="fbar"><div class="w"><div class="chs" role="group" aria-label="Filtrar">{chips}</div></div></div>
<div class="lst"><div class="w"><p class="vz"{" hidden" if itens else ""}>Novos achados chegando em breve.</p>
<div class="ag">{"".join(card(i) for i in itens)}</div>
<p class="avp">Os produtos são vendidos e entregues pelas lojas parceiras. Preços e estoque podem mudar na loja. <a href="/termos.html#s2">Termos</a></p>
</div></div></main>
{JS}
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
    ARQ.write_text(json.dumps({"atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "itens": itens},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    pagina(itens)
    print("achados:", len(itens), "produtos")


if __name__ == "__main__":
    main()
