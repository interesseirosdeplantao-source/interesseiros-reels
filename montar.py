#!/usr/bin/env python3
"""Monta Reels verticais (1080x1920) do Interesseiros de Plantão.

Fluxo: lê o catálogo exportado do DivulgaLinks (CSV público da planilha),
escolhe produtos que ainda não viraram Reels, busca um vídeo de pet no Pexels
(licença livre para uso comercial) e monta 3 cenas:
  1) vídeo do pet + gancho grande (0 a 3,2 s)
  2) foto do produto com zoom lento + "Achado do dia" + loja (3,2 a 7,4 s)
  3) chamada "Comenta QUERO" com a marca (7,4 a 9,4 s)
Os vídeos saem sem música: a música da biblioteca entra no Metricool.

Uso:
  python montar.py                 # usa CATALOGO_CSV e PEXELS_KEY do ambiente
  python montar.py --teste         # sem internet, com imagens de teste
"""
import argparse, csv, io, json, os, random, re, subprocess, sys, unicodedata
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

RAIZ = Path(__file__).resolve().parent
FONTES = RAIZ / "fontes"
W, H, FPS = 1080, 1920, 30
T1, T2, T3, XF = 3.2, 4.2, 2.0, 0.3  # duração das cenas e da transição

LARANJA = (242, 107, 29); PETROLEO = (14, 77, 92); CREME = (255, 246, 234)
AMARELO = (255, 201, 60); TINTA = (31, 42, 46); BRANCO = (255, 255, 255)

# palavra-chave no nome do produto -> (gancho cão, gancho gato, busca cão, busca gato)
TEMAS = [
    ("arranhador", ("", "Seu gato tá destruindo o sofá?", "", "cat scratching")),
    ("fonte", ("Ele bebe pouca água?", "Seu gato bebe pouca água?", "dog drinking water", "cat drinking water")),
    ("cama|caminha|almofada|colchonete", ("Ele merece dormir melhor", "Gato ama um cantinho só dele", "dog sleeping", "cat sleeping")),
    ("comedouro|bebedouro|tigela|pote", ("A hora da comida aqui é festa", "A hora da comida aqui é sagrada", "dog eating bowl", "cat eating bowl")),
    ("brinquedo|mordedor|bolinha|varinha|pelucia|kong", ("Pet entediado destrói a casa", "Gato entediado apronta", "dog playing toy", "cat playing")),
    ("petisco|snack|biscoito|bifinho|sache|dreamies", ("Ele faz essa cara pra ganhar petisco?", "Ele faz essa cara pra ganhar petisco?", "dog begging treat", "cat treat")),
    ("racao", ("Ração boa sem pagar caro", "Ração boa sem pagar caro", "dog eating bowl", "cat eating food bowl")),
    ("areia|granulado", ("", "Caixinha sem cheiro existe", "", "cat home")),
    ("tapete higienico|tapete", ("Xixi fora do lugar?", "", "puppy", "")),
    ("coleira|guia|peitoral", ("Passeio mais tranquilo", "", "dog walking leash", "")),
    ("transporte|mochila|capa protetora|cinto", ("Vai viajar com o pet?", "Vai viajar com o gato?", "dog car", "cat travel")),
    ("shampoo|banho|escova|pente|tosa", ("Banho de pet shop em casa", "Pelo bonito sem sair de casa", "dog bath", "cat brushing")),
]
PADRAO = ("Achadinho pro seu cão", "Achadinho pro seu gato", "cute puppy home", "cute kitten home")
# remédios ficam fora dos Reels (evita parecer recomendação de saúde)
EXCLUIR = re.compile(r"antipulga|carrapat|vermifug|bravecto|nexgard|simparic|seresto|drontal|remedio|comprimido|credeli|revolution", re.I)
LOJA_TXT = {"magalu": "na Magalu", "magazine": "na Magalu", "shopee": "na Shopee", "mercado": "no Mercado Livre"}


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return re.sub(r"\s+", " ", s)


def fonte(nome, tam, peso):
    f = ImageFont.truetype(str(FONTES / nome), tam)
    try:
        f.set_variation_by_axes([peso])
    except Exception:
        pass
    return f


