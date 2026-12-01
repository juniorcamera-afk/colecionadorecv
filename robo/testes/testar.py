import json, sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import coletar as c
from datetime import datetime

FAKE = {}
def baixar(url, json_=False, tentativas=2):
    for k, v in FAKE.items():
        if k in url:
            return v
    if json_: return [] if "wp-json" in url else {"products": []}
    raise RuntimeError("HTTP 404")
c.baixar = baixar

# Shopify
FAKE["brechofc.com/products.json?limit=250&page=1"] = {"products": [
 {"title": "Vitória 2003 G", "handle": "vitoria-2003-g", "tags": ["Topper"], "variants": [{"price": "529.90", "compare_at_price": None, "available": False}], "images": [{"src": "https://cdn/x.png"}]},
 {"title": "Vitória 2013 M", "handle": "vitoria", "tags": [], "variants": [{"price": "189.90", "compare_at_price": "249.90", "available": True}], "images": []},
 {"title": "Vitória do Espírito Santo 2018", "handle": "ves", "tags": [], "variants": [{"price": "100", "available": True}], "images": []},
 {"title": "Bahia 2004 GG", "handle": "bahia", "tags": [], "variants": [{"price": "349.9", "available": True}], "images": []}]}
r = c.ler_shopify({"nome": "Brechó FC", "site": "https://brechofc.com"})
assert len(r) == 2, r; assert r[0]["disponivel"] is False and r[1]["preco_de"] == 249.9 and r[1]["tamanho"] == "M" and r[0]["ano"] == 2003
print("shopify ok", [(x["titulo"], x["tamanho"], x["ano"]) for x in r])

# Woo
FAKE["vestiariofutebol.com.br/wp-json/wc/store/v1/products?search=vitoria&"] = [
 {"name": "Vit&oacute;ria Kappa 2019 Nº18 P J. Quixadá Usada Em Jogo Original", "permalink": "https://vestiariofutebol.com.br/produto/x/", "prices": {"price": "24300", "regular_price": "24300", "currency_minor_unit": 2}, "images": [{"src": "https://v/img.jpg"}], "is_in_stock": False, "is_purchasable": True},
 {"name": "Vitória da Conquista 2011", "permalink": "https://v/y", "prices": {"price": "100"}, "images": []}]
r = c.ler_woocommerce({"nome": "Vestiário", "site": "https://vestiariofutebol.com.br"})
assert len(r) == 1 and r[0]["preco"] == 243 and not r[0]["disponivel"] and r[0]["tipo"] == "Usada em jogo" and r[0]["tamanho"] == "P", r
print("woo ok", r[0]["titulo"], r[0]["tipo"])

# Nuvemshop JSON-LD
page = '''<html><script type="application/ld+json">{"@context":"https://schema.org","@type":"Product","name":"Vitória 2008 Away Penalty (G)","image":"https://acdn/x.webp","url":"https://www.atroxcasualclub.com/produtos/vitoria-2008/","offers":{"@type":"Offer","price":"399.9","priceCurrency":"BRL","availability":"https://schema.org/InStock"}}</script>
<script type="application/ld+json">{"@type":"Product","name":"Boca Juniors 1996","offers":{"price":"899.9"}}</script>
<script type="application/ld+json">{"@type":"BreadcrumbList"}</script></html>'''
FAKE["atroxcasualclub.com/search/?q=vitoria"] = page
r = c.ler_paginas({"nome": "Atrox", "site": "https://www.atroxcasualclub.com", "paginas": ["/search/?q=vitoria"]})
assert len(r) == 1 and r[0]["preco"] == 399.9 and r[0]["tamanho"] == "G" and r[0]["disponivel"], r
print("nuvemshop ok", r[0]["titulo"])

# Wix
FAKE["futclassics.com.br/store-products-sitemap.xml"] = "<urlset><url><loc>https://www.futclassics.com.br/product-page/vitoria-2018-home-11-erick</loc></url><url><loc>https://www.futclassics.com.br/product-page/vitoria-de-guimaraes-2002</loc></url><url><loc>https://www.futclassics.com.br/product-page/santos-1990</loc></url></urlset>"
FAKE["futclassics.com.br/sitemap.xml"] = "<sitemapindex><sitemap><loc>https://www.futclassics.com.br/store-products-sitemap.xml</loc></sitemap></sitemapindex>"
FAKE["product-page/vitoria-2018-home-11-erick"] = '<script type="application/ld+json">{"@type":"Product","name":"Vitoria 2018 Home #11 Erick","image":[{"url":"https://static.wixstatic.com/a.jpg"}],"offers":{"price":"229.90","availability":"https://schema.org/InStock"}}</script>'
r = c.ler_wix({"nome": "Futclassics", "site": "https://www.futclassics.com.br"})
assert len(r) == 1 and r[0]["preco"] == 229.9 and r[0]["foto"].startswith("https://static") and r[0]["tipo"] == "Jogador", r
print("wix ok", r[0]["titulo"], r[0]["tipo"])

