#!/usr/bin/env python3
"""Pacote semanal de posts no modelo novo (substitui postsDaSemanaV2 e carrosselTemas do Apps Script).

Todo domingo gera, em posts/semana-AAAA-MM-DD/:
  - carrosséis: capa (cena de IA + título) + 3 produtos do tema;
  - posts de uma imagem: cena de IA + título (os produtos vão na legenda);
  - stories 1080x1920 com a mesma cena.
Saída: semana.json na pasta + posts/semanas.json (índice). O PostsTema.gs confere as capas e põe tudo na fila.

Uso: python semana.py [--carrosseis 4] [--feeds 10]     |     python semana.py --teste (sem internet)
"""
import argparse, datetime as dt, json, os, random, re, sys
from pathlib import Path
from PIL import Image

RAIZ = Path(__file__).resolve().parent
sys.path.insert(0, str(RAIZ)); sys.path.insert(0, str(RAIZ / "arte"))
import montar, arte, posts  # noqa: E402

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


def candidatos(cat, t, usados):
    tid, bicho, busca, loja = t[0], t[1], t[5], t[8]
    out = []
    for p in cat:
        n, l = montar.norm(p["nome"]), montar.norm(p["loja"])
        g, c = re.search(ESP_RX["gato"], n), re.search(ESP_RX["cao"], n)
        if not re.search(busca, n) or montar.EXCLUIR.search(n) or "magalu" in l or "magazine" in l or re.search(r"natal|enforcador", n):
            continue
        if (bicho == "gato" and c and not g) or (bicho == "cao" and g and not c) or (loja and loja not in l):
            continue
        out.append(p)
    novos = [p for p in out if p["id"] not in usados]
    base = novos if len(novos) >= 3 else out
    random.shuffle(base)
    return base[:7]


def loja_txt(p):
    return next((v for k, v in montar.LOJA_TXT.items() if k in montar.norm(p["loja"])), "na loja online")


def legenda(t, prods):
    itens = "\n".join(f"• {montar.nome_curto(p['nome'], 60)} ({loja_txt(p).split(' ', 1)[1]})" for p in prods)
    esp = {"gato": "#gatos", "cao": "#cachorro"}.get(t[1], "#maedepet")
    return (f"#publi | {t[7]}\n{itens}\n\nO preço do dia a gente manda no grupo.\n💬 Comenta QUERO que te envio o link do grupo\n"
            f"#interesseirosdeplantao #achadinhospet #ofertapet #promocaopet {esp}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--carrosseis", type=int, default=4); ap.add_argument("--feeds", type=int, default=10)
    ap.add_argument("--teste", action="store_true")
    a = ap.parse_args()
    hoje = dt.date.today().isoformat()
    raiz = RAIZ / ("saida-teste" if a.teste else "posts"); pasta = raiz / f"semana-{hoje}"
    tmp = raiz / "_tmp"; tmp.mkdir(parents=True, exist_ok=True); pasta.mkdir(parents=True, exist_ok=True)
    est_p = raiz / "estado.json"
    est = json.loads(est_p.read_text()) if est_p.exists() else {"carrossel": 0, "feed": 0, "usados": []}
    if a.teste:
        cat = []
        for k in range(6):
            Image.new("RGB", (800, 800), (225, 225, 225)).save(tmp / f"foto{k}.jpg")
            cat.append({"id": str(k), "loja": "Shopee", "nome": f"Cama brinquedo arranhador fonte modelo {k} filhote", "foto": str(tmp / f"foto{k}.jpg")})
    else:
        cat = montar.ler_catalogo(os.environ["CATALOGO_CSV"])

    itens = []
    for tipo, lista, qtd in (("carrossel", CARROSSEIS, a.carrosseis), ("feed", FEEDS, a.feeds)):
        feitos = 0
        for _ in range(len(lista)):
            if feitos >= qtd:
                break
            t = lista[est[tipo] % len(lista)]; est[tipo] += 1
            try:
                ok = []
                for j, p in enumerate(candidatos(cat, t, set(est["usados"]))):
                    if len(ok) == 3:
                        break
                    try:
                        ok.append((p, Path(p["foto"]) if a.teste else montar.baixar(p["foto"], tmp / f"{t[0]}{j}.jpg")))
                    except Exception as e:
                        print("foto falhou", p["id"], e, file=sys.stderr)
                if len(ok) < 3:
                    raise RuntimeError("menos de 3 produtos")
                nome = f"{tipo}-{t[0]}"; cena = tmp / f"{nome}.jpg"
                if a.teste:
                    Image.new("RGB", (1088, 1360), (190, 160, 130)).save(cena)
                else:
                    arte.cena_ia(t[6] + POSE + EXTRA + ", " + arte.ESTILO, cena, 1088, 1360)
                d = {"titulo": t[2], "destaque": t[3], "sub": t[4], "cta": CTA, "fundo": cena.resolve().as_uri(), "produto": "", "ia": True}
                des = [(f"{nome}-1.png", d)]
                if tipo == "feed":
                    des.append((f"{nome}-story.png", dict(d, formato="story")))
                arte.desenhar(des, pasta)
                slides = [f"{nome}-1.png"]
                if tipo == "carrossel":
                    for k, (p, foto) in enumerate(ok, 1):
                        posts.slide_produto(foto, p["nome"], loja_txt(p), k, pasta / f"{nome}-{k + 1}.png", tmp)
                        slides.append(f"{nome}-{k + 1}.png")
                prods = [p for p, _ in ok]; est["usados"] += [p["id"] for p in prods]
                itens.append({"tipo": tipo, "tema": t[0], "titulo": t[2], "slides": slides, "legenda": legenda(t, prods),
                              "story": f"{nome}-story.png" if tipo == "feed" else "", "bicho": t[1]})
                feitos += 1; print("ok", nome)
            except Exception as e:
                print("pulei", tipo, t[0], e, file=sys.stderr)
    if not itens:
        sys.exit("nenhum post saiu")
    est["usados"] = est["usados"][-400:]
    (pasta / "semana.json").write_text(json.dumps({"data": hoje, "itens": itens}, ensure_ascii=False, indent=1))
    est_p.write_text(json.dumps(est, indent=1))
    ind = raiz / "semanas.json"; l = json.loads(ind.read_text()) if ind.exists() else []
    ind.write_text(json.dumps(([x for x in l if x != f"semana-{hoje}"] + [f"semana-{hoje}"])[-12:], indent=1))


if __name__ == "__main__":
    main()
