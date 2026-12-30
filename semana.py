#!/usr/bin/env python3
"""Pacote semanal de posts no modelo novo (substitui postsDaSemanaV2 e carrosselTemas do Apps Script).

Todo domingo gera, em posts/semana-AAAA-MM-DD/:
  - carrosséis: capa (cena de IA + título) + 3 produtos do tema;
  - posts de uma imagem em 3 estilos que se alternam (faixa e moldura com foto real; tela cheia com cena de IA) + dicas em cards;
  - stories 1080x1920 com a mesma cena.
Saída: semana.json na pasta + posts/semanas.json (índice). O PostsTema.gs confere as capas e põe tudo na fila.

Uso: python semana.py [--carrosseis 4] [--feeds 10]     |     python semana.py --teste (sem internet)
"""
import argparse, datetime as dt, json, os, random, re, sys
from pathlib import Path
from PIL import Image

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "arte"))
import montar, arte, posts, pets_fotos  # noqa: E402

CAO, GATO = montar.CAO_IA, montar.GATO_IA
CAO2 = "a black and white mixed-breed dog (vira-lata)"
CTA = "as ofertas estão no grupo:\nlink na bio 📲"
POSE = ", the animal is lying down or sitting in a side view, the head and face are clearly visible and in focus, belly and groin hidden by fluffy fur"
EXTRA = ", the upper 40% of the frame is a calm softly blurred wall, subject in the lower half"
DECOR = r"cama|caminha|fonte|arranhador|elevado|toca|casinha|nicho|madeira"

