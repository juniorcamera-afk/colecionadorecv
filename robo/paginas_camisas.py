"""Uma página no site para cada camisa (docs/camisa/<id>.html), para compartilhar:
quem recebe o link abre o Colecionador 1899 primeiro e de lá vai para o anúncio original."""
import hashlib
import io
import json
from urllib.parse import quote, urlparse

import paginas_noticias as PG

PASTA = PG.DOCS / "camisa"
PASTA_IMG = PASTA / "img"
UA = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36"}


def foto_previa(a):
    """Cópia em JPG (o WhatsApp não mostra prévia de .webp). Devolve o link da cópia, ou "" se não deu."""
    dest = PASTA_IMG / f"{a['pid']}.jpg"
    if dest.exists() and dest.stat().st_size > 2000:
        return f"{PG.SITE}/camisa/img/{a['pid']}.jpg"
    if not a.get("foto"):
        return ""
    try:
        import requests
        from PIL import Image
        r = requests.get(a["foto"], headers=UA, timeout=25)
        if r.status_code != 200 or len(r.content) < 2000:
            return ""
        im = Image.open(io.BytesIO(r.content)).convert("RGB")
        im.thumbnail((800, 800))
        PASTA_IMG.mkdir(parents=True, exist_ok=True)
        im.save(dest, "JPEG", quality=80)
        return f"{PG.SITE}/camisa/img/{a['pid']}.jpg"
    except Exception:  # noqa: BLE001
        return ""


def id_camisa(url):
    p = urlparse(url or "")
    k = (p.netloc.replace("www.", "") + p.path).rstrip("/").lower()
    return hashlib.md5(k.encode()).hexdigest()[:10]


def brl(v):
    if not v:
        return ""
    return "R$ " + f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def onde(a):
    loja = a.get("loja") or "loja"
    if loja in ("OLX",):
        return "Ver anúncio na OLX"
    if loja == "Mercado Livre":
        return "Ver no Mercado Livre"
    return f"Ver na {loja}"


def mini(a):
    img = (f'<img src="{PG.esc(a["foto"])}" alt="" loading="lazy" referrerpolicy="no-referrer">' if a.get("foto") else "")
    return (f'<article class="ac2"><a href="/camisa/{a["pid"]}.html"><div class="ai cf"><span class="ph">{PG.esc(str(a.get("ano") or "1899"))}</span>{img}</div>'
            f'<div class="at"><small class="lj">{PG.esc(a.get("loja", ""))}</small><h3>{PG.esc(a["titulo"])}</h3>'
            + (f'<b class="ap">{brl(a["preco"])}</b>' if a.get("preco") else "") + '</div></a></article>')


def parecidas(a, todas, n=6):
    vivas = [x for x in todas if x.get("disponivel") and x["pid"] != a["pid"]]
    ano = a.get("ano")
    mesmo = [x for x in vivas if ano and x.get("ano") and abs(int(x["ano"]) - int(ano)) <= 3]
    resto = [x for x in vivas if x not in mesmo]
    resto.sort(key=lambda x: x.get("desde", ""), reverse=True)
    return (mesmo + resto)[:n]


JS = r"""<script>
document.getElementById("cp").addEventListener("click",async function(){var u=location.href,s=this.querySelector("span");
try{if(navigator.share){await navigator.share({title:this.dataset.t,text:this.dataset.t,url:u})}else{await navigator.clipboard.writeText(u);s.textContent="Link copiado!";setTimeout(function(){s.textContent="Compartilhar"},2000)}}catch(e){}});
document.querySelectorAll("img").forEach(function(i){i.addEventListener("error",function f(){if(!i.dataset.e){i.dataset.e=1;i.src="https://images.weserv.nl/?w=900&url="+encodeURIComponent(i.src.replace(/^https?:\/\//,""))}else{i.removeEventListener("error",f);i.remove()}})});
</script>"""


