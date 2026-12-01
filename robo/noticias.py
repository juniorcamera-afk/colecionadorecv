"""Lê os posts do próprio @colecionadorecv marcados com #noticia e guarda em docs/noticias.json (aba Notícias do site)."""
import json, os, re, sys
from datetime import datetime, timezone
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).parent))
from instagram import meu_id, API  # noqa: E402

SAIDA = Path(__file__).resolve().parent.parent / "docs" / "noticias.json"
MARCA = re.compile(r"#not[ií]cias?\b", re.I)
HASH = re.compile(r"#\w+", re.U)


def limpar(txt):
    return re.sub(r"[ \t]+", " ", HASH.sub("", txt)).strip()


def main():
    tok = os.environ.get("INSTAGRAM_TOKEN", "").strip()
    if not tok:
        print("sem token; não mexo em nada"); return
    ig = meu_id(tok)
    r = requests.get(f"{API}/{ig}/media", params={
        "fields": "caption,media_url,thumbnail_url,permalink,timestamp,media_type", "limit": 50, "access_token": tok}, timeout=40)
    if r.status_code != 200:
        print("erro da Meta; não mexo em nada:", r.text[:200]); return
    itens = []
    for m in r.json().get("data", []):
        leg = m.get("caption") or ""
        if not MARCA.search(leg):
            continue
        linhas = [l for l in limpar(leg).split("\n") if l.strip()]
        if not linhas:
            continue
        foto = m.get("thumbnail_url") if m.get("media_type") == "VIDEO" else m.get("media_url")
        resumo = " ".join(linhas[1:])[:220]
        itens.append({"titulo": linhas[0][:140], "resumo": resumo, "foto": foto, "link": m.get("permalink"),
                      "data": (m.get("timestamp") or "")[:10]})
    itens.sort(key=lambda x: x["data"], reverse=True)
    SAIDA.write_text(json.dumps({"atualizado": datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M"), "noticias": itens[:30]},
                                ensure_ascii=False, indent=1), encoding="utf-8")
    print("notícias:", len(itens))


if __name__ == "__main__":
    main()
