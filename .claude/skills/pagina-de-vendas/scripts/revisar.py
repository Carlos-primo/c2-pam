"""Confere uma página antes de mostrar e publicar: texto, imagens, peso e o que o navegador mede.

Uso: python revisar.py <pasta_da_pagina> [--prints <pasta>]

1. Texto e HTML: marcador {{...}} ou [colchete] do modelo sobrando, botão de checkout sem link,
   travessão, emoji, seta unicode, <img> sem alt/width/height/lazy
2. Peso: total da pasta e imagens pesadas
3. Navegador (Chrome ou Edge instalado, via Playwright), servindo a pasta por HTTP local:
   desktop 1440x900 e celular 375x812. Mede LCP, CLS, requisições e KB transferidos,
   rolagem lateral no celular e erros de console. Com --prints, tira capturas rolando a página
   e monta folhas de contato (desktop-N.jpg, celular-N.jpg) para olhar com o Read, mais a primeira
   tela de cada um (desktop-dobra.jpg, celular-dobra.jpg) para mostrar à professora.

Sai com código 1 se houver PROBLEMAS.
"""

import argparse
import functools
import http.server
import re
import sys
import threading
from html.parser import HTMLParser
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
PROBLEMAS, AVISOS = [], []
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿←-⇿✓✔★☆]")


class Coleta(HTMLParser):
    def __init__(self):
        super().__init__()
        self.imgs, self.texto, self.ignorar = [], [], 0

    def handle_starttag(self, tag, attrs):
        if tag in ("script", "style"):
            self.ignorar += 1
        if tag == "img":
            self.imgs.append(dict(attrs))

    def handle_endtag(self, tag):
        if tag in ("script", "style"):
            self.ignorar -= 1

    def handle_data(self, data):
        if not self.ignorar and data.strip():
            self.texto.append(data.strip())


def conferir_html(pasta):
    html = (pasta / "index.html").read_text(encoding="utf-8")
    sem_comentarios = re.sub(r"<!--.*?-->", "", html, flags=re.S)
    for m in sorted(set(re.findall(r"\{\{[A-Z_]+\}\}", sem_comentarios))):
        PROBLEMAS.append(f"marcador não preenchido: {m}")
    c = Coleta()
    c.feed(sem_comentarios)
    texto = " ".join(c.texto)
    for m in sorted(set(re.findall(r"\[[^\]\[]{2,80}\]", texto))):
        PROBLEMAS.append(f"trecho do modelo não trocado: {m}")
    for tag in re.findall(r"<a[^>]*data-pg-checkout[^>]*>", sem_comentarios):
        href = re.search(r'href="([^"]*)"', tag)
        if not href or not href.group(1).startswith("http"):
            PROBLEMAS.append(f"botão de checkout sem link da plataforma: {tag[:90]}")
    if "\u2014" in texto or "\u2013" in texto:
        trecho = re.search(".{0,40}[\u2014\u2013].{0,40}", texto).group(0)
        PROBLEMAS.append(f"travessão no texto: ...{trecho}...")
    for m in set(EMOJI.findall(texto)):
        PROBLEMAS.append(f"emoji ou símbolo unicode no texto (usar ícone SVG): {m!r}")
    altas = 0
    for img in c.imgs:
        nome = img.get("src", "?")
        if "alt" not in img:
            PROBLEMAS.append(f"<img> sem alt: {nome}")
        if not (img.get("width") and img.get("height")):
            PROBLEMAS.append(f"<img> sem width/height (causa salto de layout): {nome}")
        if img.get("fetchpriority") == "high":
            altas += 1
        elif img.get("loading") != "lazy" and not nome.startswith("logo"):
            AVISOS.append(f"<img> sem loading=lazy fora da primeira dobra? {nome}")
        if nome.startswith("http"):
            AVISOS.append(f"imagem externa (baixar e passar pelo imagens.py): {nome}")
    if altas > 1:
        AVISOS.append(f"{altas} imagens com fetchpriority=high; deixar só a do hero")
    for m in re.findall(r'<(?:script|link)[^>]+(?:src|href)="(https?://[^"]+)"', sem_comentarios):
        if "fonts.googleapis.com" not in m and "fonts.gstatic.com" not in m:
            AVISOS.append(f"recurso externo no carregamento (pesa e atrasa): {m}")
    if 'property="og:image" content="{{' not in html and "og:image" in html and "img/og.jpg" not in html:
        AVISOS.append("og:image não aponta para img/og.jpg (gerar com imagens.py --og)")


def conferir_peso(pasta):
    total = 0
    for f in pasta.rglob("*"):
        if f.is_file():
            total += f.stat().st_size
            if f.suffix.lower() in (".webp", ".jpg", ".jpeg", ".png") and f.stat().st_size > 300 * 1024:
                AVISOS.append(f"imagem pesada ({f.stat().st_size // 1024} KB): {f.relative_to(pasta)}")
            if f.suffix.lower() in (".png", ".jpg", ".jpeg") and f.name not in ("og.jpg", "favicon.png"):
                AVISOS.append(f"imagem fora do WebP: {f.relative_to(pasta)} (passar pelo imagens.py)")
    print(f"peso da pasta: {total // 1024} KB")


