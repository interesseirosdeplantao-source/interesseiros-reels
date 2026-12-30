#!/usr/bin/env python3
"""Desenha artes no estilo favorito (foto cheia + título condensado + círculo à mão + cursiva + pílula).
Uso de teste: python arte/arte.py --teste  -> arte/testes/*.png
"""
import csv, io, json, os, random, re, sys, unicodedata
from pathlib import Path
import requests

RAIZ = Path(__file__).resolve().parent
TMP = RAIZ / "_tmp"; TMP.mkdir(exist_ok=True)
UA = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/131.0 Safari/537.36"}
PESSOAS = re.compile(r"woman|man|girl|boy|people|person|human|child|kid|lady|owner|family|couple|hand", re.I)


def norm(s):
    return unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()


def foto_fundo(busca, destino, usados):
    r = requests.get("https://pixabay.com/api/", params={"key": os.environ["PIXABAY_KEY"], "q": busca, "image_type": "photo",
                     "orientation": "vertical", "safesearch": "true", "order": "popular", "per_page": 60, "min_width": 1080}, timeout=60)
    hits = [h for h in r.json().get("hits", []) if not PESSOAS.search(h.get("tags", "")) and h["id"] not in usados]
    if not hits:
        raise RuntimeError("sem foto para " + busca)
    h = random.choice(hits[:15]); usados.add(h["id"])
    Path(destino).write_bytes(requests.get(h["largeImageURL"], headers=UA, timeout=60).content)
    return destino


def cena_ia(prompt, destino, w, h):
    """Gera a cena no Cloudflare Workers AI (FLUX.2 klein 4B, cota grátis diária)."""
    import base64
    url = f"https://api.cloudflare.com/client/v4/accounts/{os.environ['CF_ACCOUNT_ID']}/ai/run/@cf/black-forest-labs/flux-2-klein-4b"
    cab = {"Authorization": "Bearer " + os.environ["CF_API_TOKEN"]}
    campos = {"prompt": prompt, "width": str(w), "height": str(h)}
    r = requests.post(url, headers=cab, files={k: (None, v) for k, v in campos.items()}, timeout=180)
    if r.status_code >= 400:  # alguns modelos aceitam JSON em vez de formulário
        r = requests.post(url, headers=cab, json={"prompt": prompt, "width": w, "height": h}, timeout=180)
    if r.status_code >= 400:
        raise RuntimeError(f"Cloudflare {r.status_code}: {r.text[:300]}")
    if r.headers.get("content-type", "").startswith("image/"):
        Path(destino).write_bytes(r.content); return destino
    j = r.json(); img = (j.get("result") or {}).get("image") or j.get("image")
    Path(destino).write_bytes(base64.b64decode(img)); return destino


ESTILO = ("photorealistic lifestyle photograph, warm natural window light, cozy modern Brazilian apartment, soft beige, cream and warm wood tones, "
          "soft rug, plants, shallow depth of field, the upper 35% of the frame is a calm uncluttered softly blurred wall or background with no objects, "
          "subject in the lower-middle of the frame, exactly one of each animal, natural anatomically correct body with normal proportions, slim healthy weight, whole body clearly visible and not cut off, four legs, no extra or missing limbs, no duplicated or stretched body, no mirrored halves, no text, no letters, no logos, no watermark, no people, no hands")


def produto_recortado(chave, destino, catalogo):
    from rembg import remove, new_session
    from PIL import Image
    cand = [p for p in catalogo if re.search(chave, norm(p["nome"])) and "magalu" not in norm(p["loja"]) and "magazine" not in norm(p["loja"])]
    random.shuffle(cand)
    sess = new_session("isnet-general-use")
    for p in cand[:6]:
        try:
            raw = requests.get(p["foto"], headers=UA, timeout=60); raw.raise_for_status()
            im = remove(Image.open(io.BytesIO(raw.content)).convert("RGBA"), session=sess)
            im = im.crop(im.getbbox())
            if im.width < 200 or im.height < 200:
                continue
            im.save(destino); return destino, p
        except Exception as e:
            print("produto falhou", p["id"], e, file=sys.stderr)
    raise RuntimeError("sem produto para " + chave)


def catalogo():
    r = requests.get(os.environ["CATALOGO_CSV"], timeout=60)
    out = {}
    for ln in list(csv.reader(io.StringIO(r.content.decode("utf-8"))))[1:]:
        if len(ln) >= 6 and ln[5].startswith("http"):
            out[ln[2]] = {"loja": ln[1], "id": ln[2], "nome": ln[3], "foto": ln[5]}
    return list(out.values())


