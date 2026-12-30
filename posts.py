#!/usr/bin/env python3
"""Post semanal de tema (carrossel 1080x1350) no modelo novo de arte.

Capa: cena de IA (Cloudflare) + título condensado + círculo + cursiva + pílula + selo "Feito com IA".
Slides 2 a 4: os 3 produtos do tema (foto, loja, "Preço do dia no grupo"), sem preço.
Os temas giram uma vez por semana (lista da Mariana). Nunca abreviar Mercado Livre como "ML". Saída: posts/AAAA-MM-DD/ + posts/indice.json.
O Apps Script PostsTema.gs leva o carrossel para o Drive e para a fila (quinta a sábado, 20h).

Uso: python posts.py            (CATALOGO_CSV, CF_API_TOKEN, CF_ACCOUNT_ID no ambiente)
     python posts.py --teste    (sem internet)
"""
import argparse, datetime as dt, json, os, random, re, sys
from pathlib import Path
from PIL import Image, ImageDraw

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "arte"))
import montar  # noqa: E402
import arte    # noqa: E402

CTA = "as ofertas estão no grupo:\nlink na bio 📲"
CAO, GATO = montar.CAO_IA, montar.GATO_IA

# tema: título, destaque, cursiva, produtos (regex no nome), cena, abertura da legenda
TEMAS = [
    {"id": "parece-caro", "titulo": "parece caro, mas é {loja}", "destaque": "{destaque}", "sub": "pet chique, bolso feliz 😏",
     "busca": r"cama|caminha|fonte|arranhador|comedouro elevado|bebedouro|toca|casinha",
     "cena": CAO + " resting on an elegant modern pet bed next to a stylish ceramic water fountain in a chic living room",
     "intro": "Parece coisa de pet shop chique, mas saiu {loja_txt}:"},
    {"id": "carrinho", "titulo": "o que eu coloquei no carrinho", "destaque": "carrinho", "sub": "tem coisa boa aqui 👀",
     "busca": r".", "cena": CAO + " sitting curiously next to an open delivery cardboard box with new pet toys and treats on the living-room floor",
     "intro": "O que foi pro meu carrinho esta semana:"},
    {"id": "saude-bucal", "titulo": "dentinhos limpos sem drama", "destaque": "dentinhos", "sub": "pro cão e pro gato 🦷",
     "busca": r"dental|dente|escova|creme dental|pasta|osso|palito", "cena": CAO + " smiling with clean white teeth, holding a rope chew toy, sitting on a soft rug",
     "intro": "Cuidar dos dentinhos fica mais fácil com isto:"},
    {"id": "pet-idoso", "titulo": "conforto pro pet idoso", "destaque": "idoso", "sub": "ele merece cada mimo 🤍",
     "busca": r"ortoped|rampa|escada|antiderrapante|cama|colchonete|almofada", "cena": "a calm senior dog with a grey muzzle resting on a thick orthopedic bed by the window",
     "intro": "Pro pet idoso, conforto faz toda a diferença:"},
    {"id": "filhote", "titulo": "chegou filhote em casa?", "destaque": "filhote", "sub": "o kit que salva a primeira semana 🍼",
     "busca": r"filhote|tapete higienico|mordedor|brinquedo|caminha|coleira|peitoral",
     "cena": "a cute Brazilian caramel mixed-breed puppy (vira-lata caramelo) sitting on a soft rug next to a small chew toy and a tiny bed",
     "intro": "Chegou filhote? Esses achados ajudam muito:"},
    {"id": "achadinhos", "titulo": "achadinhos da semana", "destaque": "semana", "sub": "a gente garimpa por você 🐾",
     "busca": r".", "cena": GATO + " and " + CAO + " lying together on a cream sofa surrounded by a few new pet accessories",
     "intro": "Os achadinhos que mais gostei esta semana:"},
]


def escolher(catalogo, tema):
    cand = [p for p in catalogo if re.search(tema["busca"], montar.norm(p["nome"])) and not montar.EXCLUIR.search(montar.norm(p["nome"]))
            and "magalu" not in montar.norm(p["loja"]) and "magazine" not in montar.norm(p["loja"])]
    random.shuffle(cand)
    if tema["id"] == "parece-caro":  # todos da mesma loja (vai no título)
        por_loja = {}
        for p in cand:
            por_loja.setdefault("shopee" if "shopee" in montar.norm(p["loja"]) else "mercado", []).append(p)
        cand = max(por_loja.values(), key=len) if por_loja else []
    return cand[:6]  # 3 + reserva se a foto falhar


