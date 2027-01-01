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
                 "sub": "O que o Colecionador 1899 conta sobre o Leão, a história e as camisas.", "ver": "Todas as notícias",
                 "um": "notícia", "varios": "notícias", "tag": "Última notícia", "ler": "Ler notícia", "prox": "Próxima notícia", "todas": "Todas as notícias"},
    "colecao": {"marca": re.compile(r"#colecao1899\b", re.I), "nome": "Minha coleção", "chave": "posts",
                "sub": "As camisas do acervo do Colecionador 1899: cada manto, uma história do Leão.", "ver": "Toda a coleção",
                "um": "peça", "varios": "peças", "tag": "Nova na coleção", "ler": "Ver peça", "prox": "Próxima peça", "todas": "Toda a coleção"},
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
<!-- Google tag -->
<script async src="https://www.googletagmanager.com/gtag/js?id=GTM-PNQKLF9S"></script>
<script>
  window.dataLayer = window.dataLayer || [];
  function gtag(){{dataLayer.push(arguments);}}
  gtag('js', new Date());
</script>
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
  <nav class="mn" aria-label="Principal"><a href="/">Camisas</a><a href="/noticias/"{' aria-current="page"' if secao == "noticias" else ''}>Notícias</a><a href="/colecao/"{' aria-current="page"' if secao == "colecao" else ''}>Coleção</a><a href="/memorial/">Memorial 1899</a></nav>
</div></header>
'''


RODAPE = '''<footer class="g"><div class="w"><a href="/">Voltar às camisas</a> · <a href="/termos.html">Termos e privacidade</a> · <a href="https://www.instagram.com/colecionador_1899/" target="_blank" rel="noopener">@colecionador_1899</a></div></footer>
</body></html>
'''


import paginas_noticias as PG  # noqa: E402  (visual novo das páginas)


def pagina_lista(secao, itens):
    PG.pagina_lista(secao, itens, SECOES[secao])


def pagina_item(secao, it, itens):
    PG.pagina_item(secao, it, itens, SECOES[secao])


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
                      "data": (m.get("timestamp") or "")[:10], "tipo": "video" if m.get("media_type") == "VIDEO" else "foto"}
    itens = sorted(novos.values(), key=lambda x: x["data"], reverse=True)
    arq.write_text(json.dumps({"atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), cfg["chave"]: itens},
                              ensure_ascii=False, indent=1), encoding="utf-8")
    pagina_lista(secao, itens)
    if itens:
        for it in itens:
            pagina_item(secao, it, itens)
    return itens


def sitemap(todos):
    u = [(f"{SITE}/", "hourly", "1.0"), (f"{SITE}/achados/", "daily", "0.6"), (f"{SITE}/termos.html", "yearly", "0.3"), (f"{SITE}/memorial/", "monthly", "0.7"), (f"{SITE}/memorial/presidentes/", "monthly", "0.8")]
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
        todos = {"noticias": processar("noticias", posts), "colecao": processar("colecao", posts)}
        sitemap(todos)
        print("[make] notícias:", len(todos["noticias"]), "| coleção:", len(todos["colecao"]), "| posts lidos:", len(posts))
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
