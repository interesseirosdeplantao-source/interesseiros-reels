#!/usr/bin/env python3
"""Reels com vídeos reais dos pets da casa dentro dos estilos "faixa" e "moldura" (polaroid) do modelo2.html.
Uso: python reels_pets.py <pasta dos vídeos> <pasta de saída>. Sem som: a música entra no Metricool."""
import subprocess, sys, tempfile
from pathlib import Path
from PIL import Image
import numpy as np

RAIZ = Path(__file__).resolve().parent
PIL_TXT = "comenta QUERO 💬"
# nome, vídeo, estilo, variante, altura do corte (0 = topo, 1 = base), [(título, palavra, frase à mão, [(início, fim), ...]), ...]
ROTEIROS = [
    ("janela", "janela.mp4", "faixa", 1, .62, [("meu copiloto favorito", "copiloto", "vidro aberto e ventinho 🌬️", [(0, 9.4)])]),
    ("caminha", "caminha.mp4", "faixa", 3, .5, [("ele tem caminha e dorme no chão", "chão", "todo dia isso 😅", [(0.3, 3.9)]),
                                              ("até que uma hora ele lembra dela", "lembra", "caminha aprovada 😴", [(18.9, 27.5)])]),
    ("piratinha", "piratinha.mp4", "moldura", 1, .42, [("hora do lanche do estagiário", "lanche", "favor não incomodar 🦴", [(6, 10), (11, 16)])]),
    ("colega", "roupa.mp4", "faixa", 2, .3, [("meu colega de estudos é assim", "colega", "foco total… na patinha 😂", [(1, 7.8), (13.2, 14.8)])]),
    ("banho", "elevador.mp4", "moldura", 0, .3, [("voltando do banho e tosa", "banho", "cheiroso e de lencinho 💙", [(4.7, 6.7), (11.4, 13), (9.2, 10.8), (22, 23.2)])]),
]


def camada(d, destino, pw):
    """Desenha a arte com a foto em preto e em branco; a diferença vira a transparência exata."""
    ims = []
    for cor in ("#000", "#fff"):
        pg = pw.new_page(viewport={"width": 1080, "height": 1920})
        pg.goto((RAIZ / "arte/modelo2.html").as_uri())
        pg.evaluate("async d => { await Promise.all(['700 60px Caveat','600 40px Poppins','700 40px Poppins','800 40px Baloo'].map(f=>document.fonts.load(f))); montar(d); }", d)
        pg.add_style_tag(content=f".foto{{background:{cor}!important}} :root{{--pb:400px!important}} #arte{{--pb:400px}}"
                         + ("#moldura .txt{top:200px!important}#moldura .pol{top:470px!important}" if d["estilo"] == "moldura" else ""))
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
            dur = sum(b - a for q in partes for a, b in q[3]); taxa = min(4000, int(3300 * 8 / dur))   # até ~3,4 MB
            segs = []
            box = (1080, 1100, 0, 0) if estilo == "faixa" else (930, 880, 75, 440)
            for i, (tit, dest, sub, cortes) in enumerate(partes):
                cam = t / f"{nome}{i}.png"
                camada({"estilo": estilo, "titulo": tit, "destaque": dest, "sub": sub, "pil": PIL_TXT, "fundo": "", "ia": False, "variante": var, "formato": "story"}, cam, nav)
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
