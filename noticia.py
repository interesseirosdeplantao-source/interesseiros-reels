#!/usr/bin/env python3
"""Arte de notícia/evento no layout dos posts informativos (feed 1080x1350).

Lê o JSON que o Apps Script grava no Drive (arquivo público noticia-card.json):
{"data":"16/12/2026","local":"PORTO ALEGRE · RS","titulo":"Castração grátis para cães e gatos",
 "destaque":"grátis","subtitulo":"...","secoes":[{"rotulo":"Como pedir","texto":"..."}],
 "fonte":"Prefeitura de Porto Alegre (16/12/2026)"}
e gera noticias/AAAA-MM-DD.png.
"""
import json, os, sys, urllib.request
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parent
FON = RAIZ / "fontes"
W, H = 1080, 1350
PET = (14, 77, 92); LAR = (242, 107, 29); AMA = (255, 201, 60); CRE = (255, 246, 234); TIN = (31, 42, 46); BRA = (255, 255, 255)
ACENTOS = [LAR, LAR, AMA, PET]


def F(nome, t):
    return ImageFont.truetype(str(FON / nome), t)


def quebra(d, txt, f, larg):
    out, cur = [], ""
    for w in str(txt).split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=f) <= larg:
            cur = t
        else:
            if cur:
                out.append(cur)
            cur = w
    if cur:
        out.append(cur)
    return out


def titulo_colorido(d, linhas, f, x, y, destaque, alt):
    alvo = {w.strip(".,!?:").lower() for w in str(destaque).split()}
    for ln in linhas:
        cx = x
        for w in ln.split():
            cor = LAR if w.strip(".,!?:").lower() in alvo else CRE
            d.text((cx, y), w, font=f, fill=cor)
            cx += d.textlength(w + " ", font=f)
        y += alt
    return y


def chamada(local):
    """"NITERÓI · RJ" -> "ATENÇÃO, NITERÓI/RJ!"; se for o estado todo, só o nome."""
    p = [x.strip() for x in str(local).upper().split("·") if x.strip()]
    if not p:
        return "ATENÇÃO, TUTORES!"
    estados = {"GOIÁS", "PARANÁ", "BAHIA", "CEARÁ", "MINAS GERAIS", "ESPÍRITO SANTO", "SANTA CATARINA", "RIO GRANDE DO SUL", "RIO GRANDE DO NORTE", "MATO GROSSO", "MATO GROSSO DO SUL", "PERNAMBUCO", "PARAÍBA", "ALAGOAS", "SERGIPE", "PIAUÍ", "MARANHÃO", "PARÁ", "AMAPÁ", "AMAZONAS", "RORAIMA", "RONDÔNIA", "ACRE", "TOCANTINS", "DISTRITO FEDERAL", "BRASIL"}
    return "ATENÇÃO, " + (p[0] if len(p) < 2 or p[0] in estados else p[0] + "/" + p[1]) + "!"