def pagina(a, todas):
    canon = f"{PG.SITE}/camisa/{a['pid']}.html"
    preco = brl(a.get("preco"))
    de = a.get("preco_de") or (a.get("preco_anterior") if (a.get("preco_anterior") or 0) > (a.get("preco") or 0) else None)
    titulo_share = a["titulo"] + (f" · {preco}" if preco else "")
    desc = (f"{preco} · " if preco else "") + " · ".join(x for x in [a.get("loja"), a.get("tamanho") and "Tam. " + a["tamanho"], a.get("local")] if x)
    desc = (desc or "Camisa do Leão") + " · Veja no Colecionador 1899."
    og = foto_previa(a) or f"{PG.SITE}/img/og.jpg"
    s = PG.topo("camisa", a["titulo"], desc, canon, og, "product")
    viva = a.get("disponivel")
    zap = "https://wa.me/?text=" + quote(f"Olha essa camisa do Leão: {titulo_share}\n{canon}")
    info = " · ".join(x for x in [a.get("loja"), a.get("tamanho") and "Tam. " + a["tamanho"], a.get("local")] if x)
    selo = ('<span class="tg">Anúncio encerrado</span>' if not viva else
            ('<span class="tg">De jogo</span>' if "jog" in (a.get("tipo") or "").lower() else ""))
    img = (f'<img src="{PG.esc(a["foto"])}" alt="{PG.esc(a["titulo"])}" referrerpolicy="no-referrer">' if a.get("foto") else "")
    botao = (f'<a class="vb big" href="{PG.esc(a["url"])}" target="_blank" rel="noopener nofollow">{onde(a)}</a>' if viva else
             '<a class="vb big off" href="/#vitrine">Ver camisas disponíveis</a>')
    aviso = ("Esse anúncio já saiu do ar: a camisa provavelmente foi vendida. Veja outras abaixo." if not viva else
             "O Colecionador 1899 não vende nada: a compra é combinada direto com quem anunciou, no site dele.")
    outras = parecidas(a, todas)
    s += f'''<main class="nw"><section class="nhero cm"><div class="w"><div class="cmg">
<figure class="cmf"><span class="ph">{PG.esc(str(a.get("ano") or "1899"))}</span>{img}</figure>
<div class="cmt"><p class="kick"><i></i>Garimpo do Leão</p>{selo}
<h1>{PG.esc(a["titulo"])}</h1>
<p class="cmp">{f"<b>{preco}</b>" if preco else "<b class=sp>Preço no anúncio</b>"}{f"<s>{brl(de)}</s>" if de and viva else ""}</p>
<p class="cmi">{PG.esc(info)}</p>
{botao}
<div class="cms"><a class="db zp" href="{PG.esc(zap)}" target="_blank" rel="noopener">{PG.ICO_ZAP}<span>WhatsApp</span></a>
<button class="db sh" id="cp" type="button" data-t="{PG.esc(titulo_share)}">{PG.ICO_SHARE}<span>Compartilhar</span></button></div>
<p class="avp cma">{aviso} <a href="/termos.html">Termos</a></p>
</div></div></div><span class="marca" aria-hidden="true">1899</span></section>
<div class="lst"><div class="w">{PG.achados_bloco(4, a["pid"], "Pra completar a coleção")}<h2 class="dh"><span>Outras camisas</span></h2><div class="ag">{"".join(mini(x) for x in outras)}</div>
<p class="vtd2"><a class="vb big" href="/#vitrine">Ver todas as camisas</a></p></div></div></main>
{JS}
''' + PG.RODAPE
    (PASTA / f"{a['pid']}.html").write_text(s, encoding="utf-8")


def gerar(anuncios):
    PASTA.mkdir(parents=True, exist_ok=True)
    for a in anuncios:
        a["pid"] = id_camisa(a["url"])
    feitas = set()
    for a in anuncios:
        pagina(a, anuncios)
        feitas.add(a["pid"] + ".html")
    for f in PASTA.iterdir():
        if f.is_file() and f.name not in feitas:
            f.unlink()
    if PASTA_IMG.exists():
        for f in PASTA_IMG.iterdir():
            if f.stem + ".html" not in feitas:
                f.unlink()
    print(f"Páginas de camisas: {len(feitas)}")
