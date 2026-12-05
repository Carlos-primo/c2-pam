"""Cria a pasta de uma página nova (vendas ou captura) com a marca da professora.

Uso:
  python nova.py <slug> [--tipo vendas|captura] [--destino <pasta>] [--nome "Nome da marca"]
                 [--whatsapp 5511999999999] [--wa-texto "Oi! Quero saber do curso"]
                 [--webhook <url>] [--depois <url>] [--tema claro|escuro|auto]
  python nova.py --atualizar-marca <pasta_da_pagina>

Sem --destino, cria em paginas/<slug>/ na raiz do workspace. Não sobrescreve página que já existe.
A marca vem do workspace: cores e fontes de marca/design-system/tokens.css, logo de marca/logos/.
--atualizar-marca troca só tokens, fontes e logo numa página que já existe (depois de mudar a marca).
Sem --whatsapp, a página sai sem botão de WhatsApp.
"""

import argparse
import re
import shutil
import sys
from pathlib import Path
from urllib.parse import quote

sys.stdout.reconfigure(encoding="utf-8")
sys.stderr.reconfigure(encoding="utf-8")
SKILL = Path(__file__).resolve().parents[1]
WORKSPACE = SKILL.parents[2]
MARCA = WORKSPACE / "marca"


def ler_tokens():
    arq = MARCA / "design-system" / "tokens.css"
    if not arq.exists():
        print("AVISO: marca/design-system/tokens.css não existe. A página usa as cores neutras de reserva.")
        return "", ""
    css = arq.read_text(encoding="utf-8")
    links = []
    importa = re.compile(r"""^\s*@import\s+url\(\s*["']?([^"')]+)["']?\s*\)[^\n]*$""", re.M)
    for url in importa.findall(css):
        if "fonts.googleapis.com" in url:
            links.append('<link rel="preconnect" href="https://fonts.googleapis.com">'
                         '<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>')
        links.append(f'<link rel="stylesheet" href="{url}">')
    css = importa.sub("", css).strip()
    return "".join(links), css


def nome_da_marca():
    emp = WORKSPACE / "_contexto" / "empresa.md"
    if emp.exists():
        m = re.search(r"^\*\*Nome:\*\*[ \t]*(.+)$", emp.read_text(encoding="utf-8"), re.M)
        if m and m.group(1).strip() and "[" not in m.group(1):
            return m.group(1).strip()
    return ""


def preparar_logo(destino, tema, nome):
    """Converte o logo para WebP na pasta da página. Devolve o miolo do link do cabeçalho."""
    from PIL import Image
    pref = ["logo-claro.png", "logo.png"] if tema == "escuro" else ["logo.png"]
    fonte = next((MARCA / "logos" / n for n in pref if (MARCA / "logos" / n).exists()), None)
    if tema == "escuro" and fonte and fonte.name == "logo.png":
        print("AVISO: falta marca/logos/logo-claro.png. No tema escuro o logo escuro pode sumir no fundo.")
    for velho in destino.glob("logo*.webp"):
        velho.unlink()
    if not fonte:
        print("AVISO: marca/logos/logo.png não existe. O cabeçalho mostra o nome em texto.")
        return nome or "{{MARCA_NOME}}"
    im = Image.open(fonte).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    h = 80
    w = max(1, round(im.width * h / im.height))
    im.resize((w, h), Image.LANCZOS).save(destino / "logo.webp", "WEBP", quality=90, method=6)
    alt = nome or "{{MARCA_NOME}}"
    return f'<img src="logo.webp" width="{w // 2}" height="{h // 2}" alt="{alt}">'


