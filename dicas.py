"""Posts informativos (cards numerados). Só cuidados básicos e consensuais; saúde sempre com o veterinário."""
# (id, título, palavra marcada, [(negrito, texto) x4], hashtag)
DICAS = [
    ("asfalto", "asfalto quente queima a patinha", "queima", [("Teste dos 5 segundos", "não aguentou a mão no chão? ele também não"), ("Passeie cedo ou à noite", "fuja do sol forte do meio do dia"), ("Leve água", "e pare na sombra pra ele descansar"), ("Nunca deixe no carro", "nem com a janela aberta")], "#cachorro"),
    ("agua-gato", "4 jeitos do gato beber mais água", "água", [("Mais de um pote", "espalhe pela casa"), ("Longe da caixa de areia", "gato separa banheiro de cozinha"), ("Água trocada todo dia", "fresca e em pote limpo"), ("Tente a fonte", "muitos preferem água corrente")], "#gatos"),
    ("proibidos", "comidas que seu pet não pode", "não", [("Chocolate", "tóxico para cães e gatos"), ("Uva e passas", "podem fazer mal aos rins"), ("Cebola e alho", "crus, cozidos ou em tempero"), ("Xilitol", "adoçante de balas e chicletes")], "#saudepet"),
    ("viagem", "checklist da viagem com o pet", "checklist", [("Carteira de vacinação", "confira o que a empresa ou o destino exige"), ("Caixa ou cinto pet", "ele viaja preso e seguro"), ("Água e pote", "pare pra ele beber e se esticar"), ("Plaquinha com telefone", "confira se está legível")], "#viagemcompet"),
    ("dentes", "escovar os dentes sem drama", "dentes", [("Comece devagar", "primeiro o dedo, depois a escova"), ("Pasta própria pra pet", "a de gente não pode"), ("Prêmio no final", "ele associa a coisa boa"), ("Avaliação no veterinário", "bafo forte merece consulta")], "#saudepet"),
    ("caixa", "caixinha de areia sem erro", "areia", [("Uma por gato, mais uma", "2 gatos = 3 caixas"), ("Limpeza todo dia", "gato não gosta de banheiro sujo"), ("Lugar calmo", "longe da comida e do barulho"), ("Sem perfume forte", "o nariz dele é sensível")], "#gatos"),
    ("tedio", "pet entediado? tente isto", "entediado", [("Esconda petiscos", "ele fareja e gasta energia"), ("Rodízio de brinquedos", "guarde alguns e troque toda semana"), ("Caixa de papelão", "sem grampo e sem fita"), ("10 minutos com você", "a melhor brincadeira de todas")], "#cachorro"),
    ("xixi", "xixi no lugar certo: por onde começar", "certo", [("Tapete longe da comida", "e sempre no mesmo lugar"), ("Leve nos horários-chave", "ao acordar e depois de comer"), ("Acertou? Comemore na hora", "carinho ou petisco"), ("Errou? Só limpe", "brigar atrapalha o treino")], "#filhote"),
    ("plantas", "plantas que são perigo pro pet", "perigo", [("Lírio", "muito perigoso para gatos"), ("Comigo-ninguém-pode", "irrita a boca e a garganta"), ("Espada-de-são-jorge", "pode causar vômito"), ("Costela-de-adão", "também irrita a boca")], "#saudepet"),
    ("idoso", "seu pet já é idoso? cuide assim", "idoso", [("Check-up mais frequente", "combine com o veterinário"), ("Chão que não escorrega", "tapete onde ele mais anda"), ("Caminha macia e baixa", "fácil de subir e descer"), ("Passeios curtinhos", "no ritmo dele")], "#petidoso"),
    ("racao", "trocou a ração? vá com calma", "calma", [("Misture aos poucos", "por cerca de uma semana"), ("Meça a porção", "a tabela vem na embalagem"), ("Pote bem fechado", "longe do sol e da umidade"), ("Passou mal?", "pare e fale com o veterinário")], "#racao"),
    ("perdido", "e se ele fugir? previna-se", "fugir", [("Plaquinha com telefone", "o jeito mais rápido de voltar"), ("Microchip", "pergunte ao veterinário"), ("Fotos atualizadas", "de frente e de lado"), ("Portão e telas", "confira sempre que sair")], "#cachorro"),
]


def legenda(d):
    itens = "\n".join(f"{n} {b}: {t}" for n, (b, t) in zip("1️⃣ 2️⃣ 3️⃣ 4️⃣".split(), d[3]))
    return (f"{d[1][0].upper() + d[1][1:]} 🐾\n{itens}\n\nEste post é informativo: dúvida de saúde é com o veterinário.\n"
            f"Salva e manda pra quem tem pet 💛\n💬 Comenta QUERO que te envio o link do grupo de ofertas\n#interesseirosdeplantao #dicaspet #tutordepet {d[4]}")
