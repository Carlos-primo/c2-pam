"""Compacta imagens para a página: WebP em várias larguras (srcset) e a tag <img> pronta.

Uso:
  python imagens.py <pasta_da_pagina> <arquivo> <nome> [opções]

Opções:
  --larguras 480,960,1440   larguras geradas (nunca maiores que a original)
  --exibe "(min-width: 900px) 50vw, 100vw"   valor do atributo sizes
  --recorte 4:5             corta no centro para essa proporção antes de redimensionar
  --topo                    no recorte, prende no topo (bom para rosto) em vez do centro
  --qualidade 78            qualidade do WebP
  --pb                      deixa a foto em preto e branco (para fotos de luz e cor muito diferentes entre si)
  --hero                    primeira dobra: sem lazy, com fetchpriority=high e o <link rel=preload> pro <head>
  --og                      gera também img/og.jpg 1200x630 para o compartilhamento
  --alt "texto"             texto alternativo (obrigatório para foto com conteúdo)
  --classe pg-cover         classe da tag <img> (pg-cover para foto dentro de moldura)

Saída: <pasta>/img/<nome>-<largura>.webp e, no terminal, a tag <img> para colar no HTML.
"""

import argparse
import sys
from pathlib import Path

from PIL import Image, ImageEnhance, ImageOps

sys.stdout.reconfigure(encoding="utf-8")


def recortar(im, proporcao, topo):
    a, b = (float(x) for x in proporcao.split(":"))
    alvo = a / b
    w, h = im.size
    if w / h > alvo:
        nw = round(h * alvo)
        x = (w - nw) // 2
        return im.crop((x, 0, x + nw, h))
    nh = round(w / alvo)
    y = 0 if topo else (h - nh) // 2
    return im.crop((0, y, w, y + nh))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("arquivo")
    ap.add_argument("nome")
    ap.add_argument("--larguras", default="480,960,1440")
    ap.add_argument("--exibe", default="100vw")
    ap.add_argument("--recorte")
    ap.add_argument("--topo", action="store_true")
    ap.add_argument("--qualidade", type=int, default=78)
    ap.add_argument("--pb", action="store_true")
    ap.add_argument("--hero", action="store_true")
    ap.add_argument("--og", action="store_true")
    ap.add_argument("--alt", default="")
    ap.add_argument("--classe", default="")
    a = ap.parse_args()

    pasta = Path(a.pasta)
    (pasta / "img").mkdir(parents=True, exist_ok=True)
    im = ImageOps.exif_transpose(Image.open(a.arquivo))
    im = im.convert("RGBA") if im.mode in ("RGBA", "LA", "P") else im.convert("RGB")
    if a.recorte:
        im = recortar(im, a.recorte, a.topo)
    if a.pb:
        alfa = im.getchannel("A") if im.mode == "RGBA" else None
        im = ImageEnhance.Brightness(ImageEnhance.Contrast(ImageOps.grayscale(im.convert("RGB"))).enhance(1.08)).enhance(.94).convert("RGB")
        if alfa:
            im.putalpha(alfa)

    W, H = im.size
    larguras = sorted({min(int(x), W) for x in a.larguras.split(",")})
    srcset, total = [], 0
    for lw in larguras:
        lh = round(H * lw / W)
        out = pasta / "img" / f"{a.nome}-{lw}.webp"
        im.resize((lw, lh), Image.LANCZOS).save(out, "WEBP", quality=a.qualidade, method=6)
        total += out.stat().st_size
        srcset.append(f"img/{a.nome}-{lw}.webp {lw}w")
    maior = larguras[-1]
    altura = round(H * maior / W)
    padrao = f"img/{a.nome}-{larguras[min(1, len(larguras) - 1)]}.webp"

    if a.og:
        og = ImageOps.fit(im.convert("RGB"), (1200, 630), Image.LANCZOS, centering=(.5, .3))
        og.save(pasta / "img" / "og.jpg", "JPEG", quality=82, optimize=True, progressive=True)
        print(f"og: img/og.jpg ({(pasta / 'img' / 'og.jpg').stat().st_size // 1024} KB)")

    carga = 'fetchpriority="high" decoding="async"' if a.hero else 'loading="lazy" decoding="async"'
    classe = f' class="{a.classe}"' if a.classe else ""
    print(f"{len(larguras)} arquivos, {total // 1024} KB no total; maior: {maior}x{altura}")
    print(f'<img{classe} src="{padrao}" srcset="{", ".join(srcset)}" sizes="{a.exibe}" '
          f'width="{maior}" height="{altura}" alt="{a.alt}" {carga}>')
    if a.hero:
        print(f'<link rel="preload" as="image" imagesrcset="{", ".join(srcset)}" imagesizes="{a.exibe}" fetchpriority="high">')


if __name__ == "__main__":
    main()
