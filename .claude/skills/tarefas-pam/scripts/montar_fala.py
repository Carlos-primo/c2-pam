"""Monta a página dos exercícios falados: um mp3 por frase em cada voz (Edge TTS) e o index.html.

Uso:
    python montar_fala.py fala.json PASTA_SAIDA [--variante espanha|america] [--refazer] [--embutir] [--cor #RRGGBB]

fala.json segue o formato descrito no SKILL.md (dilo, pronuncia, preguntas, prohibidas, pitch).
A pasta de saída fica com index.html + audio/<voz>-<id>.mp3: abre direto no navegador ou publica como artifact.
--embutir grava os áudios dentro do index.html: um arquivo só, para mandar ao aluno por WhatsApp, e-mail ou Drive.
--cor troca o ciano dos botões pela cor de destaque da marca (a página é escura: use uma cor clara e viva).
Precisa do pacote edge-tts (pip install edge-tts). Manda só o texto das frases para o serviço de voz da Microsoft.
"""

import argparse
import asyncio
import base64
import json
import re
import sys
from pathlib import Path

VOZES = {
    "espanha": [("f", "Elvira", "es-ES-ElviraNeural"), ("m", "Álvaro", "es-ES-AlvaroNeural")],
    "america": [("f", "Dalia (México)", "es-MX-DaliaNeural"), ("m", "Tomás (Argentina)", "es-AR-TomasNeural")],
}
NOTA = {"espanha": "Voces de España.", "america": "Voces de América Latina."}
MODELO = Path(__file__).resolve().parent.parent / "assets" / "pagina-fala.html"


def frases(d: dict) -> dict:
    """id -> texto falado, de todas as seções."""
    out = {}
    for x in d.get("dilo", []):
        out[x["id"]] = x["texto"]
    for x in d.get("pronuncia", []):
        out[x["id"]] = x.get("audio") or x["palavra"]
    for x in (d.get("preguntas") or {}).get("itens", []):
        out[x["id"]] = x["texto"]
    for x in (d.get("prohibidas") or {}).get("itens", []):
        out[x["id"]] = x.get("ejemplo") or x["si"]
    modelo = (d.get("pitch") or {}).get("modelo")
    if modelo:
        out[modelo["id"]] = modelo["texto"]
    return out


async def gerar(itens: dict, vozes, pasta: Path, refazer: bool) -> int:
    import edge_tts
    n = 0
    for vid, _, voz in vozes:
        for fid, texto in itens.items():
            arq = pasta / f"{vid}-{fid}.mp3"
            if arq.exists() and not refazer:
                continue
            await edge_tts.Communicate(texto, voz).save(str(arq))
            n += 1
    return n


def aplicar_cor(html: str, cor: str) -> str:
    """Troca o ciano padrão (#00D8F5) pela cor da marca, com texto escuro ou claro por cima conforme o brilho."""
    if not re.fullmatch(r"#[0-9a-fA-F]{6}", cor):
        sys.exit("--cor precisa ser no formato #RRGGBB.")
    r, g, b = (int(cor[i:i + 2], 16) for i in (1, 3, 5))
    lum = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255
    if lum < 0.35:
        print("Aviso: a cor é escura e vai aparecer pouco no fundo preto. Prefira uma versão clara da cor da marca.")
    sobre = "#0B0B0B" if lum > 0.5 else "#FFFFFF"
    html = html.replace("--cy:#00D8F5", f"--cy:{cor}").replace("--oncy:#00171C", f"--oncy:{sobre}")
    return html.replace("0,216,245", f"{r},{g},{b}")


def main():
    p = argparse.ArgumentParser()
    p.add_argument("dados")
    p.add_argument("saida")
    p.add_argument("--variante", choices=list(VOZES), default="espanha")
    p.add_argument("--refazer", action="store_true", help="gera de novo os áudios que já existem")
    p.add_argument("--embutir", action="store_true", help="põe os áudios dentro do index.html (arquivo único)")
    p.add_argument("--cor", help="cor de destaque da marca, #RRGGBB")
    a = p.parse_args()

    try:
        import edge_tts  # noqa: F401
    except ImportError:
        sys.exit("Falta o edge-tts: crie um venv e rode `pip install edge-tts`, depois chame este script com o python do venv.")

    dados = json.loads(Path(a.dados).read_text(encoding="utf-8"))
    vozes = VOZES[a.variante]
    dados["vozes"] = [{"id": v, "nome": nome} for v, nome, _ in vozes]
    dados.setdefault("nota_vozes", NOTA[a.variante])
    dados.setdefault("nota_audio", "Audio con voz sintética (Microsoft Edge).")

    itens = frases(dados)
    ids = [k for k in itens]
    if len(ids) != len(set(ids)):
        sys.exit("Há ids repetidos no fala.json.")

    saida = Path(a.saida)
    (saida / "audio").mkdir(parents=True, exist_ok=True)
    novos = asyncio.run(gerar(itens, vozes, saida / "audio", a.refazer))

    pagina = dict(dados)
    if a.embutir:
        pagina["embutido"] = {
            f"{v}-{fid}": "data:audio/mpeg;base64,"
            + base64.b64encode((saida / "audio" / f"{v}-{fid}.mp3").read_bytes()).decode()
            for v, _, _ in vozes for fid in itens
        }
    js = json.dumps(pagina, ensure_ascii=False).replace("</", "<\\/")
    titulo = (dados.get("titulo") or "Ejercicios de habla").replace("&", "&amp;").replace("<", "&lt;")
    html = MODELO.read_text(encoding="utf-8").replace("__DADOS__", js).replace("__TITULO__", titulo)
    if a.cor:
        html = aplicar_cor(html, a.cor)
    (saida / "index.html").write_text(html, encoding="utf-8")
    (saida / "fala.json").write_text(json.dumps(dados, ensure_ascii=False, indent=1), encoding="utf-8")

    arquivos = sorted((saida / "audio").glob("*.mp3"))
    print(f"{len(itens)} frases x {len(vozes)} vozes: {novos} áudios novos, {len(arquivos)} no total.")
    mb = (saida / "index.html").stat().st_size / 1_000_000
    print(f"Página: {saida / 'index.html'} ({mb:.1f} MB{', com os áudios dentro' if a.embutir else ''})")


if __name__ == "__main__":
    main()