MEDIR = """() => new Promise(res => {
  let cls = 0, lcp = 0;
  new PerformanceObserver(l => l.getEntries().forEach(e => { if (!e.hadRecentInput) cls += e.value })).observe({type: 'layout-shift', buffered: true});
  new PerformanceObserver(l => { const e = l.getEntries(); lcp = e[e.length - 1].startTime }).observe({type: 'largest-contentful-paint', buffered: true});
  setTimeout(() => {
    const n = performance.getEntriesByType('navigation')[0], r = performance.getEntriesByType('resource');
    res({lcp: Math.round(lcp), cls: +cls.toFixed(3), req: r.length + 1,
         kb: Math.round((r.reduce((a, x) => a + (x.transferSize || x.encodedBodySize || 0), 0) + (n.transferSize || n.encodedBodySize || 0)) / 1024),
         altura: document.documentElement.scrollHeight,
         lateral: document.documentElement.scrollWidth - innerWidth,
         largos: [...document.querySelectorAll('body *')].filter(el => el.getBoundingClientRect().right > innerWidth + 1 && !el.closest('.pg-barra')).slice(0, 5).map(el => el.tagName.toLowerCase() + (el.className && typeof el.className === 'string' ? '.' + el.className.trim().split(/\\s+/).join('.') : ''))});
  }, 1500);
})"""


def folha(arquivos, saida, largura, colunas):
    from PIL import Image
    ims = [Image.open(f) for f in arquivos]
    th = round(ims[0].size[1] * largura / ims[0].size[0])
    linhas = (len(ims) + colunas - 1) // colunas
    s = Image.new("RGB", (colunas * largura + (colunas - 1) * 8, linhas * th + (linhas - 1) * 8), (255, 0, 128))
    for k, im in enumerate(ims):
        s.paste(im.convert("RGB").resize((largura, th)), ((k % colunas) * (largura + 8), (k // colunas) * (th + 8)))
    s.save(saida, quality=82)


def conferir_navegador(pasta, prints):
    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        AVISOS.append("Playwright não instalado (pip install playwright): medição e prints pulados")
        return
    class Quieto(http.server.SimpleHTTPRequestHandler):
        def log_message(self, *a):
            pass

    handler = functools.partial(Quieto, directory=str(pasta))
    srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), handler)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_address[1]}/index.html"
    with sync_playwright() as p:
        b = None
        for canal in ("chrome", "msedge", None):
            try:
                b = p.chromium.launch(channel=canal) if canal else p.chromium.launch()
                break
            except Exception:
                continue
        if not b:
            AVISOS.append("nenhum navegador encontrado (instalar o Chrome, ou rodar: python -m playwright install chromium)")
            srv.shutdown()
            return
        for nome, w, h, cols in (("desktop", 1440, 900, 2), ("celular", 375, 812, 5)):
            pg = b.new_page(viewport={"width": w, "height": h}, device_scale_factor=1)
            erros = []
            pg.on("console", lambda m: erros.append(m.text) if m.type == "error" else None)
            pg.on("pageerror", lambda e: erros.append(str(e)))
            pg.goto(url, wait_until="load")
            m = pg.evaluate(MEDIR)
            print(f"{nome}: LCP {m['lcp']} ms (em localhost) · CLS {m['cls']} · {m['req']} requisições · {m['kb']} KB · altura {m['altura']} px")
            if m["lateral"] > 1:
                PROBLEMAS.append(f"{nome}: rolagem lateral de {m['lateral']} px. Elementos estourando: {', '.join(m['largos'])}")
            if m["cls"] > .1:
                PROBLEMAS.append(f"{nome}: CLS {m['cls']} (acima de 0,1: imagem sem tamanho ou fonte trocando)")
            for e in erros:
                PROBLEMAS.append(f"{nome}: erro no console: {e[:160]}")
            if prints:
                prints.mkdir(parents=True, exist_ok=True)
                pg.screenshot(path=str(prints / f"{nome}-dobra.jpg"), type="jpeg", quality=80)
                arqs, y, i = [], 0, 0
                while y < m["altura"] and i < 40:
                    pg.evaluate(f"window.scrollTo(0,{y})")
                    pg.wait_for_timeout(700)
                    f = prints / f"_{nome}-{i:02d}.jpg"
                    pg.screenshot(path=str(f), type="jpeg", quality=72)
                    arqs.append(f)
                    y += h
                    i += 1
                por = 6 if nome == "desktop" else 10
                for k in range(0, len(arqs), por):
                    folha(arqs[k:k + por], prints / f"{nome}-{k // por}.jpg", 760 if nome == "desktop" else 300, cols)
                for f in arqs:
                    f.unlink()
            pg.close()
        b.close()
    srv.shutdown()
    if prints:
        print(f"folhas de contato em {prints}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pasta")
    ap.add_argument("--prints")
    a = ap.parse_args()
    pasta = Path(a.pasta)
    if not (pasta / "index.html").exists():
        sys.exit(f"ERRO: {pasta / 'index.html'} não existe")
    conferir_html(pasta)
    conferir_peso(pasta)
    conferir_navegador(pasta, Path(a.prints) if a.prints else None)
    for x in AVISOS:
        print("AVISO:", x)
    for x in PROBLEMAS:
        print("PROBLEMA:", x)
    print("OK" if not PROBLEMAS else f"{len(PROBLEMAS)} PROBLEMA(S)")
    sys.exit(1 if PROBLEMAS else 0)


if __name__ == "__main__":
    main()
