"""
Colecionador ECV - robô de coleta do garimpo de camisas do Vitória.

Visita cada loja da lista (fontes.json), procura camisas do Esporte Clube Vitória
e atualiza o arquivo docs/dados.json, que o site lê.

Roda sozinho todo dia pelo GitHub Actions. Não precisa mexer aqui para o dia a dia:
para incluir lojas, edite só o fontes.json.
"""
import html
import json
import os
import re
import sys
import time
import unicodedata
from datetime import datetime, timedelta, timezone
from urllib.parse import quote_plus, urljoin, urlparse

import requests

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ARQ_FONTES = os.path.join(RAIZ, "robo", "fontes.json")
ARQ_DADOS = os.path.join(RAIZ, "docs", "dados.json")
ARQ_BLOQUEIOS = os.path.join(RAIZ, "robo", "bloqueios.json")
ARQ_OCULTOS = os.path.join(RAIZ, "robo", "ocultos.json")
DIAS_GUARDAR_VENDIDAS = 120
# Mercado Livre e OLX são lidos por páginas de busca, que mostram só parte dos anúncios e mudam a ordem
# todo dia: sumir da busca não quer dizer vendido. Só conta como vendido depois desses dias sem aparecer.
LOJAS_DE_BUSCA = {"Mercado Livre", "OLX"}
DIAS_SUMIDO_BUSCA = 7
# Buscador (Tavily): 1.000 créditos grátis por mês, 1 crédito por pesquisa.
# 4 rodadas por dia (5h, 11h, 17h e 23h) x 6 pesquisas = ~744 por mês.
# Trava de segurança: para em 850 no mês, sobrando folga para testes.
HORAS_BUSCADOR = (11, 17, 23)  # 3 rodadas por dia do buscador pago (Mercado Livre)
LIMITE_CREDITOS_MES = 850
USO_BUSCADOR = {"mes": "", "creditos": 0, "dia": "", "inicio_dia": 0}


def hora_do_buscador():
    """O buscador pago (Tavily) só roda nos HORAS_BUSCADOR. Vale também para as rodadas que o relógio do
    Cloudflare dispara (elas chegam como "workflow_dispatch"); antes elas passavam direto, gastavam a cota do dia
    na OLX logo cedo e o Mercado Livre ficava sem vez. Para forçar numa rodada manual: FORCAR_BUSCADOR=1."""
    if os.environ.get("FORCAR_BUSCADOR") == "1" or not os.environ.get("GITHUB_EVENT_NAME"):
        return True
    return datetime.now(FUSO).hour in HORAS_BUSCADOR


def cota_ok(n):
    """Trava de cota: divide o que sobra do mês pelos dias que faltam e não deixa passar da cota do dia."""
    import calendar
    hoje = datetime.now(FUSO)
    dias_mes = calendar.monthrange(hoje.year, hoje.month)[1]
    faltam = dias_mes - hoje.day + 1
    teto_dia = USO_BUSCADOR["inicio_dia"] + (LIMITE_CREDITOS_MES - USO_BUSCADOR["inicio_dia"]) / faltam
    return USO_BUSCADOR["creditos"] + n <= min(teto_dia, LIMITE_CREDITOS_MES)
FUSO = timezone(timedelta(hours=-3))

SESSAO = requests.Session()
SESSAO.headers.update({
    "User-Agent": "Mozilla/5.0 (compatible; ColecionadorECV/1.0; site sem fins lucrativos de colecionadores)",
    "Accept-Language": "pt-BR,pt;q=0.9",
})


# ---------------------------------------------------------------- texto

def normalizar(txt):
    txt = unicodedata.normalize("NFD", str(txt or ""))
    txt = "".join(c for c in txt if unicodedata.category(c) != "Mn")
    return re.sub(r"\s+", " ", txt.lower()).strip()


# Outros clubes com "Vitória" no nome, que não são o Leão da Barra
OUTROS_CLUBES = [
    "setubal", "guimaraes", "vitoria sc", "vitoria sport", "espirito santo", "vitoria-es", "vitoria es ",
    "vitoria (es)", "capixaba", "conquista", "porto vitoria", "tabocas", "vitoria fc", "vitoria futebol clube",
    "santo antao", "rio branco", "uniao da vitoria", "iguacu", "sc vitoria", "sport clube vitoria",
    "pernambuco", "vitoria-pe", "vitoria pe ", "vitoria (pe)",
]


# "Vitória" como nome de pessoa (Ana Vitória, Kamily Vitória, "para a Fulana Vitória")
NOMES_PESSOA = ("maria ana joao luiza luisa julia sofia sophia alice laura isabel isabela isabella helena clara beatriz "
                "kamily kamilly camila camilly emily emilly emilly ester esther lara lavinia livia manuela gabriela rafaela "
                "mariana eduarda leticia leticia larissa vitor heloisa valentina yasmin jasmin agatha pietra rebeca "
                "anna maite cecilia lorena luana bianca nicole bruna carla paula daniela fernanda giovana amanda").split()
NOME_VITORIA_RE = re.compile(r"\b(?:" + "|".join(NOMES_PESSOA) + r")\s+vitoria\b|\b(?:para|pra)\s+(?:a|o)\s+\w+\s+vitoria\b")


def e_do_vitoria(titulo, texto_extra=""):
    t = " " + re.sub(r"[\u2010-\u2015\-]+", "-", normalizar(titulo)) + " "
    if NOME_VITORIA_RE.search(t):
        return False
    if re.search(r"vitoria\s*-\s*es\b|vitoria\s*\(es\)", t):
        return False
    if "vitoria" not in t and "victoria" not in t:
        return False
    tudo = t + " " + normalizar(texto_extra)
    if t.rstrip().endswith(" es") or " vitoria es" in t:
        return False
    return not any(o in tudo for o in OUTROS_CLUBES)


ANO_RE = re.compile(r"\b(19[5-9]\d|20[0-4]\d)\b")
ANO_CURTO_RE = re.compile(r"\b(\d{2})/(\d{2})\b")
TAM_RE = re.compile(
    r"(?:\btam(?:anho)?\.?\s*:?\s*|\(|\s-\s|\s)(PP|P|M|G|GG|XG|EG|EXG|XGG|G1|G2|G3|\d{1,2}\s?anos)(?=\)|\s|$|,|\.)",
    re.I,
)


def achar_ano(titulo):
    m = ANO_RE.search(titulo or "")
    if m:
        return int(m.group(1))
    m = ANO_CURTO_RE.search(titulo or "")
    if m:
        a = int(m.group(1))
        return 2000 + a if a < 50 else 1900 + a
    return None


