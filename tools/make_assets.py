#!/usr/bin/env python3
"""Gera assets/print.png e assets/demo.gif (820x460) com PIL.

Desenha o mesmo objeto da UI: quadro de oficina (pegboard) com trilhos,
cartões de issue/PR/release pendurados por pinos e etiquetas coloridas,
com os dados reais da demo. No GIF, um cartão de bug atravessa as colunas
(triagem → fazendo → revisão → pronto → concluído), 12 quadros.
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))
from ponte_github import core  # noqa: E402

L, A = 820, 460
FONTE = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONTE_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"


def f(tamanho, bold=False):
    return ImageFont.truetype(FONTE_B if bold else FONTE, tamanho)


CORES_TAG = {"bug": (192, 57, 43), "prioridade-alta": (123, 36, 28),
             "docs": (46, 125, 91), "enhancement": (21, 101, 192),
             "a11y": (106, 27, 154), "prerelease": (184, 134, 11)}
CORES_PINO = {"issue": (192, 57, 43), "pr": (94, 53, 177), "release": (184, 134, 11)}


def cena(demo, passo=0):
    img = Image.new("RGB", (L, A), (110, 69, 37))
    d = ImageDraw.Draw(img)
    for y in range(13, A, 26):                      # furos do pegboard
        for x in range(13, L, 26):
            d.ellipse([x - 3, y - 3, x + 3, y + 3], fill=(74, 44, 20))
    # placa de madeira
    d.rounded_rectangle([150, 12, 670, 62], 8, fill=(138, 90, 51),
                        outline=(84, 52, 26), width=4)
    for x in (172, 648):
        d.ellipse([x - 7, 30, x + 7, 44], fill=(180, 180, 180), outline=(70, 70, 70))
        d.line([x - 5, 42, x + 5, 32], fill=(70, 70, 70), width=2)
    d.text((410, 37), "OFICINA · PONTE GITHUB", font=f(21, True),
           fill=(255, 243, 214), anchor="mm")
    d.text((410, 76), f"{demo['repo']} · {demo['totais']['cartoes']} cartões · "
           f"parados >30d: {demo['parados']['total']} · revisões pendentes: "
           f"{demo['revisoes']['revisoes_pendentes']}",
           font=f(13), fill=(255, 233, 189), anchor="mm")

    por_coluna = {c: [x for x in demo["cartoes"] if x["coluna"] == c]
                  for c in core.COLUNAS}
    destaque = passo % 5
    for i, coluna in enumerate(core.COLUNAS):
        x0 = 18 + i * 160
        fundo = (255, 248, 220) if i == destaque else (247, 234, 210)
        d.rounded_rectangle([x0, 92, x0 + 148, 432], 6, fill=fundo,
                            outline=(84, 52, 26), width=3)
        d.rounded_rectangle([x0 + 10, 100, x0 + 138, 108], 4, fill=(144, 164, 174))
        rotulo = core.ROTULOS_COLUNA[coluna].upper()
        d.text((x0 + 74, 124), f"{rotulo} {len(por_coluna[coluna])}",
               font=f(13, True), fill=(46, 28, 13), anchor="mm")
        y = 140
        for c in por_coluna[coluna][:4]:
            d.rounded_rectangle([x0 + 8, y, x0 + 140, y + 62], 3,
                                fill=(255, 253, 244), outline=(201, 177, 138))
            px = x0 + 74
            d.ellipse([px - 6, y - 6, px + 6, y + 6],
                      fill=CORES_PINO[c["tipo"]], outline=(90, 30, 20))
            num = c["tag"] if c["tipo"] == "release" else f"#{c['numero']}"
            d.text((x0 + 14, y + 8), f"{c['tipo'].upper()} {num}",
                   font=f(10, True), fill=(138, 90, 51))
            import textwrap
            linhas = textwrap.wrap(c["titulo"], 19)[:2]
            for j, linha in enumerate(linhas):
                if linha:
                    d.text((x0 + 14, y + 22 + j * 13), linha,
                           font=f(10, True), fill=(46, 28, 13))
            tx = x0 + 14
            for e in c["etiquetas"][:2]:
                cor = CORES_TAG.get(e, (96, 125, 139))
                largura = 8 + len(e) * 6
                if tx + largura > x0 + 140:
                    break
                d.rounded_rectangle([tx, y + 48, tx + largura, y + 59], 5, fill=cor)
                d.text((tx + largura / 2, y + 53), e, font=f(8),
                       fill=(255, 255, 255), anchor="mm")
                tx += largura + 4
            y += 70
        resto = len(por_coluna[coluna]) - 4
        if resto > 0:
            d.text((x0 + 74, y + 4), f"+{resto} cartões", font=f(11),
                   fill=(138, 90, 51), anchor="mm")

    # cartão viajante: atravessa o quadro ao longo dos quadros do GIF
    progresso = (passo % 12) / 11
    vx = 40 + progresso * 660
    vy = 396 + (8 if passo % 2 else -4)
    d.rounded_rectangle([vx, vy, vx + 118, vy + 44], 3, fill=(255, 253, 244),
                        outline=(192, 57, 43), width=2)
    d.ellipse([vx + 53, vy - 6, vx + 65, vy + 6], fill=(192, 57, 43))
    d.text((vx + 8, vy + 7), "ISSUE #104", font=f(10, True), fill=(138, 90, 51))
    d.text((vx + 8, vy + 21), "Crash CSV · 90 pts", font=f(10, True), fill=(46, 28, 13))
    return img


def main():
    demo = core.demo()
    destino = RAIZ / "assets"
    destino.mkdir(exist_ok=True)
    cena(demo, passo=1).save(destino / "print.png")
    quadros = [cena(demo, passo=i) for i in range(12)]
    quadros[0].save(destino / "demo.gif", save_all=True,
                    append_images=quadros[1:], duration=420, loop=0)
    print(f"print.png e demo.gif (12 quadros) gerados em {destino}")


if __name__ == "__main__":
    main()
