"""Monta o carrossel a partir do roteiro.json e gera um PNG 1080x1350 por slide.

Uso:
  python montar.py nova "<tema>"          cria conteudo/<AAAA-MM-DD>-<tema>/ (entrada por texto, sem Reel)
  python montar.py <pasta-do-carrossel>   monta os slides

Lê <pasta>/roteiro.json (formato em references/roteiro.md) e grava na pasta:
  01.png, 02.png...       os slides prontos para postar
  .trabalho/previa.jpg    todos os slides lado a lado, para conferir de uma vez
  .trabalho/carrossel.html
Cores e fontes vêm de marca/design-system/tokens.css. Imprime um JSON com o que ficou
pendente: fotos marcadas "PEDIR: ...", fotos que não existem, texto que não coube mesmo
reduzido, fonte que não carregou e regra de texto quebrada.
"""

import html
import json
import re
import sys
import unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[4]
ASSETS = Path(__file__).resolve().parents[1] / "assets"
TOKENS = RAIZ / "marca" / "design-system" / "tokens.css"
LOGOS = {"claro": RAIZ / "marca" / "logos" / "logo.png", "escuro": RAIZ / "marca" / "logos" / "logo-claro.png"}
ESC_MIN = 0.76  # menor escala de texto antes de acusar estouro
ESC_MAX = 1.3   # maior escala quando o slide tem pouco texto
TIPOS = ("capa", "texto", "lista", "troca", "numero", "frase", "imagem", "cta")

SETA = '<svg viewBox="0 0 24 24" fill="none" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M12 5l7 7-7 7"/></svg>'
CHECK = '<svg viewBox="0 0 24 24" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M20 6 9 17l-5-5"/></svg>'
XIS = '<svg viewBox="0 0 24 24" fill="none" stroke-width="3" stroke-linecap="round" stroke-linejoin="round"><path d="M18 6 6 18M6 6l12 12"/></svg>'
TRAVESSAO = chr(0x2014)
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿←-⇿⬀-⯿️]")


def out(obj):
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "carrossel"


def marcar(texto):
    """Escapa e aplica *destaque* (cor de destaque) e **negrito**; linha em branco separa parágrafos."""
    t = html.escape(texto or "")
    t = re.sub(r"\*\*(.+?)\*\*", r"<strong>\1</strong>", t)
    t = re.sub(r"\*(.+?)\*", r"<em>\1</em>", t)
    return [p.strip().replace("\n", "<br>") for p in t.split("\n\n") if p.strip()]


def bloco(texto, classe, tag="div"):
    partes = marcar(texto)
    if len(partes) > 1:
        return f'<{tag} class="{classe}">' + "".join(f"<p>{p}</p>" for p in partes) + f"</{tag}>"
    return f'<{tag} class="{classe}">{partes[0] if partes else ""}</{tag}>'


def iniciais(nome):
    partes = [p for p in (nome or "").split() if p[:1].isalpha()]
    return "".join(p[0] for p in partes[:2]).upper()