def achar_tamanho(titulo):
    m = TAM_RE.search(" " + (titulo or "") + " ")
    if not m:
        return ""
    t = m.group(1).upper().replace(" ", "")
    return "Infantil" if "ANOS" in t else t


def achar_tipo(titulo):
    t = normalizar(titulo)
    if "autografad" in t:
        return "Autografada"
    if "usada em jogo" in t or "de jogo" in t or "match worn" in t:
        return "Usada em jogo"
    if "jogador" in t or re.search(r"(?:\bn[º°o]\.?|#)\s?\d", t):
        return "Jogador"
    if "retro" in t or "reedicao" in t:
        return "Retrô"
    if "treino" in t or "pre-jogo" in t or "pre jogo" in t or "concentracao" in t:
        return "Treino"
    return ""


def para_numero(v):
    if v is None or v == "":
        return None
    if isinstance(v, (int, float)):
        return float(v)
    s = re.sub(r"[^\d,\.]", "", str(v))
    if not s:
        return None
    if "," in s:
        s = s.replace(".", "").replace(",", ".")
    elif re.fullmatch(r"\d{1,3}(\.\d{3})+", s):
        s = s.replace(".", "")  # "1.499" é mil quatrocentos e noventa e nove
    try:
        return float(s)
    except ValueError:
        return None


def anuncio(loja, titulo, url, preco=None, preco_de=None, foto="", disponivel=True, origem="loja"):
    titulo = html.unescape(re.sub(r"\s+", " ", titulo or "")).strip()
    preco = para_numero(preco)
    preco_de = para_numero(preco_de)
    if preco_de and preco and preco_de <= preco:
        preco_de = None
    return {
        "titulo": titulo,
        "loja": loja,
        "url": url,
        "preco": preco,
        "preco_de": preco_de,
        "foto": foto or "",
        "disponivel": bool(disponivel),
        "ano": achar_ano(titulo),
        "tamanho": achar_tamanho(titulo),
        "tipo": achar_tipo(titulo),
        "origem": origem,
    }


def baixar(url, json_=False, tentativas=2):
    ultimo = None
    for i in range(tentativas):
        try:
            r = SESSAO.get(url, timeout=25)
            if r.status_code == 200:
                return r.json() if json_ else r.text
            ultimo = f"HTTP {r.status_code}"
            if r.status_code in (403, 404, 429):
                break
        except Exception as e:  # noqa: BLE001
            ultimo = str(e)[:120]
        time.sleep(2 + i * 3)
    raise RuntimeError(ultimo or "falha ao baixar")


# ---------------------------------------------------------------- leitores por plataforma

def ler_shopify(f):
    """Shopify mostra o catálogo inteiro em /products.json."""
    site, itens = f["site"].rstrip("/"), []
    for pagina in range(1, 40):
        dados = baixar(f"{site}/products.json?limit=250&page={pagina}", json_=True)
        produtos = dados.get("products", [])
        if not produtos:
            break
        for p in produtos:
            if not e_do_vitoria(p.get("title", ""), " ".join(p.get("tags", []) if isinstance(p.get("tags"), list) else [str(p.get("tags", ""))])):
                continue
            variantes = p.get("variants") or [{}]
            disp = [v for v in variantes if v.get("available")]
            v = (disp or variantes)[0]
            fotos = p.get("images") or []
            itens.append(anuncio(
                f["nome"], p.get("title"), f"{site}/products/{p.get('handle')}",
                v.get("price"), v.get("compare_at_price"),
                fotos[0].get("src", "") if fotos else "", bool(disp),
            ))
        time.sleep(1)
    return itens


def ler_woocommerce(f):
    """WooCommerce tem uma API pública da loja em /wp-json/wc/store/v1/products."""
    site, itens = f["site"].rstrip("/"), []
    for termo in ("vitoria", "vitória"):
        for pagina in range(1, 6):
            url = f"{site}/wp-json/wc/store/v1/products?search={quote_plus(termo)}&per_page=100&page={pagina}"
            produtos = baixar(url, json_=True)
            if not produtos:
                break
            for p in produtos:
                nome = html.unescape(p.get("name", ""))
                if not e_do_vitoria(nome):
                    continue
                pr = p.get("prices") or {}
                casas = int(pr.get("currency_minor_unit", 2) or 2)
                div = 10 ** casas
                preco = int(pr["price"]) / div if pr.get("price") else None
                regular = int(pr["regular_price"]) / div if pr.get("regular_price") else None
                fotos = p.get("images") or []
                itens.append(anuncio(
                    f["nome"], nome, p.get("permalink"), preco, regular,
                    fotos[0].get("src", "") if fotos else "",
                    p.get("is_in_stock", True) and p.get("is_purchasable", True),
                ))
            if len(produtos) < 100:
                break
    return itens


JSONLD_RE = re.compile(r'<script[^>]*application/ld\+json[^>]*>(.*?)</script>', re.S | re.I)


def produtos_jsonld(texto):
    """Lê os dados estruturados (schema.org Product) que a maioria das lojas coloca na página."""
    saida = []

    def visitar(o):
        if isinstance(o, list):
            for x in o:
                visitar(x)
        elif isinstance(o, dict):
            tipo = o.get("@type")
            tipos = tipo if isinstance(tipo, list) else [tipo]
            if "Product" in tipos or "ProductGroup" in tipos:
                saida.append(o)
            for chave in ("@graph", "itemListElement", "item", "mainEntity"):
                if chave in o:
                    visitar(o[chave])

    for bloco in JSONLD_RE.findall(texto):
        bloco = bloco.strip()
        try:
            visitar(json.loads(bloco))
        except json.JSONDecodeError:
            try:
                visitar(json.loads(re.sub(r"[\x00-\x1f]", " ", bloco)))
            except json.JSONDecodeError:
                continue
    return saida


def de_jsonld(loja, p, base):
    ofertas = p.get("offers") or p.get("hasVariant") or {}
    if isinstance(ofertas, list):
        lista = [o.get("offers", o) if isinstance(o, dict) else {} for o in ofertas]
    else:
        lista = [ofertas]
    lista = [o for o in lista if isinstance(o, dict)] or [{}]
    disp_lista = [o for o in lista if "instock" in str(o.get("availability", "")).lower()]
    o = (disp_lista or lista)[0]
    preco = o.get("price") or o.get("lowPrice")
    if preco is None and isinstance(o.get("priceSpecification"), (dict, list)):
        ps = o["priceSpecification"]
        ps = ps[0] if isinstance(ps, list) else ps
        preco = ps.get("price")
    disponivel = True if not any("availability" in x for x in lista) else bool(disp_lista)
    foto = p.get("image")
    if isinstance(foto, list):
        foto = foto[0] if foto else ""
    if isinstance(foto, dict):
        foto = foto.get("url") or foto.get("contentUrl") or ""
    url = p.get("url") or o.get("url") or p.get("@id") or base
    return anuncio(loja, p.get("name", ""), urljoin(base, url), preco, None, foto or "", disponivel)


