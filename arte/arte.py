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
            w, h = (1080, 1920) if d.get("formato") == "reel" else (1080, 1350)
            pg = b.new_page(viewport={"width": w, "height": h})
            pg.goto((RAIZ / "modelo.html").as_uri())
            pg.evaluate("d => montar(d)", d)
            pg.wait_for_timeout(600)
            pg.locator("#arte").screenshot(path=str(pasta / nome))
            pg.close()
            print("ok", nome)
        b.close()


TESTES = [
    ("teste-1-brinquedos.png", "dog living room", r"brinquedo|mordedor|bolinha", {"titulo": "brinquedos que distraem o cão quando você sai", "destaque": "distraem", "sub": "adeus sofá roído 😅", "cta": "a gente seleciona os melhores:\nlink do grupo na bio 📲"}),
    ("teste-2-gato.png", "cat sofa home", r"arranhador|fonte|cama.*gat", {"titulo": "achados que todo gateiro ama", "destaque": "gateiro", "sub": "eu aprovei todos 😼", "cta": "gateiros, as ofertas estão no grupo:\nlink na bio 📲"}),
    ("teste-3-reel-cama.png", "dog sleeping home", r"cama|caminha", {"titulo": "parece caro, mas é da shopee", "destaque": "shopee", "sub": "achado 1 de 3 ✨", "cta": "comenta QUERO que te envio\no link do grupo 💬", "formato": "reel"}),
]


def main():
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
