"""Posts das lojas do Instagram, via Make (sem token da Meta).

O cenário do Make "Site: posts das lojas do Instagram para a planilha" lê, uma vez por dia, os posts recentes de
10 das 30 lojas (3 grupos que se revezam) e grava na aba "lojas" da planilha do site.
Colunas da aba: coletado, loja, id, data, tipo, link, mídia, legenda (sem cabeçalho).

Este script lê a aba, fica só com anúncio de camisa do Leão, guarda uma cópia da foto (o link do Instagram expira)
e atualiza docs/instagram.json, que o site usa na seção "Lojas no Instagram"."""
import csv, io, json, shutil, subprocess, sys, tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).parent))
import re  # noqa: E402
from instagram import e_anuncio, preco_da, VENDIDA, DIAS_VALIDOS, VITORIA  # noqa: E402
from coletar import normalizar, e_do_vitoria  # noqa: E402

# Perfis que não vendem pelo Instagram (só anunciam): o Jorge pediu para não puxar (20/12/2026)
FORA = {"lojadovitoriaoficial", "lojadoleaocapemi", "barganheibrecho", "brechodofutebolfsa"}
# sinais de venda que as lojas usam sem "camisa" nem "R$": "Vitória. G. 240,00", "disponível", "tam M"
VENDA_SOLTA = re.compile(r"\b\d{2,4},\d{2}\b|r\$|\bpreco|\bvalor|disponive|a venda|vend[eo]|vendid|\btam(anho)?\b|"
                         r"\b(pp|p|m|g|gg|eg|xg|exg|g[123])\b|direct|\bdm\b|chegou|chegaram|lancamento|ultimas pecas|pix")
NAO_CAMISA = re.compile(r"\bbone|caneca|chaveiro|toalha|\bmeia|copo|garrafa|squeeze|chinelo|mochila|bolsa|\bshort|"
                        r"bermuda|\bsaia|almofada|bandeira|cachecol|horario|funcionamento")


def e_post_do_leao(loja, legenda):
    """Anúncio de camisa do Leão? Mais aberto que o filtro antigo, que exigia 'camisa' + 'Vitória' + palavra de venda."""
    if loja in FORA:
        return False
    if e_anuncio(legenda):
        return True
    n = normalizar(legenda)
    if not n.strip() or NAO_CAMISA.search(n) or not VENDA_SOLTA.search(n):
        return False
    return bool(VITORIA.search(n)) and e_do_vitoria("vitoria " + n[:120] if "vitoria" not in n[:120] else n[:120], n)

RAIZ = Path(__file__).resolve().parent.parent
DOCS = RAIZ / "docs"
SAIDA = DOCS / "instagram.json"
PASTA = "img/insta"
SHEET_CSV = ("https://docs.google.com/spreadsheets/d/1IwUwQE7sXY7mMbOqz-r-j4uyGXJrNEGWk1CuOPutaww"
             "/export?format=csv&gid=1537830404")


def baixar(url, mid, video):
    """Guarda a foto do post em docs/img/insta/<id>.jpg. Vídeo: tira um quadro com o ffmpeg."""
    rel = f"{PASTA}/{mid}.jpg"
    dest = DOCS / rel
    if dest.exists() and dest.stat().st_size > 1000:
        return rel
    if not url:
        return ""
    try:
        r = requests.get(url, timeout=60)
        if r.status_code != 200 or len(r.content) < 1000:
            return ""
    except requests.RequestException:
        return ""
    dest.parent.mkdir(parents=True, exist_ok=True)
    if not video:
        dest.write_bytes(r.content)
        return rel
    if not shutil.which("ffmpeg"):
        return ""
    with tempfile.NamedTemporaryFile(suffix=".mp4") as tmp:
        tmp.write(r.content); tmp.flush()
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-ss", "1", "-i", tmp.name, "-frames:v", "1",
                        "-vf", "scale='min(1080,iw)':-2", "-q:v", "3", str(dest)], check=False, timeout=60)
    return rel if dest.exists() and dest.stat().st_size > 1000 else ""


def ler_planilha():
    r = requests.get(SHEET_CSV, timeout=40)
    if r.status_code != 200 or "<html" in r.text[:200].lower():
        print("aba lojas não abriu (HTTP", r.status_code, "); não mexo em nada")
        return None
    linhas = [l for l in csv.reader(io.StringIO(r.text, newline="")) if len(l) >= 7 and l[2].strip().isdigit()]
    return linhas


def main():
    linhas = ler_planilha()
    if linhas is None:
        return
    dados = json.loads(SAIDA.read_text(encoding="utf-8")) if SAIDA.exists() else {"perfis": {}, "posts": []}
    agora = datetime.now(timezone.utc)
    limite = (agora - timedelta(days=DIAS_VALIDOS)).strftime("%Y-%m-%d")
    # só fica post com foto guardada no site (os links antigos do Instagram já expiraram)
    posts = {p["link"]: p for p in dados.get("posts", [])
             if str(p.get("foto", "")).startswith(PASTA) and p.get("perfil") not in FORA}
    vistos = novos = 0
    for l in linhas:
        loja, mid, quando, tipo, link, midia = (c.strip() for c in l[1:7])
        legenda = l[7] if len(l) > 7 else ""
        vistos += 1
        data = quando[:10]
        if not link or data < limite or not e_post_do_leao(loja, legenda):
            continue
        if link in posts:
            posts[link]["vendida"] = posts[link]["vendida"] or bool(VENDIDA.search(normalizar(legenda)))
            continue
        foto = baixar(midia, mid, video=(tipo == "VIDEO" or ".mp4" in midia))
        if not foto:
            continue
        posts[link] = {"perfil": loja, "link": link, "foto": foto, "legenda": legenda[:400], "preco": preco_da(legenda),
                       "data": data, "vendida": bool(VENDIDA.search(normalizar(legenda)))}
        novos += 1
    manter = sorted((p for p in posts.values() if p["data"] >= limite), key=lambda p: p["data"], reverse=True)
    usadas = {p["foto"] for p in manter}
    pasta = DOCS / PASTA
    if pasta.exists():
        for arq in pasta.glob("*.jpg"):
            if f"{PASTA}/{arq.name}" not in usadas:
                arq.unlink()
    dados["posts"] = manter
    dados["lojas_atualizado"] = agora.strftime("%Y-%m-%d %H:%M")
    SAIDA.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"[lojas] linhas lidas: {vistos} | posts novos de camisa: {novos} | no site: {len(manter)}")


if __name__ == "__main__":
    main()
