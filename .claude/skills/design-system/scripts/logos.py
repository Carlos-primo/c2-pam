"""Prepara os logos da professora ou da escola em marca/logos/ a partir de um arquivo.

Uso (da raiz do workspace):
  python .claude/skills/design-system/scripts/logos.py <logo-original.png> [--simbolo <simbolo.png>]

Gera:
  marca/logos/logo.png         o logo recortado (sem borda vazia), para fundo claro
  marca/logos/logo-claro.png   a mesma forma toda em branco, para fundo escuro (capa, carrossel, slide)
  marca/logos/selo.png         o símbolo (--simbolo) ou, sem ele, o próprio logo, num quadrado

O original precisa ter fundo transparente (PNG). Com fundo branco, o script avisa e tenta tirar o branco.
Precisa do Pillow: python -m pip install pillow
"""
import argparse
import sys
from pathlib import Path

try:
    from PIL import Image
except ImportError:
    sys.exit("Falta o Pillow. Rode: python -m pip install pillow")

RAIZ = Path(__file__).resolve().parents[4]
DESTINO = RAIZ / "marca" / "logos"


def abrir(caminho):
    im = Image.open(caminho).convert("RGBA")
    canto = im.getpixel((0, 0))
    if canto[3] > 0 and min(canto[:3]) > 240:
        print(f"Aviso: {Path(caminho).name} tem fundo branco. Tirando o branco (confira o resultado).")
        dados = [(r, g, b, 0) if min(r, g, b) > 240 else (r, g, b, a) for r, g, b, a in im.getdata()]
        im.putdata(dados)
    caixa = im.getbbox()
    return im.crop(caixa) if caixa else im


def em_branco(im):
    fundo = Image.new("RGBA", im.size, (255, 255, 255, 255))
    fundo.putalpha(im.getchannel("A"))
    return fundo


def quadrado(im, lado=600):
    im = im.copy()
    im.thumbnail((lado, lado))
    q = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    q.paste(im, ((lado - im.width) // 2, (lado - im.height) // 2), im)
    return q


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("logo")
    ap.add_argument("--simbolo")
    a = ap.parse_args()
    DESTINO.mkdir(parents=True, exist_ok=True)
    logo = abrir(a.logo)
    if logo.width > 1600:
        logo.thumbnail((1600, 1600))
    logo.save(DESTINO / "logo.png")
    em_branco(logo).save(DESTINO / "logo-claro.png")
    quadrado(abrir(a.simbolo) if a.simbolo else logo).save(DESTINO / "selo.png")
    print(f"Logos salvos em {DESTINO}: logo.png, logo-claro.png, selo.png")


if __name__ == "__main__":
    main()