def render(n, saida):
    img = Image.new("RGB", (W, H), CRE)
    d = ImageDraw.Draw(img)
    # faixa do topo
    d.rectangle([0, 0, W, 96], fill=PET)
    fb = F("Poppins-SemiBold.ttf", 34)
    t = "Link do grupo de ofertas na bio"
    d.text(((W - d.textlength(t, font=fb)) / 2, 26), t, font=fb, fill=CRE)
    # cabeçalho
    ft = F("Poppins-Bold.ttf", 70)
    fs = F("Poppins-SemiBold.ttf", 31)
    tl = quebra(d, n["titulo"], ft, W - 130)[:3]
    fonte_txt = n.get("local", "")
    sl = quebra(d, n.get("subtitulo", ""), fs, W - 130)[:2]
    alto = 96 + 112 + 34 + len(tl) * 84 + 20 + len(sl) * 44 + 40
    d.rectangle([0, 96, W, alto], fill=PET)
    # chamada: faixa amarela de ponta a ponta com a cidade
    ch = chamada(n.get("local", ""))
    for tam in range(66, 30, -2):
        fl = F("Poppins-Bold.ttf", tam)
        if d.textlength(ch, font=fl) <= W - 90:
            break
    d.rectangle([0, 96, W, 208], fill=AMA)
    d.text((W / 2, 153), ch, font=fl, fill=TIN, anchor="mm")
    y = 96 + 112 + 34
    y = titulo_colorido(d, tl, ft, 65, y, n.get("destaque", ""), 84)
    y += 14
    for ln in sl:
        d.text((65, y), ln, font=F("Poppins-Regular.ttf", 31), fill=(224, 236, 238))
        y += 44
    # seções
    rodape = 96
    secs = n.get("secoes", [])[:4]
    y = alto + 34
    livre = H - rodape - 30 - y
    fr = F("Poppins-Bold.ttf", 36)
    for tam in (37, 34, 31, 29, 27, 25, 23):  # diminui a letra até caber tudo, sem cortar texto
        fx = F("Poppins-Regular.ttf", tam); passo = int(tam * 1.42)
        blocos = [(s.get("rotulo", ""), quebra(d, s.get("texto", ""), fx, W - 200)) for s in secs]
        blocos = [(r, l, 30 + 50 + len(l) * passo + 24) for r, l in blocos]
        total = sum(b[2] for b in blocos) + 22 * max(0, len(blocos) - 1)
        if total <= livre:
            break
    while blocos and total > livre:  # ainda não coube: tira a última seção
        blocos.pop(); total = sum(b[2] for b in blocos) + 22 * max(0, len(blocos) - 1)
    for i, (rot, linhas, h) in enumerate(blocos):
        d.rounded_rectangle([50, y, W - 50, y + h], 22, fill=BRA, outline=(240, 226, 205), width=2)
        d.rounded_rectangle([50, y, 62, y + h], 6, fill=ACENTOS[i % 4])
        d.text((96, y + 24), rot, font=fr, fill=LAR)
        yy = y + 24 + 54
        for ln in linhas:
            d.text((96, yy), ln, font=fx, fill=TIN)
            yy += passo
        y += h + 22
    # rodapé
    d.rectangle([0, H - rodape, W, H], fill=LAR)
    ff = F("Poppins-SemiBold.ttf", 26)
    fonte = "Fonte: " + n.get("fonte", "")
    fl2 = quebra(d, fonte, ff, 560)[:2]
    for k, ln in enumerate(fl2):
        d.text((50, H - rodape + 18 + k * 32 + (16 if len(fl2) == 1 else 0)), ln, font=ff, fill=BRA)
    fh = F("Poppins-Bold.ttf", 27)
    hd = "@interesseirosde_plantao"
    d.text((W - 50 - d.textlength(hd, font=fh), H - rodape + 30), hd, font=fh, fill=BRA)
    img.save(saida, optimize=False)
    # versão story: mesma arte centralizada, com as cores do topo e do rodapé esticadas
    st = Image.new("RGB", (1080, 1920), PET)
    ImageDraw.Draw(st).rectangle([0, 1000, 1080, 1920], fill=LAR)
    st.paste(img, (0, 285)); st.save(str(saida).replace(".png", "-story.png"))


def main():
    if len(sys.argv) > 1:
        j = json.load(open(sys.argv[1], encoding="utf-8"))
    else:
        url = "https://drive.google.com/uc?export=download&id=" + os.environ["NOTICIA_JSON_ID"]
        j = json.loads(urllib.request.urlopen(url, timeout=60).read().decode("utf-8").replace("toxidade", "toxicidade"))
    for n in j.get("lista") or [j]:   # vários eventos por dia
        try:
            if not n.get("titulo") or not n.get("data"):
                continue
            dd, mm, aa = n["data"].split("/")
            destino = RAIZ / "noticias" / f"{n.get('arquivo') or f'{aa}-{mm}-{dd}'}.png"
            destino.parent.mkdir(exist_ok=True)
            render(n, destino); print("ok", destino.name)
        except Exception as e:
            print("falhou", n.get("titulo"), e, file=sys.stderr)


if __name__ == "__main__":
    main()
