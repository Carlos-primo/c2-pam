"""Gera o PDF de um documento no Doc System da professora.

Uso:
    python gerar_documento.py entrada.html                  -> entrada.pdf ao lado
    python gerar_documento.py entrada.html --pdf saida.pdf
    python gerar_documento.py entrada.html --png previa.png  -> imagem de todas as folhas, para conferir
    python gerar_documento.py entrada.html --html final.html -> HTML autossuficiente (CSS, ícones e imagens embutidos)

Marcadores resolvidos no HTML de entrada:
    {{DOC_CSS}}          conteúdo de assets/doc-system.css, seguido de marca/design-system/tokens.css (a marca da professora)
    {{ICONS}}            sprite com os ícones Lucide de marca/icones (use <svg class="i"><use href="#i-NOME"/></svg>)
    {{ASSET:caminho}}    imagem de marca/ (ex.: logos/logo.png) embutida como data URI. Se faltar, sai uma imagem vazia e um aviso.

O PDF sai pelo Chrome ou Edge em modo headless, que respeitam @page A4 e todo o CSS do doc system.
Folha deitada (certificado): <section class="sheet cert land">, com @page{size:A4 landscape} no modelo.
Toda rodada também confere se algum bloco passou do rodapé ou da borda da folha. Se passou, avisa e sai com código 3
(o arquivo é gerado mesmo assim, para conferir na prévia).
"""
import argparse
import base64
import html as htmllib
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
REPO = SKILL.parents[2]
MARCA = REPO / "marca"
SHEET_PX = (794, 1123)  # A4 em pé, em px. Folha deitada usa os dois invertidos.
AVISADOS = set()
VAZIO = "data:image/gif;base64,R0lGODlhAQABAIAAAAAAAP///yH5BAEAAAAALAAAAAABAAEAAAIBRAA7"

# Roda no navegador depois que as fontes carregam: marca o que passou do rodapé ou da borda de cada folha.
CHECAGEM = r"""<script>
(async () => {
  try { await document.fonts.ready; } catch (e) {}
  const out = [];
  document.querySelectorAll('.sheet').forEach((s, i) => {
    const sr = s.getBoundingClientRect();
    const foot = s.querySelector(':scope > .runfoot, :scope > .cfoot, :scope > .cbot');
    const limite = foot ? foot.getBoundingClientRect().top - 4 : sr.bottom - 24;
    const fora = el => el.closest('.runfoot, .runhead, .cfoot, .cbot, .halo, .photo, .frame');
    const ruins = [];
    s.querySelectorAll('*').forEach(el => {
      if (fora(el)) return;
      const r = el.getBoundingClientRect();
      if (!r.width || !r.height) return;
      if (r.bottom > limite + 0.5 || r.right > sr.right - 20 || r.left < sr.left + 20) ruins.push(el);
    });
    const pontas = ruins.filter(el => !ruins.some(o => o !== el && el.contains(o)));
    if (pontas.length) out.push({folha: i + 1, total: pontas.length,
      itens: pontas.slice(0, 3).map(el => (el.textContent || el.getAttribute('class') || el.tagName).trim().replace(/\s+/g, ' ').slice(0, 70))});
  });
  document.documentElement.setAttribute('data-vazou', JSON.stringify(out));
})();
</script>"""


def find_browser():
    env = os.environ.get("CHROME_PATH")
    if env and Path(env).exists():
        return env
    candidates = [
        r"C:\Program Files\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Google\Chrome\Application\chrome.exe",
        r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe",
        r"C:\Program Files\Microsoft\Edge\Application\msedge.exe",
        "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome",
        "/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge",
    ]
    for c in candidates:
        if Path(c).exists():
            return c
    for name in ("google-chrome", "chromium", "chromium-browser", "microsoft-edge"):
        found = shutil.which(name)
        if found:
            return found
    sys.exit("Chrome ou Edge não encontrado. Defina a variável CHROME_PATH com o caminho do navegador.")


