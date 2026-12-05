"""C2Pilot da aula: copiloto ao vivo da professora de espanhol nas aulas on-line.

Escuta o som do computador (o aluno na chamada) e o microfone (a professora), transcreve no próprio
computador com faster-whisper (na placa de vídeo NVIDIA, se houver) e, quando o aluno fala uma frase,
pede ao Claude Code (pela assinatura, sem chave de API) a correção. A janela fica por cima do Meet ou
do Zoom e mostra o card "Dijo / Lo correcto", com o porquê numa linha e a pronúncia quando o som não
existe em português. A professora decide se corrige na hora.

- Só a fala do aluno é corrigida. A da professora é contexto, e quando ela corrige o aluno ou explica
  uma regra em voz alta, isso vai para alunos/<slug>/professora-ensinou.md e vale acima de tudo.
- Fala do aluno em português conta como erro.
- Duas correções rodam ao mesmo tempo; cada card fica pelo menos alguns segundos e pula para a mais nova.
- "Sí", "ok" e alucinações do Whisper não chamam o Claude.
- Ao fechar: correcoes.md (formato da skill tarefas-pam), placar do aluno somado entre as aulas
  (erros.json e placar.md) e resumen.md para a professora, sem chamar o Claude.

Uso (o iniciar.bat da skill já faz isso):
  python c2pilot_aula.py                      abre a lista de alunos
  python c2pilot_aula.py --aluno ana-souza
  python c2pilot_aula.py --aluno ana-souza --simular falas.txt   (teste sem áudio: linhas "P: ..." e "A: ...")

Só Windows: a captura do som do computador usa o loopback do Windows (PyAudioWPatch).
"""

import argparse
import datetime as dt
import glob
import json
import os
import queue
import re
import shutil
import site
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

# As DLLs do CUDA vêm dos pacotes nvidia-* do pip (só com placa NVIDIA).
for _sp in site.getsitepackages():
    for _d in glob.glob(os.path.join(_sp, "nvidia", "*", "bin")):
        if hasattr(os, "add_dll_directory"):
            os.add_dll_directory(_d)
        os.environ["PATH"] = _d + os.pathsep + os.environ["PATH"]

import numpy as np  # noqa: E402
import tkinter as tk  # noqa: E402
from tkinter import font as tkfont  # noqa: E402
from tkinter import ttk  # noqa: E402

sys.path.insert(0, str(Path(__file__).resolve().parent))
from idioma import parece_espanhol, parece_portugues, so_resposta_curta  # noqa: E402
from resumen import OTRO_IDIOMA, montar as montar_resumen  # noqa: E402

SKILL = Path(__file__).resolve().parents[1]   # .claude/skills/c2pilot-aula
RAIZ = SKILL.parents[2]                        # raiz do kit
ALUNOS = RAIZ / "alunos"                       # fora do Git (LGPD)
LOCAL = RAIZ / "local" / "c2pilot"             # fora do Git: instalação e contexto montado da sessão
TAXA = 16000
CWD_CLAUDE = Path(tempfile.gettempdir()) / "c2pilot-aula-claude"
PRONUNCIA_SEO = RAIZ / ".claude" / "skills" / "tarefas-pam" / "references" / "pronuncia-seo.md"
# Gancho opcional: com um currículo, o porquê cita o nível e a clase do tema. Sem ele, nada muda.
CURRICULOS = [SKILL / "referencias" / "curriculo.md", RAIZ / "materiais" / "curriculo.md"]

PROFE, ALUMNO = "Profesora", "Alumno"
PAUSA_ALUMNO = 1.4   # quem aprende para para pensar; com 0,9 s a fala vinha picada e o idioma saía errado
PAUSA_PROFE = 0.9

# Frases que o Whisper inventa em silêncio ou ruído (português e espanhol).
ALUCINACOES = re.compile(
    r"amara\.org|legendas? (pela|por)|inscreva-se|obrigad[oa] por assistir|^\W*(obrigad[oa]|tchau)\W*$|"
    r"subt[íi]tulos (realizados )?por|suscr[íi]bete|gracias por ver|^\W*gracias\W*$|www\.|\.com\b",
    re.I,
)
# A professora corrigindo ou explicando em voz alta: vale uma chamada mesmo sem fala nova do aluno.
PROFE_CORRIGE = re.compile(
    r"\bse dice\b|\bdecimos\b|\bno se dice\b|\blo correcto\b|\bse escribe\b|\bse pronuncia\b|\bla regla\b|"
    r"\bes incorrecto\b|\bmejor (decir|di)\b|\brepite\b",
    re.I,
)
VARIANTES = {
    "america": "espanhol da América Latina (tú e ustedes, nunca vosotros; pretérito indefinido para o passado "
               "recente, hoy hablé; nada de expressões só da Espanha, como vale, majo e qué pasada)",
    "espanha": "espanhol da Espanha (castelhano peninsular: vosotros; pretérito perfecto para o passado recente, "
               "hoy he hablado)",
}
NOME_VARIANTE = {"america": "español de América", "espanha": "español de España"}


# --------------------------------------------------------------------------- utilidades

def ler(p: Path) -> str:
    try:
        return p.read_text(encoding="utf-8") if p.exists() else ""
    except OSError:
        return ""


def campo(saida, nome):
    """Valor de uma linha "NOME: ..." da resposta do Claude (pode ter mais de uma linha)."""
    m = re.search(rf"^{nome}:\s*(.*?)(?=^[A-Z]{{4,}}:|\Z)", saida, re.M | re.S)
    v = (m.group(1).strip() if m else "")
    return "" if v in {"-", "->", "\u2014", "nada", "(nada)"} else v


def campo_md(texto: str, nome: str) -> str:
    """Valor de uma linha "**Nome:** valor" de um .md. Linha ainda do modelo ("(...)" ou "[a | b]") vale vazio."""
    m = re.search(rf"^\*\*{re.escape(nome)}:\*\*[ \t]*(.*)$", texto, re.M | re.I)
    v = m.group(1).strip() if m else ""
    if not v or v.startswith("(") or (v.startswith("[") and "|" in v):
        return ""
    return v


def chave_norm(k: str) -> str:
    return re.sub(r"\s+", " ", k.strip().strip("\"'“”«»").lower())


def achar_claude():
    """O claude.exe da extensão do VS Code (o mais novo) ou o Claude Code instalado no terminal."""
    pad = Path.home() / ".vscode" / "extensions"
    exes = sorted(pad.glob("anthropic.claude-code-*/resources/native-binary/claude.exe"))
    if exes:
        return str(exes[-1])
    for nome in ("claude", "claude.exe", "claude.cmd"):
        achado = shutil.which(nome)
        if achado:
            return achado
    local = Path.home() / ".local" / "bin" / "claude.exe"
    return str(local) if local.exists() else None


