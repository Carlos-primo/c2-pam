"""Baixa um Reel do Instagram pelo link, transcreve e separa quadros do vídeo.

Uso:
  python baixar.py <link-do-reel> [--tema "<tema>"] [--idioma auto|pt|es] [--modelo medium]
  python baixar.py quadro <pasta-do-carrossel> <segundo> [nome]

O primeiro cria conteudo/<AAAA-MM-DD>-<tema>/ (sem --tema: <AAAA-MM-DD>-reel-<codigo>) com:
  transcricao.md        texto do vídeo com minutagem, legenda original e dados do post
  .trabalho/video.mp4   o Reel baixado
  .trabalho/quadros.jpg folha com um quadro a cada 2 s, para escolher imagem de slide
O segundo tira um quadro em resolução cheia do segundo pedido e salva em img/<nome>.jpg.

Baixa com o yt-dlp (link público, sem login). Transcreve com o faster-whisper neste
computador: nenhum áudio sai da máquina.
"""

import json
import os
import re
import shutil
import subprocess
import sys
import unicodedata
from datetime import date
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[4]
SAIDA = RAIZ / "conteudo"
TRANSCREVER = Path(__file__).with_name("transcrever.py")
INTERVALO = 2  # segundos entre os quadros da folha


def out(obj):
    sys.stdout.reconfigure(encoding="utf-8")
    print(json.dumps(obj, ensure_ascii=False, indent=1))


def slug(texto):
    t = unicodedata.normalize("NFKD", texto).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "-", t).strip("-")[:60] or "carrossel"


def ffmpeg():
    achado = shutil.which("ffmpeg")
    if achado:
        return achado
    base = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft" / "WinGet" / "Packages"
    for p in base.glob("Gyan.FFmpeg*/**/bin/ffmpeg.exe"):
        return str(p)
    sys.exit("ffmpeg não encontrado. Windows: winget install Gyan.FFmpeg | Mac: brew install ffmpeg")


def codigo_do_link(link):
    m = re.search(r"instagram\.com/(?:[\w.]+/)?(?:reel|reels|p|tv)/([\w-]+)", link)
    if not m:
        sys.exit(f"Não reconheci o link do Instagram: {link}")
    return m.group(1)


# ---------------------------------------------------------------- download

def baixar_ytdlp(link, trabalho):
    try:
        import yt_dlp
    except ImportError:
        sys.exit("yt-dlp não instalado. Instalar com: python -m pip install yt-dlp")
    opcoes = {"outtmpl": str(trabalho / "video.%(ext)s"), "format": "mp4/best",
              "quiet": True, "no_warnings": True, "noprogress": True}
    with yt_dlp.YoutubeDL(opcoes) as ydl:
        info = ydl.extract_info(link, download=True)
    return {
        "perfil": info.get("channel") or info.get("uploader_id") or info.get("uploader"),
        "data": (info.get("upload_date") or "")[:8],
        "duracao_s": round(info.get("duration") or 0),
        "legenda": info.get("description") or "",
    }


# ---------------------------------------------------------------- transcrição e quadros

def python_whisper():
    """O Python que tem o faster-whisper: este, ou o indicado em WHISPER_PYTHON."""
    try:
        import faster_whisper  # noqa: F401
        return sys.executable
    except ImportError:
        outro = os.environ.get("WHISPER_PYTHON")
        if outro and Path(outro).exists():
            return outro
        sys.exit("faster-whisper não instalado. Instalar com: python -m pip install faster-whisper")


def transcrever(trabalho, modelo, idioma):
    audio = trabalho / "audio.wav"
    subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-i", str(trabalho / "video.mp4"),
                    "-ac", "1", "-ar", "16000", str(audio)], check=True)
    segmentos = trabalho / "segmentos.json"
    subprocess.run([python_whisper(), str(TRANSCREVER), str(audio), str(segmentos), modelo, idioma], check=True)
    return json.loads(segmentos.read_text(encoding="utf-8"))


