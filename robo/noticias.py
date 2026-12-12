"""Lê os posts do próprio @colecionador_1899 marcados com #noticia1899 (Notícias) e #colecao1899 (Minha coleção),
guarda uma cópia das fotos e gera as páginas do site: lista, página de cada item e o JSON da amostra da home."""
import html, json, os, re, sys, unicodedata
from datetime import datetime, timezone
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).parent))
from instagram import meu_id, API  # noqa: E402

DOCS = Path(__file__).resolve().parent.parent / "docs"
SITE = "https://colecionador1899.com.br"
SHEET_CSV = "https://docs.google.com/spreadsheets/d/1IwUwQE7sXY7mMbOqz-r-j4uyGXJrNEGWk1CuOPutaww/export?format=csv"
JUNK = re.compile(r"foto:|📸|📱|cupom|fullphone|https?://|cr[eé]dito", re.I)
HASH = re.compile(r"#\w+", re.U)
SECOES = {
    "noticias": {"marca": re.compile(r"#noticia1899\b", re.I), "nome": "Notícias", "chave": "noticias",
                 "sub": "O que o Colecionador 1899 conta sobre o Leão, a história e as camisas.", "ver": "Todas as notícias"},
    "colecao": {"marca": re.compile(r"#colecao1899\b", re.I), "nome": "Minha coleção", "chave": "posts",
                "sub": "As camisas do acervo do Colecionador 1899.", "ver": "Toda a coleção"},
}
MESES = ["janeiro", "fevereiro", "março", "abril", "maio", "junho", "julho", "agosto", "setembro", "outubro", "novembro", "dezembro"]


def limpar(txt):
    t = HASH.sub("", txt)
    t = re.sub(r"[ \t]+", " ", t)
    t = re.sub(r"[ \t]*\n[ \t]*", "\n", t)
    return re.sub(r"\n{3,}", "\n\n", t).strip()


def slugar(t, mid):
    s = unicodedata.normalize("NFD", t.lower()).encode("ascii", "ignore").decode()
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")[:60].strip("-")
    return f"{s or 'post'}-{str(mid)[-6:]}"


def data_br(iso):
    try:
        y, m, d = iso.split("-")
        return f"{int(d)} de {MESES[int(m) - 1]} de {y}"
    except Exception:
        return ""


def baixar(url, secao, mid):
    if not url:
        return ""
    rel = f"img/{secao}/{mid}.jpg"
    dest = DOCS / rel
    if dest.exists() and dest.stat().st_size > 1000:
        return rel
    try:
        r = requests.get(url, timeout=40)
        if r.status_code == 200 and len(r.content) > 1000:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(r.content)
            return rel
    except requests.RequestException:
        pass
    return ""


def esc(t):
    return html.escape(t or "", quote=True)


def topo(secao, titulo, desc, canon, og, tipo="website", extra=""):
    return f'''<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>{esc(titulo)} · Colecionador 1899</title>
<meta name="description" content="{esc(desc)}">
<link rel="canonical" href="{canon}">
<meta name="theme-color" content="#0c0c0c">
<link rel="icon" href="/img/favicon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/img/icone-180.png">
<meta property="og:type" content="{tipo}">
<meta property="og:title" content="{esc(titulo)}">
<meta property="og:description" content="{esc(desc)}">
<meta property="og:url" content="{canon}">
<meta property="og:image" content="{og}">
<meta name="twitter:card" content="summary_large_image">
<link rel="stylesheet" href="/pagina.css">
{extra}</head>
<body>
<header class="g"><div class="w">
  <a class="logo ass" href="/"><b>COLECIONADOR</b><i>1899</i><small>camisas • história • memória</small></a>
  <nav class="mn" aria-label="Principal"><a href="/">Camisas</a><a href="/noticias/"{' aria-current="page"' if secao == "noticias" else ''}>Notícias</a><a href="/colecao/"{' aria-current="page"' if secao == "colecao" else ''}>Coleção</a></nav>
</div></header>
'''


RODAPE = '''<footer class="g"><div class="w"><a href="/">Voltar às camisas</a> · <a href="/termos.html">Termos e privacidade</a> · <a href="https://www.instagram.com/colecionador_1899/" target="_blank" rel="noopener">@colecionador_1899</a></div></footer>
</body></html>
'''


