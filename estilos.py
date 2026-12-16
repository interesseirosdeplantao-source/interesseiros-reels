"""Três estilos para a cena de produto dos Reels (1080x1920).
Áreas seguras do Reels: topo 270 px, rodapé 670 px, lateral 65 px; canto inferior direito livre (botões)."""
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter, ImageEnhance, ImageOps

RAIZ = Path(__file__).resolve().parent
FONTES = RAIZ / "fontes"
W, H = 1080, 1920
LARANJA = (242, 107, 29); AMARELO = (255, 201, 60); CREME = (255, 246, 234); TINTA = (31, 32, 34)


def F(nome, tam, peso=None):
    f = ImageFont.truetype(str(FONTES / nome), tam)
    if peso:
        try:
            f.set_variation_by_axes([peso])
        except Exception:
            pass
    return f


def quebra(d, txt, f, larg):
    out, cur = [], ""
    for w in txt.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= larg:
            cur = t
        else:
            out.append(cur); cur = w
    out.append(cur)
    return [x for x in out if x]


def cobrir(im, w, h):
    return ImageOps.fit(im.convert("RGB"), (w, h), Image.LANCZOS)


def pilula(d, txt, f, y, fundo, cor, cx=W // 2):
    lw = d.textlength(txt, font=f); asc, desc = f.getmetrics(); ph = asc + desc + 44
    d.rounded_rectangle([cx - lw / 2 - 50, y, cx + lw / 2 + 50, y + ph], ph // 2, fill=fundo)
    d.text((cx - lw / 2, y + 20), txt, font=f, fill=cor)


def circulo_mao(d, caixa, cor, larg=9):
    x0, y0, x1, y1 = caixa
    d.arc([x0 - 26, y0 - 8, x1 + 26, y1 + 14], 200, 520, fill=cor, width=larg)


def recorte(foto):
    from rembg import remove, new_session
    global _SESSAO
    try:
        _SESSAO
    except NameError:
        _SESSAO = new_session("u2netp")  # modelo pequeno (~5 MB)
    return remove(Image.open(foto).convert("RGBA"), session=_SESSAO)


# ---------- A: foto cheia ----------
def estilo_foto(foto, nome, k, n, loja):
    im = Image.open(foto).convert("RGB")
    fundo = cobrir(im, W, H).filter(ImageFilter.GaussianBlur(40))
    fundo = ImageEnhance.Brightness(fundo).enhance(0.8)
    frente = ImageOps.contain(im, (W, int(H * 0.62)))
    fundo.paste(frente, ((W - frente.width) // 2, 640))
    base = fundo.convert("RGBA")
    grad = Image.new("L", (1, H))
    for y in range(H):
        grad.putpixel((0, y), int(max(0, 1 - y / 800) * 200))
    base.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), grad.resize((W, H)))
    d = ImageDraw.Draw(base)
    f = F("Oswald.ttf", 118, 600)
    linhas = quebra(d, nome.lower(), f, W - 150)[:2]
    y = 280
    for i, ln in enumerate(linhas):
        d.text((70, y), ln, font=f, fill=CREME)
        if i == 0:
            p = ln.split()[0]
            circulo_mao(d, (70, y + 28, 70 + d.textlength(p, font=f), y + 150), LARANJA)
        y += 138
    d.text((78, y + 6), f"achado {k} de {n} · {loja}", font=F("Caveat.ttf", 74, 700), fill=AMARELO)
    pilula(d, "preço do dia no grupo do WhatsApp", F("Poppins-SemiBold.ttf", 42), 1150, AMARELO, TINTA)
    return base.convert("RGB")


# ---------- B: cena aconchegante (fundo = a própria foto, desfocada e quente) ----------
def estilo_aconchego(foto, nome, k, n, loja):
    im = Image.open(foto).convert("RGB")
    fundo = cobrir(im, W, H).filter(ImageFilter.GaussianBlur(28))
    fundo = ImageEnhance.Color(fundo).enhance(0.8)
    quente = Image.new("RGB", (W, H), (255, 214, 170))
    fundo = Image.blend(fundo, quente, 0.28)
    fundo = ImageEnhance.Brightness(fundo).enhance(0.72).convert("RGBA")
    rec = recorte(foto)
    rec = rec.crop(rec.getbbox())
    rec = ImageOps.contain(rec, (900, 720))
    sombra = Image.new("RGBA", (rec.width + 120, 140), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).ellipse([40, 30, rec.width + 80, 120], fill=(0, 0, 0, 120))
    sombra = sombra.filter(ImageFilter.GaussianBlur(26))
    px, py = (W - rec.width) // 2, 1220 - rec.height
    fundo.alpha_composite(sombra, (px - 60, 1220 - 90))
    fundo.alpha_composite(rec, (px, py))
    d = ImageDraw.Draw(fundo)
    ft = F("Playfair.ttf", 112, 600)
    d.text(((W - d.textlength("achado", font=ft)) / 2, 285), "achado", font=ft, fill=AMARELO)
    fn = F("Playfair.ttf", 112, 600)
    t2 = f"{k} de {n}"
    d.text(((W - d.textlength(t2, font=fn)) / 2, 400), t2, font=fn, fill=CREME)
    fs = F("Poppins-SemiBold.ttf", 38)
    for i, ln in enumerate(quebra(d, nome, fs, W - 260)[:2]):
        d.text(((W - d.textlength(ln, font=fs)) / 2, 545 + i * 52), ln, font=fs, fill=(255, 240, 225))
    # selo "preço do dia no grupo"
    cx, cy, r = 205, py + 60, 120
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=AMARELO)
    fsel = F("Caveat.ttf", 54, 700)
    for i, ln in enumerate(["preço do", "dia no", "grupo"]):
        d.text((cx - d.textlength(ln, font=fsel) / 2, cy - 82 + i * 52), ln, font=fsel, fill=TINTA)
    pilula(d, f"{loja} · comenta QUERO", F("Poppins-SemiBold.ttf", 42), 1260 - 110, LARANJA, (255, 255, 255))
    return fundo.convert("RGB")


# ---------- C: editorial claro ----------
def estilo_editorial(foto, nome, k, n, loja):
    base = Image.new("RGB", (W, H), (247, 241, 232))
    luz = Image.new("L", (W, H))
    dl = ImageDraw.Draw(luz)
    for i in range(0, 900, 6):
        dl.ellipse([W - 200 - i, -300 - i, W + 400 + i, 500 + i], fill=max(0, 70 - i // 13))
    base.paste(Image.new("RGB", (W, H), (255, 252, 246)), (0, 0), luz.filter(ImageFilter.GaussianBlur(60)))
    base = base.convert("RGBA")
    d = ImageDraw.Draw(base)
    f1 = F("Playfair.ttf", 104, 500)
    palavras = nome.lower().split()
    t1 = " ".join(palavras[:2]); t2 = " ".join(palavras[2:4]) or loja
    d.text((70, 285), t1, font=f1, fill=TINTA)
    fi = F("Playfair.ttf", 104, 700)
    d.text((70, 400), t2, font=fi, fill=(225, 160, 20))
    foto_im = ImageOps.fit(Image.open(foto).convert("RGB"), (800, 620), Image.LANCZOS)
    mask = Image.new("L", foto_im.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 799, 619], 44, fill=255)
    sh = Image.new("RGBA", (880, 700), (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([40, 50, 840, 670], 48, fill=(0, 0, 0, 55))
    base.alpha_composite(sh.filter(ImageFilter.GaussianBlur(22)), (100, 520))
    base.paste(foto_im, (140, 540), mask)
    # bilhete de caderno
    nota = Image.new("RGBA", (560, 170), (255, 255, 255, 255))
    dn = ImageDraw.Draw(nota)
    for x in range(20, 560, 34):
        dn.ellipse([x, 8, x + 12, 20], fill=(215, 210, 200))
    dn.text((30, 40), f"achado {k} de {n}", font=F("Caveat.ttf", 64, 700), fill=TINTA)
    dn.text((30, 104), f"{loja} · preço no grupo", font=F("Caveat.ttf", 46, 600), fill=(90, 90, 90))
    nota = nota.rotate(-3, expand=True, resample=Image.BICUBIC)
    base.alpha_composite(nota, (70, 1080))
    d = ImageDraw.Draw(base)
    d.arc([640, 1060, 900, 1230], 200, 330, fill=TINTA, width=6)
    d.polygon([(645, 1110), (640, 1150), (675, 1132)], fill=TINTA)
    return base.convert("RGB")


# ================= versão 2 (fundo de casa/pet, produto flutuando) =================
def foto_redonda(foto, larg, alt, raio=46):
    im = ImageOps.fit(Image.open(foto).convert("RGB"), (larg, alt), Image.LANCZOS, centering=(0.5, 0.35))
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, larg - 1, alt - 1], raio, fill=255)
    out = Image.new("RGBA", (larg + 80, alt + 90), (0, 0, 0, 0))
    sh = Image.new("RGBA", out.size, (0, 0, 0, 0))
    ImageDraw.Draw(sh).rounded_rectangle([40, 55, larg + 40, alt + 55], raio, fill=(0, 0, 0, 110))
    out.alpha_composite(sh.filter(ImageFilter.GaussianBlur(24)))
    im = im.convert("RGBA"); im.putalpha(m); out.alpha_composite(im, (40, 30))
    return out


def v2_video(fundo, foto, nome, k, n, loja):
    """A: o vídeo do pet continua atrás o tempo todo; o produto aparece por cima."""
    base = cobrir(Image.open(fundo), W, H)
    base = ImageEnhance.Brightness(base).enhance(0.62).convert("RGBA")
    d = ImageDraw.Draw(base)
    f = F("Oswald.ttf", 112, 600)
    linhas = quebra(d, nome.lower(), f, W - 150)[:2]
    y = 280
    for i, ln in enumerate(linhas):
        d.text((70, y), ln, font=f, fill=CREME)
        if i == 0:
            p = ln.split()[0]
            circulo_mao(d, (70, y + 30, 70 + d.textlength(p, font=f), y + 145), LARANJA)
        y += 128
    d.text((76, y + 4), f"achado {k} de {n} · {loja}", font=F("Caveat.ttf", 70, 700), fill=AMARELO)
    base.alpha_composite(foto_redonda(foto, 760, 520), (120, y + 100))
    pilula(d, "preço do dia no grupo do WhatsApp", F("Poppins-SemiBold.ttf", 40), 1200, AMARELO, TINTA)
    return base.convert("RGB")


def v2_sala(fundo, foto, nome, k, n, loja):
    """B: sala aconchegante desfocada e quente, título serifado e selo."""
    base = cobrir(Image.open(fundo), W, H).filter(ImageFilter.GaussianBlur(14))
    base = Image.blend(base, Image.new("RGB", (W, H), (255, 220, 180)), 0.18)
    base = ImageEnhance.Brightness(base).enhance(0.7).convert("RGBA")
    d = ImageDraw.Draw(base)
    d.line([(W / 2 - 40, 292), (W / 2 + 40, 292)], fill=AMARELO, width=3)
    ft = F("Playfair.ttf", 100, 500)
    curto = " ".join(nome.lower().split()[:2])
    for i, ln in enumerate([curto, f"achado {k} de {n}"]):
        cor = AMARELO if i == 0 else CREME
        fx = ft if i == 0 else F("Playfair.ttf", 64, 500)
        d.text(((W - d.textlength(ln, font=fx)) / 2, 320 + i * 125), ln, font=fx, fill=cor)
    base.alpha_composite(foto_redonda(foto, 760, 560), (120, 560))
    cx, cy, r = 880, 590, 110
    d.ellipse([cx - r, cy - r, cx + r, cy + r], fill=AMARELO)
    fs = F("Caveat.ttf", 50, 700)
    for i, ln in enumerate(["preço do", "dia no", "grupo"]):
        d.text((cx - d.textlength(ln, font=fs) / 2, cy - 76 + i * 48), ln, font=fs, fill=TINTA)
    pilula(d, f"{loja} · comenta QUERO", F("Poppins-SemiBold.ttf", 40), 1200, LARANJA, (255, 255, 255))
    return base.convert("RGB")


def v2_editorial(foto, nome, k, n, loja):
    """C: claro e limpo, luz de janela, serifa preta + destaque amarelo, bilhete."""
    base = Image.new("RGB", (W, H), (246, 239, 229))
    luz = Image.new("L", (W, H)); dl = ImageDraw.Draw(luz)
    dl.polygon([(W, 0), (W, 900), (300, 0)], fill=90)
    base.paste(Image.new("RGB", (W, H), (255, 252, 247)), (0, 0), luz.filter(ImageFilter.GaussianBlur(120)))
    base = base.convert("RGBA"); d = ImageDraw.Draw(base)
    pal = nome.lower().split()
    d.text((70, 285), " ".join(pal[:2]), font=F("Playfair.ttf", 100, 500), fill=TINTA)
    d.text((70, 395), " ".join(pal[2:4]) + "?", font=F("Playfair.ttf", 100, 700), fill=(226, 160, 18))
    base.alpha_composite(foto_redonda(foto, 800, 560), (100, 540))
    nota = Image.new("RGBA", (600, 170), (255, 255, 255, 255)); dn = ImageDraw.Draw(nota)
    for x in range(22, 600, 36):
        dn.ellipse([x, 8, x + 12, 20], fill=(210, 205, 196))
    dn.text((30, 38), f"achado {k} de {n} · {loja}", font=F("Caveat.ttf", 58, 700), fill=TINTA)
    dn.text((30, 100), "o preço do dia vai no grupo", font=F("Caveat.ttf", 48, 500), fill=(95, 95, 95))
    base.alpha_composite(nota.rotate(-2.5, expand=True, resample=Image.BICUBIC), (90, 1065))
    pilula(d, "comenta QUERO e receba o link", F("Poppins-SemiBold.ttf", 40), 1250, LARANJA, (255, 255, 255))
    return base.convert("RGB")


# ================= v3: estilo "card informativo" da marca (creme, petróleo, marca-texto amarelo) =================
PETROLEO = (14, 77, 92)


def v3_marca(foto, titulo, destaque, kicker, sub):
    base = Image.new("RGB", (W, H), CREME); d = ImageDraw.Draw(base)
    fk = F("Poppins-Bold.ttf", 40)
    d.text(((W - d.textlength(kicker, font=fk)) / 2, 300), kicker, font=fk, fill=LARANJA)
    ft = F("Poppins-Bold.ttf", 108)
    y = 370
    for ln in [titulo, destaque]:
        lw = d.textlength(ln, font=ft); x = (W - lw) / 2
        if ln == destaque:
            d.rectangle([x - 14, y + 78, x + lw + 14, y + 128], fill=AMARELO)
        d.text((x, y), ln, font=ft, fill=PETROLEO)
        y += 122
    fs = F("Poppins-SemiBold.ttf", 40)
    d.text(((W - d.textlength(sub, font=fs)) / 2, y + 16), sub, font=fs, fill=PETROLEO)
    im = ImageOps.fit(Image.open(foto).convert("RGB"), (760, 470), Image.LANCZOS, centering=(0.5, 0.4))
    m = Image.new("L", im.size, 0); ImageDraw.Draw(m).rounded_rectangle([0, 0, 759, 469], 36, fill=255)
    base.paste(im, (160, y + 100), m)
    pilula(d, "Interesseiros de Plantão", F("Poppins-SemiBold.ttf", 38), y + 600, PETROLEO, (255, 255, 255))
    return base