def slide_produto(foto, nome, loja_txt, k, destino, tmp, total=3):
    """Cartão de produto dos Reels (1080x1920) encaixado no feed 1080x1350."""
    montar.cartao_produto(foto, tmp / "c.jpg")
    montar.camada_produto(montar.nome_curto(nome), loja_txt, tmp / "p.png", k, total)
    alto = Image.open(tmp / "c.jpg").convert("RGBA")
    alto.alpha_composite(Image.open(tmp / "p.png"))
    alto = alto.crop((0, 120, 1080, 1800)).convert("RGB")  # tira as sobras de cima e de baixo
    alto.thumbnail((1080, 1350))
    base = Image.new("RGB", (1080, 1350), montar.CREME)
    base.paste(alto, ((1080 - alto.width) // 2, (1350 - alto.height) // 2))
    base.save(destino)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--teste", action="store_true")
    ap.add_argument("--tema", help="força um tema (id)")
    a = ap.parse_args()
    hoje = dt.date.today()
    tema = next((t for t in TEMAS if t["id"] == a.tema), None) or TEMAS[hoje.isocalendar()[1] % len(TEMAS)]
    pasta = RAIZ / "posts" / hoje.isoformat(); pasta.mkdir(parents=True, exist_ok=True)
    tmp = RAIZ / "posts" / "_tmp"; tmp.mkdir(parents=True, exist_ok=True)

    if a.teste:
        catalogo = []
        for k in range(4):
            Image.new("RGB", (800, 800), (240, 240, 240)).save(tmp / f"foto{k}.jpg")
            catalogo.append({"id": str(k), "loja": "Shopee", "nome": f"Cama Pet Ortopédica Modelo {k} Lavável", "foto": str(tmp / f"foto{k}.jpg")})
    else:
        catalogo = montar.ler_catalogo(os.environ["CATALOGO_CSV"])
    prods = escolher(catalogo, tema)

    ok = []
    for j, p in enumerate(prods):
        if len(ok) == 3:
            break
        try:
            foto = Path(p["foto"]) if a.teste else montar.baixar(p["foto"], tmp / f"f{j}.jpg")
            loja = next((v for k, v in montar.LOJA_TXT.items() if k in montar.norm(p["loja"])), "na loja online")
            ok.append((p, foto, loja))
        except Exception as e:
            print("foto falhou", p["id"], e, file=sys.stderr)
    if len(ok) < 3:
        sys.exit(f"tema {tema['id']}: menos de 3 produtos com foto")

    shopee = "shopee" in montar.norm(ok[0][0]["loja"])
    titulo = tema["titulo"].format(loja="da shopee" if shopee else "do mercado livre")
    destaque = tema["destaque"].format(destaque="shopee" if shopee else "mercado")
    extra = ", the upper 40% of the frame is a calm softly blurred wall, subject in the lower half"
    if a.teste:
        Image.new("RGB", (1088, 1360), (190, 160, 130)).save(tmp / "cena.jpg"); fundo = tmp / "cena.jpg"
    else:
        fundo = arte.cena_ia(tema["cena"] + extra + ", " + arte.ESTILO, tmp / "cena.jpg", 1088, 1360)
    arte.desenhar([("1-capa.png", {"titulo": titulo, "destaque": destaque, "sub": tema["sub"], "cta": CTA,
                                    "fundo": Path(fundo).resolve().as_uri(), "produto": "", "ia": True})], pasta)
    for k, (p, foto, loja) in enumerate(ok, 1):
        slide_produto(foto, p["nome"], loja, k, pasta / f"{k + 1}-produto.png", tmp)

    itens = "\n".join(f"• {montar.nome_curto(p['nome'], 60)} ({loja.split(' ', 1)[1]})" for p, _, loja in ok)
    intro = tema["intro"].format(loja_txt="da Shopee" if shopee else "do Mercado Livre")
    legenda = (f"#publi | {intro}\n{itens}\n\nO preço do dia a gente manda no grupo do WhatsApp (link na bio) 📲\n"
               f"Salva pra não perder e manda pra quem tem pet 🐾\n"
               f"#interesseirosdeplantao #achadinhospet #promocaopet #ofertapet #{tema['id'].replace('-', '')}")
    info = {"data": hoje.isoformat(), "tema": tema["id"], "titulo": titulo, "legenda": legenda, "feito_com_ia": True,
            "slides": sorted(x.name for x in pasta.glob("*.png")), "produtos": [p["id"] for p, _, _ in ok]}
    (pasta / "post.json").write_text(json.dumps(info, ensure_ascii=False, indent=1))
    ind = RAIZ / "posts" / "indice.json"
    lista = json.loads(ind.read_text()) if ind.exists() else []
    lista = [x for x in lista if x != hoje.isoformat()] + [hoje.isoformat()]
    ind.write_text(json.dumps(lista[-12:], indent=1))
    print("ok", tema["id"], "|", titulo, "|", info["slides"])


if __name__ == "__main__":
    main()