# (id, bicho, título, palavra do círculo, cursiva, busca no nome, cena, abertura da legenda, loja exigida)
CARROSSEIS = [
    ("filhote", "cao", "chegou filhote em casa?", "filhote", "o kit da primeira semana 🍼", r"filhote|tapete higienico|mordedor|brinquedo|caminha|coleira", "a cute Brazilian caramel mixed-breed puppy (vira-lata caramelo) lying on a soft rug next to a small chew toy", "Chegou filhote? Esses achados ajudam muito:", ""),
    ("caro-shopee", "ambos", "parece caro, mas é da shopee", "shopee", "pet chique, bolso feliz 😏", DECOR, CAO + " resting on an elegant modern pet bed in a chic living room", "Parece coisa de pet shop chique, mas é da Shopee:", "shopee"),
    ("carrinho", "ambos", "o que eu coloquei no carrinho", "carrinho", "tem coisa boa aqui 👀", r".", CAO + " sitting curiously next to an open plain cardboard box with new pet toys on the living-room floor", "O que foi pro meu carrinho esta semana:", ""),
    ("viagem", "ambos", "vai viajar com o pet?", "viajar", "a mala dele tá pronta 🧳", r"transporte|portatil|garrafa|cinto|bolsa|mochila|assento", CAO2 + " lying next to a small suitcase and an open pet travel carrier by the front door", "Pra viagem com o pet ficar mais tranquila:", ""),
    ("saude-gato", "gato", "mimos que seu gato merece", "gato", "gateiros, salvem este 😼", r"fonte|escova|arranhador|toca|catnip|varinha|rede", GATO + " lying on a cream armchair next to a sisal scratching post", "Pra casa de gateiro:", ""),
    ("caro-mercado", "ambos", "parece caro, mas é do mercado livre", "mercado", "achado de respeito 😏", DECOR, GATO + " resting on an elegant modern pet bed next to a stylish floor lamp", "Parece de loja chique, mas é do Mercado Livre:", "mercado"),
    ("sozinho", "cao", "ele fica sozinho em casa?", "sozinho", "isso aqui distrai 🏠", r"recheav|kong|lamber|lambedor|automatico|alimentador|interativ|mordedor", CAO + " lying on a rug licking a silicone lick mat in a quiet sunny living room", "Pra quando você precisa sair e ele fica em casa:", ""),
    ("bucal", "ambos", "dentinhos limpos sem drama", "dentinhos", "pro cão e pro gato 🦷", r"dental|dente|creme dental|palito", CAO + " lying on a soft rug holding a rope chew toy", "Cuidar dos dentinhos fica mais fácil com isto:", ""),
    ("banho", "ambos", "banho e tosa em casa", "banho", "cheirinho de pet shop 🛁", r"shampoo|condicionador|escova|rasqueadeira|tosa|toalha|unha|luva", CAO2 + " wrapped in a soft towel after a bath in a bright bathroom", "Pet cheiroso sem sair de casa:", ""),
    ("casa-limpa", "ambos", "casa limpa mesmo com pet", "limpa", "pelo e cheiro sob controle ✨", r"removedor|rolo|eliminador|odor|tapete higienico|limpa|sanitario|granulado|coletor", GATO + " lying on a spotless cream sofa in a tidy bright living room", "Pra manter a casa em ordem:", ""),
    ("idoso", "cao", "conforto pro pet idoso", "idoso", "ele merece cada mimo 🤍", r"ortoped|rampa|escada|antiderrapante|senior|elevado|colchonete", "a calm senior dog with a grey muzzle resting on a thick orthopedic bed by the window", "Pro pet idoso, conforto faz toda a diferença:", ""),
    ("cantinho", "ambos", "cantinho do pet que vira decoração", "cantinho", "casa bonita, pet feliz 🪴", DECOR, CAO + " sleeping on a beautiful linen pet bed in a cozy reading corner with a basket", "Casa bonita e pet feliz:", ""),
]
FEEDS = [
    ("brinquedos", "cao", "brinquedos que distraem quando você sai", "distraem", "adeus sofá roído 😅", r"brinquedo|mordedor|bolinha|corda|interativ", CAO + " lying on the living-room rug with colorful chew toys", "Pet entretido, sofá salvo:", ""),
    ("arranhador", "gato", "salve o seu sofá", "sofá", "o gato arranha onde pode 😼", r"arranhador", GATO + " stretching next to a tall sisal scratching post beside a cream sofa", "Arranhador é o melhor amigo do seu sofá:", ""),
    ("fonte", "gato", "seu gato bebe pouca água?", "água", "água corrente ajuda 💧", r"fonte|bebedouro", GATO + " next to a modern ceramic pet water fountain on the kitchen floor", "Muito gato prefere água corrente. Dá uma olhada:", ""),
    ("cama", "cao", "ele merece dormir melhor", "dormir", "olha essas caminhas 😴", r"\bcama|caminha|colchonete|almofada", CAO2 + " sleeping on an elegant grey pet bed with a light blanket", "Caminha nova, soneca garantida:", ""),
    ("racao", "cao", "a ração acabou de novo?", "ração", "estoque sem susto 🛒", r"racao", CAO + " sitting next to a full ceramic bowl of kibble in a sunny kitchen", "Antes que o pote fique vazio:", ""),
    ("areia", "gato", "caixinha sem cheiro existe", "cheiro", "gateiros, confiem 😹", r"\bareia|granulado|caixa de areia", GATO + " sitting next to a clean modern covered litter box in a bright laundry room", "Pra caixinha ficar em ordem:", ""),
    ("passeio", "cao", "passeio mais tranquilo", "passeio", "tudo pronto pra rua 🦮", r"\bguia|peitoral|coleira", CAO + " wearing a colorful harness and leash, lying by the apartment front door", "Pra sair sem aperto:", ""),
    ("petisco", "cao", "quem resiste a essa carinha?", "carinha", "petiscos pra mimar 🦴", r"petisco|snack|biscoito|bifinho|sache", CAO2 + " with big begging eyes next to a small jar of treats on a low coffee table", "Pra mimar sem exagero:", ""),
    ("tapete", "cao", "xixi fora do lugar?", "xixi", "tem jeito, sim 🙏", r"tapete higienico|tapete sanitario|educador|fralda", "a cute caramel mixed-breed puppy (vira-lata) lying next to a clean white pee pad in a bright apartment", "Pra ajudar no treino do xixi:", ""),
    ("comedouro", "cao", "ele come rápido demais?", "rápido", "o comedouro certo ajuda 🐢", r"\blento|antivoracidade|labirinto|lamber|lambedor", CAO + " next to a slow-feeder bowl with kibble on a wooden kitchen floor", "Pra hora da comida ficar mais calma:", ""),
    ("escova", "ambos", "pelo pela casa toda?", "pelo", "a escova certa resolve ✨", r"escova|rasqueadeira|removedor de pelo|tira pelo|luva", GATO + " lying relaxed on a rug next to a pet grooming brush", "Menos pelo no sofá, mais carinho:", ""),
    ("transporte", "gato", "o gato vai junto?", "gato", "sem drama na caixinha 😼", r"transporte|mochila|bolsa", GATO + " sitting calmly inside an open pet travel carrier in a cozy living room", "Pra levar o gato com conforto:", ""),
    ("rotina", "ambos", "menos trabalho, mais carinho", "carinho", "a rotina agradece ⏰", r"automatico|alimentador|dispenser|bebedouro|fonte", CAO2 + " lying next to an automatic pet feeder in a modern kitchen", "Achados que facilitam o dia a dia:", ""),
    ("gateiro", "gato", "achados que todo gateiro ama", "gateiro", "aprovados pelo chefe 😼", r"varinha|catnip|tunel|toca|rede|ratinho|bolinha", GATO + " playing with a feather wand toy on a cream rug", "Só coisa de gateiro:", ""),
]
ESP_RX = {"gato": r"\bgat[oa]|felin|\bcat\b", "cao": r"\bcao\b|\bcaes\b|cachorr|canin|\bdog\b"}