class Montador:
    def __init__(self, pasta, roteiro):
        self.pasta = pasta
        self.r = roteiro
        self.fundo = "escuro" if roteiro.get("fundo") == "escuro" else "claro"
        self.autor = {"nome": "", "perfil": "", "foto": "", "verificado": False, **roteiro.get("autor", {})}
        self.pendentes, self.faltando = [], []

    # ---------- fotos

    def caminho(self, ref):
        for base in (self.pasta, RAIZ):
            p = (base / ref).resolve()
            if p.exists():
                return p
        return None

    def foto(self, n, s, classe):
        ref = s.get("foto")
        if not ref:
            return ""
        pb = " pb" if s.get("pb") else ""
        pos = f' style="object-position:{html.escape(s["foto_posicao"])}"' if s.get("foto_posicao") else ""
        if ref.upper().startswith("PEDIR:"):
            desc = ref.split(":", 1)[1].strip()
            self.pendentes.append({"slide": n, "imagem": desc})
            return f'<div class="{classe} pendente"><b>IMAGEM PENDENTE</b><span>{html.escape(desc)}</span></div>'
        p = self.caminho(ref)
        if not p:
            self.faltando.append({"slide": n, "foto": ref})
            return f'<div class="{classe} pendente"><b>ARQUIVO NÃO ENCONTRADO</b><span>{html.escape(ref)}</span></div>'
        return f'<img class="{classe}{pb}" src="{p.as_uri()}"{pos}>'

    def avatar(self, classe="avatar"):
        p = self.caminho(self.autor["foto"]) if self.autor.get("foto") else None
        if p:
            return f'<img class="{classe}" src="{p.as_uri()}">'
        ini = iniciais(self.autor.get("nome"))
        return f'<div class="{classe} sem-foto">{html.escape(ini)}</div>' if ini else ""

    def logo(self):
        p = LOGOS[self.fundo]
        return p if p.exists() else None

    # ---------- moldura

    def moldura(self, n, total, s, miolo, fundo="", classe_miolo="miolo"):
        ultimo = n == total
        eyebrow = s.get("eyebrow", self.r.get("tema", ""))
        topo = (f'<div class="topo"><div class="eyebrow">{html.escape(eyebrow)}</div>'
                f'<div class="contador">{n:02d} / {total:02d}</div></div>') if eyebrow else \
               f'<div class="topo"><span></span><div class="contador">{n:02d} / {total:02d}</div></div>'
        logo = self.logo()
        if ultimo:
            direita = f'<img class="logo-mini" src="{logo.as_uri()}">' if logo else "<span></span>"
        else:
            direita = f'<div class="arraste">{html.escape(self.r.get("texto_arraste", "Arraste"))} {SETA}</div>'
        assina = ""
        if self.r.get("estilo") != "tweet" and self.autor.get("perfil"):  # no tweet o perfil já está no topo
            assina = f'{self.avatar()}@{html.escape(self.autor["perfil"].lstrip("@"))}'
        rodape = f'<div class="rodape"><div class="assina">{assina}</div>{direita}</div>'
        halo = "a" if n % 2 else "b"
        estilo = self.r.get("estilo", "editorial")
        return (f'<section class="slide {estilo} {self.fundo}" data-n="{n}">'
                f'<div class="halo {halo}"></div>{fundo}{topo}'
                f'<div class="{classe_miolo}">{miolo}</div>{rodape}</section>')

    # ---------- tipos do estilo editorial

    def capa(self, n, s):
        modo = s.get("foto_modo", "fundo")
        fundo, baixo = "", " baixo"
        if s.get("foto") and modo in ("recorte", "fundo"):
            fundo = self.foto(n, s, modo) + '<div class="protege-topo"></div><div class="protege"></div>'
        miolo = bloco(s.get("titulo"), "titulo grande")
        if s.get("subtitulo"):
            miolo += bloco(s["subtitulo"], "sub")
        if s.get("foto") and modo == "card":
            miolo = self.foto(n, s, "foto-card") + miolo
        if not s.get("foto") or modo == "card":
            baixo = ""
        return fundo, miolo, "miolo" + baixo

    def texto(self, n, s):
        miolo = bloco(s.get("titulo"), "titulo medio") if s.get("titulo") else ""
        if s.get("corpo"):
            miolo += bloco(s["corpo"], "corpo")
        if s.get("foto"):
            miolo += self.foto(n, s, "foto-card")
        return "", miolo, "miolo"

    def lista(self, n, s):
        miolo = bloco(s.get("titulo"), "titulo medio") if s.get("titulo") else ""
        itens = "".join(f'<li><span class="n">{i:02d}</span><span>{(marcar(t) or [""])[0]}</span></li>'
                        for i, t in enumerate(s.get("itens", []), 1))
        return "", miolo + f'<ul class="lista">{itens}</ul>', "miolo"

    def troca(self, n, s):
        """Não diga / Diga: o erro comum ao lado da forma certa."""
        miolo = bloco(s.get("titulo"), "titulo medio") if s.get("titulo") else ""
        miolo += (f'<div class="troca-linha errado"><span class="selo-troca">{XIS}</span><div>'
                  f'<div class="rotulo">{html.escape(s.get("rotulo_errado", "Não diga"))}</div>'
                  f'{bloco(s.get("errado"), "frase-troca")}</div></div>'
                  f'<div class="troca-linha certo"><span class="selo-troca">{CHECK}</span><div>'
                  f'<div class="rotulo">{html.escape(s.get("rotulo_certo", "Diga"))}</div>'
                  f'{bloco(s.get("certo"), "frase-troca")}</div></div>')
        if s.get("explicacao"):
            miolo += bloco(s["explicacao"], "corpo")
        return "", miolo, "miolo"

    def numero(self, n, s):
        miolo = f'<div class="valor">{html.escape(s.get("valor", ""))}</div>' + bloco(s.get("legenda"), "legenda")
        if s.get("corpo"):
            miolo += bloco(s["corpo"], "corpo")
        if s.get("fonte"):
            miolo += f'<div class="fonte">Fonte: {html.escape(s["fonte"])}</div>'
        return "", miolo, "miolo"

    def frase(self, n, s):
        miolo = '<div class="aspas">&ldquo;</div>' + bloco(s.get("frase"), "frase")
        if s.get("assinatura"):
            miolo += f'<div class="fonte">{html.escape(s["assinatura"])}</div>'
        return "", miolo, "miolo"

    def imagem(self, n, s):
        fundo = self.foto(n, s, "fundo") + '<div class="protege-topo"></div><div class="protege"></div>'
        miolo = bloco(s.get("titulo"), "titulo medio") if s.get("titulo") else ""
        if s.get("corpo"):
            miolo += bloco(s["corpo"], "corpo")
        return fundo, miolo, "miolo baixo"

    def cta(self, n, s):
        logo = self.logo()
        if logo:
            miolo = f'<div class="marca"><img class="logo-cta" src="{logo.as_uri()}"></div>'
        elif self.autor.get("nome"):
            miolo = f'<div class="marca">{self.avatar("avatar grande")}<div class="wordmark">{html.escape(self.autor["nome"])}</div></div>'
        else:
            miolo = ""
        miolo += bloco(s.get("titulo"), "titulo")
        if s.get("corpo"):
            miolo += bloco(s["corpo"], "corpo")
        if s.get("acao"):
            miolo += f'<div class="acao">{html.escape(s["acao"])}</div>'
        return "", miolo, "miolo"

    # ---------- estilo tweet

    def tweet(self, n, s):
        selo = f'<span class="selo">{CHECK}</span>' if self.autor.get("verificado") else ""
        handle = (f'<div class="handle">@{html.escape(self.autor["perfil"].lstrip("@"))}</div>'
                  if self.autor.get("perfil") else "")
        perfil = (f'<div class="perfil">{self.avatar()}<div><div class="nome">{html.escape(self.autor.get("nome", ""))}{selo}</div>'
                  f'{handle}</div></div>')
        miolo = perfil + bloco(s.get("texto") or s.get("titulo"), "tweet-texto")
        if s.get("foto"):
            miolo += self.foto(n, s, "foto-card")
        if s.get("acao"):
            miolo += f'<div class="acao">{html.escape(s["acao"])}</div>'
        return "", miolo, "miolo"

    # ----------

    def html(self):
        slides = self.r["slides"]
        total = len(slides)
        partes = []
        for n, s in enumerate(slides, 1):
            if self.r.get("estilo") == "tweet":
                fundo, miolo, cm = self.tweet(n, s)
            else:
                tipo = s.get("tipo", "texto")
                if tipo not in TIPOS:
                    sys.exit(f"Slide {n}: tipo desconhecido '{tipo}'. Tipos: {', '.join(TIPOS)}")
                fundo, miolo, cm = getattr(self, tipo)(n, s)
            partes.append(self.moldura(n, total, s, miolo, fundo, cm))
        tokens = TOKENS.read_text(encoding="utf-8")
        css = (ASSETS / "carrossel.css").read_text(encoding="utf-8")
        # data-theme="light" impede o bloco de tema escuro do tokens.css de entrar sozinho
        return (f'<!doctype html><html lang="pt-BR" data-theme="light"><head><meta charset="utf-8">'
                f'<style>{tokens}</style><style>{css}</style></head><body>{"".join(partes)}</body></html>')