def ler_paginas(f):
    """Nuvemshop, Loja Integrada e outras: lê páginas de busca/categoria."""
    site, itens, abriu, erro = f["site"].rstrip("/"), [], False, None
    for caminho in f.get("paginas", []):
        for pagina in range(1, 8):
            url = site + caminho
            if pagina > 1:
                url += ("&" if "?" in url else "?") + f"page={pagina}"
            try:
                texto = baixar(url)
                abriu = True
            except RuntimeError as e:
                erro = erro or e
                break
            achados = [de_jsonld(f["nome"], p, url) for p in produtos_jsonld(texto)]
            achados = [a for a in achados if a["titulo"] and e_do_vitoria(a["titulo"])]
            novos = [a for a in achados if a["url"] not in {i["url"] for i in itens}]
            itens.extend(novos)
            if not novos:
                break
            time.sleep(1)
    if not abriu:
        raise erro or RuntimeError("nenhuma página abriu")
    return itens


def ler_wix(f):
    """Wix: a busca só abre no navegador, então o robô usa o mapa do site (sitemap)
    para achar os produtos com "vitoria" no endereço e lê cada um."""
    site, itens = f["site"].rstrip("/"), []
    mapas = [f"{site}/store-products-sitemap.xml"]
    try:
        indice = baixar(f"{site}/sitemap.xml")
        mapas += [m for m in re.findall(r"<loc>([^<]+)</loc>", indice) if "product" in m and m not in mapas]
    except RuntimeError:
        pass
    enderecos = set()
    for m in mapas:
        try:
            xml = baixar(m)
        except RuntimeError:
            continue
        for loc in re.findall(r"<loc>([^<]+)</loc>", xml):
            slug = normalizar(loc.rsplit("/", 1)[-1].replace("-", " "))
            if "/product-page/" in loc and "vitoria" in slug and e_do_vitoria(slug):
                enderecos.add(html.unescape(loc))
    if not enderecos and len(mapas) <= 1:
        raise RuntimeError("mapa do site não encontrado")
    for loc in sorted(enderecos):
        try:
            texto = baixar(loc)
        except RuntimeError:
            continue
        prods = produtos_jsonld(texto)
        if prods:
            a = de_jsonld(f["nome"], prods[0], loc)
            a["url"] = loc
            if not a["foto"]:
                og = re.search(r'<meta[^>]+property="og:image"[^>]+content="([^"]+)"', texto)
                a["foto"] = html.unescape(og.group(1)) if og else ""
            if e_do_vitoria(a["titulo"]):
                itens.append(a)
        time.sleep(1)
    return itens


def jina(url, tentativas=2):
    """Jina Reader: abre a página por um leitor gratuito (a OLX não bloqueia). Limite: 20 páginas por minuto."""
    ultimo = None
    for i in range(tentativas):
        try:
            r = requests.get("https://r.jina.ai/" + url, timeout=90, headers={"X-Return-Format": "markdown"})
            if r.status_code == 200 and len(r.text) > 500:
                return r.text
            ultimo = f"HTTP {r.status_code}"
        except requests.RequestException as e:
            ultimo = str(e)
        time.sleep(6)
    raise RuntimeError(f"Jina não abriu: {ultimo}")


def ler_olx_jina(f):
    """OLX pelo Jina Reader (grátis): lê as primeiras páginas da busca, com preço, preço riscado, foto e cidade."""
    # (termo, ordem, máximo de páginas): "&sf=1" = mais recentes primeiro (é onde mais aparece camisa do Vitória)
    buscas = f.get("buscas_jina") or [("camisa vitoria", "&sf=1", 30), ("camisa vitoria", "", 3), ("camisa vitoria antiga", "", 3),
                                      ("camisa vitoria de jogo", "", 3), ("camisa ec vitoria", "", 3), ("manto vitoria", "", 2)]
    itens, vistos = [], set()
    for termo, ordem, maximo in [(b, "", 3) if isinstance(b, str) else tuple(b) for b in buscas]:
      vazias = 0
      for n in range(1, maximo + 1):
        url = f"https://www.olx.com.br/brasil?q={quote_plus(termo)}{ordem}" + (f"&o={n}" if n > 1 else "")
        try:
            txt = jina(url)
        except RuntimeError as e:
            print(f"     OLX pelo Jina ({termo}): {e}")
            break
        if n == 1:
            tm = re.search(r"([\d\.]+)\s+(?:resultados?|an[uú]ncios? encontrados?)", txt, re.I)
            print(f"     OLX, '{termo}'{' (recentes)' if ordem else ''}: a busca mostra {tm.group(1) if tm else '(total não aparece na página)'} resultados")
        blocos = re.split(r"\n#{1,3} (?=\[)", txt)
        achou = 0
        for bl in blocos[1:]:
            m = re.match(r"\[([^\]]{3,200})\]\((https?://[^)\s]*olx\.com\.br/[^)\s]+)", bl)
            if not m:
                continue
            titulo, link = re.sub(r"\s+", " ", m.group(1)).strip(), m.group(2).split("?")[0]
            if not OLX_ANUNCIO.search(link) or link in vistos or not e_do_vitoria(titulo):
                continue
            vistos.add(link)
            achou += 1
            corpo = bl.split("\n* * *")[0]
            pm = re.search(r"^#{2,4} R\$\s?([\d\.]+(?:,\d{2})?)", corpo, re.M) or PRECO_RE.search(corpo[:600])
            dm = re.search(r"^R\$\s?([\d\.]+(?:,\d{2})?)\s*\n#{2,4} R\$", corpo, re.M)
            fm = re.search(r"!\[[^\]]*\]\((https://img\.olx\.com\.br/[^)\s]+)", corpo)
            item = anuncio(f["nome"], titulo, link, pm.group(1) if pm else None, dm.group(1) if dm else None,
                           fm.group(1) if fm else "", True, "buscador")
            lm = re.search(r"sem juros\s*\n([^\n#\[!]{3,60}, [^\n#\[!]{2,60})\n", corpo)
            item["local"] = lm.group(1).strip() if lm else ""
            itens.append(item)
        na_pagina = len({re.match(r"\[[^\]]{3,200}\]\((https?://[^)\s]*olx\.com\.br/[^)\s?]+)", b).group(1)
                         for b in blocos[1:] if re.match(r"\[[^\]]{3,200}\]\((https?://[^)\s]*olx\.com\.br/[^)\s?]+)", b)})
        print(f"     OLX pelo Jina, '{termo}'{' (recentes)' if ordem else ''} página {n}: {achou} anúncios novos do Vitória (de {na_pagina} na página)")
        time.sleep(4)
        vazias = vazias + 1 if achou == 0 else 0
        if vazias >= 3 or (achou == 0 and n == 1):
            break
    if not itens:
        raise RuntimeError("Jina abriu a OLX mas não achou anúncios")
    return itens