def card(secao, it):
    img = f'<img src="/{esc(it["foto"])}" alt="{esc(it["titulo"])}" loading="lazy">' if it.get("foto") else ""
    return (f'<a class="cd" href="{esc(it["url"])}"><div class="im"><span class="ph">1899</span>{img}</div>'
            f'<div class="tx"><time datetime="{esc(it["data"])}">{data_br(it["data"])}</time><h2>{esc(it["titulo"])}</h2>'
            f'<p>{esc(it.get("resumo", ""))}</p><span class="mais">Ler mais</span></div></a>')


def pagina_lista(secao, itens):
    cfg = SECOES[secao]
    s = topo(secao, cfg["nome"], cfg["sub"], f"{SITE}/{secao}/", f"{SITE}/img/og.jpg")
    s += f'<main class="g"><div class="w lg"><p class="mig"><a href="/">Início</a> › {cfg["nome"]}</p><h1>{cfg["nome"]}</h1><p class="sb">{esc(cfg["sub"])}</p>'
    s += ('<div class="lista">' + "".join(card(secao, i) for i in itens) + "</div>") if itens else '<p class="sb">Em breve, novidades por aqui.</p>'
    s += "</div></main>\n" + RODAPE
    d = DOCS / secao
    d.mkdir(parents=True, exist_ok=True)
    (d / "index.html").write_text(s, encoding="utf-8")


def pagina_item(secao, it, itens):
    cfg = SECOES[secao]
    canon = f"{SITE}{it['url']}"
    og = f"{SITE}/{it['foto']}" if it.get("foto") else f"{SITE}/img/og.jpg"
    desc = (it.get("resumo") or it["titulo"])[:160]
    ld = json.dumps({"@context": "https://schema.org", "@type": "Article", "headline": it["titulo"], "datePublished": it["data"],
                     "image": [og], "author": {"@type": "Organization", "name": "Colecionador 1899"},
                     "mainEntityOfPage": canon}, ensure_ascii=False)
    s = topo(secao, it["titulo"], desc, canon, og, "article", f'<script type="application/ld+json">{ld}</script>\n')
    paras = "".join(f"<p>{esc(p).replace(chr(10), '<br>')}</p>" for p in re.split(r"\n\s*\n", it.get("texto", "")) if p.strip())
    img = f'<img class="hero" src="/{esc(it["foto"])}" alt="{esc(it["titulo"])}">' if it.get("foto") else ""
    rel = [i for i in itens if i["id"] != it["id"]][:3]
    outras = (f'<section class="rel"><h2>Veja também</h2><div class="lista">{"".join(card(secao, i) for i in rel)}</div></section>' if rel else "")
    s += f'''<main class="g"><article class="w art"><p class="mig"><a href="/">Início</a> › <a href="/{secao}/">{cfg["nome"]}</a></p>
<h1>{esc(it["titulo"])}</h1><time datetime="{esc(it["data"])}">{data_br(it["data"])}</time>
{img}<div class="corpo">{paras}</div>
<div class="bts"><a class="bt p" href="{esc(it["link"])}" target="_blank" rel="noopener">Ver o post no Instagram</a><button class="bt" id="cp" type="button" data-t="{esc(it["titulo"])}">Compartilhar</button></div>
<p class="vt"><a href="/{secao}/">← Voltar para {cfg["nome"].lower()}</a></p></article>
<div class="w lg">{outras}</div></main>
<script>document.getElementById("cp").addEventListener("click",async function(){{var u=location.href;try{{if(navigator.share){{await navigator.share({{title:this.dataset.t,url:u}})}}else{{await navigator.clipboard.writeText(u);this.textContent="Link copiado!"}}}}catch(e){{}}}});</script>
''' + RODAPE
    (DOCS / secao).mkdir(parents=True, exist_ok=True)
    (DOCS / secao / f"{it['slug']}.html").write_text(s, encoding="utf-8")


