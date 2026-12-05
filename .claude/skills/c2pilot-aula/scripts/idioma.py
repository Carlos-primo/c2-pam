"""Confere pelo texto o idioma de uma fala e filtra o que não precisa de correção.

Sem dependência nenhuma (nada de Whisper ou áudio), para dar para testar com transcrições salvas.
O Whisper erra o idioma em fala curta: marca como português muita fala em espanhol e, ao transcrever
em português, ainda troca palavras ("Inglés con" vira "Inglês com"). Aqui o texto decide.
"""

import re

_ES = set("""
el los las la lo le les es y con una un unos unas esto eso tú yo mi mis aquí ahora pero muy más qué cómo
sí si del al estoy tienes puedes quiero quieres quizás hablar hablamos tengo hice necesito verdad hay bueno
mejor cuando donde ejemplo error errores ayer mañana también entonces estaba hoy
""".split())

_PT = set("""
você vocês eu não sim ele ela uma um com o os as é e em na nas do da dos das mas mais isso isto aqui agora
tá tô né aí só também muito estou tenho fiz falar falando acho vou ver deixa cara nossa desculpa precisa sinto
ontem amanhã então estava hoje
""".split())

# "Sí", "ok", "m-hmm": resposta curta, sem o que corrigir. Não vale uma chamada ao Claude.
_CURTA = re.compile(r"(s[ií]|ok|okay|m+-?h+m+|aham|uh-?huh|ah|eh|um|hm+|mm+|no|claro|exacto|exactamente|perfecto|"
                    r"bien|bueno|ajá|aja|entiendo|entendí|gracias|vale|dale|listo|ya|jaja|jajaja)", re.I)


def _palavras(texto: str) -> list:
    # O hífen fica na palavra: "melhorá-la" é português, não um "la" solto.
    return re.findall(r"[a-zà-ÿñ]+(?:-[a-zà-ÿñ]+)*", texto.lower())


def pontos(texto: str) -> tuple:
    """(pontos de espanhol, pontos de português) do texto."""
    pal = _palavras(texto)
    es = sum(p in _ES for p in pal) + 2 * len(re.findall(r"[¿¡ñ]", texto))
    es += sum(p.endswith(("ción", "ciones")) for p in pal)
    pt = sum(p in _PT for p in pal) + sum(p.endswith(("ção", "ções", "ão", "ões")) for p in pal)
    pt += 2 * len(re.findall(r"[ãõç]|lh", texto.lower()))
    return es, pt


def parece_espanhol(texto: str) -> bool:
    """O Whisper disse português, mas o texto é espanhol (ou portunhol): vale retranscrever em espanhol."""
    es, pt = pontos(texto)
    return es > pt


def parece_portugues(texto: str) -> bool:
    """Sem o Whisper (modo de teste): a fala está claramente em português."""
    es, pt = pontos(texto)
    return pt >= 2 and pt > es


def so_resposta_curta(texto: str) -> bool:
    """Fala que é só "sí", "ok", "m-hmm", sem frase nenhuma."""
    pal = re.findall(r"[\wÀ-ÿ-]+", texto)
    return bool(pal) and all(_CURTA.fullmatch(p) for p in pal)