# Só poses em que a IA quase não erra: retrato (cabeça e peito) ou enrolado dormindo. Nunca corpo inteiro.
RETRATO = ("close-up front portrait of {pet}, only the head, neck and front of the chest are visible, facing the camera with both eyes looking at the viewer, "
           "the rest of the body is out of frame, sitting behind {objeto}, cozy warm living room softly blurred behind")
ENROLADO = "{pet} curled up asleep in a tight ball on a soft round pet bed, seen from slightly above, face visible and resting on its own paws"
ESTILO_IA = ("photorealistic lifestyle photograph, warm natural window light, soft beige, cream and warm wood tones, shallow depth of field, exactly one animal, "
             "natural anatomy, no text, no letters, no logos, no watermark, no people, no hands")
# tema: (objeto da cena de IA, busca de foto real no Pixabay)
CENA = {
    "filhote": ("a small chew toy", "puppy cute"), "caro-shopee": ("a linen cushion", "dog bed home"), "carrinho": ("an open plain cardboard box", "dog curious"),
    "viagem": ("a small suitcase", "dog car travel"), "saude-gato": ("a woven basket", "cat portrait"), "caro-mercado": ("a linen cushion", "cat bed home"),
    "sozinho": ("a rope toy", "dog waiting window"), "bucal": ("a rope chew toy", "dog smile teeth"), "banho": ("a stack of folded towels", "dog bath"),
    "casa-limpa": ("a tidy folded blanket", "cat sofa"), "idoso": ("a thick soft blanket", "old dog"), "cantinho": ("a woven basket", "dog blanket home"),
    "brinquedos": ("a colorful rubber ball", "dog toy ball"), "arranhador": ("the arm of a cream sofa", "cat sofa"), "fonte": ("a ceramic water bowl", "cat drinking water"),
    "cama": ("a soft blanket", "dog sleeping"), "racao": ("a ceramic bowl of kibble", "dog food bowl"), "areia": ("a potted plant", "cat home"),
    "passeio": ("a folded colorful leash", "dog leash walk"), "petisco": ("a small jar of dog treats", "dog begging"), "tapete": ("a folded white towel", "puppy floor"),
    "comedouro": ("a ceramic bowl of kibble", "dog eating"), "escova": ("a wooden pet brush", "cat fluffy"), "transporte": ("a small travel bag", "cat bag"),
    "rotina": ("a coffee mug on a low table", "dog home morning"), "gateiro": ("a feather toy", "cat playing"),
}
DORME = {"cama", "idoso", "caro-shopee", "caro-mercado", "cantinho"}
GENTE = re.compile(r"woman|man\b|girl|boy|people|person|human|child|kid|lady|owner|family|couple|hand|baby|bride", re.I)
FORA = re.compile(r"\bai\b|ai generated|generated|illustration|drawing|cartoon|lion|tiger|wolf|fox|wild|leopard|statue|sculpture|shelter|cage|sad|stray|chain|muzzle|toy dog|stuffed|christmas|halloween|snow|horse|bird|monkey|chicken|hen|farm|duck|goat|cow|fight|vet|surgery|sick", re.I)