def duracao(video):
    ffprobe = str(Path(ffmpeg()).with_name("ffprobe" + Path(ffmpeg()).suffix))
    r = subprocess.run([ffprobe, "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(video)],
                       capture_output=True, text=True)
    return float(r.stdout.strip() or 0)


def folha_de_quadros(trabalho):
    """Até 48 quadros em grade de 6 colunas, para o Claude olhar de uma vez.
    Um a cada INTERVALO s; em vídeo longo o intervalo cresce para caber tudo."""
    folha = trabalho / "quadros.jpg"
    segundos = int(duracao(trabalho / "video.mp4"))
    intervalo = max(INTERVALO, -(-segundos // 48))
    linhas = max(1, -(-(segundos // intervalo + 1) // 6))
    subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-i", str(trabalho / "video.mp4"),
                    "-vf", f"fps=1/{intervalo},scale=240:-2,tile=6x{linhas}:padding=6:color=0x111111",
                    "-frames:v", "1", "-q:v", "3", str(folha)], check=True)
    return folha, intervalo


def mmss(s):
    return f"{int(s) // 60:02d}:{int(s) % 60:02d}"


def salvar_transcricao(pasta, link, info, segmentos):
    data = info["data"]
    data_fmt = f"{data[6:8]}/{data[4:6]}/{data[:4]}" if len(data) == 8 else "?"
    corrido = " ".join(s["texto"] for s in segmentos)
    linhas = [
        "# Transcrição do Reel", "",
        f"- **Link:** {link}",
        f"- **Perfil:** @{info['perfil']}" if info.get("perfil") else "- **Perfil:** ?",
        f"- **Publicado em:** {data_fmt}",
        f"- **Duração:** {info['duracao_s']} s" if info.get("duracao_s") else "- **Duração:** ?",
        "", "## Legenda original", "", info["legenda"].strip() or "(sem legenda)",
        "", "## Fala com minutagem", "",
        *[f"[{mmss(s['inicio'])}] {s['texto']}" for s in segmentos],
        "", "## Texto corrido", "", corrido, "",
    ]
    (pasta / "transcricao.md").write_text("\n".join(linhas), encoding="utf-8")
    return corrido


# ---------------------------------------------------------------- comandos

def baixar(link, tema, modelo, idioma):
    codigo = codigo_do_link(link)
    nome = slug(tema) if tema else f"reel-{codigo.lower()}"
    pasta = SAIDA / f"{date.today().isoformat()}-{nome}"
    trabalho = pasta / ".trabalho"
    trabalho.mkdir(parents=True, exist_ok=True)
    (pasta / "img").mkdir(exist_ok=True)

    try:
        info = baixar_ytdlp(link, trabalho)
    except Exception as e:  # noqa: BLE001
        out({"erro": "nao_baixou", "detalhe": str(e), "pasta": str(pasta)})
        return

    info["duracao_s"] = info.get("duracao_s") or round(duracao(trabalho / "video.mp4"))
    segmentos = transcrever(trabalho, modelo, idioma)
    corrido = salvar_transcricao(pasta, link, info, segmentos)
    folha, intervalo = folha_de_quadros(trabalho)
    out({
        "pasta": str(pasta),
        "perfil": info.get("perfil"),
        "duracao_s": info.get("duracao_s"),
        "palavras": len(corrido.split()),
        "transcricao": str(pasta / "transcricao.md"),
        "folha_de_quadros": str(folha),
        "intervalo_quadros_s": intervalo,
        "dica": "quadro N da folha (da esquerda pra direita, de cima pra baixo, começando em 0) = segundo N*intervalo",
    })


def quadro(pasta, segundo, nome):
    pasta = Path(pasta)
    destino = pasta / "img" / f"{nome}.jpg"
    destino.parent.mkdir(exist_ok=True)
    subprocess.run([ffmpeg(), "-y", "-loglevel", "error", "-ss", str(segundo),
                    "-i", str(pasta / ".trabalho" / "video.mp4"), "-frames:v", "1", "-q:v", "2",
                    str(destino)], check=True)
    out({"quadro": str(destino), "segundo": segundo})


def opcao(args, nome, padrao):
    return args[args.index(nome) + 1] if nome in args and args.index(nome) + 1 < len(args) else padrao


def main():
    args = sys.argv[1:]
    if not args:
        sys.exit(__doc__)
    if args[0] == "quadro":
        if len(args) < 3:
            sys.exit(__doc__)
        quadro(args[1], float(args[2]), args[3] if len(args) > 3 else f"quadro-{args[2]}s")
        return
    baixar(args[0], opcao(args, "--tema", ""), opcao(args, "--modelo", "medium"), opcao(args, "--idioma", "auto"))


if __name__ == "__main__":
    main()
