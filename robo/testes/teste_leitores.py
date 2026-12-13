import re, requests
r = requests.get("https://r.jina.ai/https://www.olx.com.br/brasil?q=camisa+vitoria", timeout=90, headers={"X-Return-Format": "markdown"})
t = r.text
i = t.find("olx.com.br/", t.find("-1") )
m = re.search(r"https://[a-z]{2}\.olx\.com\.br/[^\s)]+-\d{7,}", t)
i = m.start() if m else 0
print("AMOSTRA_INICIO")
print(t[max(0, i - 600): i + 2200])
print("AMOSTRA_FIM")
r2 = requests.get("https://r.jina.ai/https://ba.olx.com.br/grande-salvador/roupas/camisa-do-vitoria-premium-1525303441", timeout=90, headers={"X-Return-Format": "markdown"})
print("ANUNCIO_INICIO"); print(r2.text[:2500]); print("ANUNCIO_FIM")
