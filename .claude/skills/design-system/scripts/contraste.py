"""Confere o contraste das cores de marca/design-system/tokens.css.

Uso (da raiz do workspace):
  python .claude/skills/design-system/scripts/contraste.py

Mede os pares texto/fundo que os documentos, o painel e as páginas usam e aponta os que ficam abaixo de 4,5:1
(WCAG AA para texto normal). Cor de "sinal" (--p-signal, --ds-signal) não é usada em texto e fica fora.
Lê cores em hexadecimal (#RRGGBB) e rgba(). Cor com transparência é medida sobre o fundo do painel (--ds-surface).
"""
import re
import sys
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[4]
TOKENS = RAIZ / "marca" / "design-system" / "tokens.css"

PARES = [
    ("--p-ink", "--p-paper", "Texto do documento"),
    ("--p-ink-muted", "--p-paper", "Legenda do documento"),
    ("--p-ink-muted", "--p-tint", "Legenda em card do documento"),
    ("--p-accent-ink", "--p-paper", "Destaque em texto no documento"),
    ("--p-good", "--p-good-soft", "Status verde no documento"),
    ("--p-warn", "--p-warn-soft", "Status âmbar no documento"),
    ("--p-bad", "--p-bad-soft", "Status vermelho no documento"),
    ("--c-ink", "--c-bg", "Texto da capa escura"),
    ("--c-ink-3", "--c-bg", "Legenda da capa escura"),
    ("--ds-text", "--ds-surface", "Texto do painel"),
    ("--ds-text-muted", "--ds-surface", "Legenda do painel"),
    ("--ds-accent-ink", "--ds-surface", "Destaque em texto no painel"),
    ("--ds-on-accent", "--ds-accent", "Texto sobre botão de destaque no painel"),
    ("--ds-good", "--ds-good-soft", "Status verde no painel"),
    ("--ds-warn", "--ds-warn-soft", "Status âmbar no painel"),
    ("--ds-bad", "--ds-bad-soft", "Status vermelho no painel"),
]


def blocos(css):
    """Variáveis do tema claro (primeiro :root) e do tema escuro ([data-theme="dark"])."""
    claro = re.search(r":root\s*\{(.*?)\n\}", css, re.S)
    escuro = re.search(r':root\[data-theme="dark"\]\s*\{(.*?)\}', css, re.S)
    base = ler(claro.group(1) if claro else "")
    texto_escuro = escuro.group(1) if escuro else ""
    return {"claro": base, "escuro": {**base, **ler(texto_escuro, ler(texto_escuro).get("--ds-surface"))}}


def ler(texto, fundo=None):
    cores = dict(re.findall(r"(--[\w-]+)\s*:\s*(#[0-9A-Fa-f]{6})\b", texto or ""))
    fundo = fundo or cores.get("--ds-surface", "#FFFFFF")
    f = [int(fundo[i:i + 2], 16) for i in (1, 3, 5)]
    for nome, r, g, b, a in re.findall(r"(--[\w-]+)\s*:\s*rgba\(\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)\s*,\s*([\d.]+)\s*\)", texto or ""):
        cor = [round(float(a) * int(c) + (1 - float(a)) * fc) for c, fc in zip((r, g, b), f)]
        cores[nome] = "#" + "".join(f"{x:02X}" for x in cor)
    return cores


def lum(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    c = [x / 12.92 if x <= 0.03928 else ((x + 0.055) / 1.055) ** 2.4 for x in c]
    return 0.2126 * c[0] + 0.7152 * c[1] + 0.0722 * c[2]


def razao(a, b):
    la, lb = sorted((lum(a), lum(b)), reverse=True)
    return (la + 0.05) / (lb + 0.05)


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    temas = blocos(TOKENS.read_text(encoding="utf-8"))
    ruins = 0
    for tema, v in temas.items():
        print(f"\n## Tema {tema}")
        for fg, bg, nome in PARES:
            if tema == "escuro" and not fg.startswith("--ds"):
                continue
            if fg not in v or bg not in v:
                continue
            r = razao(v[fg], v[bg])
            ok = r >= 4.5
            ruins += not ok
            print(f"{'ok ' if ok else 'BAIXO'} {r:4.1f}:1  {nome} ({fg} {v[fg]} sobre {bg} {v[bg]})")
    print(f"\n{ruins} par(es) abaixo de 4,5:1." if ruins else "\nTodos os pares com contraste de pelo menos 4,5:1.")


if __name__ == "__main__":
    main()