def rodar_claude(arq_sistema: Path, prompt: str, modelo: str, esforco: str, timeout: int) -> str:
    CWD_CLAUDE.mkdir(exist_ok=True)
    cmd = [achar_claude(), "-p", "--model", modelo, "--effort", esforco,
           "--system-prompt-file", str(arq_sistema),
           "--strict-mcp-config", "--setting-sources", "", "--no-session-persistence",
           "--disable-slash-commands", "--output-format", "text", "--tools", ""]
    try:
        r = subprocess.run(cmd, input=prompt.encode("utf-8"), capture_output=True, timeout=timeout,
                           cwd=CWD_CLAUDE, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return r.stdout.decode("utf-8", "replace").strip() or r.stderr.decode("utf-8", "replace").strip()
    except subprocess.TimeoutExpired:
        return f"ESTADO: el Claude tardó más de {timeout} s"


def nome_profe() -> str:
    """Primeiro nome da professora, da linha **Nome:** de _contexto/empresa.md."""
    v = campo_md(ler(RAIZ / "_contexto" / "empresa.md"), "Nome")
    return re.split(r"\s+[–-]\s+|\s*[·|,(/]\s*", v)[0].strip() if v else ""


def listar_alunos() -> list:
    if not ALUNOS.exists():
        return []
    return sorted(p.name for p in ALUNOS.iterdir() if p.is_dir() and not p.name.startswith(("_", ".")))


def dados_aluno(slug: str) -> dict:
    ctx = ler(ALUNOS / slug / "contexto.md")
    var = campo_md(ctx, "Variante do espanhol").lower()
    return {
        "nome": campo_md(ctx, "Como chamar") or campo_md(ctx, "Nome") or slug.replace("-", " ").title(),
        "nivel": campo_md(ctx, "Nível") or campo_md(ctx, "Nivel"),
        "variante": "espanha" if re.search(r"espanha|españa|espana", var) else "america" if var else "",
        "erros": campo_md(ctx, "Erros que mais se repetem"),
        "objetivo": campo_md(ctx, "Para que ele quer o espanhol"),
    }


# --------------------------------------------------------------------------- visual
# Design system da professora (marca/design-system/tokens.css), no tema escuro, que cansa menos por
# cima da chamada. O Tk não tem transparência: os tons intermediários são misturas sólidas.
# "ciano" é o nome histórico da cor de destaque da marca.

TOKENS = RAIZ / "marca" / "design-system" / "tokens.css"
PADRAO = {  # o padrão neutro do tokens.css, se o arquivo faltar
    "bg": "#0F141C", "surface": "#161D28", "surface-2": "#1E2734", "border": "#2A3442",
    "text-strong": "#F2F4F7", "text": "#CDD3DC", "text-muted": "#8F99A8", "accent": "#8FB3E0",
    "on-accent": "#0F141C", "signal": "#F09A7E", "good": "#4FD1A1", "warn": "#F2B84B", "bad": "#FF7A85",
}


def _hex(c):
    c = c.strip().lstrip("#")
    if len(c) == 3:
        c = "".join(x * 2 for x in c)
    return tuple(int(c[i:i + 2], 16) for i in (0, 2, 4))


def misturar(a, b, t):
    """Cor sólida entre a e b (t = 0 é a, t = 1 é b)."""
    x, y = _hex(a), _hex(b)
    return "#" + "".join(f"{round(p + (q - p) * t):02X}" for p, q in zip(x, y))


def ler_tokens():
    css = ler(TOKENS)
    cores = dict(PADRAO)
    escuro = re.search(r':root\[data-theme="dark"\]\s*\{(.*?)\}', css, re.S)
    if escuro:
        cores.update(re.findall(r"--ds-([\w-]+):\s*(#[0-9A-Fa-f]{3,6})\b", escuro.group(1)))
    fontes = {k: re.findall(r'"([^"]+)"', v)[:1] for k, v in re.findall(r"--d-(sans|title|mono):\s*([^;]+);", css)}
    return cores, {k: (v[0] if v else "") for k, v in fontes.items()}


def montar_cores():
    t, _ = ler_tokens()
    bg, sup, borda, muted, acc, warn = t["bg"], t["surface"], t["border"], t["text-muted"], t["accent"], t["warn"]
    return {
        "fundo": bg, "solida": misturar(bg, sup, 0.5), "vidro": sup, "vidro_hover": t["surface-2"],
        "borda": borda, "borda_controle": misturar(borda, muted, 0.25), "borda_forte": misturar(borda, muted, 0.55),
        "borda_ciano": misturar(bg, acc, 0.45),
        "ciano": acc, "ciano_hover": misturar(acc, "#FFFFFF", 0.2), "ciano_press": misturar(acc, bg, 0.15),
        "sobre_ciano": t["on-accent"], "sinal": t["signal"],
        "forte": t["text-strong"], "corpo": t["text"], "secundario": misturar(t["text"], muted, 0.5),
        "apagado": muted, "verde": t["good"], "ambar": warn, "ambar_hover": misturar(warn, "#FFFFFF", 0.2),
        "vermelho": t.get("bad", PADRAO["bad"]),
    }


COR = montar_cores()
FONTE = {}


def carregar_fontes():
    """Fontes da pasta fontes/ da skill e de marca/fontes/, só para este processo (não instala no Windows)."""
    if sys.platform == "win32":
        import ctypes
        for pasta in (SKILL / "fontes", RAIZ / "marca" / "fontes"):
            for f in list(pasta.glob("*.ttf")) + list(pasta.glob("*.otf")):
                ctypes.windll.gdi32.AddFontResourceExW(str(f), 0x10, 0)  # FR_PRIVATE


def preparar_janela(root, titulo, largura, altura, x=20, y=30):
    root.title(titulo)
    altura = min(altura, root.winfo_screenheight() - 90)
    root.geometry(f"{largura}x{altura}+{x}+{y}")
    root.configure(bg=COR["fundo"])
    fams = set(tkfont.families(root))
    _, f = ler_tokens()
    sans = f.get("sans") or "Inter"
    inter = sans if sans in fams else "Inter" if "Inter" in fams else "Segoe UI"
    semi = f"{inter} SemiBold" if f"{inter} SemiBold" in fams else inter
    mono = f.get("mono") or "JetBrains Mono"
    mono = mono if mono in fams else "Consolas"
    serif = f.get("title") or ""
    display = (serif, "bold") if serif in fams else (inter, "bold")
    FONTE.update(
        marca=(display[0], 14, display[1]), titulo=(display[0], 17, display[1]), certo=(semi, 18),
        corpo=(inter, 11), corpo_forte=(semi, 11), pequeno=(inter, 9), botao=(semi, 9),
        eyebrow=(mono, 8, "bold"), mono=(mono, 8), campo=(inter, 10),
    )


def trazer_para_frente(root):
    """Aberto pelo Claude Code, o Tk nasce atrás do VS Code: sobe a janela uma vez."""
    root.lift()
    root.attributes("-topmost", True)
    root.focus_force()


def retangulo_redondo(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class Botao(tk.Canvas):
    """Botão do design system: cantos de 12px; primário na cor de destaque, secundário em vidro com borda."""

    CORES = {  # fundo, fundo no hover, borda, borda no hover, texto
        "primario": ("ciano", "ciano_hover", "ciano", "ciano_hover", "sobre_ciano"),
        "secundario": ("vidro", "vidro_hover", "borda_controle", "borda_forte", "forte"),
        "atencao": ("ambar", "ambar_hover", "ambar", "ambar_hover", "fundo"),
    }

    def __init__(self, pai, texto, cmd, tipo="secundario"):
        super().__init__(pai, bg=pai.cget("bg"), highlightthickness=0, bd=0, cursor="hand2")
        self.cmd, self.hover, self.press = cmd, False, False
        self.estilo(texto, tipo)
        self.bind("<Configure>", lambda e: self.desenhar())
        self.bind("<Enter>", lambda e: self._mudar(hover=True))
        self.bind("<Leave>", lambda e: self._mudar(hover=False, press=False))
        self.bind("<ButtonPress-1>", lambda e: self._mudar(press=True))
        self.bind("<ButtonRelease-1>", self._soltar)

    def estilo(self, texto, tipo):
        self.texto, self.tipo = texto, tipo
        f = tkfont.Font(font=FONTE["botao"])
        self.config(width=f.measure(texto) + 32, height=f.metrics("linespace") + 14)
        self.desenhar()

    def _mudar(self, **kw):
        for k, v in kw.items():
            setattr(self, k, v)
        self.desenhar()

    def _soltar(self, e):
        dentro = 0 <= e.x <= self.winfo_width() and 0 <= e.y <= self.winfo_height()
        self._mudar(press=False)
        if dentro:
            self.cmd()

    def desenhar(self):
        self.delete("all")
        w = self.winfo_width() if self.winfo_width() > 1 else int(self.cget("width"))
        h = self.winfo_height() if self.winfo_height() > 1 else int(self.cget("height"))
        fundo, fundo_h, borda, borda_h, texto = (COR[c] for c in self.CORES[self.tipo])
        if self.press and self.tipo == "primario":
            fundo = COR["ciano_press"]
        elif self.hover or self.press:
            fundo, borda = fundo_h, borda_h
        retangulo_redondo(self, 1, 1, w - 1, h - 1, 12, fill=fundo, outline=borda)
        self.create_text(w / 2, h / 2, text=self.texto, fill=texto, font=FONTE["botao"])


def ponto(pai, cor):
    c = tk.Canvas(pai, width=8, height=8, bg=pai.cget("bg"), highlightthickness=0, bd=0)
    c.create_oval(1, 1, 7, 7, fill=cor, outline=cor, tags="p")
    return c


def eyebrow(pai, texto, cor_ponto=None, cor=None):
    """Rótulo em mono maiúsculo, com o ponto à esquerda. Devolve o Label."""
    linha = tk.Frame(pai, bg=pai.cget("bg"))
    linha.pack(fill="x")
    if cor_ponto:
        ponto(linha, cor_ponto).pack(side="left", padx=(0, 7))
    rot = tk.Label(linha, text=texto.upper(), bg=pai.cget("bg"), fg=cor or COR["ciano"],
                   font=FONTE["eyebrow"], anchor="w")
    rot.pack(side="left")
    return rot


def cartao(pai, fundo="vidro", borda="borda", borda_hover="borda_forte"):
    f = tk.Frame(pai, bg=COR[fundo], highlightthickness=1,
                 highlightbackground=COR[borda], highlightcolor=COR[borda])
    f.cores = (COR[borda], COR[borda_hover])
    return f


def campo_linha(pai):
    return tk.Entry(pai, bg=COR["solida"], fg=COR["forte"], insertbackground=COR["ciano"],
                    font=FONTE["corpo"], relief="flat", highlightthickness=1,
                    highlightbackground=COR["borda_controle"], highlightcolor=COR["ciano"],
                    selectbackground=COR["borda_ciano"])


def cabecalho(root, subtitulo):
    topo = tk.Frame(root, bg=COR["fundo"])
    topo.pack(fill="x", padx=16, pady=(14, 0))
    vivo = ponto(topo, COR["sinal"])
    vivo.pack(side="left", padx=(0, 8))
    tk.Label(topo, text="C2Pilot", bg=COR["fundo"], fg=COR["forte"], font=FONTE["marca"]).pack(side="left")
    if subtitulo:
        tk.Label(topo, text=subtitulo.upper(), bg=COR["fundo"], fg=COR["apagado"],
                 font=FONTE["eyebrow"]).pack(side="left", padx=(10, 0), pady=(4, 0))
    return topo, vivo


# --------------------------------------------------------------------------- áudio

class Canal:
    """Junta o áudio de um dispositivo e corta em falas (para quando há silêncio)."""

    def __init__(self, nome, saida: queue.Queue, pausa: float = PAUSA_PROFE):
        self.nome = nome
        self.saida = saida
        self.pausa = pausa                  # segundos de silêncio que encerram uma fala
        self.buf = []
        self.fala_seg = 0.0
        self.silencio_seg = 0.0
        self.ruido = 0.003
        self.ultimo = time.time()
        self.trava = threading.Lock()
        self.inicio_fala = None

    def adicionar(self, audio16k: np.ndarray):
        dur = len(audio16k) / TAXA
        rms = float(np.sqrt(np.mean(audio16k ** 2))) if len(audio16k) else 0.0
        limiar = max(0.006, self.ruido * 3)
        falando = rms > limiar
        if not falando:
            self.ruido = 0.95 * self.ruido + 0.05 * rms
        with self.trava:
            self.ultimo = time.time()
            if falando:
                if not self.buf:
                    self.inicio_fala = dt.datetime.now()
                self.fala_seg += dur
                self.silencio_seg = 0.0
            elif self.buf:
                self.silencio_seg += dur
            if self.buf or falando:
                self.buf.append(audio16k)
            total = sum(len(b) for b in self.buf) / TAXA
            if self.buf and (self.silencio_seg >= self.pausa or total >= 14):
                self._cortar()

    def _cortar(self):
        if self.fala_seg >= 0.4:
            self.saida.put((self.nome, self.inicio_fala, np.concatenate(self.buf)))
        self.buf, self.fala_seg, self.silencio_seg = [], 0.0, 0.0

    def conferir_parado(self):
        # O loopback para de mandar quadros quando nada toca: corta o que sobrou.
        with self.trava:
            if self.buf and time.time() - self.ultimo > 1.0:
                self._cortar()


def para_16k(bruto: bytes, canais: int, taxa: int) -> np.ndarray:
    a = np.frombuffer(bruto, dtype=np.int16).astype(np.float32) / 32768.0
    if canais > 1:
        a = a.reshape(-1, canais).mean(axis=1)
    if taxa != TAXA and len(a):
        n = int(len(a) * TAXA / taxa)
        a = np.interp(np.linspace(0, len(a) - 1, n), np.arange(len(a)), a).astype(np.float32)
    return a


def ouvir(pa, disp, canal: Canal, parar: threading.Event):
    import pyaudiowpatch as pyaudio
    canais = int(disp["maxInputChannels"]) or 2
    taxa = int(disp["defaultSampleRate"])
    bloco = int(taxa * 0.05)
    try:
        stream = pa.open(format=pyaudio.paInt16, channels=canais, rate=taxa, input=True,
                         input_device_index=disp["index"], frames_per_buffer=bloco)
    except OSError as e:
        print(f"no se abrió {disp['name']}: {e}")
        return
    while not parar.is_set():
        try:
            bruto = stream.read(bloco, exception_on_overflow=False)
        except OSError:
            continue
        canal.adicionar(para_16k(bruto, canais, taxa))
    stream.close()


# --------------------------------------------------------------------------- a aula

class Aula:
    def __init__(self, args):
        self.args = args
        self.slug = args.aluno
        self.dir_aluno = ALUNOS / self.slug
        d = dados_aluno(self.slug)
        self.nome, self.objetivo, self.erros_ctx = d["nome"], d["objetivo"], d["erros"]
        self.nivel = d["nivel"] or "no informado"
        self.variante = args.variante or d["variante"] or "america"
        self.profe = nome_profe()
        self.pide = f"Pide en el Claude: gera a tarefa do {self.nome}"

        self.hoje = dt.date.today()
        self.pasta = self.dir_aluno / "aulas" / f"{self.hoje:%Y-%m-%d}"
        self.pasta.mkdir(parents=True, exist_ok=True)
        self.arq_transcricao = self.pasta / "transcricao.md"
        self.arq_correcoes = self.pasta / "correcoes.md"
        self.arq_rodadas = self.pasta / "rodadas.jsonl"
        self.arq_resumen = self.pasta / "resumen.md"
        self.arq_erros = self.dir_aluno / "erros.json"
        self.arq_placar = self.dir_aluno / "placar.md"
        self.arq_ensinou = self.dir_aluno / "professora-ensinou.md"
        self.sessao = dt.datetime.now().strftime("%H:%M")
        novo = not self.arq_transcricao.exists()
        with open(self.arq_transcricao, "a", encoding="utf-8") as f:
            if novo:
                f.write(f"# Clase de {self.nome} · {self.hoje:%d/%m/%Y}\n\n"
                        f"Transcripción automática del C2Pilot. Profesora = micrófono"
                        f"{f' ({self.profe})' if self.profe else ''}. Alumno = sonido de la computadora "
                        f"({self.nome}).\n")
            f.write(f"\n## Sesión de las {self.sessao}{' (simulación)' if args.simular else ''}\n\n")

        self.erros = self.ler_erros()           # acumulado das aulas anteriores
        self.placar = {}                        # chave -> vezes nesta sessão
        self.ensinou = []                       # o que a professora corrigiu ou explicou nesta sessão
        self.correcoes = []
        LOCAL.mkdir(parents=True, exist_ok=True)
        self.sist_corrigir = LOCAL / "sesion-corregir.md"
        self.sist_responder = LOCAL / "sesion-responder.md"
        self.sist_corrigir.write_text(self.montar_sistema(), encoding="utf-8")
        self.sist_responder.write_text(self.preencher(ler(SKILL / "prompts" / "responder.md")) + "\n\n" +
                                       ler(PRONUNCIA_SEO), encoding="utf-8")

        self.falas = []                         # (hora, quem, texto)
        self.chegada = []                       # quando cada fala ficou pronta (mede o atraso)
        self.visto = 0
        self.ultima_chamada = 0.0
        self.em_curso = 0                       # correções esperando o Claude
        self.trava = threading.Lock()
        self.trava_placar = threading.Lock()
        self.trava_arq = threading.Lock()
        self.pedidos = queue.Queue()
        self.ui = queue.Queue()
        self.parar = threading.Event()
        self.pausado = threading.Event()
        self.inicio = time.time()
        self.modelo = None

    # ---- contexto

    def ler_erros(self) -> dict:
        try:
            return json.loads(self.arq_erros.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return {}

    def preencher(self, texto: str) -> str:
        return (texto.replace("{variante}", VARIANTES[self.variante]).replace("{nivel}", self.nivel)
                .replace("{alumno}", self.nome).replace("{profesora}", self.profe or "a professora"))

    def montar_sistema(self) -> str:
        partes = [self.preencher(ler(SKILL / "prompts" / "corregir.md"))]
        if self.objetivo:
            partes.append(f"\n# Para que o aluno quer o espanhol\n{self.objetivo}")
        ensinou = ler(self.arq_ensinou)
        if ensinou.strip():
            partes.append("\n# La profesora enseñó (clases anteriores; vale acima de tudo)\n" + ensinou)
        top = sorted(((k, v) for k, v in self.erros.items() if k not in OTRO_IDIOMA),
                     key=lambda kv: -kv[1]["total"])[:12]
        if top or self.erros_ctx:
            partes.append("\n# Erros que o aluno repete (vigie desde o início, use a mesma CLAVE)\n" +
                          (f"Segundo a professora: {self.erros_ctx}\n" if self.erros_ctx else "") +
                          "\n".join(f"- {k} ({v['total']}x)" for k, v in top))
        if PRONUNCIA_SEO.exists():
            partes.append("\n# Pronúncia\n" + ler(PRONUNCIA_SEO))
        curriculo = next((c for c in CURRICULOS if c.exists()), None)
        if curriculo:
            partes.append("\n# Currículo da professora (se o erro é claramente de um tema daqui, termine o PORQUE "
                          "com o nível e a clase entre parênteses, ex.: \"(Básico 2, clase 9)\"; isso não conta no "
                          "limite de palavras. Sem certeza, não cite.)\n" + ler(curriculo))
        return "\n".join(partes)

    # ---- falas (vêm do Whisper ou da simulação, pelo mesmo caminho)

    def nova_fala(self, quem: str, texto: str, quando=None, **medidas):
        texto = (texto or "").strip()
        if not texto or ALUCINACOES.search(texto):
            return
        hora = (quando or dt.datetime.now()).strftime("%H:%M:%S")
        self.registrar(tipo="fala", hora=hora, quem=quem, texto=texto, **medidas)
        with self.trava:
            self.falas.append((hora, quem, texto))
            self.chegada.append(time.time())
        with open(self.arq_transcricao, "a", encoding="utf-8") as f:
            f.write(f"[{hora}] **{quem}:** {texto}\n\n")
        self.ui.put(("fala", f"[{hora}] {quem}: {texto}\n", PROFE if quem == PROFE else ALUMNO))

    def vocab(self) -> str:
        v = f"{self.nome}, " + (f"{self.profe}, " if self.profe else "") + \
            "profesora, clase, tarea, ¿cómo se dice?, ustedes, fíjate."
        return v + (" " + self.args.vocab if self.args.vocab else "")

    def carregar_whisper(self):
        """Na placa de vídeo NVIDIA, se houver; senão no processador, com um modelo menor."""
        from faster_whisper import WhisperModel
        try:
            self.ui.put(("status", "cargando la transcripción en la tarjeta de video..."))
            m = WhisperModel(self.args.whisper or "large-v3-turbo", device="cuda", compute_type="float16",
                             num_workers=2)
            m.transcribe(np.zeros(TAXA, dtype=np.float32), language="es")  # falha aqui se faltar CUDA
            return m, True
        except Exception:  # noqa: BLE001 - sem placa NVIDIA: usa o processador
            self.ui.put(("status", "cargando la transcripción en el procesador (sin tarjeta de video)..."))
            return WhisperModel(self.args.whisper or "small", device="cpu", compute_type="int8"), False

    def transcrever(self, entrada: queue.Queue):
        try:
            modelo, gpu = self.carregar_whisper()
        except Exception as e:  # noqa: BLE001 - sem transcrição, avisa na janela em vez de sumir calado
            print(f"No se pudo cargar la transcripción: {e}", flush=True)
            self.ui.put(("status", "no se pudo cargar la transcripción: cierra y abre de nuevo"))
            return
        if not gpu:
            self.args.ao_vivo = False           # no processador, a transcrição ao vivo pesa demais
        self.modelo = modelo
        print(f"Transcripción lista ({'tarjeta de video' if gpu else 'procesador'}). Escuchando.", flush=True)
        self.ui.put(("status", "escuchando"))
        opcoes = dict(vad_filter=True, beam_size=1, condition_on_previous_text=False, initial_prompt=self.vocab())
        while not self.parar.is_set():
            try:
                quem, quando, audio = entrada.get(timeout=0.5)
            except queue.Empty:
                continue
            if self.pausado.is_set():
                continue
            t0 = time.time()
            # Português e inglês ficam no idioma em que foram ditos (do aluno, contam como erro); o resto é
            # transcrito como espanhol, para o portunhol aparecer como foi falado. Em fala curta o Whisper
            # quase adivinha o idioma: se o texto em "português" é espanhol, refaz em espanhol.
            segs, info = self.transcrever_audio(modelo, audio, None, opcoes)
            idioma, prob = info.language, info.language_probability
            if idioma == "pt" and prob >= 0.8 and not parece_espanhol(self.juntar(segs)):
                if quem == ALUMNO:
                    quem = f"{ALUMNO} (portugués)"
            elif idioma == "en" and prob >= 0.8:
                if quem == ALUMNO:
                    quem = f"{ALUMNO} (inglés)"
            elif idioma != "es":
                segs, _ = self.transcrever_audio(modelo, audio, "es", opcoes)
            self.nova_fala(quem, self.juntar(segs), quando, idioma=idioma, prob=round(prob, 2),
                           segundos=round(len(audio) / TAXA, 1), whisper=round(time.time() - t0, 2))

    def ao_vivo(self, canais: list):
        """Enquanto alguém fala, relê a fala em curso a cada ~0,4 s e mostra a linha se escrevendo (em ciano).
        Só para a tela: a fala final (depois da pausa) é a que vale para correção e arquivo."""
        visto, mostrado = {}, {}
        while not self.parar.wait(0.15):
            modelo = self.modelo
            if modelo is None or self.pausado.is_set() or not self.args.ao_vivo:
                continue
            opcoes = dict(beam_size=1, condition_on_previous_text=False, initial_prompt=self.vocab(),
                          without_timestamps=True)
            for c in list(canais):
                with c.trava:
                    audio = np.concatenate(c.buf) if c.buf and c.fala_seg >= 0.3 else None
                if audio is None:
                    visto.pop(id(c), None)
                    if c.nome in mostrado and time.time() - mostrado[c.nome] > 3:
                        del mostrado[c.nome]
                        self.ui.put(("parcial", c.nome, ""))
                    continue
                if len(audio) - visto.get(id(c), 0) < TAXA * 0.4:
                    continue
                visto[id(c)] = len(audio)
                try:
                    segs, _ = modelo.transcribe(audio, language=None if c.nome == ALUMNO else "es", **opcoes)
                    texto = self.juntar(list(segs))
                except Exception:  # noqa: BLE001 - parcial nunca derruba a aula
                    continue
                if texto and not ALUCINACOES.search(texto):
                    mostrado[c.nome] = time.time()
                    self.ui.put(("parcial", c.nome, texto))

    def simular(self, arq: Path):
        """Teste sem áudio: linhas "P: ..." (professora) e "A: ..." (aluno), uma a cada --simular-intervalo s."""
        self.ui.put(("status", "simulación (sin audio)"))
        for linha in ler(arq).splitlines():
            m = re.match(r"\s*(P|A|Profesora|Alumno|Professora|Aluno)\s*:\s*(.+)", linha, re.I)
            if not m:
                continue
            if self.parar.wait(self.args.simular_intervalo):
                return
            while self.pausado.is_set() and not self.parar.wait(0.3):
                pass
            quem = PROFE if m.group(1).upper().startswith("P") else ALUMNO
            texto = m.group(2).strip()
            if quem == ALUMNO and parece_portugues(texto):
                quem = f"{ALUMNO} (portugués)"
            self.nova_fala(quem, texto, idioma="simulado")
        self.ui.put(("status", "simulación terminada"))

    @staticmethod
    def transcrever_audio(modelo, audio, idioma, opcoes):
        segs, info = modelo.transcribe(audio, language=idioma, **opcoes)
        return list(segs), info

    @staticmethod
    def juntar(segs) -> str:
        return " ".join(s.text.strip() for s in segs if s.no_speech_prob < 0.6).strip()

    def registrar(self, **dados):
        """Uma linha por fala e por correção em rodadas.jsonl: é o que dá para medir depois da aula."""
        with self.trava_arq, open(self.arq_rodadas, "a", encoding="utf-8") as f:
            f.write(json.dumps(dados, ensure_ascii=False) + "\n")

    # ---- correções

    @staticmethod
    def conversa(falas, limite=3500) -> str:
        t = "\n".join(f"[{h}] {q}: {x}" for h, q, x in falas)
        return ("(início cortado)\n" + t[-limite:]) if len(t) > limite else t

    def pegar_novas(self):
        """Separa as falas novas para uma correção, se o aluno falou uma frase de verdade (ou a professora
        corrigiu em voz alta). Atômico: rodam --paralelo corretores."""
        with self.trava:
            novas = self.falas[self.visto:]
            if self.pausado.is_set() or time.time() - self.ultima_chamada < self.args.intervalo:
                return None
            # "Sí", "ok", "m-hmm" não chamam o Claude: ficam na conversa para a próxima fala de verdade.
            chegou = [t for t, (_, q, x) in zip(self.chegada[self.visto:], novas)
                      if (q.startswith(ALUMNO) and not so_resposta_curta(x)) or
                      (q == PROFE and PROFE_CORRIGE.search(x))]
            if not chegou:
                return None
            antes = self.falas[:self.visto]
            self.visto = len(self.falas)
            self.ultima_chamada = time.time()
            self.em_curso += 1
            return antes, novas, max(chegou)

    def corrigir(self, antes, novas, chegou):
        with self.trava_placar:
            ultimas = "\n".join(f"- {c['dijo']} → {c['correcto']}" for c in self.correcoes[-6:]) or "(nenhuma)"
            chaves = "; ".join(self.placar) or "(nenhuma)"
            ensinou = "; ".join(self.ensinou) or "(nada ainda)"
        prompt = (
            f"## La profesora enseñó en esta clase\n{ensinou}\n\n"
            f"## Chaves usadas nesta aula\n{chaves}\n\n"
            f"## Suas últimas correções (não repita)\n{ultimas}\n\n"
            f"## Conversa até aqui\n{self.conversa(antes) or '(início da aula)'}\n\n"
            f"## FALAS NOVAS (corrija só as do aluno)\n{self.conversa(novas)}\n\n"
            "Responda no formato descrito."
        )
        t0 = time.time()
        saida = rodar_claude(self.sist_corrigir, prompt, self.args.modelo, self.args.esforco, 60)
        lat = time.time() - t0
        estado = campo(saida, "ESTADO").lower()
        c = {"hora": dt.datetime.now().strftime("%H:%M:%S"), "estado": estado,
             "dijo": campo(saida, "DIJO"), "correcto": campo(saida, "CORRECTO"),
             "porque": campo(saida, "PORQUE"), "pronuncia": campo(saida, "PRONUNCIA"), "claves": []}
        novo = campo(saida, "ENSINOU").strip()
        if "→" in novo:
            novo = chave_norm(novo)
        elif not novo.lower().startswith("regla:"):
            novo = ""
        atraso = time.time() - chegou
        with self.trava_placar:
            novo_ensinou = bool(novo) and novo not in self.ensinou
            if novo_ensinou:
                self.ensinou.append(novo)
            if estado.startswith("erro"):
                for k in campo(saida, "CLAVE").split(" · "):
                    k = chave_norm(k)
                    if k and k not in {"-", "->"}:
                        self.placar[k] = self.placar.get(k, 0) + 1
                        c["claves"].append(k)
            mostra = bool(c["correcto"] and (estado.startswith("erro") or estado.startswith("travou")))
            if mostra:
                self.correcoes.append(c)
        self.registrar(tipo="correccion", segundos=round(lat, 1), atraso=round(atraso, 1), ensino=novo, **c)
        if novo_ensinou:
            self.ui.put(("ensinou", novo))
        self.ui.put(("correcao", c, atraso) if mostra else ("ok", estado, atraso))

    def ciclo_correcoes(self):
        """Um corretor. Rodam --paralelo deles: enquanto um espera o Claude, o outro pega a fala seguinte."""
        while not self.parar.is_set():
            time.sleep(0.1)
            pedido = self.pegar_novas()
            if not pedido:
                continue
            self.ui.put(("pensando",))
            try:
                self.corrigir(*pedido)
            except Exception as e:  # noqa: BLE001 - nunca derrubar a aula
                self.ui.put(("ok", f"no se pudo llamar al Claude ({type(e).__name__})", 0))
            finally:
                with self.trava:
                    self.em_curso -= 1

    # ---- perguntas digitadas pela professora

    def ciclo_respostas(self):
        while not self.parar.is_set():
            try:
                texto = self.pedidos.get(timeout=0.5)
            except queue.Empty:
                continue
            with self.trava:
                falas = list(self.falas)
            prompt = (f"## Final da conversa\n{self.conversa(falas, 2500) or '(vazia)'}\n\n"
                      f"## Pergunta da professora\n{texto}")
            try:
                saida = rodar_claude(self.sist_responder, prompt, self.args.modelo, self.args.esforco, 60)
            except Exception as e:  # noqa: BLE001
                saida = f"RESPUESTA: no se pudo llamar al Claude ({type(e).__name__})"
            resp = campo(saida, "RESPUESTA") or campo(saida, "RESPOSTA") or saida[:400]
            self.registrar(tipo="pregunta", hora=dt.datetime.now().strftime("%H:%M:%S"), texto=texto, respuesta=resp)
            self.ui.put(("resposta", texto, resp))

    # ---- fim da aula

    def salvar(self) -> dict:
        """correcoes.md, erros.json, placar.md, professora-ensinou.md e resumen.md. Devolve números para a tela."""
        cel = lambda s: (s or "").replace("|", "/").replace("\n", " ").strip()  # noqa: E731
        novo = not self.arq_correcoes.exists()
        linhas = []
        if novo:
            linhas += [f"# Correcciones de la clase de {self.nome} · {self.hoje:%d/%m/%Y}", "",
                       "Hechas por el C2Pilot durante la clase. Solo el habla del alumno.", ""]
        linhas += [f"## Sesión de las {self.sessao}{' (simulación)' if self.args.simular else ''}", "",
                   "| Dijo | Lo correcto | Por qué |", "|---|---|---|"]
        for c in self.correcoes:
            dijo = c["dijo"] if c["estado"].startswith("erro") else f"(se trabó) {c['dijo']}".strip()
            pq = cel(c["porque"]) + (f" Pronunciación: {cel(c['pronuncia'])}" if c["pronuncia"] else "")
            linhas.append(f"| {cel(dijo)} | {cel(c['correcto'])} | {pq.strip()} |")
        if not self.correcoes:
            linhas.append("| (sin correcciones en esta sesión) | | |")
        if self.placar:
            linhas += ["", "**Errores de esta sesión:** " + " · ".join(
                f"{k} ×{n}" for k, n in sorted(self.placar.items(), key=lambda kv: -kv[1]))]
        if self.ensinou:
            linhas += ["", "**La profesora corrigió o explicó:** " + " · ".join(self.ensinou)]
        with open(self.arq_correcoes, "a", encoding="utf-8") as f:
            f.write("\n".join(linhas) + "\n\n")

        hoje = f"{self.hoje:%Y-%m-%d}"
        erros = self.ler_erros()
        for k, n in self.placar.items():
            e = erros.setdefault(k, {"total": 0, "aulas": {}})
            e["total"] += n
            e["aulas"][hoje] = e["aulas"].get(hoje, 0) + n
        self.arq_erros.write_text(json.dumps(erros, ensure_ascii=False, indent=1), encoding="utf-8")
        ranking = sorted(erros.items(), key=lambda kv: (-kv[1]["total"], kv[0]))
        self.arq_placar.write_text(
            f"# Placar de errores de {self.nome}\n\nGenerado por el C2Pilot al cerrar cada clase "
            f"(última: {self.hoje:%d/%m/%Y}). Suma de todas las clases, a partir de erros.json.\n\n"
            "| Error | Veces | Clases | Última vez |\n|---|---|---|---|\n" +
            "\n".join(f"| {k} | {v['total']} | {len(v['aulas'])} | {max(v['aulas']) if v['aulas'] else ''} |"
                      for k, v in ranking) + "\n", encoding="utf-8")

        ja_tinha = ler(self.arq_ensinou)
        novos = [k for k in self.ensinou if f"- {k} (" not in ja_tinha]
        if novos:
            with open(self.arq_ensinou, "a", encoding="utf-8") as f:
                if not ja_tinha:
                    f.write(f"# Lo que la profesora enseñó a {self.nome}\n\nVale por encima de cualquier "
                            "sugerencia del C2Pilot y de la tarea. El C2Pilot suma una línea por cada corrección "
                            "o regla que ella dice en clase. Se puede editar o borrar.\n\n")
                f.write("".join(f"- {k} ({self.hoje:%d/%m/%Y})\n" for k in novos))

        minutos = int((time.time() - self.inicio) / 60)
        self.registrar(tipo="sesion", inicio=self.sessao, minutos=minutos, correcciones=len(self.correcoes))
        # O resumo é do dia inteiro: se a janela foi aberta mais de uma vez, soma as sessões.
        sessoes = [json.loads(x) for x in ler(self.arq_rodadas).splitlines() if '"tipo": "sesion"' in x]
        n_corr = sum(s.get("correcciones", 0) for s in sessoes)
        placar_dia = {k: v["aulas"][hoje] for k, v in erros.items() if hoje in v["aulas"]}
        data_br = f"({self.hoje:%d/%m/%Y})"
        ensino_dia = [ln[2:].replace(f" {data_br}", "") for ln in ler(self.arq_ensinou).splitlines()
                      if ln.startswith("- ") and ln.endswith(data_br)]
        texto = montar_resumen(self.nome, f"{self.hoje:%d/%m/%Y}", sum(s.get("minutos", 0) for s in sessoes),
                               self.correcoes, placar_dia, erros, ensino_dia, self.pide, n_corr)
        self.arq_resumen.write_text(texto, encoding="utf-8")
        return {"correcoes": n_corr, "minutos": minutos, "ensinou": len(ensino_dia),
                "repetidos": sum(1 for k, n in placar_dia.items() if n >= 2 and k not in OTRO_IDIOMA)}

    # ---- janela

    def janela(self):
        root = tk.Tk()
        preparar_janela(root, f"C2Pilot · clase con {self.nome}", 540, 940)
        trazer_para_frente(root)
        F, bg = FONTE, COR["fundo"]
        f_disse = tkfont.Font(family=F["corpo"][0], size=12, overstrike=1)
        f_riscado = tkfont.Font(family=F["corpo"][0], size=9, overstrike=1)

        topo, vivo = cabecalho(root, f"Clase · {self.nome}")
        Botao(topo, "Terminar", lambda: fechar()).pack(side="right")
        b_pausa = Botao(topo, "Pausar", lambda: alternar_pausa())
        b_pausa.pack(side="right", padx=(0, 8))
        status = tk.Label(root, text="iniciando", bg=bg, fg=COR["apagado"], font=F["mono"], anchor="w")
        status.pack(fill="x", padx=16, pady=(6, 0))

        corpo = tk.Frame(root, bg=bg)           # tudo menos a tela final
        corpo.pack(fill="both", expand=True)
        meio = tk.Frame(corpo, bg=bg)
        meio.pack(fill="x", padx=16)

        # Card principal: o que o aluno disse riscado, o certo grande, o porquê numa linha, a pronúncia.
        c_diga = cartao(meio, borda="borda_ciano", borda_hover="ciano")
        c_diga.pack(fill="x", pady=(10, 0))
        d = tk.Frame(c_diga, bg=c_diga.cget("bg"))
        d.pack(fill="x", padx=16, pady=14)
        rot_diga = eyebrow(d, "Corrección", COR["ciano"])
        dbg = d.cget("bg")
        linha_disse = tk.Frame(d, bg=dbg)
        tk.Label(linha_disse, text="DIJO", bg=dbg, fg=COR["apagado"], font=F["eyebrow"], width=12,
                 anchor="w").pack(side="left")
        l_disse = tk.Label(linha_disse, text="", bg=dbg, fg=COR["apagado"], font=f_disse, anchor="w",
                           justify="left", wraplength=360)
        l_disse.pack(side="left", fill="x")
        linha_certo = tk.Frame(d, bg=dbg)
        tk.Label(linha_certo, text="LO CORRECTO", bg=dbg, fg=COR["ciano"], font=F["eyebrow"],
                 anchor="w").pack(fill="x")
        l_certo = tk.Label(linha_certo, text=f"Esperando que {self.nome} hable.", bg=dbg, fg=COR["forte"],
                           font=F["certo"], anchor="w", justify="left", wraplength=470)
        l_certo.pack(fill="x", pady=(2, 0))
        l_porque = tk.Label(d, text="", bg=dbg, fg=COR["secundario"], font=F["corpo"], anchor="w",
                            justify="left", wraplength=470)
        l_pron = tk.Label(d, text="", bg=dbg, fg=COR["ciano"], font=F["mono"], anchor="w",
                          justify="left", wraplength=470)
        linha_disse.pack(fill="x", pady=(10, 0))
        linha_certo.pack(fill="x", pady=(8, 0))
        l_porque.pack(fill="x", pady=(6, 0))
        l_pron.pack(fill="x", pady=(4, 0))

        l_ultima = tk.Label(meio, text="", bg=bg, fg=COR["apagado"], font=F["pequeno"], anchor="w",
                            justify="left", wraplength=500)
        l_ultima.pack(fill="x", pady=(6, 0))

        # Resposta à pergunta digitada (só aparece quando tem).
        c_resp = cartao(meio)
        r = tk.Frame(c_resp, bg=c_resp.cget("bg"))
        r.pack(fill="x", padx=16, pady=12)
        rot_resp = eyebrow(r, "Respuesta", COR["ciano"])
        l_resp = tk.Label(r, text="", bg=r.cget("bg"), fg=COR["forte"], font=F["corpo"], anchor="w",
                          justify="left", wraplength=470)
        l_resp.pack(fill="x", pady=(6, 0))

        # Placar: erros repetidos nesta aula, com o total de todas as aulas.
        c_placar = cartao(meio)
        c_placar.pack(fill="x", pady=(10, 0))
        p = tk.Frame(c_placar, bg=c_placar.cget("bg"))
        p.pack(fill="x", padx=16, pady=12)
        eyebrow(p, "Errores que repite", COR["vermelho"], COR["secundario"])
        t_placar = tk.Text(p, bg=p.cget("bg"), fg=COR["corpo"], font=F["corpo"], relief="flat", height=3,
                           wrap="word", highlightthickness=0, bd=0, cursor="arrow")
        t_placar.pack(fill="x", pady=(6, 0))
        t_placar.tag_config("rep", foreground=COR["vermelho"])
        t_placar.tag_config("um", foreground=COR["apagado"])
        t_placar.tag_config("n", foreground=COR["secundario"], font=F["mono"])

        rot_h = tk.Frame(corpo, bg=bg)
        rot_h.pack(fill="x", padx=16, pady=(14, 6))
        eyebrow(rot_h, "Correcciones anteriores", cor=COR["apagado"])
        hist = tk.Text(corpo, bg=COR["solida"], fg=COR["corpo"], font=F["corpo"], wrap="word", relief="flat",
                       height=6, padx=10, pady=8, highlightthickness=1, highlightbackground=COR["borda"],
                       highlightcolor=COR["borda"], cursor="arrow")
        hist.pack(fill="x", padx=16)
        hist.tag_config("disse", foreground=COR["apagado"], font=f_riscado)
        hist.tag_config("certo", foreground=COR["forte"])
        hist.tag_config("hora", foreground=COR["apagado"], font=F["mono"])

        rodape = tk.Frame(corpo, bg=bg)
        rodape.pack(side="bottom", fill="x", padx=16, pady=(8, 14))
        entrada = campo_linha(rodape)
        entrada.pack(fill="x", ipady=7)
        tk.Label(rodape, text="Enter: pregunta lo que quieras (\"¿cómo se dice cílios?\")", bg=bg,
                 fg=COR["apagado"], font=F["pequeno"], anchor="w").pack(fill="x", pady=(4, 0))

        rot_t = tk.Frame(corpo, bg=bg)
        rot_t.pack(fill="x", padx=16, pady=(14, 6))
        eyebrow(rot_t, "Transcripción", cor=COR["apagado"])
        trans = tk.Text(corpo, bg=COR["solida"], fg=COR["corpo"], font=F["pequeno"], wrap="word", relief="flat",
                        height=5, padx=10, pady=8, highlightthickness=1, highlightbackground=COR["borda"],
                        highlightcolor=COR["borda"])
        trans.pack(fill="both", expand=True, padx=16)
        trans.tag_config(ALUMNO, foreground=COR["forte"])
        trans.tag_config(PROFE, foreground=COR["secundario"])
        trans.tag_config("parcial", foreground=COR["ciano"])
        parciais = {}

        def desenhar_parciais():
            faixa = trans.tag_ranges("parcial")
            if faixa:
                trans.delete(faixa[0], faixa[-1])
            for nome, txt in parciais.items():
                trans.insert("end", f"{nome}: {txt} …\n", "parcial")
            trans.see("end")

        est = {"atual": None, "desde": 0.0, "fila": [], "lat": 0.0, "pensando": 0, "respondendo": 0,
               "fechando": False, "salvo": False}

        def para_historico(c):
            hist.insert("1.0", "\n")
            hist.insert("1.0", c["correcto"], "certo")
            if c["dijo"]:
                hist.insert("1.0", "  →  ", "hora")
                hist.insert("1.0", c["dijo"], "disse")
            hist.insert("1.0", c["hora"][:5] + "  ", "hora")

        def acender():
            c_diga.config(highlightbackground=COR["ciano"], highlightcolor=COR["ciano"])
            root.after(1500, lambda: c_diga.config(highlightbackground=c_diga.cores[0],
                                                   highlightcolor=c_diga.cores[0]))

        def mostrar(c):
            if est["atual"]:
                para_historico(est["atual"])
            est["atual"], est["desde"] = c, time.time()
            erro = c["estado"].startswith("erro")
            pt = any(k in OTRO_IDIOMA for k in c["claves"])
            rot_diga.config(text="HABLÓ EN PORTUGUÉS" if pt else "CORRECCIÓN" if erro else "SE TRABÓ: PUEDE DECIR")
            l_disse.config(text=c["dijo"] if erro else "")
            if erro and c["dijo"]:
                linha_disse.pack(fill="x", pady=(10, 0), before=linha_certo)
            else:
                linha_disse.pack_forget()
            l_certo.config(text=c["correcto"])
            l_porque.config(text=c["porque"])
            l_pron.config(text=(f"pronunciación: {c['pronuncia']}" if c["pronuncia"] else ""))
            acender()

        def desenhar_placar():
            t_placar.config(state="normal")
            t_placar.delete("1.0", "end")
            with self.trava_placar:
                placar = dict(self.placar)
            # Português tem linha fixa, para não empurrar os erros de espanhol para fora.
            em_pt = sum(n for k, n in placar.items() if k in OTRO_IDIOMA)
            itens = sorted(((k, n) for k, n in placar.items() if k not in OTRO_IDIOMA),
                           key=lambda kv: -kv[1])[:5]
            if em_pt:
                itens.insert(0, ("en portugués", em_pt))
            if not itens:
                # Antes do primeiro erro: o que vigiar, das aulas anteriores.
                antigos = sorted(((k, v["total"]) for k, v in self.erros.items() if k not in OTRO_IDIOMA),
                                 key=lambda kv: -kv[1])[:3]
                if antigos:
                    t_placar.insert("end", "De clases anteriores:\n", "um")
                    for k, n in antigos:
                        t_placar.insert("end", "● ", "um")
                        t_placar.insert("end", k)
                        t_placar.insert("end", f"  ×{n}\n", "n")
                elif self.erros_ctx:
                    t_placar.insert("end", f"Vigilar: {self.erros_ctx}", "um")
                else:
                    t_placar.insert("end", "ninguno todavía", "um")
                linhas = int(t_placar.index("end-1c").split(".")[0])
                t_placar.config(height=min(4, max(1, linhas)), state="disabled")
                return
            t_placar.config(height=len(itens))
            for k, n in itens:
                total = n + (self.erros.get(k, {}).get("total", 0) if k != "en portugués" else
                             sum(v["total"] for kk, v in self.erros.items() if kk in OTRO_IDIOMA))
                t_placar.insert("end", "● ", "rep" if total >= 2 else "um")
                t_placar.insert("end", k)
                t_placar.insert("end", f"  ×{n} hoy" + (f" · {total} en total" if total > n else "") + "\n", "n")
            t_placar.config(state="disabled")

        def enviar(_=None):
            txt = entrada.get().strip()
            if txt:
                entrada.delete(0, "end")
                self.pedidos.put(txt)
                est["respondendo"] += 1
                rot_resp.config(text=f"PREGUNTA: {txt[:44]}".upper())
                l_resp.config(text="pensando...")
                if not c_resp.winfo_ismapped():
                    c_resp.pack(fill="x", pady=(10, 0), after=l_ultima)

        entrada.bind("<Return>", enviar)

        def alternar_pausa():
            if self.pausado.is_set():
                self.pausado.clear()
                b_pausa.estilo("Pausar", "secundario")
                vivo.itemconfig("p", fill=COR["sinal"], outline=COR["sinal"])
            else:
                self.pausado.set()
                b_pausa.estilo("Seguir", "atencao")
                vivo.itemconfig("p", fill=COR["ambar"], outline=COR["ambar"])

        def puxar():
            if est["fechando"]:
                return
            try:
                while True:
                    tipo, *dados = self.ui.get_nowait()
                    if tipo == "status":
                        est["status"] = dados[0]
                    elif tipo == "fala":
                        parciais.pop(dados[1], None)
                        faixa = trans.tag_ranges("parcial")
                        if faixa:
                            trans.delete(faixa[0], faixa[-1])
                        trans.insert("end", dados[0], dados[1])
                        desenhar_parciais()
                    elif tipo == "parcial":
                        if dados[1]:
                            parciais[dados[0]] = dados[1]
                        else:
                            parciais.pop(dados[0], None)
                        desenhar_parciais()
                    elif tipo == "pensando":
                        est["pensando"] += 1
                    elif tipo == "correcao":
                        c, est["lat"] = dados
                        est["pensando"] = max(0, est["pensando"] - 1)
                        est["fila"].append(c)
                        desenhar_placar()
                    elif tipo == "ok":
                        estado, est["lat"] = dados
                        est["pensando"] = max(0, est["pensando"] - 1)
                        hora = dt.datetime.now().strftime("%H:%M")
                        if estado.startswith("ok"):
                            l_ultima.config(text=f"{hora}  bien dicho", fg=COR["verde"])
                        else:
                            l_ultima.config(text=f"{hora}  {estado[:80]}", fg=COR["apagado"])
                    elif tipo == "ensinou":
                        l_ultima.config(text=f"Guardado lo que corregiste: {dados[0][:90]}", fg=COR["ciano"])
                    elif tipo == "resposta":
                        pergunta, resp = dados
                        est["respondendo"] = max(0, est["respondendo"] - 1)
                        rot_resp.config(text=f"PREGUNTA: {pergunta[:44]}".upper())
                        l_resp.config(text=resp)
                        if not c_resp.winfo_ismapped():
                            c_resp.pack(fill="x", pady=(10, 0), after=l_ultima)
            except queue.Empty:
                pass
            # Cada correção fica pelo menos --segurar s. Na espera, só a mais nova: as que ficaram para trás
            # vão direto para o histórico, senão o card mostra o que o aluno disse 15 s atrás.
            while len(est["fila"]) > 1:
                para_historico(est["fila"].pop(0))
            if est["fila"] and (est["atual"] is None or time.time() - est["desde"] >= self.args.segurar):
                mostrar(est["fila"].pop(0))
            minutos = int((time.time() - self.inicio) / 60)
            if self.pausado.is_set():
                st = "PAUSADO: no escucha ni corrige"
            else:
                st = f"{est.get('status', '')}  ·  {minutos} min  ·  {NOME_VARIANTE[self.variante]}"
                if est["lat"]:
                    st += f"  ·  demora {est['lat']:.0f}s"
                if est["pensando"]:
                    st += "  ·  corrigiendo..."
                if est["respondendo"]:
                    st += "  ·  respondiendo..."
            status.config(text=st)
            root.after(100, puxar)

        def tela_final(numeros):
            corpo.destroy()
            f = tk.Frame(root, bg=bg)
            f.pack(fill="both", expand=True, padx=16, pady=20)
            tk.Label(f, text="Clase guardada", bg=bg, fg=COR["forte"], font=F["titulo"], anchor="w").pack(fill="x")
            linhas = [f"{numeros['correcoes']} correcciones · {numeros['repetidos']} errores repetidos · "
                      f"{numeros['ensinou']} cosas que corregiste guardadas",
                      f"Todo quedó en la carpeta de {self.nome}, con un resumen de la clase."]
            tk.Label(f, text="\n".join(linhas), bg=bg, fg=COR["corpo"], font=F["corpo"], anchor="w",
                     justify="left", wraplength=480).pack(fill="x", pady=(10, 0))
            c = cartao(f, borda="borda_ciano")
            c.pack(fill="x", pady=(18, 0))
            dentro = tk.Frame(c, bg=c.cget("bg"))
            dentro.pack(fill="x", padx=16, pady=14)
            eyebrow(dentro, "Para la tarea de casa", COR["ciano"])
            tk.Label(dentro, text=self.pide, bg=dentro.cget("bg"), fg=COR["forte"], font=F["certo"], anchor="w",
                     justify="left", wraplength=460).pack(fill="x", pady=(8, 0))
            Botao(f, "Cerrar", root.destroy, tipo="primario").pack(fill="x", pady=(18, 0))
            status.config(text="clase terminada")
            if self.args.fechar_em:
                root.after(6000, root.destroy)

        def fechar():
            if est["salvo"]:
                root.destroy()
                return
            if est["fechando"]:
                return                          # ainda salvando: o segundo clique não pode perder a aula
            est["fechando"] = True
            self.parar.set()
            status.config(text="guardando la clase...")
            limite = time.time() + 25

            def esperar():
                # Correções que já estavam com o Claude entram no arquivo.
                if self.em_curso > 0 and time.time() < limite:
                    root.after(300, esperar)
                    return
                try:
                    numeros = self.salvar()
                except Exception as e:  # noqa: BLE001 - salvar o que der
                    print(f"no se guardó todo: {e}")
                    numeros = {"correcoes": len(self.correcoes), "repetidos": 0, "ensinou": len(self.ensinou),
                               "minutos": 0}
                est["salvo"] = True
                print(f"Clase guardada en alumnos/{self.slug}/aulas/{self.hoje:%Y-%m-%d}/")
                print(self.pide)
                tela_final(numeros)

            esperar()

        desenhar_placar()
        root.protocol("WM_DELETE_WINDOW", fechar)
        root.after(200, puxar)
        if self.args.fechar_em:
            root.after(int(self.args.fechar_em * 1000), fechar)
        root.mainloop()

    def rodar(self):
        threads = [(self.ciclo_respostas, ())] + [(self.ciclo_correcoes, ())] * max(1, self.args.paralelo)
        if self.args.simular:
            threads.append((self.simular, (Path(self.args.simular),)))
        else:
            import pyaudiowpatch as pyaudio
            pa = pyaudio.PyAudio()
            # Escuta todas as saídas de som: o Meet pode tocar num fone que não é o padrão do Windows.
            loops = list(pa.get_loopback_device_info_generator())
            mic = pa.get_default_input_device_info()
            print(f"{ALUMNO:10} = " + " | ".join(d["name"] for d in loops))
            print(f"{PROFE:10} = {mic['name']}")
            self.ui.put(("status", f"audífono: {len(loops)} salida(s) · mic: {mic['name'][:30]}"))
            falas = queue.Queue()
            pares = [(d, Canal(ALUMNO, falas, PAUSA_ALUMNO)) for d in loops] + [(mic, Canal(PROFE, falas))]
            canais = [c for _, c in pares]
            for disp, canal in pares:
                threading.Thread(target=ouvir, args=(pa, disp, canal, self.parar), daemon=True).start()

            def vigiar():
                while not self.parar.is_set():
                    for c in list(canais):
                        c.conferir_parado()
                    time.sleep(0.25)

            def fones_novos():
                # Fone ligado depois de abrir (ex.: Bluetooth no meio da aula) também vira "Alumno".
                abertos = {d["name"] for d in loops}
                instancias = []
                while not self.parar.wait(4):
                    try:
                        pa2 = pyaudio.PyAudio()
                        novos = [d for d in pa2.get_loopback_device_info_generator() if d["name"] not in abertos]
                    except Exception:  # noqa: BLE001
                        continue
                    if not novos:
                        pa2.terminate()
                        continue
                    instancias.append(pa2)
                    for d in novos:
                        abertos.add(d["name"])
                        canal = Canal(ALUMNO, falas, PAUSA_ALUMNO)
                        canais.append(canal)
                        threading.Thread(target=ouvir, args=(pa2, d, canal, self.parar), daemon=True).start()
                        self.ui.put(("status", f"audífono nuevo: {d['name'][:40]}"))

            threads += [(vigiar, ()), (fones_novos, ()), (self.transcrever, (falas,)), (self.ao_vivo, (canais,))]
        print(f"Carpeta  = alumnos/{self.slug}/aulas/{self.hoje:%Y-%m-%d}/")
        for alvo, a in threads:
            threading.Thread(target=alvo, args=a, daemon=True).start()
        self.janela()
        # Sai direto: fechar o PyAudio e o CUDA com as threads ainda lendo derruba o Python.
        sys.stdout.flush()
        os._exit(0)


# --------------------------------------------------------------------------- escolher o aluno

def escolher_aluno() -> str:
    alunos = listar_alunos()
    root = tk.Tk()
    preparar_janela(root, "C2Pilot · elige el alumno", 460, 520, 60, 40)
    trazer_para_frente(root)
    bg = COR["fundo"]
    cabecalho(root, "Nueva clase")
    escolha = {}
    tk.Label(root, text="¿Con quién es la clase?" if alunos else
             "Todavía no hay alumnos. Pide en el Claude: novo aluno", bg=bg, fg=COR["forte"],
             font=FONTE["corpo_forte"], anchor="w", wraplength=420, justify="left").pack(fill="x", padx=16,
                                                                                         pady=(16, 8))
    rodape = tk.Frame(root, bg=bg)
    rodape.pack(side="bottom", fill="x", padx=16, pady=16)
    if not alunos:
        Botao(rodape, "Cerrar", root.destroy).pack(fill="x")
        root.mainloop()
        return ""
    lista = tk.Listbox(root, bg=COR["solida"], fg=COR["forte"], font=FONTE["corpo"], relief="flat",
                       highlightthickness=1, highlightbackground=COR["borda_controle"], highlightcolor=COR["ciano"],
                       selectbackground=COR["borda_ciano"], selectforeground=COR["forte"], activestyle="none",
                       exportselection=False)
    for slug in alunos:
        d = dados_aluno(slug)
        lista.insert("end", "  " + d["nome"] + (f"   ·   {d['nivel']}" if d["nivel"] else ""))
    lista.pack(fill="both", expand=True, padx=16)
    lista.selection_set(0)
    lista.focus_set()

    def empezar(_=None):
        sel = lista.curselection()
        if sel:
            escolha["slug"] = alunos[sel[0]]
            root.destroy()

    lista.bind("<Double-Button-1>", empezar)
    lista.bind("<Return>", empezar)
    Botao(rodape, "Empezar la clase", empezar, tipo="primario").pack(fill="x")
    root.mainloop()
    return escolha.get("slug", "")


def main():
    p = argparse.ArgumentParser(description="C2Pilot da aula: corrige ao vivo o espanhol do aluno")
    p.add_argument("--aluno", help="pasta do aluno em alunos/ (ex.: ana-souza); sem isso, abre a lista")
    p.add_argument("--variante", choices=list(VARIANTES), help="força a variante (padrão: a do contexto.md)")
    p.add_argument("--modelo", default="sonnet", help="modelo do Claude (sonnet, opus, haiku)")
    p.add_argument("--esforco", default="low", help="esforço do modelo (low é mais rápido)")
    p.add_argument("--whisper", help="modelo de transcrição (padrão: large-v3-turbo na placa de vídeo, small sem ela)")
    p.add_argument("--vocab", default="", help="nomes e termos da aula para a transcrição acertar a grafia")
    p.add_argument("--intervalo", type=float, default=0, help="segundos mínimos entre correções")
    p.add_argument("--paralelo", type=int, default=2, help="correções ao mesmo tempo")
    p.add_argument("--segurar", type=float, default=5, help="segundos mínimos de cada correção no card")
    p.add_argument("--sem-ao-vivo", dest="ao_vivo", action="store_false",
                   help="desliga a transcrição ao vivo (se a placa de vídeo pesar)")
    p.add_argument("--simular", help="teste sem áudio: arquivo .txt com linhas 'P: ...' e 'A: ...'")
    p.add_argument("--simular-intervalo", type=float, default=4, help="segundos entre as falas simuladas")
    p.add_argument("--fechar-em", type=float, help="termina sozinho depois de N segundos (teste)")
    args = p.parse_args()
    if sys.platform != "win32" and not args.simular:
        sys.exit("El C2Pilot de la clase funciona solo en Windows por ahora.")
    if not achar_claude():
        sys.exit("No encontré el Claude Code en esta computadora. Instala la extensión del Claude Code en el "
                 "VS Code y entra con tu cuenta.")
    carregar_fontes()
    if not args.aluno:
        args.aluno = escolher_aluno()
        if not args.aluno:
            sys.exit(0)
    if not (ALUNOS / args.aluno).is_dir():
        sys.exit(f"No encontré al alumno '{args.aluno}' en la carpeta alumnos.")
    if args.simular and not Path(args.simular).exists():
        sys.exit("No encontré el archivo de la simulación.")
    Aula(args).rodar()


if __name__ == "__main__":
    main()