# OLX
nd = {"props": {"pageProps": {"ads": [
 {"subject": "Camisa Vitória BA Penalty Original 2010", "url": "https://sp.olx.com.br/x-1431077042", "price": "R$ 259", "thumbnail": "https://img.olx/1.jpg", "location": "São Paulo - SP"},
 {"subject": "Camisa Vitória de Guimarães - Original", "url": "https://olx/2", "price": "R$ 269"}]}}}
FAKE["olx.com.br/brasil?q="] = '<script id="__NEXT_DATA__" type="application/json">' + json.dumps(nd) + '</script>'
r = c.ler_olx({"nome": "OLX", "buscas": ["camisa vitoria"]})
assert len(r) == 1 and r[0]["preco"] == 259 and r[0]["local"] == "São Paulo - SP", r
print("olx ok", r[0]["titulo"])

# Juntar (histórico)
agora = datetime(2026, 12, 1, 6, tzinfo=c.FUSO)
antigos = [{"titulo": "Velha", "loja": "Brechó FC", "url": "https://brechofc.com/products/velha", "preco": 100, "disponivel": True, "desde": "2026-11-20"},
           {"titulo": "Vitória 2013 M", "loja": "Brechó FC", "url": "https://brechofc.com/products/vitoria", "preco": 199.9, "disponivel": True, "desde": "2026-11-01", "foto": "f.jpg"},
           {"titulo": "OLX velha", "loja": "OLX", "url": "https://sp.olx.com.br/x/camisa-vitoria-1234567890", "preco": 50, "disponivel": True, "desde": "2026-11-01"}]
novos = {"Brechó FC": c.ler_shopify({"nome": "Brechó FC", "site": "https://brechofc.com"})}
j = {chave: a for a in c.juntar(antigos, novos, {"Brechó FC"}, agora) for chave in [a["titulo"]]}
assert j["Velha"]["disponivel"] is False and j["Velha"]["vendida_em"] == "2026-12-01"
assert j["Vitória 2013 M"]["desde"] == "2026-11-01" and j["Vitória 2013 M"]["preco_anterior"] == 199.9 and j["Vitória 2013 M"]["foto"] == "f.jpg"
assert j["OLX velha"]["disponivel"] is True  # OLX falhou hoje: mantém
print("juntar ok")

# filtro
for t, esperado in [("CAMISA E. C. VITÓRIA - THIRD 2011", True), ("Camisa Vitória-ES 2009", False), ("Vitoria FC 2010 Away #10", False), ("Camisa Topper Vitória I 2018", True), ("Shorts Vitória de Setúbal", False)]:
    assert c.e_do_vitoria(t) == esperado, t
print("filtro ok")
print("TUDO OK")

# Buscador (Tavily) simulado
class R:
    status_code=200
    def json(self): return {"results":[
      {"title":"Camisa Vitória BA Penalty Original 2010 Futebol | OLX","url":"https://sp.olx.com.br/sao-paulo/roupas/camisa-vitoria-ba-penalty-original-2010-futebol-1431077042","content":"Camisa Vitória BA Original R$ 259"},
      {"title":"Camisas do Vitória - OLX","url":"https://www.olx.com.br/anuncios/camisas-do-vitoria","content":""},
      {"title":"Camisa Vitória de Guimarães","url":"https://olx.com.br/x-1234567890","content":"R$ 100"}]}
c.requests.post=lambda *a,**k: R()
os.environ["TAVILY_API_KEY"]="teste"
r=c.via_buscador({"nome":"OLX","buscas":["camisa vitoria"]},"olx.com.br",c.OLX_ANUNCIO)
assert len(r)==1 and r[0]["preco"] is None and r[0]["origem"]=="buscador", r
print("buscador ok", r[0]["titulo"])
