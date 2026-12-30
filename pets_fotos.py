"""Fotos dos pets da casa nos posts: "crua" (recorte da foto original) ou com fundo novo (cor lisa ou adesivo)."""
import random
from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

PASTA = Path(__file__).resolve().parent / "fotos-pets"
# tema -> [(foto, fundo)]; fundo: "crua" | "cor" | "adesivo". Fotos de cone ficam fora dos posts de produto.
USOS = {
    "bucal": [("bocejo", "adesivo"), ("sorriso", "crua")], "petisco": [("sorriso", "crua"), ("lingua", "adesivo")],
    "passeio": [("lingua", "crua"), ("carro", "crua")], "viagem": [("carro", "crua")], "brinquedos": [("sorriso", "crua"), ("lingua", "crua")],
    "carrinho": [("madeira", "crua"), ("caramelo", "cor")], "sozinho": [("madeira", "crua"), ("caramelo", "crua")],
    "racao": [("lingua", "adesivo"), ("caramelo", "adesivo")], "comedouro": [("lingua", "adesivo"), ("caramelo", "cor")],
    "banho": [("lingua", "adesivo")], "rotina": [("bocejo", "cor")], "casa-limpa": [("lingua", "adesivo")],
}
CORES = [((255, 214, 170), (255, 236, 205)), ((178, 222, 240), (222, 242, 250)), ((255, 214, 102), (255, 236, 170)), ((190, 226, 200), (228, 245, 232))]


def _degrade(w, h, a, b):
    t = np.linspace(0, 1, h)[:, None, None]
    return Image.fromarray((np.array(a) * (1 - t) + np.array(b) * t).repeat(w, 1).astype("uint8"))


def cor(w, h, k, rnd):
    a, b = CORES[k % len(CORES)]; im = _degrade(w, h, a, b).convert("RGBA")
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(ov); r = int(min(w, h) * .47); d.ellipse([w // 2 - r, int(h * .56) - r, w // 2 + r, int(h * .56) + r], fill=(255, 255, 255, 120))
    for _ in range(9):   # patinhas
        x, y, s = rnd.randint(30, w - 30), rnd.randint(30, int(h * .8)), rnd.randint(12, 22)
        if abs(x - w / 2) < w * .27 and y > h * .1: continue
        d.ellipse([x - s, y - s * .8, x + s, y + s * .9], fill=(255, 255, 255, 150))
        for dx, dy in ((-1.25, -1.2), (-.45, -1.75), (.45, -1.75), (1.25, -1.2)): d.ellipse([x + dx * s - s * .38, y + dy * s - s * .46, x + dx * s + s * .38, y + dy * s + s * .46], fill=(255, 255, 255, 150))
    return Image.alpha_composite(im, ov).convert("RGB")


def montar_foto(nome, fundo, w, h, destino, k=0, folga=0):
    """folga: faixa de baixo que a onda laranja cobre."""
    rnd = random.Random(f"{nome}{fundo}{k}")
    if fundo == "crua":
        im = Image.open(PASTA / f"{nome}.jpg").convert("RGB"); e = max(w / im.width, h / im.height)
        im = im.resize((round(im.width * e), round(im.height * e)), Image.LANCZOS); x, y = (im.width - w) // 2, int((im.height - h) * (.8 if nome == "sorriso" else .3))
        im.crop((x, y, x + w, y + h)).save(destino, quality=92); return destino
    bg = cor(w, h, k, rnd)
    p = Image.open(PASTA / "recortes" / f"{nome}.png").convert("RGBA")
    e = min((h * .86 - folga * .4) / p.height, w * .74 / p.width); p = p.resize((round(p.width * e), round(p.height * e)), Image.LANCZOS)
    chao = nome in ("lingua", "bocejo"); x, y = (w - p.width) // 2, h - p.height - (folga + int(h * .015) if chao else int(folga * .35))
    al = p.split()[3]; cheia = Image.new("L", (w, h), 0); cheia.paste(al, (x, y))
    if fundo == "adesivo":
        b = max(5, w // 90); borda = cheia.point(lambda v: 255 if v > 90 else 0).filter(ImageFilter.MaxFilter(2 * b + 1)).filter(ImageFilter.GaussianBlur(2))
        som = Image.new("L", (w, h), 0); som.paste(borda.point(lambda v: v * 70 // 255), (0, b)); som = som.filter(ImageFilter.GaussianBlur(w // 60)); bg.paste((40, 40, 40), (0, 0), som); bg.paste((255, 255, 255), (0, 0), borda)
    elif chao:   # sombra no chão
        som = Image.new("L", (w, h), 0); ImageDraw.Draw(som).ellipse([x + p.width * .06, y + p.height * .86, x + p.width * .97, y + p.height * 1.03], fill=120); som = som.filter(ImageFilter.GaussianBlur(w // 45)); bg.paste((120, 95, 70), (0, 0), som)
    bg.paste(p, (x, y), p); bg.save(destino, quality=93); return destino