def preparar_favicon(destino):
    from PIL import Image
    fonte = next((MARCA / "logos" / n for n in ("selo.png", "logo.png") if (MARCA / "logos" / n).exists()), None)
    if (destino / "favicon.png").exists():
        (destino / "favicon.png").unlink()
    if not fonte:
        return '<link rel="icon" href="data:,">'
    im = Image.open(fonte).convert("RGBA")
    bbox = im.getbbox()
    if bbox:
        im = im.crop(bbox)
    lado = max(im.size)
    quadro = Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    quadro.paste(im, ((lado - im.width) // 2, (lado - im.height) // 2))
    quadro.resize((64, 64), Image.LANCZOS).save(destino / "favicon.png", "PNG", optimize=True)
    return '<link rel="icon" href="favicon.png" type="image/png">'


def aplicar_marca(html, destino, tema, nome):
    links, css = ler_tokens()
    html = re.sub(r"<!-- FONTES:INICIO -->.*?<!-- FONTES:FIM -->",
                  lambda _: f"<!-- FONTES:INICIO -->{links}<!-- FONTES:FIM -->", html, flags=re.S)
    html = re.sub(r"/\* TOKENS:INICIO \*/.*?/\* TOKENS:FIM \*/",
                  lambda _: f"/* TOKENS:INICIO */\n{css}\n/* TOKENS:FIM */", html, flags=re.S)
    logo = preparar_logo(destino, tema, nome)
    html = re.sub(r'(<a class="pg-logo"[^>]*>).*?(</a>)', lambda m: m.group(1) + logo + m.group(2), html, count=1, flags=re.S)
    fav = preparar_favicon(destino)
    html = re.sub(r'<!-- FAVICON -->|<link rel="icon"[^>]*>', lambda _: fav, html, count=1)
    return html


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("slug", nargs="?")
    ap.add_argument("--tipo", choices=["vendas", "captura"], default="vendas")
    ap.add_argument("--destino", help="pasta onde criar (padrão: paginas/<slug> no workspace)")
    ap.add_argument("--nome", help="nome da marca no cabeçalho e no rodapé (padrão: **Nome:** de _contexto/empresa.md)")
    ap.add_argument("--whatsapp", default="", help="número só com dígitos, com 55; vazio = sem WhatsApp")
    ap.add_argument("--wa-texto", default="Oi! Vim pela página e quero saber mais.")
    ap.add_argument("--webhook", default="", help="captura: endereço que recebe o formulário")
    ap.add_argument("--depois", default="", help="captura: link aberto depois da inscrição")
    ap.add_argument("--tema", choices=["claro", "escuro", "auto"], default="claro")
    ap.add_argument("--atualizar-marca", metavar="PASTA")
    a = ap.parse_args()

    if a.atualizar_marca:
        pasta = Path(a.atualizar_marca)
        arq = pasta / "index.html"
        if not arq.exists():
            sys.exit(f"ERRO: {arq} não existe")
        html = arq.read_text(encoding="utf-8")
        tema = "escuro" if 'data-theme="dark"' in html[:300] else "claro"
        arq.write_text(aplicar_marca(html, pasta, tema, a.nome or nome_da_marca()), encoding="utf-8")
        print(f"marca atualizada em {pasta}")
        return

    if not a.slug or not re.fullmatch(r"[a-z0-9][a-z0-9-]{1,60}", a.slug):
        sys.exit("ERRO: informe um slug em minúsculas, sem acento, com hífen (ex.: espanhol-do-zero)")
    destino = Path(a.destino) if a.destino else WORKSPACE / "paginas" / a.slug
    if (destino / "index.html").exists():
        sys.exit(f"ERRO: {destino / 'index.html'} já existe. Editar a página existente em vez de recriar.")
    (destino / "img").mkdir(parents=True, exist_ok=True)

    nome = a.nome or nome_da_marca()
    whats = re.sub(r"\D", "", a.whatsapp)
    html = (SKILL / "assets" / "base.html").read_text(encoding="utf-8")
    secoes = (SKILL / "assets" / f"secoes-{a.tipo}.html").read_text(encoding="utf-8")
    html = html.replace("<!-- SECOES -->", secoes)
    if a.tipo == "vendas":
        nav = ('<a href="#metodo">Método</a><a href="#conteudo-curso">Conteúdo</a><a href="#duvidas">Dúvidas</a>'
               '<a class="pg-btn pg-btn-primary" href="#oferta">Inscreva-se</a>')
    else:
        nav = '<a class="pg-btn pg-btn-primary" href="#inscricao">Quero participar</a>'
    html = html.replace("<!-- NAV -->", nav)
    if whats:
        html = html.replace("<!-- WHATSAPP:INICIO -->", "").replace("<!-- WHATSAPP:FIM -->", "")
        html = html.replace("{{WHATSAPP}}", whats).replace("{{WA_TEXTO}}", quote(a.wa_texto))
    else:
        html = re.sub(r"\s*<!-- WHATSAPP:INICIO -->.*?<!-- WHATSAPP:FIM -->", "", html, flags=re.S)
    tema_attr = {"claro": ' data-theme="light"', "escuro": ' data-theme="dark"', "auto": ""}[a.tema]
    html = html.replace(' data-theme="light"', tema_attr, 1)
    for k, v in {"{{WHATSAPP_CFG}}": whats, "{{WEBHOOK}}": a.webhook, "{{DEPOIS_DO_ENVIO}}": a.depois,
                 "{{SLUG}}": a.slug}.items():
        html = html.replace(k, v)
    if nome:
        html = html.replace("{{MARCA_NOME}}", nome)
    html = aplicar_marca(html, destino, a.tema, nome)
    (destino / "index.html").write_text(html, encoding="utf-8")
    print(destino)


if __name__ == "__main__":
    main()
