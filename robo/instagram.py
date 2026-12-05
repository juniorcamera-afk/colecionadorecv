"""Lê, pela API oficial da Meta (Business Discovery), os posts recentes de perfis profissionais do Instagram
e guarda só os que parecem anúncio de camisa do Vitória. Resultado em docs/instagram.json.
Não aparece no site até o Jorge aprovar a lista."""
import json, os, re, sys, time
from datetime import datetime, timedelta, timezone
from pathlib import Path
import requests

sys.path.insert(0, str(Path(__file__).parent))
from coletar import e_do_vitoria, normalizar  # noqa: E402

RAIZ = Path(__file__).resolve().parent.parent
SAIDA = RAIZ / "docs" / "instagram.json"
API = "https://graph.facebook.com/v21.0"
LOTE = 120                      # perfis por rodada (limite da Meta: ~200 consultas por hora)
DIAS_VALIDOS = 45               # post mais velho que isso não entra
CAMISA = re.compile(r"camisa|manto|camiseta|jersey")
VITORIA = re.compile(r"vitoria|\becv\b|leao da barra|barradao")
VENDA = re.compile(r"vend[eo]|r\$|valor|preco|disponivel|a venda|direct|\bdm\b|chama|interessad|pix|parcel")
VENDIDA = re.compile(r"vendid|vendeu|\bsold\b|reservad|indisponivel")
PRECO = re.compile(r"r\$\s?([\d\.]+(?:,\d{2})?)", re.I)


def preco_da(legenda):
    m = PRECO.search(legenda)
    if not m:
        return None
    try:
        return float(m.group(1).replace(".", "").replace(",", "."))
    except ValueError:
        return None


def meu_id(tok):
    r = requests.get(f"{API}/me/accounts", params={"fields": "instagram_business_account,name", "access_token": tok}, timeout=30)
    if r.status_code != 200:
        print("META RECUSOU /me/accounts:", r.status_code, r.text[:400])
        r.raise_for_status()
    for p in r.json().get("data", []):
        if p.get("instagram_business_account"):
            return p["instagram_business_account"]["id"]
    raise RuntimeError("não achei a conta do Instagram ligada à página")


def ler_perfil(tok, ig, usuario):
    campos = ("business_discovery.username(%s){username,name,biography,followers_count,profile_picture_url,media.limit(30)"
              "{caption,media_url,thumbnail_url,permalink,timestamp,media_type,children{media_url}}}" % usuario)
    r = requests.get(f"{API}/{ig}", params={"fields": campos, "access_token": tok}, timeout=40)
    if r.status_code != 200:
        erro = r.json().get("error", {})
        return None, erro.get("message", f"HTTP {r.status_code}"), erro.get("code")
    return r.json()["business_discovery"], None, None


def e_anuncio(legenda):
    n = normalizar(legenda)
    if not (CAMISA.search(n) and VITORIA.search(n) and VENDA.search(n)):
        return False
    return e_do_vitoria(n[:120] if "vitoria" in n else "vitoria " + n[:120], n)


def main():
    tok = os.environ.get("INSTAGRAM_TOKEN")
    if not tok:
        print("sem INSTAGRAM_TOKEN: nada a fazer"); return
    perfis = json.loads((RAIZ / "robo" / "instagram_perfis.json").read_text(encoding="utf-8"))["perfis"]
    dados = json.loads(SAIDA.read_text(encoding="utf-8")) if SAIDA.exists() else {"perfis": {}, "posts": [], "cursor": 0}
    ig = meu_id(tok)
    agora = datetime.now(timezone.utc)
    limite = agora - timedelta(days=DIAS_VALIDOS)
    ini = dados.get("cursor", 0) % len(perfis)
    fila = [perfis[(ini + i) % len(perfis)] for i in range(min(LOTE, len(perfis)))]
    posts = {p["link"]: p for p in dados["posts"]}
    feitos = 0
    for u in fila:
        info, erro, cod = ler_perfil(tok, ig, u)
        if erro and cod in (4, 17, 32, 613):          # limite da Meta: para e retoma deste mesmo perfil
            print("limite da Meta atingido; paro por aqui"); break
        feitos += 1
        st = dados["perfis"].setdefault(u, {})
        if erro:
            st.update(status="erro", motivo=erro[:120])
            continue
        st.update(status="ok", nome=info.get("name") or u, lido_em=agora.strftime("%Y-%m-%d"),
                  bio=(info.get("biography") or "")[:200], seguidores=info.get("followers_count"), foto=info.get("profile_picture_url") or "",
                  bio_vitoria=bool(VITORIA.search(normalizar(info.get("biography") or ""))))
        for m in (info.get("media") or {}).get("data", []):
            leg = m.get("caption") or ""
            quando = datetime.fromisoformat(m["timestamp"].replace("+0000", "+00:00"))
            if quando < limite or not e_anuncio(leg):
                continue
            foto = m.get("media_url") if m.get("media_type") != "VIDEO" else m.get("thumbnail_url")
            posts[m["permalink"]] = {
                "perfil": u, "link": m["permalink"], "foto": foto or "", "legenda": leg[:400],
                "preco": preco_da(leg), "data": quando.strftime("%Y-%m-%d"),
                "vendida": bool(VENDIDA.search(normalizar(leg))),
            }
        time.sleep(1.2)
    dados["cursor"] = (ini + feitos) % len(perfis)
    dados["posts"] = sorted((p for p in posts.values() if p["data"] >= limite.strftime("%Y-%m-%d")), key=lambda p: p["data"], reverse=True)
    dados["atualizado"] = agora.strftime("%Y-%m-%d %H:%M")
    SAIDA.write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")
    ok = sum(1 for v in dados["perfis"].values() if v.get("status") == "ok")
    print(f"perfis lidos ok: {ok}/{len(dados['perfis'])} | posts de camisa à venda: {len(dados['posts'])}")


if __name__ == "__main__":
    main()