def foto_real(t, destino, usadas):
    """Foto de bicho de verdade (Pixabay, uso comercial liberado). Sem gente e sem imagem gerada por IA."""
    import requests
    esp = r"\bcat|kitten|feline" if t[1] == "gato" else r"\bdog|puppy|canine"
    outra = r"\bdog|puppy" if t[1] == "gato" else r"\bcat|kitten"
    for q in (CENA[t[0]][1], "cat portrait" if t[1] == "gato" else "dog portrait"):
        r = requests.get("https://pixabay.com/api/", params={"key": os.environ["PIXABAY_KEY"], "q": q, "image_type": "photo", "category": "animals",
                         "safesearch": "true", "order": "popular", "per_page": 100, "min_width": 1200, "min_height": 1000}, timeout=60)
        hits = [h for h in r.json().get("hits", []) if h["id"] not in usadas and not h.get("isAiGenerated") and re.search(esp, h["tags"], re.I)
                and not re.search(outra, h["tags"], re.I) and not GENTE.search(h["tags"]) and not FORA.search(h["tags"]) and h["imageWidth"] / h["imageHeight"] < 1.8]
        if hits:
            h = random.choice(hits[:12]); usadas.append(h["id"])
            Path(destino).write_bytes(requests.get(h["largeImageURL"], headers=arte.UA, timeout=60).content)
            print("foto real", t[0], h["id"], "|", h["tags"][:80], "|", h["user"])
            return destino
    raise RuntimeError("sem foto real")


def fundo_ia(t, destino):
    pet = GATO if t[1] == "gato" else random.choice([CAO, CAO2])
    pose = (ENROLADO if t[0] in DORME else RETRATO).format(pet=pet, objeto=CENA[t[0]][0])
    return arte.cena_ia(pose + ", the upper 40% of the frame is a calm softly blurred wall, the animal is in the lower half, " + ESTILO_IA, destino, 1088, 1360)


POR_CARROSSEL = 5   # pedido da Mariana 30/12: pelo menos 5 produtos por carrossel


def candidatos(cat, t, usados, minimo=3):
    tid, bicho, busca, loja = t[0], t[1], t[5], t[8]
    out = []
    for p in cat:
        n, l = montar.norm(p["nome"]), montar.norm(p["loja"])
        g, c = re.search(ESP_RX["gato"], n), re.search(ESP_RX["cao"], n)
        if not re.search(busca, n) or montar.EXCLUIR.search(n) or "magalu" in l or "magazine" in l or re.search(r"natal|enforcador|infantil|piscina|roedor|aves", n):
            continue
        if (bicho == "gato" and c and not g) or (bicho == "cao" and g and not c) or (loja and loja not in l):
            continue
        if tid == "filhote" and re.search(r"\bossos?\b.*(natural|defumado|suino|bovino|femur)|femur|defumado", n):
            continue   # osso natural pode lascar: não vai no kit de filhote
        out.append(p)
    novos = [p for p in out if p["id"] not in usados]
    if len(novos) < minimo:   # completa com os que já saíram, sem repetir
        resto = [p for p in out if p["id"] in usados]; random.shuffle(resto); novos += resto[:minimo + 3 - len(novos)]
    base = novos
    random.shuffle(base)
    vistos, out = set(), []
    for p in base:   # tira anúncio repetido do mesmo produto
        c = " ".join(montar.norm(p["nome"]).split()[:5])
        if c not in vistos:
            vistos.add(c); out.append(p)
    return out[:minimo + 4]


def loja_txt(p):
    return next((v for k, v in montar.LOJA_TXT.items() if k in montar.norm(p["loja"])), "na loja online")


def legenda(t, prods):
    itens = "\n".join(f"• {montar.nome_curto(p['nome'], 60)} ({loja_txt(p).split(' ', 1)[1]})" for p in prods)
    esp = {"gato": "#gatos", "cao": "#cachorro"}.get(t[1], "#maedepet")
    return (f"#publi | {t[7]}\n{itens}\n\nO preço do dia a gente manda no grupo.\n💬 Comenta QUERO que te envio o link do grupo\n"
            f"#interesseirosdeplantao #achadinhospet #ofertapet #promocaopet {esp}")


# (título, palavra marcada, frase à mão)
PETS = [
    ("cadê a foto do seu pet?", "foto", "ele pode aparecer aqui 💛"),
    ("procura-se modelo de 4 patas", "modelo", "cachê: muito carinho 🦴"),
    ("qual é o nome do seu pet?", "nome", "conta pra gente 💬"),
    ("quem manda aí na sua casa?", "manda", "manda a foto do chefe 😎"),
    ("seu pet merece fama", "fama", "manda a foto na DM 📸"),
    ("qual o apelido mais doido dele?", "apelido", "aqui tem uns 10 😂"),
    ("mostra a carinha dele!", "carinha", "estamos curiosos 👀"),
    ("pet da semana pode ser o seu", "semana", "manda a foto na DM 🐾"),
]