def processar(secao, posts):
    cfg = SECOES[secao]
    arq = DOCS / f"{secao}.json"
    try:
        antigos = {i["id"]: i for i in json.loads(arq.read_text(encoding="utf-8")).get(cfg["chave"], [])}
    except Exception:
        antigos = {}
    try:
        ignorar = set(json.loads((Path(__file__).parent / "posts_ignorados.json").read_text(encoding="utf-8"))["ids"])
    except Exception:
        ignorar = set()
    for mid in [m for m in antigos if m in ignorar]:  # tira do site o que foi marcado para ignorar
        it = antigos.pop(mid)
        for arq_velho in (DOCS / secao / f"{it.get('slug')}.html", DOCS / (it.get("foto") or "-")):
            if arq_velho.is_file():
                arq_velho.unlink()
    novos = dict(antigos)
    for m in posts:
        if m.get("id") in ignorar:
            continue
        leg = m.get("caption") or ""
        if not cfg["marca"].search(leg):
            continue
        txt = limpar(leg)
        linhas = [l for l in txt.split("\n") if l.strip()]
        if not linhas:
            continue
        mid = m["id"]
        foto_url = m.get("thumbnail_url") if m.get("media_type") == "VIDEO" else m.get("media_url")
        foto = baixar(foto_url, secao, mid) or antigos.get(mid, {}).get("foto", "")
        titulo, resto = linhas[0], linhas[1:]
        if len(titulo) > 90:
            m1 = re.search(r"(?<=[a-zA-Z0-9À-ú])\.\s+(?=[A-ZÀ-Ú])", titulo)
            if m1 and m1.start() >= 25:
                resto = [titulo[m1.end():]] + resto
                titulo = titulo[:m1.start()]
        titulo = titulo[:140]
        corpo = "\n".join(resto).strip()
        util = [l for l in resto if not JUNK.search(l)]
        slug = antigos.get(mid, {}).get("slug") or slugar(titulo, mid)
        novos[mid] = {"id": mid, "slug": slug, "url": f"/{secao}/{slug}.html", "titulo": titulo, "texto": corpo,
                      "resumo": re.sub(r"\s+", " ", util[0])[:160] if util else "", "foto": foto, "link": m.get("permalink"),
                      "data": (m.get("timestamp") or "")[:10]}
    itens = sorted(novos.values(), key=lambda x: x["data"], reverse=True)
    arq.write_text(json.dumps({"atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), cfg["chave"]: itens},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    pagina_lista(secao, itens)
    if itens:
        for it in itens:
            pagina_item(secao, it, itens)
    return itens


def sitemap(todos):
    u = [(f"{SITE}/", "hourly", "1.0"), (f"{SITE}/termos.html", "yearly", "0.3")]
    for secao, itens in todos.items():
        if itens:
            u.append((f"{SITE}/{secao}/", "daily", "0.7"))
            u += [(f"{SITE}{i['url']}", "monthly", "0.6") for i in itens]
    x = '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
    x += "".join(f"  <url><loc>{l}</loc><changefreq>{c}</changefreq><priority>{p}</priority></url>\n" for l, c, p in u)
    (DOCS / "sitemap.xml").write_text(x + "</urlset>\n", encoding="utf-8")


def main():
    csvf = Path(__file__).parent / "posts_make.csv"
    if csvf.exists():  # posts exportados pelo Make (planilha) — não precisa do token da Meta
        import csv, io
        def ler(txt):
            return [{k: (v or None) for k, v in r.items()} for r in csv.DictReader(io.StringIO(txt, newline=""))]
        posts = ler(csvf.read_text(encoding="utf-8"))
        try:  # versão mais nova, direto da planilha que o Make alimenta
            r = requests.get(SHEET_CSV, timeout=40)
            if r.status_code == 200 and r.text.startswith("id,"):
                novos = ler(r.text)
                ids = {p["id"] for p in novos}
                posts = novos + [p for p in posts if p["id"] not in ids]
                csvf.write_text(r.text, encoding="utf-8")
                print("planilha lida:", len(novos), "posts")
            else:
                print("planilha ainda não está pública (HTTP", r.status_code, "); uso a cópia guardada")
        except requests.RequestException as e:
            print("planilha fora do ar; uso a cópia guardada:", e)
        todos = {"noticias": processar("noticias", posts), "colecao": processar("colecao", [])}
        sitemap(todos)
        print("[make] notícias:", len(todos["noticias"]), "| posts lidos:", len(posts))
        return
    tok = os.environ.get("INSTAGRAM_TOKEN", "").strip()
    if not tok:
        print("sem token; não mexo em nada"); return
    ig = meu_id(tok)
    posts, url = [], f"{API}/{ig}/media"
    params = {"fields": "id,caption,media_url,thumbnail_url,permalink,timestamp,media_type", "limit": 50, "access_token": tok}
    for _ in range(3):  # até 150 posts mais recentes
        r = requests.get(url, params=params, timeout=40)
        if r.status_code != 200:
            print("erro da Meta; não mexo em nada:", r.text[:200]); return
        j = r.json(); posts += j.get("data", [])
        url = j.get("paging", {}).get("next"); params = None
        if not url:
            break
    todos = {s: processar(s, posts) for s in SECOES}
    sitemap(todos)
    print("notícias:", len(todos["noticias"]), "| coleção:", len(todos["colecao"]), "| posts lidos:", len(posts))


if __name__ == "__main__":
    main()
