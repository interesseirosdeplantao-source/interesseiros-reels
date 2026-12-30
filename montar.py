#!/usr/bin/env python3
"""Monta Reels verticais (1080x1920) do Interesseiros de Plantão.

Fluxo: lê o catálogo exportado do DivulgaLinks (CSV público da planilha),
escolhe produtos que ainda não viraram Reels, busca um vídeo de pet no Pexels
(licença livre para uso comercial) e monta 3 cenas:
  1) abertura: cena de IA (Cloudflare) no modelo novo de arte, com zoom lento;
     sem CF_API_TOKEN (ou se a IA falhar), vídeo do pet do Pixabay + gancho grande (0 a 3,2 s)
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
T1, TP, T3, XF = 3.2, 2.2, 2.0, 0.3  # gancho, cada produto, final, transição
POR_REEL = 3  # duração das cenas e da transição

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
# modelo novo (abertura com IA): tema -> 3 versões de (título, palavra do círculo, frase cursiva).
# As versões A, B e C se alternam dentro de cada leva; a coluna "versao_gancho" do legendas.csv diz qual saiu,
# e a aba "Métricas" (1ª linha da legenda = título) mostra qual prende mais.
TITULOS = {
    "arranhador": [("salve o seu sofá", "sofá", "o gato arranha onde pode 😼"),
                   ("seu gato destrói o sofá?", "sofá", "a culpa não é dele 😹"),
                   ("arranhador que o gato usa de verdade", "verdade", "adeus sofá arranhado ✨")],
    "fonte": [("ele bebe pouca água?", "água", "3 achados que ajudam ✨"),
              ("gato que não bebe água?", "água", "a fonte muda tudo 💧"),
              ("água fresquinha o dia todo", "fresquinha", "sem trocar toda hora 💧")],
    "cama": [("cama de pet de rico", "rico", "sem pagar caro 😏"),
             ("ele merece dormir melhor", "melhor", "olha essas caminhas 🐾"),
             ("parece cama de hotel", "hotel", "mas é achadinho 😴")],
    "comedouro": [("a hora da comida é sagrada", "sagrada", "3 achados pra ela 🍽️"),
                  ("ele come rápido demais?", "rápido", "o comedouro certo ajuda 🐢"),
                  ("comedouro bonito e barato", "barato", "existe sim 😏")],
    "brinquedo": [("brinquedos que distraem quando você sai", "distraem", "adeus sofá roído 😅"),
                  ("pet entediado destrói a casa", "entediado", "3 brinquedos que salvam 🙏"),
                  ("o brinquedo favorito dele", "favorito", "pode ser um destes 🐾")],
    "petisco": [("ele faz essa cara pra ganhar petisco", "petisco", "e a gente sempre cede 🙈"),
                ("petisco que ele ama", "ama", "e cabe no bolso 😋"),
                ("quem resiste a essa carinha?", "carinha", "petiscos pra mimar 🦴")],
    "racao": [("ração boa sem pagar caro", "caro", "olha esses achados 👀"),
              ("pacote grande compensa?", "compensa", "faz a conta com a gente 🧮"),
              ("a ração acabou de novo?", "acabou", "estoque sem susto 🛒")],
    "areia": [("caixinha sem cheiro existe", "existe", "gateiros, confiem 😼"),
              ("areia que não espalha", "espalha", "casa limpa de verdade ✨"),
              ("cheiro de caixinha nunca mais", "nunca", "3 achados pra gateiros 😼")],
    "tapete higienico": [("xixi fora do lugar?", "xixi", "3 achados que salvam 🙏"),
                         ("filhote fazendo xixi em tudo?", "xixi", "começa por aqui 🐶"),
                         ("tapete que segura mesmo", "segura", "sem vazar no chão ✨")],
    "coleira": [("passeio mais tranquilo", "tranquilo", "achados pro passeio 🐾"),
                ("ele puxa na guia?", "puxa", "o peitoral certo ajuda 🦮"),
                ("pronto pro passeio", "passeio", "com conforto e estilo 🐾")],
    "transporte": [("vai viajar com o pet?", "viajar", "leva junto com conforto 🧳"),
                   ("ida ao vet sem drama", "drama", "a caixa certa ajuda 🐱"),
                   ("pet viajando com estilo", "estilo", "achados pra levar junto 🚗")],
    "shampoo": [("banho de pet shop em casa", "casa", "e cheirosinho 🛁"),
                ("cheirinho de banho por mais tempo", "cheirinho", "3 achados pro banho 🫧"),
                ("banho em casa sem bagunça", "bagunça", "olha esses achados 🛁")],
    "geral": [("achadinhos que a gente garimpou", "achadinhos", "3 achados do dia 🐾"),
              ("o que tá valendo a pena hoje", "valendo", "3 achados pet 🐾"),
              ("achados que parecem caros", "caros", "mas não são 😏")],
}
_VERSOES = {}


def titulo_do_tema(tema):
    """Próxima versão (A, B, C) do título deste tema nesta leva."""
    opcoes = TITULOS.get(tema, TITULOS["geral"])
    k = _VERSOES.get(tema, 0)
    _VERSOES[tema] = k + 1
    return "ABC"[k % len(opcoes)], opcoes[k % len(opcoes)]


CAO_IA = "a happy Brazilian caramel mixed-breed dog (vira-lata caramelo)"
GATO_IA = "a relaxed tabby cat"
CENAS = {  # {pet} vira o cão ou o gato
    "arranhador": "{pet} stretching next to a tall sisal cat scratching post beside a cream sofa",
    "fonte": "{pet} drinking from a modern ceramic pet water fountain on the kitchen floor",
    "cama": "{pet} sleeping on an elegant grey orthopedic pet bed with a light blanket next to the sofa",
    "comedouro": "{pet} looking excitedly at a raised ceramic food bowl with kibble on the kitchen floor",
    "brinquedo": "{pet} playing on the living-room rug with colorful chew toys and a puzzle ball",
    "petisco": "{pet} sitting politely with big begging eyes looking up at a small jar of treats on a coffee table",
    "racao": "{pet} sitting next to a big bag of pet food and a full bowl of kibble in the kitchen",
    "areia": "{pet} sitting next to a clean modern covered litter box in a bright laundry room",
    "tapete higienico": "{pet} (a puppy) sitting proudly next to a clean white pee pad on the floor of a bright apartment",
    "coleira": "{pet} wearing a colorful harness and leash, waiting happily by the apartment front door",
    "transporte": "{pet} resting inside an open pet travel carrier next to a small suitcase",
    "shampoo": "{pet} wrapped in a soft towel after a bath, fluffy and clean, in a bright bathroom",
    "geral": "{pet} relaxing on a soft rug surrounded by a few new pet accessories",
}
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


def camada_produto(nome, loja_txt, caminho, k=1, total=3):
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    texto_central(d, [f"Achado {k} de {total}"], fonte("Baloo2.ttf", 104, 800), 170, PETROLEO + (255,))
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


def especie_da_busca(busca):
    """Espécie do bicho que aparece no vídeo/cena (vale para a hashtag e para a IA)."""
    return "gato" if re.search(r"\b(cat|kitten)", busca or "") else "cao"


def escolher(prods, usados, n):
    """Devolve n grupos de 3 produtos, de preferência do mesmo tema."""
    cand = [p for p in prods if p["id"] not in usados and not EXCLUIR.search(norm(p["nome"])) and "magalu" not in norm(p["loja"]) and "magazine" not in norm(p["loja"])]
    random.shuffle(cand)
    por_tema = {}
    for p in cand:
        p["tema"], p["gancho"], p["busca"] = tema_do(p["nome"])
        por_tema.setdefault(p["tema"], []).append(p)
    grupos = []
    temas = sorted(por_tema, key=lambda t: -len(por_tema[t]))
    while len(grupos) < n and sum(len(v) for v in por_tema.values()) >= POR_REEL:
        avancou = False
        for t in temas:
            if len(grupos) >= n:
                break
            if len(por_tema[t]) >= POR_REEL + 1:  # +1 de reserva caso uma foto falhe
                grupos.append([por_tema[t].pop() for _ in range(POR_REEL + 1)])
                avancou = True
        if not avancou:  # sobras: mistura temas
            resto = [p for t in temas for p in por_tema[t]]
            for t in temas:
                por_tema[t] = []
            while len(grupos) < n and len(resto) >= POR_REEL:
                g = [resto.pop() for _ in range(min(POR_REEL + 1, len(resto)))]
                txt = norm(" ".join(p["nome"] for p in g))
                gato, cao = bool(re.search(r"\bgat|felin", txt)), bool(re.search(r"\bcao|\bcaes|cachorr|canin", txt))
                gancho, busca = ("3 achadinhos pro seu gato", "cute kitten home") if gato and not cao else \
                                ("3 achadinhos pro seu cão", "cute puppy home") if cao and not gato else \
                                ("3 achadinhos pet do dia", random.choice(["cute puppy home", "cute kitten home"]))
                for p in g:
                    p["gancho"], p["busca"], p["tema"] = gancho, busca, "geral"
                grupos.append(g)
            break
    return grupos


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
            and re.search(bicho, ",".join(h.get("tags", "").split(",")[:3])) and not selvagem.search(h.get("tags", ""))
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


def abertura_ia(tema, busca, destino, tmp, versao=None):
    """Cena de IA + título no modelo novo (arte/modelo.html), formato 1080x1920."""
    sys.path.insert(0, str(RAIZ / "arte"))
    import arte
    especie = especie_da_busca(busca)
    pet = GATO_IA if especie == "gato" else CAO_IA
    # 30/12: só retrato (cabeça e peito) ou enrolado dormindo; corpo inteiro saía deformado
    objetos = {"arranhador": "the arm of a cream sofa", "fonte": "a ceramic water bowl", "comedouro": "a ceramic bowl of kibble", "brinquedo": "a rope chew toy",
               "petisco": "a small jar of pet treats", "racao": "a ceramic bowl of kibble", "areia": "a potted plant", "tapete higienico": "a folded white towel",
               "coleira": "a folded colorful leash", "transporte": "a small suitcase", "shampoo": "a stack of folded towels"}
    if tema == "cama":
        cena = f"{pet} curled up asleep in a tight ball on a soft round pet bed, seen from slightly above, face visible and resting on its own paws"
    else:
        cena = (f"close-up front portrait of {pet}, only the head, neck and front of the chest are visible, facing the camera with both eyes looking at the viewer, "
                f"the rest of the body is out of frame, sitting behind {objetos.get(tema, 'a linen cushion')}, cozy warm living room softly blurred behind")
    fundo = arte.cena_ia(cena + ", the upper 40% of the frame is a calm softly blurred wall, the animal is in the lower half, photorealistic lifestyle photograph, warm natural window light, "
                         "soft beige, cream and warm wood tones, exactly one animal, natural anatomy, no text, no logos, no people, no hands", tmp / "cena.jpg", 1080, 1920)
    titulo, destaque, sub = versao or TITULOS.get(tema, TITULOS["geral"])[0]
    d = {"titulo": titulo, "destaque": destaque, "sub": sub, "cta": "", "formato": "reel",
         "fundo": Path(fundo).resolve().as_uri(), "produto": "", "ia": True, "desce": 0 if tema == "cama" else 420}
    arte.desenhar([(Path(destino).name, d)], Path(destino).resolve().parent)
    return destino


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


def montar_reel(clipe, inicio, itens, gancho, saida, tmp, abertura=None):
    """itens = lista de (foto, nome, loja_txt). abertura = PNG da cena de IA (no lugar do vídeo + gancho)."""
    tmp.mkdir(parents=True, exist_ok=True)
    camada_gancho(gancho, tmp / "g.png")
    quadro_final(tmp / "f.jpg")
    entradas = (["-loop", "1", "-i", str(abertura)] if abertura else ["-i", str(clipe)]) + ["-loop", "1", "-i", str(tmp / "g.png")]
    for k, (foto, nome, loja_txt) in enumerate(itens, 1):
        cartao_produto(foto, tmp / f"c{k}.jpg")
        camada_produto(nome, loja_txt, tmp / f"p{k}.png", k, len(itens))
        entradas += ["-loop", "1", "-i", str(tmp / f"c{k}.jpg"), "-loop", "1", "-i", str(tmp / f"p{k}.png")]
    ifinal = 2 + 2 * len(itens)
    entradas += ["-loop", "1", "-i", str(tmp / "f.jpg"), "-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"]
    nprod = int((TP + XF) * FPS)
    if abertura:  # cena parada com zoom lento (movimento) e o título já desenhado
        f = [f"[0:v]scale={int(W*1.25)}:-1,zoompan=z='min(zoom+0.0004,1.04)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
             f"d={int((T1 + XF) * FPS)}:s={W}x{H}:fps={FPS},format=yuv420p[s0]"]
    else:
        f = [f"[0:v]trim=start={inicio}:duration={T1 + XF},setpts=PTS-STARTPTS,scale={W}:{H}:force_original_aspect_ratio=increase,"
             f"crop={W}:{H},fps={FPS},format=yuv420p[v0]",
             "[v0][1:v]overlay=0:0:enable='gte(t,0.15)'[s0]"]
    for k in range(1, len(itens) + 1):
        c, pcam = 2 * k, 2 * k + 1
        f.append(f"[{c}:v]scale={int(W*1.25)}:-1,zoompan=z='min(zoom+0.0012,1.10)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                 f"d={nprod}:s={W}x{H}:fps={FPS},format=yuv420p[c{k}];[c{k}][{pcam}:v]overlay=0:0[s{k}]")
    f.append(f"[{ifinal}:v]scale={W}:{H},zoompan=z='min(zoom+0.0012,1.06)':d={int(T3*FPS)}:s={W}x{H}:fps={FPS},format=yuv420p[sf]")
    atual, off = "s0", T1
    for k in range(1, len(itens) + 1):
        f.append(f"[{atual}][s{k}]xfade=transition=slideleft:duration={XF}:offset={off:.2f}[x{k}]")
        atual, off = f"x{k}", off + TP
    f.append(f"[{atual}][sf]xfade=transition=fade:duration={XF}:offset={off:.2f}[v]")
    total = off + T3 + XF
    ffmpeg(entradas + ["-filter_complex", ";".join(f), "-map", "[v]", "-map", f"{ifinal + 1}:a", "-t", f"{total:.2f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "21", "-pix_fmt", "yuv420p", "-r", str(FPS),
            "-c:a", "aac", "-b:a", "128k", "-movflags", "+faststart", str(saida)])


def legenda(grupo, lojas):
    itens = "\n".join(f"• {nome_curto(p['nome'], 60)} ({l.split(' ', 1)[1]})" for p, l in zip(grupo, lojas))
    especie = "gatos" if especie_da_busca(grupo[0].get("busca")) == "gato" else "cachorro"
    return (f"#publi | {grupo[0]['gancho']} 🐾\n{itens}\n"
            f"O preço do dia a gente manda no grupo.\n💬 Comenta QUERO que te envio o link do grupo\n"
            f"#interesseirosdeplantao #achadinhospet #promocaopet #{especie} #ofertapet")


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
        for k, cor in enumerate([LARANJA, PETROLEO, AMARELO, TINTA]):
            im = Image.new("RGB", (800, 800), (240, 240, 240)); ImageDraw.Draw(im).ellipse([150, 150, 650, 650], fill=cor); im.save(tmp / f"foto{k}.jpg")
        prods = [{"id": str(k), "loja": "Shopee", "nome": f"Arranhador Para Gatos Modelo {k} Sisal 40cm Com Bolinha", "foto": ""} for k in range(4)]
        grupos = escolher(prods, set(), 1)
    else:
        prods = ler_catalogo(os.environ["CATALOGO_CSV"])
        grupos = escolher(prods, set(reg["produtos"]), a.n + 5)
    print(f"{len(grupos)} grupos de produtos")

    pex_usados = set(reg["pexels"])
    with open(saida / "legendas.csv", "w", newline="", encoding="utf-8") as fcsv:
        wr = csv.writer(fcsv); wr.writerow(["arquivo", "legenda", "produto", "loja", "id", "credito_video", "feito_com_ia", "versao_gancho"])
        i = 0
        for grupo in grupos:
            if i >= a.n:
                break
            arq = saida / f"reel-{i + 1:02d}.mp4"
            try:
                ok = []
                for j, p in enumerate(grupo):
                    if len(ok) == POR_REEL:
                        break
                    try:
                        foto = tmp / f"foto{j}.jpg" if a.teste else baixar(p["foto"], tmp / f"f{i}_{j}.jpg")
                        ok.append((p, foto))
                    except Exception as e:
                        print("foto falhou", p["id"], e, file=sys.stderr)
                if len(ok) < POR_REEL:
                    raise RuntimeError("menos de 3 fotos")
                lojas = [next((v for k, v in LOJA_TXT.items() if k in norm(p["loja"])), "na loja online") for p, _ in ok]
                abertura, ia, letra = None, False, ""
                if os.environ.get("CF_API_TOKEN") and not os.environ.get("SEM_IA"):
                    try:
                        (tmp / f"r{i}").mkdir(parents=True, exist_ok=True)
                        letra, ver = titulo_do_tema(grupo[0].get("tema", "geral"))
                        abertura = abertura_ia(grupo[0].get("tema", "geral"), grupo[0]["busca"], tmp / f"r{i}" / "abertura.png", tmp / f"r{i}", ver)
                        ia = True
                        t = ver[0]
                        grupo[0]["gancho"] = t[0].upper() + t[1:]
                    except Exception as e:
                        print("IA falhou, uso vídeo do Pixabay:", e, file=sys.stderr)
                clipe, credito, inicio = None, "cena feita com IA (Cloudflare)", 0
                if not abertura:
                    if a.teste:
                        clipe, credito = tmp / "clip.mp4", "teste"
                    else:
                        v, banco = video_pet(grupo[0]["busca"], tmp / f"clip{i}.mp4", pex_usados)
                        clipe, credito = tmp / f"clip{i}.mp4", f"{v['user']['name']} ({banco})"
                    d = duracao(clipe)
                    inicio = round(random.uniform(0, max(0, d - T1 - XF - 0.5)), 2)
                itens = [(foto, nome_curto(p["nome"]), l) for (p, foto), l in zip(ok, lojas)]
                montar_reel(clipe, inicio, itens, grupo[0]["gancho"], arq, tmp / f"r{i}", abertura)
                ps = [p for p, _ in ok]
                wr.writerow([arq.name, legenda(ps, lojas), " | ".join(p["nome"] for p in ps), " | ".join(p["loja"] for p in ps),
                             " | ".join(p["id"] for p in ps), credito, "sim" if ia else "não", (grupo[0].get("tema", "geral") + " " + letra) if ia else ""])
                reg["produtos"] += [p["id"] for p in ps]
                i += 1
                print("ok", arq.name, "|", grupo[0]["gancho"], "|", " / ".join(nome_curto(p["nome"], 30) for p in ps))
            except Exception as e:
                print("pulei grupo", e, file=sys.stderr)
    reg["pexels"] = sorted(pex_usados)
    if not a.teste:
        reg_path.write_text(json.dumps(reg, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