def story_pet(k, fotos):
    t = PETS[k % len(PETS)]; f = fotos[(k + k // len(PETS)) % len(fotos)]
    return {"estilo": "faixa" if k % 3 == 2 else "moldura", "titulo": t[0], "destaque": t[1], "sub": t[2], "pil": "responda este story 💬",
            "fundo": f.resolve().as_uri(), "ia": False, "variante": k % 4, "formato": "story"}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--carrosseis", type=int, default=4); ap.add_argument("--feeds", type=int, default=9); ap.add_argument("--dicas", type=int, default=3); ap.add_argument("--pets", type=int, default=1)
    ap.add_argument("--teste", action="store_true")
    a = ap.parse_args()
    hoje = dt.date.today().isoformat()
    raiz = RAIZ / ("saida-teste" if a.teste else "posts"); sufixo, _, so = os.environ.get("SUFIXO", "").partition(":"); so = [x for x in so.split(",") if x]; hoje += sufixo; pasta = raiz / f"semana-{hoje}"
    tmp = raiz / "_tmp"; tmp.mkdir(parents=True, exist_ok=True); pasta.mkdir(parents=True, exist_ok=True)
    est_p = raiz / "estado.json"
    est = json.loads(est_p.read_text()) if est_p.exists() else {"carrossel": 0, "feed": 0, "usados": []}
    if a.teste:
        cat = []
        for k in range(12):
            Image.new("RGB", (800, 800), (225, 225, 225)).save(tmp / f"foto{k}.jpg")
            cat.append({"id": str(k), "loja": "Shopee", "nome": f"Modelo {k} cama brinquedo arranhador fonte filhote", "foto": str(tmp / f"foto{k}.jpg")})
    else:
        cat = montar.ler_catalogo(os.environ["CATALOGO_CSV"])

    est.setdefault("dica", 0); est.setdefault("estilo", 0); est.setdefault("fotos", [])
    # rodízio de estilos: "foto" (tela cheia, cena de IA) entra 1 em cada 5; os outros usam foto real
    ESTILOS = ["faixa", "moldura", "faixa", "foto", "moldura"]   # a Mariana ama faixa e polaroid (30/12)

    def capa(t, nome, story):
        k = est["estilo"]; est["estilo"] += 1
        estilo = ESTILOS[k % len(ESTILOS)]; ia = estilo == "foto"; cena = tmp / f"{nome}.jpg"
        # tema de cachorro: metade das vezes usa foto dos pets da casa (crua ou com fundo novo; pedido da Mariana 30/12)
        proprias = pets_fotos.USOS.get(t[0]) if not ia and t[1] == "cao" else None
        if proprias:
            est["propria"] = est.get("propria", 0) + 1
            if est["propria"] % 2 == 0:
                proprias = None
        if proprias:
            foto, fundo = proprias[(est["propria"] // 2) % len(proprias)]; fx = estilo == "faixa"
            pets_fotos.montar_foto(foto, fundo, *((1080, 820) if fx else (800, 640)), cena, k, 80 if fx else 0)
            cena_st = tmp / f"{nome}-st.jpg"; pets_fotos.montar_foto(foto, fundo, *((1080, 1090) if fx else (860, 760)), cena_st, k, 80 if fx else 0)
        elif a.teste:
            Image.new("RGB", (1088, 1360), (190, 160, 130)).save(cena)
        elif ia:
            fundo_ia(t, cena)
        else:
            foto_real(t, cena, est["fotos"])
        d = {"titulo": t[2], "destaque": t[3], "sub": t[4], "cta": CTA, "fundo": cena.resolve().as_uri(), "produto": "", "ia": ia, "variante": [1, 0, 2, 1, 3, 0][k % 6] if estilo == "faixa" else k}
        if not ia:
            d["estilo"] = estilo
        elif t[0] not in DORME:
            d["desce"] = 300
        ds = dict(d, formato="story")
        if proprias:
            ds["fundo"] = cena_st.resolve().as_uri()
        if ia:   # no story, tela cheia deixava o texto em cima do rosto: vai em polaroid ou faixa
            ds["estilo"] = "moldura" if k % 2 else "faixa"; ds["variante"] = k % 4
        des = [(f"{nome}-1.png", d)] + ([(f"{nome}-story.png", ds)] if story else [])
        arte.desenhar(des, pasta)
        return ia, estilo, bool(proprias)

    itens = []
    for tipo, lista, qtd in (("carrossel", CARROSSEIS, a.carrosseis), ("feed", FEEDS, a.feeds)):
        feitos = 0; precisa = POR_CARROSSEL if tipo == "carrossel" else 3
        if so and tipo == "carrossel":   # refazer temas escolhidos: letra "e:filhote,bucal" no campo do GitHub
            lista = [t for t in CARROSSEIS if t[0] in so]; qtd = len(lista); est["guarda"] = est["carrossel"]; est["carrossel"] = 0
        for _ in range(len(lista)):
            if feitos >= qtd:
                break
            t = lista[est[tipo] % len(lista)]; est[tipo] += 1
            if t[1] == "ambos":
                t = (t[0], "gato" if "cat" in CENA[t[0]][1] else "cao") + t[2:]
            try:
                ok = []
                for j, p in enumerate(candidatos(cat, t, set(est["usados"]), precisa)):
                    if len(ok) == precisa:
                        break
                    try:
                        ok.append((p, Path(p["foto"]) if a.teste else montar.baixar(p["foto"], tmp / f"{t[0]}{j}.jpg")))
                    except Exception as e:
                        print("foto falhou", p["id"], e, file=sys.stderr)
                if len(ok) < precisa:
                    raise RuntimeError(f"menos de {precisa} produtos")
                nome = f"{tipo}-{t[0]}"
                ia, estilo, propria = capa(t, nome, tipo == "feed")
                slides = [f"{nome}-1.png"]
                if tipo == "carrossel":
                    for k, (p, foto) in enumerate(ok, 1):
                        posts.slide_produto(foto, p["nome"], loja_txt(p), k, pasta / f"{nome}-{k + 1}.png", tmp, precisa)
                        slides.append(f"{nome}-{k + 1}.png")
                prods = [p for p, _ in ok]; est["usados"] += [p["id"] for p in prods]
                itens.append({"tipo": tipo, "tema": t[0], "estilo": estilo, "ia": ia, "revisar": not propria, "titulo": t[2], "slides": slides, "legenda": legenda(t, prods),
                              "story": f"{nome}-story.png" if tipo == "feed" else ""})
                feitos += 1; print("ok", nome, estilo)
            except Exception as e:
                print("pulei", tipo, t[0], e, file=sys.stderr)
    if "guarda" in est:
        est["carrossel"] = est.pop("guarda")
    # dicas informativas (cards numerados), intercaladas com os posts de produto
    import dicas
    novas = []
    for _ in range(a.dicas):
        k = est["dica"]; d = dicas.DICAS[k % len(dicas.DICAS)]; est["dica"] += 1; nome = f"dica-{d[0]}"
        base = {"estilo": "dica", "titulo": d[1], "destaque": d[2], "itens": d[3], "variante": k, "fundo": ""}
        arte.desenhar([(f"{nome}-1.png", base), (f"{nome}-story.png", dict(base, formato="story"))], pasta)
        novas.append({"tipo": "feed", "tema": nome, "estilo": "dica", "ia": False, "revisar": False, "titulo": d[1], "slides": [f"{nome}-1.png"], "legenda": dicas.legenda(d), "story": f"{nome}-story.png"})
    # stories "seu pet aqui" (1 por semana, sábado 18h; pedido da Mariana 30/12): perguntas com foto real dos pets da casa (pasta fotos-pets)
    est.setdefault("pet", 0); fotos = sorted((RAIZ / "fotos-pets").glob("*.jpg")); pets = []
    for _ in range(a.pets):
        k = est["pet"]; est["pet"] += 1; nome = f"pet-{k % len(PETS)}-story.png"
        arte.desenhar([(nome, story_pet(k, fotos))], pasta)
        pets.append({"tipo": "pet", "tema": "seu pet aqui", "revisar": False, "titulo": PETS[k % len(PETS)][0], "slides": [], "legenda": "", "story": nome})
    car = [i for i in itens if i["tipo"] == "carrossel"]; fee = [i for i in itens if i["tipo"] == "feed"]; mix = []
    while fee or novas:
        mix += fee[:2]; fee = fee[2:]; mix += novas[:1]; novas = novas[1:]
    itens = car + mix + pets
    if not itens:
        sys.exit("nenhum post saiu")
    est["usados"] = est["usados"][-400:]; est["fotos"] = est["fotos"][-300:]
    (pasta / "semana.json").write_text(json.dumps({"data": hoje, "itens": itens}, ensure_ascii=False, indent=1))
    est_p.write_text(json.dumps(est, indent=1))
    ind = raiz / "semanas.json"; l = json.loads(ind.read_text()) if ind.exists() else []
    ind.write_text(json.dumps(([x for x in l if x != f"semana-{hoje}"] + [f"semana-{hoje}"])[-12:], indent=1))


if __name__ == "__main__":
    main()