def regras(roteiro):
    """Regras de texto que dá para conferir automaticamente."""
    avisos = []
    ignorar = ("foto", "foto_modo", "foto_posicao", "tipo")
    for n, s in enumerate(roteiro["slides"], 1):
        textos = [v for k, v in s.items() if isinstance(v, str) and k not in ignorar]
        textos += [t for t in s.get("itens", []) if isinstance(t, str)]
        for t in textos:
            if TRAVESSAO in t:
                avisos.append({"slide": n, "regra": "travessão", "trecho": t[:80]})
            if EMOJI.search(t):
                avisos.append({"slide": n, "regra": "emoji ou símbolo como ícone", "trecho": t[:80]})
            if re.search(r"\b[A-ZÁÉÍÓÚÂÊÔÃÕÇÑÜ]{3,}(\s+[A-ZÁÉÍÓÚÂÊÔÃÕÇÑÜ]{3,}){3,}", t):
                avisos.append({"slide": n, "regra": "frase inteira em caixa alta", "trecho": t[:80]})
    return avisos


AJUSTAR = """() => {
  const res = [];
  for (const s of document.querySelectorAll('.slide')) {
    const m = s.querySelector('.miolo');
    let esc = 1;
    const k = m.children;
    const pt = parseFloat(getComputedStyle(m).paddingTop);
    const usa = () => k[k.length - 1].getBoundingClientRect().bottom - k[0].getBoundingClientRect().top;
    // mede pelas caixas dos blocos: o scrollHeight acusa falso estouro com título serifado no pé do slide
    // e não vê o texto que sobe para fora quando o miolo é alinhado embaixo
    const sobra = () => {
      if (!k.length) return 0;
      const r = m.getBoundingClientRect();
      return Math.max(0, k[k.length - 1].getBoundingClientRect().bottom - r.bottom, r.top + pt - k[0].getBoundingClientRect().top);
    };
    const estoura = () => sobra() > 1 || m.scrollWidth > m.clientWidth + 1;
    const muda = d => { esc = Math.round((esc + d) * 100) / 100; s.style.setProperty('--esc', esc); };
    // pouco texto: cresce até ocupar ~60%% da área (sem passar de %s)
    if (m.children.length && !s.querySelector('.foto-card, .fundo, .recorte'))
      while (!estoura() && usa() < m.clientHeight * 0.6 && esc < %s) muda(0.02);
    while (estoura() && esc > %s) muda(-0.02);
    res.push({slide: +s.dataset.n, escala: esc, estoura: estoura(), sobra_px: Math.round(sobra())});
  }
  return res;
}""" % (ESC_MAX, ESC_MAX, ESC_MIN)