def quebrar(draw, texto, f, largura):
    linhas, atual = [], ""
    for p in texto.split():
        t = (atual + " " + p).strip()
        if draw.textlength(t, font=f) <= largura:
            atual = t
        else:
            if atual:
                linhas.append(atual)
            atual = p
    if atual:
        linhas.append(atual)
    return linhas


def texto_central(draw, linhas, f, y, cor, entre=1.08, sombra=None):
    asc, desc = f.getmetrics()
    alt = int((asc + desc) * entre)
    for ln in linhas:
        x = (W - draw.textlength(ln, font=f)) / 2
        if sombra:
            draw.text((x + 4, y + 5), ln, font=f, fill=sombra)
        draw.text((x, y), ln, font=f, fill=cor)
        y += alt
    return y


def etiqueta(draw, texto, f, cx, y, fundo, cor):
    larg = draw.textlength(texto, font=f)
    asc, desc = f.getmetrics()
    pad = 34
    draw.rounded_rectangle([cx - larg / 2 - pad, y, cx + larg / 2 + pad, y + asc + desc + 24], 28, fill=fundo)
    draw.text((cx - larg / 2, y + 10), texto, font=f, fill=cor)
    return y + asc + desc + 24


def nome_curto(nome, maxc=46):
    nome = re.sub(r"\s+", " ", nome).strip()
    if len(nome) <= maxc:
        return nome
    corte = nome[:maxc].rsplit(" ", 1)[0]
    return corte.rstrip(" -,") + "…"


# ---------- camadas (PNG transparentes) ----------
def camada_gancho(gancho, caminho):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    grad = Image.new("L", (1, H))
    for y in range(H):
        grad.putpixel((0, y), int(max(0, (y - H * 0.5) / (H * 0.5)) * 140))
    img.paste(Image.new("RGBA", (W, H), (0, 0, 0, 255)), (0, 0), grad.resize((W, H)))
    d = ImageDraw.Draw(img)
    f = fonte("Baloo2.ttf", 112, 800)
    linhas = quebrar(d, gancho, f, W - 140)
    asc, desc = f.getmetrics()
    y0 = H - 520 - len(linhas) * int((asc + desc) * 1.02)
    texto_central(d, linhas, f, y0, BRANCO, 1.02, sombra=(0, 0, 0, 160))
    etiqueta(d, "Interesseiros de Plantão", fonte("Baloo2.ttf", 46, 700), W / 2, 120, LARANJA + (255,), BRANCO)
    img.save(caminho)


