"""Teste: o Jina Reader e o Firecrawl (sem chave) conseguem abrir a OLX e o Mercado Livre?"""
import re
import time

import requests

PAGINAS = {
    "OLX busca": "https://www.olx.com.br/brasil?q=camisa+vitoria",
    "ML busca": "https://lista.mercadolivre.com.br/camisa-vitoria",
    "OLX anúncio": "https://ba.olx.com.br/grande-salvador/roupas/camisa-do-vitoria-premium-1525303441",
    "ML anúncio": "https://produto.mercadolivre.com.br/MLB-4020708609-camisa-vitoria-atleta-concentraco-original-volt-dry-ray-_JM",
}


def resumo(nome, ferramenta, status, txt, seg):
    olx = len(set(re.findall(r"olx\.com\.br/[^\s)\"']+-\d{7,}", txt)))
    ml = len(set(re.findall(r"mercadolivre\.com\.br/MLB-?\d+|/p/MLB\d+", txt)))
    precos = re.findall(r"R\$\s?[\d\.]+(?:,\d{2})?", txt)
    fotos = len(set(re.findall(r"img\.olx\.com\.br/[^\s)\"']+|http2\.mlstatic\.com/D_[^\s)\"']+", txt)))
    bloqueio = bool(re.search(r"captcha|access denied|acesso negado|forbidden|are you a robot|verifique", txt[:3000], re.I))
    print(f"{ferramenta:9} | {nome:12} | HTTP {status} | {len(txt):7} letras | {seg:4.1f}s | anúncios OLX {olx:3} ML {ml:3} | "
          f"preços {len(precos):3} (1º: {precos[0] if precos else '-'}) | fotos {fotos:3} | bloqueio? {bloqueio}")


for nome, url in PAGINAS.items():
    t = time.time()
    try:
        r = requests.get("https://r.jina.ai/" + url, timeout=90, headers={"X-Return-Format": "markdown"})
        resumo(nome, "Jina", r.status_code, r.text, time.time() - t)
    except Exception as e:  # noqa: BLE001
        print("Jina", nome, "ERRO", e)
    time.sleep(4)

for nome, url in PAGINAS.items():
    t = time.time()
    try:
        r = requests.post("https://api.firecrawl.dev/v2/scrape", timeout=120,
                          json={"url": url, "formats": ["markdown"], "onlyMainContent": False})
        try:
            j = r.json()
        except ValueError:
            j = {}
        txt = ((j.get("data") or {}).get("markdown") or "") if isinstance(j, dict) else ""
        if not txt:
            print("Firecrawl resposta:", r.status_code, r.text[:300].replace("\n", " "))
        resumo(nome, "Firecrawl", r.status_code, txt, time.time() - t)
    except Exception as e:  # noqa: BLE001
        print("Firecrawl", nome, "ERRO", e)
    time.sleep(4)