def desenhar(itens, pasta):
    from playwright.sync_api import sync_playwright
    pasta.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as pw:
        b = pw.chromium.launch()
        for nome, d in itens:
            w, h = (1080, 1920) if d.get("formato") in ("reel", "story") else (1080, 1350)
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto((RAIZ / ("modelo2.html" if d.get("estilo") in ("faixa", "moldura", "dica") else "modelo.html")).as_uri())
            pg.evaluate("async d => { await Promise.all([document.fonts.load('600 100px Oswald'), document.fonts.load('700 60px Caveat'), document.fonts.load('600 40px Poppins'), document.fonts.load('700 40px Poppins'), document.fonts.load('400 40px Poppins'), document.fonts.load('800 40px Baloo').catch(() => 0)]); await document.fonts.ready; montar(d); }", d)
            pg.wait_for_timeout(600)
            pg.locator("#arte").screenshot(path=str(pasta / nome))
            pg.close()
            print("ok", nome)
        b.close()


TESTES_IA = [
    ("ia-1-brinquedos.png", "a happy Brazilian caramel mixed-breed dog (vira-lata caramelo) playing on the living-room rug with chew toys: a red rubber treat toy, a yellow and orange puzzle ball, an orange slow-feeder lick mat with kibble", {"titulo": "brinquedos que distraem o cão quando você sai", "destaque": "distraem", "sub": "adeus sofá roído 😅", "cta": "a gente seleciona os melhores:\nlink do grupo na bio 📲"}),
    ("ia-2-gato.png", "a relaxed tabby cat sitting on a cream armchair next to a sisal cat scratching post, a ceramic water fountain and a wand toy with feathers", {"titulo": "achados que todo gateiro ama", "destaque": "gateiro", "sub": "eu aprovei todos 😼", "cta": "gateiros, as ofertas estão no grupo:\nlink na bio 📲"}),
    ("ia-3-reel-cama.png", "a black and white mixed-breed street dog (vira-lata) sleeping on an elegant grey orthopedic dog bed with a light blanket, next to the sofa, the dog and bed in the vertical center of the frame, empty floor in the bottom third", {"titulo": "parece caro, mas é da shopee", "destaque": "shopee", "sub": "cama de pet de rico 😏", "cta": "comenta QUERO que te envio\no link do grupo 💬", "formato": "reel"}),
]

TESTES = [
    ("teste-1-brinquedos.png", "dog living room", r"brinquedo|mordedor|bolinha", {"titulo": "brinquedos que distraem o cão quando você sai", "destaque": "distraem", "sub": "adeus sofá roído 😅", "cta": "a gente seleciona os melhores:\nlink do grupo na bio 📲"}),
    ("teste-2-gato.png", "cat sofa home", r"arranhador|fonte|cama.*gat", {"titulo": "achados que todo gateiro ama", "destaque": "gateiro", "sub": "eu aprovei todos 😼", "cta": "gateiros, as ofertas estão no grupo:\nlink na bio 📲"}),
    ("teste-3-reel-cama.png", "dog sleeping home", r"cama|caminha", {"titulo": "parece caro, mas é da shopee", "destaque": "shopee", "sub": "achado 1 de 3 ✨", "cta": "comenta QUERO que te envio\no link do grupo 💬", "formato": "reel"}),
]


def main_ia():
    itens = []
    for nome, cena, d in TESTES_IA:
        d = dict(d); reel = d.get("formato") == "reel"
        try:
            extra = (", wide shot from a distance, the main subject is small and placed exactly in the vertical center of the frame, "
                     "the bottom 35% of the frame is empty plain wooden floor with nothing on it") if reel else ""
            f = cena_ia(cena + extra + ", " + ESTILO, TMP / (nome + ".jpg"), 1088 if not reel else 1080, 1360 if not reel else 1920)
            d["fundo"] = Path(f).as_uri(); d["produto"] = ""; d["ia"] = True
            itens.append((nome, d))
        except Exception as e:
            print("pulei", nome, e, file=sys.stderr)
    desenhar(itens, RAIZ / "testes")


def main():
    if os.environ.get("CF_API_TOKEN"):
        return main_ia()
    cat = catalogo(); usados = set(); itens = []
    for nome, busca, chave, d in TESTES:
        try:
            d = dict(d)
            d["fundo"] = Path(foto_fundo(busca, TMP / (nome + ".fundo.jpg"), usados)).as_uri()
            prod, p = produto_recortado(chave, TMP / (nome + ".produto.png"), cat)
            d["produto"] = Path(prod).as_uri()
            itens.append((nome, d)); print("produto:", p["nome"][:60], "|", p["loja"])
        except Exception as e:
            print("pulei", nome, e, file=sys.stderr)
    desenhar(itens, RAIZ / "testes")


if __name__ == "__main__":
    main()