def cartao_produto(foto, caminho):
    """Foto do produto num cartão branco arredondado, maior que a tela para dar zoom."""
    base = Image.new("RGB", (W, H), CREME)
    card = Image.new("RGB", (860, 860), BRANCO)
    try:
        p = Image.open(foto).convert("RGB")
        p.thumbnail((780, 780))
        card.paste(p, ((860 - p.width) // 2, (860 - p.height) // 2))
    except Exception:
        pass
    mask = Image.new("L", card.size, 0)
    ImageDraw.Draw(mask).rounded_rectangle([0, 0, 859, 859], 48, fill=255)
    sombra = Image.new("RGBA", (920, 920), (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rounded_rectangle([30, 40, 890, 900], 52, fill=(0, 0, 0, 60))
    sombra = sombra.filter(ImageFilter.GaussianBlur(18))
    base.paste(sombra, (80, 460), sombra)
    base.paste(card, (110, 470), mask)
    base.save(caminho, quality=92)


def camada_produto(nome, loja_txt, caminho):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    texto_central(d, ["Achado do dia"], fonte("Baloo2.ttf", 104, 800), 170, PETROLEO + (255,))
    etiqueta(d, loja_txt, fonte("Baloo2.ttf", 64, 800), W / 2, 330, LARANJA + (255,), BRANCO)
    f = fonte("Nunito.ttf", 58, 800)
    linhas = quebrar(d, nome, f, W - 160)[:2]
    texto_central(d, linhas, f, 1390, TINTA + (255,), 1.15)
    etiqueta(d, "Preço do dia no grupo", fonte("Nunito.ttf", 50, 800), W / 2, 1600, PETROLEO + (255,), BRANCO)
    fh = fonte("Nunito.ttf", 30, 700)
    d.text(((W - d.textlength("@interesseirosde_plantao", font=fh)) / 2, 1725), "@interesseirosde_plantao", font=fh, fill=(31, 42, 46, 150))
    img.save(caminho)


def quadro_final(caminho):
    img = Image.new("RGB", (W, H), PETROLEO)
    d = ImageDraw.Draw(img)
    y = 560
    y = texto_central(d, ["Comenta"], fonte("Baloo2.ttf", 120, 800), y, CREME)
    y = etiqueta(d, "QUERO", fonte("Baloo2.ttf", 190, 800), W / 2, y + 10, AMARELO, TINTA)
    y = texto_central(d, ["que te envio o link", "do grupo de ofertas"], fonte("Nunito.ttf", 64, 800), y + 60, CREME, 1.2)
    etiqueta(d, "Interesseiros de Plantão", fonte("Baloo2.ttf", 58, 800), W / 2, H - 360, LARANJA, BRANCO)
    img.save(caminho, quality=92)


# ---------- dados ----------
def baixar(url, destino, headers=None):
    import requests
    padrao = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
              "Accept": "image/avif,image/webp,image/*,*/*;q=0.8", "Referer": "https://www.magazineluiza.com.br/"}
    r = requests.get(url, headers=headers or padrao, timeout=60)
    r.raise_for_status()
    Path(destino).write_bytes(r.content)
    return destino


def ler_catalogo(url):
    import requests
    r = requests.get(url, timeout=60)
    r.raise_for_status()
    linhas = list(csv.reader(io.StringIO(r.content.decode("utf-8"))))
    prods = {}
    for ln in linhas[1:]:
        if len(ln) < 6 or not ln[2].strip() or not ln[5].startswith("http"):
            continue
        prods[ln[2].strip()] = {"data": ln[0], "loja": ln[1], "id": ln[2].strip(), "nome": ln[3], "foto": ln[5]}
    return list(prods.values())


def tema_do(nome):
    n = norm(nome)
    especie = "gato" if re.search(r"\bgat|\bcat\b|felin", n) else ("cao" if re.search(r"\bcao|\bcaes|cachorr|\bdog|canin", n) else random.choice(["cao", "gato"]))
    for chave, t in TEMAS:
        if re.search(chave, n):
            g = t[0] if especie == "cao" else t[1]
            q = t[2] if especie == "cao" else t[3]
            if not g:  # tema só existe para a outra espécie
                g, q = (t[1], t[3]) if especie == "cao" else (t[0], t[2])
            return chave.split("|")[0], g, q
    return "geral", PADRAO[0 if especie == "cao" else 1], PADRAO[2 if especie == "cao" else 3]


def escolher(prods, usados, n):
    cand = [p for p in prods if p["id"] not in usados and not EXCLUIR.search(norm(p["nome"])) and "magalu" not in norm(p["loja"]) and "magazine" not in norm(p["loja"])]
    random.shuffle(cand)
    por_tema = {}
    for p in cand:
        p["tema"], p["gancho"], p["busca"] = tema_do(p["nome"])
        por_tema.setdefault(p["tema"], []).append(p)
    escolhidos, temas = [], [t for t in por_tema if t != "geral"] + (["geral"] if "geral" in por_tema else [])
    while len(escolhidos) < n and any(por_tema.values()):
        for t in temas:
            if por_tema.get(t) and len(escolhidos) < n:
                escolhidos.append(por_tema[t].pop())
    return escolhidos


def video_pexels(busca, chave, destino, ja_usados):
    import requests
    r = requests.get("https://api.pexels.com/videos/search", params={"query": busca, "orientation": "portrait", "per_page": 30},
                     headers={"Authorization": chave}, timeout=60)
    r.raise_for_status()
    vids = [v for v in r.json().get("videos", []) if v["id"] not in ja_usados and 4 <= v.get("duration", 0) <= 60]
    random.shuffle(vids)
    for v in vids:
        arqs = [a for a in v["video_files"] if a.get("height") and a.get("width") and a["height"] > a["width"] and a["height"] >= 1280]
        if arqs:
            a = min(arqs, key=lambda a: abs(a["height"] - 1920))
            baixar(a["link"], destino)
            ja_usados.add(v["id"])
            return v
    raise RuntimeError("sem vídeo vertical para " + busca)


def video_pixabay(busca, chave, destino, ja_usados):
    import requests
    r = requests.get("https://pixabay.com/api/videos/", params={"key": chave, "q": busca, "video_type": "film",
                     "safesearch": "true", "order": "popular", "per_page": 50, "min_height": 1080}, timeout=60)
    r.raise_for_status()
    bicho = r"\b(cat|cats|kitten|kitty)\b" if re.search(r"\bcat", busca) else r"\b(dog|dogs|puppy)\b"
    outro = r"\b(dog|dogs|puppy)\b" if "cat" in bicho else r"\b(cat|cats|kitten)\b"
    selvagem = re.compile(r"lion|tiger|leopard|cheetah|lynx|cougar|jaguar|panther|wild|safari|wolf|fox|coyote|zoo|prey|woman|man|girl|boy|people|person|human|child|kid|lady|owner|family|couple", re.I)
    hits = [h for h in r.json().get("hits", []) if f"px{h['id']}" not in ja_usados and 4 <= h.get("duration", 0) <= 60
            and re.search(bicho, h.get("tags", "")) and not selvagem.search(h.get("tags", ""))
            and not re.search(outro, h.get("tags", ""))]
    # prefere vídeo vertical; depois o 4K (dá para cortar em 9:16 sem perder nitidez)
    hits.sort(key=lambda h: (h["videos"]["medium"]["height"] <= h["videos"]["medium"]["width"], not h["videos"]["large"]["url"], random.random()))
    for h in hits:
        v = h["videos"]["large"] if h["videos"]["large"]["url"] else h["videos"]["medium"]
        if v["url"]:
            baixar(v["url"], destino)
            ja_usados.add(f"px{h['id']}")
            if brilho(destino) < 85:  # vídeo escuro demais fica "macabro"
                continue
            return {"user": {"name": h.get("user", "")}}
    raise RuntimeError("sem vídeo para " + busca)


def brilho(arq):
    """Brilho médio (0 a 255) de um quadro do meio do vídeo."""
    out = subprocess.run(["ffmpeg", "-v", "error", "-ss", "2", "-i", str(arq), "-frames:v", "1", "-vf", "scale=1:1,format=gray",
                          "-f", "rawvideo", "-"], capture_output=True).stdout
    return out[0] if out else 0


def video_pet(busca, destino, ja_usados):
    if os.environ.get("PIXABAY_KEY"):
        return video_pixabay(busca, os.environ["PIXABAY_KEY"], destino, ja_usados), "Pixabay"
    return video_pexels(busca, os.environ["PEXELS_KEY"], destino, ja_usados), "Pexels"


# ---------- montagem ----------
def ffmpeg(args):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + args, check=True)


def montar_reel(clipe, inicio, foto, gancho, nome, loja_txt, saida, tmp):
    tmp.mkdir(parents=True, exist_ok=True)
    camada_gancho(gancho, tmp / "g.png")
    cartao_produto(foto, tmp / "c.jpg")
    camada_produto(nome, loja_txt, tmp / "p.png")
    quadro_final(tmp / "f.jpg")
    n2 = int((T2 + XF) * FPS)
    filtro = (
        f"[0:v]trim=start={inicio}:duration={T1 + XF},setpts=PTS-STARTPTS,scale={W}:{H}:force_original_aspect_ratio=increase,"
        f"crop={W}:{H},fps={FPS},format=yuv420p[v0];"
        f"[v0][1:v]overlay=0:0:enable='gte(t,0.15)'[s1];"
        f"[2:v]scale={int(W*1.25)}:-1,zoompan=z='min(zoom+0.0009,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={n2}:s={W}x{H}:fps={FPS},"
        f"format=yuv420p[c2];[c2][3:v]overlay=0:0[s2];"
        f"[4:v]scale={W}:{H},zoompan=z='min(zoom+0.0012,1.06)':d={int((T3)*FPS)}:s={W}x{H}:fps={FPS},format=yuv420p[s3];"
        f"[s1][s2]xfade=transition=slideleft:duration={XF}:offset={T1}[a];"
        f"[a][s3]xfade=transition=fade:duration={XF}:offset={T1 + T2}[v]"
    )
    total = T1 + T2 + T3 + XF
    ffmpeg(["-i", str(clipe), "-loop", "1", "-i", str(tmp / "g.png"), "-loop", "1", "-i", str(tmp / "c.jpg"),
            "-loop", "1", "-i", str(tmp / "p.png"), "-loop", "1", "-i", str(tmp / "f.jpg"),
            "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100",
            "-filter_complex", filtro, "-map", "[v]", "-map", "5:a", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(saida)])


def legenda(p, loja_txt):
    return (f"#publi | {p['gancho']} 🐾\n{nome_curto(p['nome'], 70)}, {loja_txt}.\n"
            f"O preço do dia a gente manda no grupo.\n💬 Comenta QUERO que te envio o link do grupo\n"
            f"#interesseirosdeplantao #achadinhospet #promocaopet #{'gatos' if 'gato' in norm(p['gancho'] + p['nome']) else 'cachorro'} #ofertapet")


def duracao(arq):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(arq)],
                         capture_output=True, text=True).stdout.strip()
    return float(out or 0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=int(os.environ.get("QTD_REELS", 20)))
    ap.add_argument("--saida", default="saida")
    ap.add_argument("--teste", action="store_true")
    a = ap.parse_args()
    saida = Path(a.saida); saida.mkdir(exist_ok=True)
    tmp = saida / "_tmp"; tmp.mkdir(exist_ok=True)
    reg_path = RAIZ / "usados.json"
    reg = json.loads(reg_path.read_text()) if reg_path.exists() else {"produtos": [], "pexels": []}

    if a.teste:
        ffmpeg(["-f", "lavfi", "-i", f"testsrc2=size=720x1280:rate=30:duration=6", "-pix_fmt", "yuv420p", str(tmp / "clip.mp4")])
        im = Image.new("RGB", (800, 800), (240, 240, 240)); ImageDraw.Draw(im).ellipse([150, 150, 650, 650], fill=LARANJA); im.save(tmp / "foto.jpg")
        prods = [{"id": "1", "loja": "Shopee", "nome": "Arranhador Para Gatos Poste Brinquedo Bolinha Interativo Sisal 40cm", "foto": ""}]
        escolhidos = escolher(prods, set(), 1)
    else:
        prods = ler_catalogo(os.environ["CATALOGO_CSV"])
        escolhidos = escolher(prods, set(reg["produtos"]), a.n * 3)
    print(f"{len(escolhidos)} produtos escolhidos")

    pex_usados = set(reg["pexels"])
    with open(saida / "legendas.csv", "w", newline="", encoding="utf-8") as fcsv:
        wr = csv.writer(fcsv); wr.writerow(["arquivo", "legenda", "produto", "loja", "id", "credito_video"])
        i = 0
        for p in escolhidos:
            if i >= a.n:
                break
            i += 1
            loja_txt = next((v for k, v in LOJA_TXT.items() if k in norm(p["loja"])), "na loja online")
            nome = nome_curto(p["nome"])
            arq = saida / f"reel-{i:02d}.mp4"
            try:
                if a.teste:
                    clipe, foto, credito = tmp / "clip.mp4", tmp / "foto.jpg", "teste"
                else:
                    foto = baixar(p["foto"], tmp / f"foto{i}.jpg")
                    v, banco = video_pet(p["busca"], tmp / f"clip{i}.mp4", pex_usados)
                    clipe, credito = tmp / f"clip{i}.mp4", f"{v['user']['name']} ({banco})"
                d = duracao(clipe)
                inicio = round(random.uniform(0, max(0, d - T1 - XF - 0.5)), 2)
                montar_reel(clipe, inicio, foto, p["gancho"], nome, loja_txt, arq, tmp / f"r{i}")
                wr.writerow([arq.name, legenda(p, loja_txt), p["nome"], p["loja"], p["id"], credito])
                reg["produtos"].append(p["id"])
                print("ok", arq.name, "|", p["gancho"], "|", nome)
            except Exception as e:
                print("pulei", p.get("id"), e, file=sys.stderr)
                i -= 1
    reg["pexels"] = sorted(pex_usados)
    if not a.teste:
        reg_path.write_text(json.dumps(reg, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
