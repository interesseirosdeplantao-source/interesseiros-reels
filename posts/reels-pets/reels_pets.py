#!/usr/bin/env python3
"""Reels com vídeos reais dos pets da casa em dois formatos: "meme" (tela cheia) e "polaroid" (venda).
Uso: python reels_pets.py <pasta dos vídeos> <pasta de saída>. Sem som: a música entra no Metricool."""
import subprocess, sys, tempfile
from pathlib import Path
from PIL import Image
import numpy as np

RAIZ = Path(__file__).resolve().parent
CHAMADA = "clique na bio ou comenta QUERO 💬"
# Aprendido em 30/12 olhando os Reels de pet que mais rodam no Instagram:
#   "meme"     = humor: vídeo em TELA CHEIA, piada curta em letra branca com contorno preto, sem moldura e sem venda na tela.
#   "polaroid" = venda: vídeo na polaroid, título em cima e a oferta embaixo.
# nome, vídeo, estilo, variante, altura do corte (0 = topo, 1 = base),
# partes: [(título, palavra marcada ou posição do texto "topo"/"base", frase à mão, oferta, [(início, fim), ...]), ...]
ROTEIROS = [
    ("frango", "janela.mp4", "meme", 0, .5, [("eu depois que ela comeu\no frango INTEIRO\ne nem me ofereceu", "topo", "", "", [(0, 9.4)])]),
    ("petisco", "roupa.mp4", "meme", 0, .5, [("se acabar o dinheiro\neu vou ter que caçar", "topo", "", "", [(1, 4.6)]),
                                               ("e eu nem sei\nonde mora o petisco de frango", "topo", "", "", [(4.6, 7.8), (13.2, 14.8)])]),
    ("caminha", "caminha.mp4", "meme", 0, .5, [("eu: comprei a caminha\nmais fofa da loja\n\nele:", "topo", "", "", [(0.3, 4.1)]),
                                                 ("quando eu falo\nque vou devolver:", "topo", "", "", [(18.9, 26.5)])]),
    ("piratinha", "piratinha.mp4", "polaroid", 1, .42, [("hora do lanche do estagiário", "lanche", "favor não incomodar 🦴", "petiscos pra pet com desconto", [(6, 10), (11, 16)])]),
    ("banho", "elevador.mp4", "polaroid", 0, .3, [("voltando do banho e tosa", "banho", "cheiroso e de lencinho 💙", "produtos pra manter seu pet cheiroso a semana toda", [(4.7, 6.7), (11.4, 13), (9.2, 10.8), (22, 23.2)])]),
]


def camada_meme(texto, onde, destino, pw):
    """Texto nativo do Instagram: branco, negrito, contorno preto."""
    pg = pw.new_page(viewport={"width": 1080, "height": 1920})
    pos = "top:240px" if onde == "topo" else "bottom:520px"
    html = destino.with_suffix(".html"); html.write_text(f"""<meta charset="utf-8"><style>@font-face{{font-family:P;src:url({(RAIZ / 'fontes/Poppins-Bold.ttf').as_uri()})}}
      body{{margin:0;background:transparent}}div{{position:absolute;left:70px;right:70px;{pos};text-align:center;font:700 60px/1.24 P;color:#fff;white-space:pre-line;
      -webkit-text-stroke:11px #000;paint-order:stroke fill;text-shadow:0 4px 14px rgba(0,0,0,.45)}}</style><div>{texto}</div>""", encoding="utf-8"); pg.goto(html.resolve().as_uri())
    pg.wait_for_timeout(500); pg.screenshot(path=str(destino), omit_background=True); pg.close()


def camada(d, destino, pw):
    """Desenha a arte com a foto em preto e em branco; a diferença vira a transparência exata."""
    ims = []
    for cor in ("#000", "#fff"):
        pg = pw.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto((RAIZ / "arte/modelo2.html").as_uri())
        pg.evaluate("async d => { await Promise.all(['700 60px Caveat','600 40px Poppins','700 40px Poppins','800 40px Baloo'].map(f=>document.fonts.load(f))); montar(d); }", d)
        pg.add_style_tag(content=f".foto{{background:{cor}!important}} #arte{{--pb:350px}} #moldura .txt{{top:170px!important}} #moldura .pol{{top:410px!important}} "
                         "#oferta{position:absolute;left:80px;right:80px;top:1345px;text-align:center;font:700 50px/1.22 Poppins,'Noto Color Emoji';color:#F26B1D}")
        pg.evaluate("t => { const o = document.createElement('div'); o.id = 'oferta'; o.textContent = t; document.getElementById('moldura').appendChild(o); }", d["oferta"])
        pg.wait_for_timeout(500); p = destino.with_suffix(f".{len(ims)}.png"); pg.screenshot(path=str(p)); pg.close()
        ims.append(np.asarray(Image.open(p).convert("RGB")).astype(float))
    a = 1 - np.clip((ims[1] - ims[0]).max(axis=2) / 255, 0, 1)
    cor = np.where(a[..., None] > 0.004, ims[0] / np.maximum(a[..., None], 0.004), 0)
    Image.fromarray(np.dstack([np.clip(cor, 0, 255), a * 255]).astype("uint8"), "RGBA").save(destino)


def main(orig, saida):
    from playwright.sync_api import sync_playwright
    orig, saida = Path(orig), Path(saida); saida.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p, tempfile.TemporaryDirectory() as t:
        t = Path(t); nav = p.chromium.launch()
        for nome, vid, estilo, var, alt, partes in ROTEIROS:
            dur = sum(b - a for q in partes for a, b in q[4]); taxa = min(4000, int(3300 * 8 / dur))   # até ~3,4 MB
            segs = []
            box = (1080, 1920, 0, 0) if estilo == "meme" else (930, 880, 75, 380)
            for i, (tit, dest, sub, oferta, cortes) in enumerate(partes):
                cam = t / f"{nome}{i}.png"
                if estilo == "meme":
                    camada_meme(tit, dest, cam, nav)
                else:
                    camada({"estilo": "moldura", "titulo": tit, "destaque": dest, "sub": sub, "pil": CHAMADA, "oferta": oferta, "fundo": "", "ia": False, "variante": var, "formato": "story"}, cam, nav)
                for a, b in cortes:
                    s = t / f"{nome}{len(segs)}.mp4"; w, h, x, y = box
                    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(a), "-t", str(b - a), "-i", str(orig / vid), "-loop", "1", "-i", str(cam), "-filter_complex",
                        f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase:flags=lanczos,crop={w}:{h}:(iw-{w})/2:(ih-{h})*{alt},fps=30,setsar=1,pad=1080:1920:{x}:{y}[v];[v][1:v]overlay=shortest=1,format=yuv420p",
                        "-an", "-c:v", "libx264", "-crf", "21", "-maxrate", f"{taxa}k", "-bufsize", f"{taxa}k", "-t", str(b - a), str(s)], check=True)
                    segs.append(s)
            lista = t / "l.txt"; lista.write_text("".join(f"file '{s}'\n" for s in segs))
            subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(lista), "-c", "copy", "-movflags", "+faststart", str(saida / f"pet-{nome}.mp4")], check=True)
            print("ok", nome)
        nav.close()


if __name__ == "__main__":
    main(*sys.argv[1:3])
