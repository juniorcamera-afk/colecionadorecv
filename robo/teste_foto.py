import os, re, json, requests
k = os.environ["TAVILY_API_KEY"]
urls = ["https://produto.mercadolivre.com.br/MLB-4020708609-camisa-vitoria-atleta-concentraco-original-volt-dry-ray-_JM",
        "https://www.mercadolivre.com.br/camisa-vitoria-liga-retro-home-original/up/MLBU1745125424"]
for depth in ("basic", "advanced"):
    r = requests.post("https://api.tavily.com/extract", timeout=120, headers={"Authorization": f"Bearer {k}"},
                      json={"urls": urls, "extract_depth": depth, "include_images": True})
    print("==", depth, r.status_code)
    j = r.json()
    print("falhas:", json.dumps(j.get("failed_results"))[:300])
    for res in j.get("results", []):
        raw = res.get("raw_content") or ""
        print(res.get("url")[:70], "| imagens:", (res.get("images") or [])[:5], "| len raw", len(raw))
        print("  mlstatic no texto:", re.findall(r"https?://[^\s)\"']*mlstatic\.com[^\s)\"']*", raw)[:4])
        print("  trecho:", raw[:200].replace("\n", " "))