def data_uri(rel):
    path = MARCA / rel
    if not path.exists():
        if rel in AVISADOS:
            return VAZIO
        AVISADOS.add(rel)
        print(f"Aviso: marca/{rel} não existe. O documento sai sem essa imagem (ver marca/logos/README.md).")
        return VAZIO
    raw = path.read_bytes()
    mime = {".png": "image/png", ".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".svg": "image/svg+xml", ".webp": "image/webp"}[path.suffix.lower()]
    if len(raw) > 400_000 and mime in ("image/png", "image/jpeg"):
        try:
            from PIL import Image
            im = Image.open(io.BytesIO(raw))
            im.thumbnail((900, 1200))
            buf = io.BytesIO()
            if im.mode in ("RGBA", "LA", "P"):
                im.save(buf, "PNG", optimize=True)
            else:
                im.convert("RGB").save(buf, "JPEG", quality=80, optimize=True)
                mime = "image/jpeg"
            raw = buf.getvalue()
        except ImportError:
            pass
    return f"data:{mime};base64,{base64.b64encode(raw).decode()}"


def icon_sprite():
    symbols = []
    for svg in sorted((MARCA / "icones").glob("*.svg")):
        shapes = re.findall(r"<(?:path|circle|line|polyline|rect|polygon)\b[^>]*/?>", svg.read_text(encoding="utf-8"))
        if shapes:
            symbols.append(f'<symbol id="i-{svg.stem}" viewBox="0 0 24 24">{"".join(shapes)}</symbol>')
    return '<svg width="0" height="0" style="position:absolute" aria-hidden="true">' + "".join(symbols) + "</svg>"


def build(html):
    css = (SKILL / "assets" / "doc-system.css").read_text(encoding="utf-8")
    tokens = MARCA / "design-system" / "tokens.css"
    if tokens.exists():
        # Folha separada para o @import das fontes da marca continuar valendo
        css += "\n</style>\n<style>\n" + tokens.read_text(encoding="utf-8")
    html = html.replace("{{DOC_CSS}}", css)
    html = html.replace("{{ICONS}}", icon_sprite())
    html = re.sub(r"\{\{ASSET:([^}]+)\}\}", lambda m: data_uri(m.group(1).strip()), html)
    left = re.findall(r"\{\{[^}]*\}\}", html)
    if left:
        sys.exit(f"Marcadores sem valor no documento: {', '.join(sorted(set(left)))}")
    faltam = sorted(set(re.findall(r'href="#i-([a-z0-9-]+)"', html)) - {p.stem for p in (MARCA / "icones").glob("*.svg")})
    if faltam:
        print(f"Aviso: ícone(s) sem arquivo em marca/icones: {', '.join(faltam)}. Saem em branco.")
    return html


def run(browser, args, capturar=False):
    r = subprocess.run([browser, "--headless=new", "--disable-gpu", "--hide-scrollbars", "--virtual-time-budget=6000", *args],
                       check=True, stdout=subprocess.PIPE if capturar else subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    return r.stdout.decode("utf-8", errors="replace") if capturar else ""


def conferir(browser, final, tmp):
    """Abre o documento com a checagem e devolve as folhas com conteúdo vazado ([] se nada vazou, None se não rodou)."""
    alvo = Path(tmp) / "conferencia.html"
    alvo.write_text(final.replace("</body>", CHECAGEM + "\n</body>", 1), encoding="utf-8")
    try:
        dom = run(browser, ["--window-size=1400,1200", "--dump-dom", alvo.as_uri()], capturar=True)
    except subprocess.CalledProcessError:
        return None
    m = re.search(r'data-vazou="([^"]*)"', dom)
    return json.loads(htmllib.unescape(m.group(1))) if m else None


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    ap = argparse.ArgumentParser(description="Gera PDF de documento com a marca da professora")
    ap.add_argument("entrada")
    ap.add_argument("--pdf")
    ap.add_argument("--png")
    ap.add_argument("--html")
    a = ap.parse_args()

    src = Path(a.entrada).resolve()
    text = src.read_text(encoding="utf-8")
    sheets = re.findall(r'<section class="sheet\b([^"]*)"', text)
    pages = len(sheets)
    deitadas = [bool(re.search(r"\bland\b", c)) for c in sheets]
    final = build(text)
    if a.html:
        Path(a.html).write_text(final, encoding="utf-8")
        print(f"HTML: {Path(a.html).resolve()}")

    browser = find_browser()
    with tempfile.TemporaryDirectory() as tmp:
        built = Path(tmp) / "documento.html"
        built.write_text(final, encoding="utf-8")
        url = built.as_uri()
        if a.png:
            w = (SHEET_PX[1] if any(deitadas) else SHEET_PX[0]) + 80
            h = sum((SHEET_PX[0] if d else SHEET_PX[1]) + 24 for d in deitadas) + 48
            run(browser, [f"--window-size={w},{h}", f"--screenshot={Path(a.png).resolve()}", url])
            print(f"PNG: {Path(a.png).resolve()} ({pages} folhas)")
        if a.pdf or not (a.png or a.html):
            out = Path(a.pdf) if a.pdf else src.with_suffix(".pdf")
            run(browser, ["--no-pdf-header-footer", "--print-to-pdf-no-header", f"--print-to-pdf={out.resolve()}", url])
            print(f"PDF: {out.resolve()} ({pages} folhas)")
        vazou = conferir(browser, final, tmp)

    if vazou is None:
        print("Conferência automática não rodou. Olhe a prévia em PNG folha por folha.")
    elif vazou:
        for v in vazou:
            print(f"ATENÇÃO: folha {v['folha']} tem {v['total']} bloco(s) passando do rodapé ou da borda: "
                  + " | ".join(f'"{t}"' for t in v["itens"]))
        print("O arquivo foi gerado, mas o conteúdo não coube. Encurte o texto ou leve a última seção para uma folha nova.")
        sys.exit(3)
    else:
        print("Conferência: nada vazou da folha.")


if __name__ == "__main__":
    main()