FONTES = """() => {
  const css = getComputedStyle(document.documentElement);
  const falta = [];
  const limpa = t => t.replace(/["']/g, '').trim();
  for (const v of ['--d-title', '--d-sans', '--d-mono']) {
    const familia = limpa(css.getPropertyValue(v).split(',')[0]);
    if (familia && ![...document.fonts].some(f => limpa(f.family) === familia && f.status === 'loaded')) falta.push(familia);
  }
  return falta;
}"""


def abrir_navegador(pw):
    """Chrome instalado; senão Edge; senão o Chromium do Playwright."""
    for canal in ("chrome", "msedge", None):
        try:
            return pw.chromium.launch(channel=canal, args=["--force-color-profile=srgb"])
        except Exception:  # noqa: BLE001
            continue
    sys.exit("Nenhum navegador. Instalar com: python -m playwright install chromium")


def previa(pngs, destino):
    from PIL import Image
    cols = min(len(pngs), 5)
    lin = -(-len(pngs) // cols)
    w, h, gap = 324, 405, 16
    folha = Image.new("RGB", (cols * (w + gap) + gap, lin * (h + gap) + gap), (40, 40, 40))
    for i, p in enumerate(pngs):
        im = Image.open(p).convert("RGB").resize((w, h), Image.LANCZOS)
        folha.paste(im, (gap + (i % cols) * (w + gap), gap + (i // cols) * (h + gap)))
    folha.save(destino, quality=88)


def nova(tema):
    pasta = RAIZ / "conteudo" / f"{date.today().isoformat()}-{slug(tema)}"
    (pasta / "img").mkdir(parents=True, exist_ok=True)
    out({"pasta": str(pasta)})


def montar(pasta):
    if not TOKENS.exists():
        sys.exit(f"Não achei {TOKENS}. A skill design-system cria esse arquivo.")
    roteiro = json.loads((pasta / "roteiro.json").read_text(encoding="utf-8"))
    m = Montador(pasta, roteiro)
    doc = m.html()
    trabalho = pasta / ".trabalho"
    trabalho.mkdir(exist_ok=True)
    arquivo = trabalho / "carrossel.html"
    arquivo.write_text(doc, encoding="utf-8")

    for velho in pasta.glob("[0-9][0-9].png"):
        velho.unlink()

    from playwright.sync_api import sync_playwright
    with sync_playwright() as pw:
        nav = abrir_navegador(pw)
        pag = nav.new_page(viewport={"width": 1160, "height": 1400}, device_scale_factor=1, color_scheme="light")
        pag.goto(arquivo.as_uri())
        try:
            pag.wait_for_load_state("networkidle", timeout=15000)
        except Exception:  # noqa: BLE001  (sem internet: segue com a fonte do sistema)
            pass
        pag.evaluate("document.fonts.ready.then(() => true)")
        sem_fonte = pag.evaluate(FONTES)
        ajuste = pag.evaluate(AJUSTAR)
        pngs = []
        for i, el in enumerate(pag.query_selector_all(".slide"), 1):
            destino = pasta / f"{i:02d}.png"
            el.screenshot(path=str(destino))
            pngs.append(destino)
        nav.close()

    previa(pngs, trabalho / "previa.jpg")
    out({
        "slides": len(pngs),
        "pngs": [str(p) for p in pngs],
        "previa": str(trabalho / "previa.jpg"),
        "imagens_pendentes": m.pendentes,
        "fotos_nao_encontradas": m.faltando,
        "texto_estourado": [a for a in ajuste if a["estoura"]],
        "escala_do_texto": {a["slide"]: a["escala"] for a in ajuste if a["escala"] != 1 and not a["estoura"]},
        "fontes_sem_carregar": sem_fonte,
        "regras_quebradas": regras(roteiro),
    })


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0] == "nova":
        if len(args) < 2:
            sys.exit(__doc__)
        nova(" ".join(args[1:]))
        return
    montar(Path(args[0]).resolve())


if __name__ == "__main__":
    main()