def ler_olx(f):
    try:
        return ler_olx_direto(f)
    except Exception as e:  # noqa: BLE001
        try:
            itens = ler_olx_jina(f)
            if itens:
                return itens
        except Exception as e3:  # noqa: BLE001
            print(f"     OLX pelo Jina falhou: {e3}")
        try:
            itens = ler_olx_extract(f)
            if itens:
                return itens
        except Exception as e2:  # noqa: BLE001
            print(f"     OLX pelo leitor de páginas falhou: {e2}")
        itens = via_buscador(f, "olx.com.br", OLX_ANUNCIO)
        if itens is None:
            raise RuntimeError(f"{e}; sem chave do buscador")
        return itens


def ler_olx_extract(f):
    """OLX: pede ao Tavily para abrir as páginas de busca da OLX (a OLX bloqueia o GitHub).
    5 páginas = 1 crédito. Lê os links e preços da página inteira, não só o que o Google conhece."""
    chave_api = os.environ.get("TAVILY_API_KEY")
    if not chave_api:
        return []
    if not hora_do_buscador():
        raise RuntimeError("fora do horário do buscador")
    termo = f.get("busca_pagina", "camisa vitoria")
    urls = [f"https://www.olx.com.br/brasil?q={quote_plus(termo)}" + (f"&o={n}" if n > 1 else "")
            for n in range(1, f.get("paginas", 5) + 1)]
    if not cota_ok(2 * ((len(urls) + 4) // 5)):
        raise RuntimeError("cota do dia do buscador já usada")
    r = requests.post("https://api.tavily.com/extract", timeout=150,
                      headers={"Authorization": f"Bearer {chave_api}"},
                      json={"urls": urls, "extract_depth": "advanced", "format": "markdown"})
    USO_BUSCADOR["creditos"] += 2 * ((len(urls) + 4) // 5)
    if r.status_code != 200:
        raise RuntimeError(f"leitor recusou (HTTP {r.status_code})")
    corpo = r.json()
    itens, vistos = [], set()
    for res in corpo.get("results", []):
        txt = res.get("raw_content") or ""
        print(f"     página OLX lida: {res.get('url')} ({len(txt)} letras)")
        blocos = re.split(r"\n#{1,3} (?=\[)", txt)
        for bl in blocos[1:]:
            m = re.match(r"\[([^\]]{3,200})\]\((https?://[^)\s]*olx\.com\.br/[^)\s]+)(?:\s+\"[^\"]*\")?\)", bl)
            if not m:
                continue
            titulo, link = re.sub(r"\s+", " ", m.group(1)).strip(), m.group(2).split("?")[0]
            if not OLX_ANUNCIO.search(link) or link in vistos or not e_do_vitoria(titulo):
                continue
            vistos.add(link)
            pm = PRECO_RE.search(bl[:600])
            fm = re.search(r"!\[[^\]]*\]\((https://img\.olx\.com\.br/[^)\s]+)", bl)
            item = anuncio(f["nome"], titulo, link, pm.group(1) if pm else None, None,
                           fm.group(1) if fm else "", True, "buscador")
            lm = re.search(r"R\$[^\n]*\n(?:[^\n]*(?:sem juros|x de)[^\n]*\n)?\s*\n?([^\n#\[!]{3,60}, [^\n#\[!]{2,60})\n", bl)
            item["local"] = lm.group(1).strip() if lm else ""
            itens.append(item)
    for fr in corpo.get("failed_results", []):
        print(f"     página OLX falhou: {fr}")
    if not itens and corpo.get("results"):
        t0 = corpo["results"][0].get("raw_content") or ""
        i = t0.find("R$")
        print("     amostra:", t0[max(0, i - 1500):i + 600].replace("\n", " | "))
    return itens


def ler_olx_direto(f):
    """OLX: lê os dados que a própria página de busca traz (__NEXT_DATA__)."""
    itens, vistos = [], set()
    for termo in f.get("buscas", []):
        url = f"https://www.olx.com.br/brasil?q={quote_plus(termo)}"
        texto = baixar(url)
        m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', texto, re.S)
        if not m:
            raise RuntimeError("página da OLX sem dados (provável bloqueio)")
        dados = json.loads(m.group(1))
        anuncios = (dados.get("props", {}).get("pageProps", {}) or {}).get("ads", []) or []
        for a in anuncios:
            titulo, link = a.get("subject") or a.get("title"), a.get("url") or a.get("friendlyUrl")
            if not titulo or not link or link in vistos or not e_do_vitoria(titulo):
                continue
            vistos.add(link)
            foto = a.get("thumbnail") or ((a.get("images") or [{}])[0] or {}).get("original", "")
            item = anuncio(f["nome"], titulo, link, a.get("price") or a.get("priceValue"), a.get("oldPrice"), foto, True)
            loc = a.get("location") or a.get("locationDetails") or ""
            if isinstance(loc, dict):
                loc = ", ".join(x for x in (loc.get("municipality"), loc.get("uf")) if x)
            item["local"] = loc if isinstance(loc, str) else ""
            itens.append(item)
        time.sleep(3)
    return itens


def token_mercadolivre():
    cid, segredo = os.environ.get("ML_CLIENT_ID"), os.environ.get("ML_CLIENT_SECRET")
    if not cid or not segredo:
        return None
    r = requests.post("https://api.mercadolibre.com/oauth/token", timeout=25, data={
        "grant_type": "client_credentials", "client_id": cid, "client_secret": segredo,
    })
    if r.status_code != 200:
        raise RuntimeError(f"Mercado Livre recusou a chave (HTTP {r.status_code})")
    return r.json().get("access_token")


def ler_mercadolivre_site(f):
    """Sem chave da API: lê as páginas de busca públicas (lista.mercadolivre.com.br)."""
    itens, vistos = [], set()
    for termo in f.get("buscas", []):
        url = "https://lista.mercadolivre.com.br/" + quote_plus(normalizar(termo)).replace("+", "-")
        texto = baixar(url)
        achou = 0
        for p in produtos_jsonld(texto):
            a = de_jsonld(f["nome"], p, url)
            if a["titulo"] and a["url"] not in vistos and e_do_vitoria(a["titulo"]):
                vistos.add(a["url"]); itens.append(a); achou += 1
        if not achou:
            # Formato alternativo: cartões "poly-card" com título, link e preço
            for bloco in re.findall(r'<li class="ui-search-layout__item.*?</li>', texto, re.S)[:60]:
                m = re.search(r'<a[^>]+href="(https://[^"]+)"[^>]*>([^<]{6,200})</a>', bloco)
                if not m:
                    continue
                link, titulo = m.group(1).split("#")[0], html.unescape(m.group(2))
                preco = re.search(r'andes-money-amount__fraction[^>]*>([\d\.]+)<', bloco)
                foto = re.search(r'<img[^>]+(?:data-src|src)="(https://http2\.mlstatic[^"]+)"', bloco)
                if link in vistos or not e_do_vitoria(titulo):
                    continue
                vistos.add(link)
                itens.append(anuncio(f["nome"], titulo, link, preco.group(1) if preco else None, None,
                                     foto.group(1) if foto else "", True))
        time.sleep(3)
    if not itens:
        raise RuntimeError("página do Mercado Livre sem anúncios legíveis (provável bloqueio)")
    return itens


def ler_mercadolivre(f):
    token = token_mercadolivre()
    if not token:
        try:
            return ler_mercadolivre_site(f)
        except Exception as e:  # noqa: BLE001
            itens = via_buscador(f, "mercadolivre.com.br", ML_ANUNCIO)
            if itens is None:
                raise RuntimeError(f"{e}; sem chave do buscador")
            return itens
    itens, vistos = [], set()
    for termo in f.get("buscas", []):
        for inicio in (0, 50, 100):
            r = requests.get(
                "https://api.mercadolibre.com/sites/MLB/search",
                params={"q": termo, "offset": inicio, "limit": 50},
                headers={"Authorization": f"Bearer {token}"}, timeout=25,
            )
            if r.status_code != 200:
                raise RuntimeError(f"busca do Mercado Livre recusada (HTTP {r.status_code})")
            resultados = r.json().get("results", [])
            for p in resultados:
                if p.get("permalink") in vistos or not e_do_vitoria(p.get("title", "")):
                    continue
                vistos.add(p.get("permalink"))
                foto = (p.get("thumbnail") or "").replace("-I.jpg", "-O.jpg").replace("http://", "https://")
                item = anuncio(f["nome"], p.get("title"), p.get("permalink"), p.get("price"),
                               p.get("original_price"), foto, True)
                if p.get("condition") == "used" and not item["tipo"]:
                    item["tipo"] = "Usada"
                itens.append(item)
            if len(resultados) < 50:
                break
    return itens


OLX_ANUNCIO = re.compile(r"olx\.com\.br/.+-\d{7,}(?:[/?#]|$)")
ML_ANUNCIO = re.compile(r"(produto\.mercadolivre\.com\.br/MLB-?\d+|mercadolivre\.com\.br/.+/(?:p|up)/MLBU?\d+)", re.I)
PRECO_RE = re.compile(r"R\$\s?([\d\.]+(?:,\d{2})?)")


def via_buscador(f, dominio, padrao):
    """Pergunta ao Tavily (busca gratuita, 1.000 créditos/mês) pelos anúncios que os buscadores conhecem."""
    chave = os.environ.get("TAVILY_API_KEY")
    if not chave:
        return None
    # Cota grátis do buscador: só 4 rodadas por dia (ou quando rodar na mão), com trava mensal.
    if not hora_do_buscador():
        raise RuntimeError("buscador só roda às " + ", ".join(f"{h}h" for h in HORAS_BUSCADOR) + " (cota grátis)")
    if not cota_ok(len(f.get("buscas", []))):
        raise RuntimeError("cota do dia do buscador já usada")
    itens, vistos = [], set()
    for termo in f.get("buscas", []):
        r = requests.post("https://api.tavily.com/search", timeout=40,
                          headers={"Authorization": f"Bearer {chave}"},
                          json={"query": termo, "include_domains": [dominio], "max_results": 20,
                                "search_depth": "basic", "country": "brazil"})
        USO_BUSCADOR["creditos"] += 1
        if r.status_code != 200:
            raise RuntimeError(f"buscador recusou (HTTP {r.status_code})")
        for res in r.json().get("results", []):
            url = (res.get("url") or "").split("#")[0].split("?")[0]
            titulo = re.sub(r"\s*[\|\-–]\s*(OLX|Mercado Livre).*$", "", res.get("title") or "", flags=re.I)
            if not padrao.search(url) or url in vistos or not e_do_vitoria(titulo):
                print(f"     ignorado ({dominio}): {url[:90]} | {titulo[:50]}")
                continue
            vistos.add(url)
            # o resumo do buscador costuma trazer parcelas ou preços de outros anúncios da página,
            # então o preço fica em branco ("Ver preço") para não mostrar valor errado
            itens.append(anuncio(f["nome"], titulo, url, None, None, "", True, "buscador"))
        time.sleep(1)
    return itens


LEITORES = {
    "shopify": ler_shopify, "woocommerce": ler_woocommerce, "nuvemshop": ler_paginas,
    "pagina": ler_paginas, "wix": ler_wix, "olx": ler_olx, "mercadolivre": ler_mercadolivre,
}


# ---------------------------------------------------------------- juntar com o histórico

def chave(url):
    p = urlparse(url or "")
    return (p.netloc.replace("www.", "") + p.path).rstrip("/").lower()


def juntar(antigos, novos_por_fonte, fontes_ok, agora):
    hoje = agora.strftime("%Y-%m-%d")
    mapa = {chave(a["url"]): a for a in antigos}
    for loja, itens in novos_por_fonte.items():
        for n in itens:
            k = chave(n["url"])
            velho = mapa.get(k)
            if velho:
                n["desde"] = velho.get("desde", hoje)
                n["foto"] = n["foto"] or velho.get("foto", "")
                if velho.get("preco") and n.get("preco") and abs(velho["preco"] - n["preco"]) > 0.01:
                    n["preco_anterior"] = velho["preco"]
                elif velho.get("preco_anterior"):
                    n["preco_anterior"] = velho["preco_anterior"]
                if n["disponivel"]:
                    n.pop("vendida_em", None)
                else:
                    n["vendida_em"] = velho.get("vendida_em") or hoje
            else:
                n["desde"] = hoje
                if not n["disponivel"]:
                    n["vendida_em"] = hoje
            n["visto_em"] = hoje
            mapa[k] = n
    limite = (agora - timedelta(days=DIAS_GUARDAR_VENDIDAS)).strftime("%Y-%m-%d")
    resultado = []
    for k, a in mapa.items():
        # link que não é de um anúncio de verdade (página de busca) não entra
        if (a["loja"] == "OLX" and not OLX_ANUNCIO.search(a["url"])) or (a["loja"] == "Mercado Livre" and not ML_ANUNCIO.search(a["url"])):
            continue
        de_busca = a["loja"] in LOJAS_DE_BUSCA and a.get("origem") != "buscador"
        limite_sumido = (agora - timedelta(days=DIAS_SUMIDO_BUSCA)).strftime("%Y-%m-%d")
        # Anúncio de busca marcado como vendido só porque não apareceu numa leitura: volta enquanto foi visto há pouco
        if de_busca and not a.get("disponivel") and a.get("vendida_em") and a.get("visto_em", "") >= limite_sumido:
            a["disponivel"] = True
            a.pop("vendida_em", None)
        # Sumiu de uma loja que foi lida com sucesso hoje: considera vendida
        if a["loja"] in fontes_ok and a.get("visto_em") != hoje and a.get("disponivel"):
            limite_busca = (agora - timedelta(days=14)).strftime("%Y-%m-%d")
            if a.get("origem") == "buscador":
                vendida = a.get("visto_em", hoje) < limite_busca
            elif de_busca:
                vendida = a.get("visto_em", hoje) < limite_sumido
            else:
                vendida = True  # loja lida por inteiro: se sumiu, saiu do catálogo
            if vendida:
                a["disponivel"] = False
                a["vendida_em"] = hoje
        if not a["disponivel"] and a.get("vendida_em", hoje) < limite:
            continue
        resultado.append(a)
    resultado.sort(key=lambda a: (not a["disponivel"], a.get("desde", "")), reverse=False)
    return resultado


# ---------------------------------------------------------------- bloqueios (rival, réplica, links)

# Jeitos normais de escrever "Vitória da Bahia" ou o endereço do vendedor: não contam como Bahia
BAHIA_PERMITIDA = re.compile(
    r"\bvitoria (?:da |de |do )?(?:bahia|ba)\b|\bsalvador (?:bahia|ba)\b|\b(?:estado|interior) da bahia\b")
BAHIA_RIVAL = re.compile(r"\b(?:bahia|bahea|baea|bahiaa)\b")


def carregar_bloqueios():
    try:
        b = json.load(open(ARQ_BLOQUEIOS, encoding="utf-8"))
    except (OSError, ValueError):
        b = {}
    return {
        "palavras": [normalizar(x) for x in b.get("palavras_bloqueadas", []) if x],
        "bloqueados": {chave(u) for u in b.get("links_bloqueados", []) if u},
        "liberados": {chave(u) for u in b.get("links_liberados", []) if u},
    }


# Coisas que não são camisa nem item do Vitória e aparecem só porque o título tem "vitória" (ex.: rodas "Gold Vitoria")
NAO_E_CAMISA = re.compile(
    r" (?:rodas?|aro \d+|pneus?|calotas?|carros?|automotiv\w*|honda|civic|volkswagen|chevrolet|toyota|hyundai|"
    r"motos?|motocicleta|volante|farol|retrovisor|parachoque|para choque|livros?|dedeira|chaveiro automotivo) ")
# No Mercado Livre e na OLX a busca traz de tudo: lá só entra o que tem cara de camisa ou de peça do clube
CARA_DE_CAMISA = re.compile(
    r" (?:camisas?|camiseta|manto|uniforme|jaqueta|agasalho|blusa|regata|polo|shorts?|calcao|meiao|bone|moletom|"
    r"corta vento|casaco|kit|conjunto|body|baby ?look|infantil|goleiro|treino|jogo|cachecol|toalha|bandeira|"
    r"ec vitoria|esporte clube vitoria|leao|rubro negro|volt|penalty|topper|dellerba|kappa|umbro|diadora|lotto|puma|"
    r"adidas|nike|super bolla|finta|asics|retro|original|oficial|licenciad\w*|basquete|premium|"
    r"(?:19|20)\d\d|pp|p|m|g|gg|xg|xgg|eg) ")


# Regra do Jorge: "nada de política sobe". Nomes, eleição, partido e as estampas do gráfico da eleição.
POLITICA = re.compile(
    r" (?:lula|lulinha|bolsonaro|bolsonarista|petista|lulista|janja|haddad|alckmin|eleicao|eleicoes|eleitoral|eleito|"
    r"politica|politico|partido|presidente|presidencial|aviao da fuga|fugiu|faz o l|anistia|golpe|comunista|"
    r"grafico|graficos|64 256|51 79) ")


# Outro clube no título de anúncio do ML/OLX (ex.: "Camisa Botafogo Vitória Preta"): não é camisa do Leão
OUTRO_CLUBE_BR = re.compile(
    r" (?:botafogo|flamengo|mengo|fluminense|vasco|corinthians|timao|palmeiras|santos|gremio|cruzeiro|"
    r"atletico mineiro|atletico mg|galo|sport recife|fortaleza|ceara|juventude|coritiba|goias|guimaraes) ")


def motivo_bloqueio(a, regras):
    """Diz por que o anúncio não deve aparecer no site (ou None se está liberado)."""
    k = chave(a.get("url"))
    if k in regras["liberados"]:
        return None
    if k in regras["bloqueados"]:
        return "bloqueado manualmente"
    t = " " + re.sub(r"[^a-z0-9]+", " ", normalizar(a.get("titulo"))) + " "
    for palavra in regras["palavras"]:
        if " " + palavra in t:
            return "palavra bloqueada: " + palavra
    if BAHIA_RIVAL.search(BAHIA_PERMITIDA.sub(" ", t)):
        return "cita o Bahia"
    if POLITICA.search(t):
        return "política"
    if " sc vitoria " in t or " vitoria sc " in t or " sport clube vitoria " in t:
        return "Vitória SC (Portugal), não é o Leão"
    so_tit = " " + re.sub(r"[^a-z0-9]+", " ", normalizar(re.split(r" - (?:roupas|esportes)", a.get("titulo") or "", flags=re.I)[0])) + " "
    if re.search(r" (?:pernambuco|tabocas|vitoria pe|santo antao) ", so_tit):
        return "Vitória de Pernambuco, não é o Leão"
    # na OLX o título vem com " - Roupas Esportivas - Bairro, Cidade": o bairro (Flamengo, Santos) não conta
    so_titulo = " " + re.sub(r"[^a-z0-9]+", " ", normalizar(re.split(r" - (?:roupas|esportes)", a.get("titulo") or "", flags=re.I)[0])) + " "
    if a.get("loja") in LOJAS_DE_BUSCA and OUTRO_CLUBE_BR.search(so_titulo):
        return "outro clube no título"
    if NAO_E_CAMISA.search(t):
        return "não é camisa nem item do Vitória"
    if a.get("loja") in LOJAS_DE_BUSCA and not CARA_DE_CAMISA.search(t):
        return "não parece camisa nem item do Vitória"
    return None


def separar_bloqueados(anuncios):
    regras = carregar_bloqueios()
    visiveis, ocultos = [], []
    for a in anuncios:
        m = motivo_bloqueio(a, regras)
        if m:
            ocultos.append({"motivo": m, "titulo": a.get("titulo"), "loja": a.get("loja"), "url": a.get("url")})
        else:
            visiveis.append(a)
    with open(ARQ_OCULTOS, "w", encoding="utf-8") as fh:
        json.dump({"_obs": "Anúncios escondidos do site. Para liberar um, cole o link em links_liberados no bloqueios.json.",
                   "ocultos": ocultos}, fh, ensure_ascii=False, indent=1)
    print(f"Bloqueios: {len(ocultos)} anúncios escondidos (lista em robo/ocultos.json)")
    return visiveis


def preco_da_pagina(txt, titulo):
    """Preço principal da página de um anúncio: o primeiro "R$" logo depois do título,
    ignorando parcelas ("10x de R$ ...") e valores fora do normal para camisa."""
    if not txt:
        return None
    base = normalizar(txt)
    chave_t = normalizar(titulo)[:25]
    ini = base.find(chave_t) if chave_t else -1
    trecho = txt[ini:ini + 2500] if ini >= 0 else txt[:3000]
    for m in PRECO_RE.finditer(trecho):
        antes = trecho[max(0, m.start() - 25):m.start()].lower().split("\n")[-1]  # só a mesma linha
        if re.search(r"\d+\s?x|x de|parcela|frete|economize|desconto de", antes):
            continue
        bruto = m.group(1)
        try:
            v = float(bruto.replace(".", "").replace(",", ".")) if "," in bruto else float(bruto.replace(".", ""))
        except ValueError:
            continue
        if 15 <= v <= 20000:
            return v
    return None


def completar_olx_jina(anuncios, maximo=12):
    """Anúncios da OLX sem preço ou sem foto: abre a página de cada um pelo Jina (grátis)."""
    hoje = datetime.now(FUSO).strftime("%Y-%m-%d")

    def tenta(a, campo):
        # até 2 tentativas no dia, por no máximo 7 dias
        return a.get(campo + "_dia") != hoje or a.get(campo, 0) < 2

    fila = [a for a in anuncios if a.get("disponivel") and a.get("loja") == "OLX" and a.get("desde", hoje) >= (datetime.now(FUSO) - timedelta(days=60)).strftime("%Y-%m-%d")
            and ((not a.get("preco") and tenta(a, "preco_tentativas_jina") and a.get("preco_dias_jina", 0) < 7)
                 or (not a.get("foto") and tenta(a, "foto_tentativas_jina") and a.get("foto_dias_jina", 0) < 7))][:maximo]
    for a in fila:
        try:
            txt = jina(a["url"], tentativas=1)
        except RuntimeError as e:
            print("   OLX (Jina):", e)
            txt = ""
        for campo, dias in (("preco_tentativas_jina", "preco_dias_jina"), ("foto_tentativas_jina", "foto_dias_jina")):
            if a.get(campo + "_dia") != hoje:
                a[campo + "_dia"], a[campo], a[dias] = hoje, 0, a.get(dias, 0) + 1
        if not a.get("preco"):
            a["preco_tentativas_jina"] = a.get("preco_tentativas_jina", 0) + 1
            v = preco_da_pagina(txt, a["titulo"])
            if v:
                a["preco"] = v
                print(f"   preço (Jina): R$ {v:.2f} |", a["titulo"][:40])
        if not a.get("foto"):
            a["foto_tentativas_jina"] = a.get("foto_tentativas_jina", 0) + 1
            fm = re.search(r"https://img\.olx\.com\.br/[^)\s\"']+", txt)
            if fm:
                a["foto"] = fm.group(0)
                print("   foto (Jina):", a["titulo"][:40])
        time.sleep(3.5)


UA_CELULAR = {"User-Agent": "Mozilla/5.0 (Linux; Android 13) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120 Mobile Safari/537.36",
              "Accept-Language": "pt-BR,pt;q=0.9"}


def completar_fotos_ml_direto(anuncios, maximo=12):
    """Mercado Livre sem foto: abre a página do anúncio e pega a foto de capa (og:image).
    Não usa o buscador, então não gasta crédito e roda em toda rodada. Tenta no máximo 3 vezes por anúncio."""
    fila = [a for a in anuncios if a.get("disponivel") and a.get("loja") == "Mercado Livre"
            and not a.get("foto") and a.get("foto_tentativas_pagina", 0) < 3][:maximo]
    achou = 0
    for a in fila:
        a["foto_tentativas_pagina"] = a.get("foto_tentativas_pagina", 0) + 1
        try:
            r = requests.get(a["url"], headers=UA_CELULAR, timeout=25, allow_redirects=True)
        except requests.RequestException:
            continue
        if r.status_code != 200:
            continue
        m = re.search(r'<meta[^>]+property=["\']og:image["\'][^>]+content=["\']([^"\']+)', r.text) or \
            re.search(r'<meta[^>]+content=["\']([^"\']+)["\'][^>]+property=["\']og:image', r.text)
        foto = html.unescape(m.group(1)).replace("http://", "https://") if m else ""
        if re.search(r"mlstatic\.com/D_", foto) and not re.search(r"logo|icon|sprite", foto, re.I):
            a["foto"] = foto
            achou += 1
            print("   foto (página do ML):", a["titulo"][:40])
        time.sleep(2)
    if fila:
        print(f"   fotos do Mercado Livre pela página: {achou} de {len(fila)}")


def completar_fotos(anuncios, maximo=5):
    """Anúncios da OLX e do Mercado Livre que vieram sem foto: pede ao Tavily para abrir a página de cada um
    e pega a primeira foto. Tenta no máximo 2 vezes por anúncio e só gasta crédito se houver cota."""
    chave_api = os.environ.get("TAVILY_API_KEY")
    if not chave_api:
        return
    if not hora_do_buscador():
        return
    def falta_foto(a):
        return not a.get("foto") and a.get("foto_tentativas", 0) < 2

    def falta_preco(a):
        return not a.get("preco") and a.get("preco_tentativas", 0) < 1

    fila = [a for a in anuncios if a.get("disponivel") and a.get("loja") == "Mercado Livre"
            and (falta_foto(a) or falta_preco(a))][:maximo]
    for i in range(0, len(fila), 5):
        lote = fila[i:i + 5]
        if not cota_ok(2):
            print("   fotos/preços: cota do dia já usada")
            return
        try:
            r = requests.post("https://api.tavily.com/extract", timeout=120,
                              headers={"Authorization": f"Bearer {chave_api}"},
                              json={"urls": [a["url"] for a in lote], "extract_depth": "advanced" if any(a.get("foto_tentativas", 0) >= 1 for a in lote) else "basic", "include_images": True})
        except requests.RequestException as e:
            print("   fotos: falhou", e)
            return
        USO_BUSCADOR["creditos"] += 2 if any(a.get("foto_tentativas", 0) >= 1 for a in lote) else 1
        for a in lote:
            if not a.get("foto"):
                a["foto_tentativas"] = a.get("foto_tentativas", 0) + 1
            if not a.get("preco"):
                a["preco_tentativas"] = a.get("preco_tentativas", 0) + 1
        if r.status_code != 200:
            print("   fotos: leitor recusou", r.status_code)
            continue
        for res in r.json().get("results", []):
            alvo = next((a for a in lote if chave(a["url"]) == chave(res.get("url", ""))), None)
            if not alvo:
                continue
            if not alvo.get("preco"):
                v = preco_da_pagina(res.get("raw_content") or "", alvo["titulo"])
                if v:
                    alvo["preco"] = v
                    print(f"   preço encontrado: R$ {v:.2f} |", alvo["titulo"][:40])
            for img in ([] if alvo.get("foto") else (res.get("images") or [])):
                u = img if isinstance(img, str) else (img.get("url") or "")
                if re.search(r"img\.olx\.com\.br/|mlstatic\.com/D_(NQ_NP|Q_NP|NQ_)", u) and not re.search(r"logo|icon|sprite", u):
                    alvo["foto"] = u
                    print("   foto encontrada:", alvo["titulo"][:40])
                    break


def main():
    agora = datetime.now(FUSO)
    fontes = json.load(open(ARQ_FONTES, encoding="utf-8"))["fontes"]
    antigos = {}
    if os.path.exists(ARQ_DADOS):
        antigos = json.load(open(ARQ_DADOS, encoding="utf-8"))
    status_antigo = {s["nome"]: s for s in antigos.get("fontes", [])}
    uso = antigos.get("buscador_uso") or {}
    USO_BUSCADOR["mes"] = agora.strftime("%Y-%m")
    USO_BUSCADOR["creditos"] = uso.get("creditos", 0) if uso.get("mes") == USO_BUSCADOR["mes"] else 0
    USO_BUSCADOR["dia"] = agora.strftime("%Y-%m-%d")
    USO_BUSCADOR["inicio_dia"] = (uso.get("inicio_dia", USO_BUSCADOR["creditos"]) if uso.get("dia") == USO_BUSCADOR["dia"]
                                  else USO_BUSCADOR["creditos"])

    novos, fontes_ok, status = {}, set(), []
    so = set(sys.argv[1:])
    for f in fontes:
        if so and f["nome"] not in so:
            continue
        leitor = LEITORES.get(f["tipo"])
        info = {"nome": f["nome"], "tipo": f["tipo"], "site": f.get("site", "")}
        try:
            itens = leitor(f)
            tinha = sum(1 for a in antigos.get("anuncios", []) if a.get("loja") == f["nome"] and a.get("disponivel"))
            if not itens and tinha >= 2:
                # Loja que tinha várias camisas e hoje voltou vazia: provável mudança no site.
                # Não marca nada como vendido; mantém a lista de ontem.
                raise RuntimeError("leitura voltou vazia; mantida a lista anterior")
            novos[f["nome"]] = itens
            fontes_ok.add(f["nome"])
            info.update(estado="ok", qtd=len(itens), ultima_leitura=agora.strftime("%d/%m/%Y %H:%M"))
            print(f"OK   {f['nome']}: {len(itens)} anúncios")
        except Exception as e:  # noqa: BLE001
            ant = status_antigo.get(f["nome"], {})
            info.update(estado="erro", erro=str(e)[:160], qtd=ant.get("qtd", 0),
                        ultima_leitura=ant.get("ultima_leitura", ""))
            print(f"ERRO {f['nome']}: {e}")
        status.append(info)

    anuncios = juntar(antigos.get("anuncios", []), novos, fontes_ok, agora)
    anuncios = separar_bloqueados(anuncios)
    completar_olx_jina(anuncios)
    completar_fotos_ml_direto(anuncios)
    completar_fotos(anuncios)
    saida = {
        "atualizado_em": agora.strftime("%d/%m/%Y às %H:%M"),
        "fontes": status,
        "buscador_uso": USO_BUSCADOR,
        "anuncios": anuncios,
    }
    os.makedirs(os.path.dirname(ARQ_DADOS), exist_ok=True)
    try:
        import paginas_camisas
        paginas_camisas.gerar(saida["anuncios"])
    except Exception as e:  # noqa: BLE001
        print("Páginas de camisas: falhou", e)
    with open(ARQ_DADOS, "w", encoding="utf-8") as fh:
        json.dump(saida, fh, ensure_ascii=False, indent=1)
    disp = sum(1 for a in anuncios if a["disponivel"])
    print(f"Buscador: {USO_BUSCADOR['creditos']} créditos usados em {USO_BUSCADOR['mes']} (limite {LIMITE_CREDITOS_MES})")
    print(f"\nTotal: {len(anuncios)} anúncios ({disp} disponíveis). Fontes ok: {len(fontes_ok)}/{len(status)}")


if __name__ == "__main__":
    main()
