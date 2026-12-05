"""Monta o painel dos alunos: do que pede ação agora ao que está em dia, e os números do negócio.

Uso (da raiz do workspace):

  python .claude/skills/painel-alunos/scripts/montar.py                 monta o painel
  python .claude/skills/painel-alunos/scripts/montar.py --diagnostico   o que falta preencher (JSON), sem montar

Lê:
  alunos/*/contexto.md            nome, status, formato, nível, variante, objetivo, pacote, pagamento, combinados, histórico
  alunos/*/aulas/<AAAA-MM-DD>/    data da última aula
  alunos/*/exercicios/            se a tarefa da última aula já saiu (<AAAA-MM-DD>.md ou fala-<AAAA-MM-DD>/)
  cursos/*/contexto.md            nome, tipo, status, plataforma e a seção Datas
  local/painel/financeiro.json    valor mensal de cada aluno e vendas dos cursos no mês (fica só neste computador)
  local/painel/notas.json         alertas extras por aluno, opcional
  local/painel/config.json        dias sem aula para alertar, números da equipe no WhatsApp, agendamento
  local/whatsapp/                 conversas dos alunos (skill grupos-whatsapp), para ver quem espera resposta
  marca/design-system/tokens.css  cores e fontes
  marca/logos/logo.png            logo, opcional

Grava painel/index.html (autossuficiente, abre direto no navegador) e painel/status.json.
O visual é fixo e mora aqui: o que muda de uma rodada para outra é só o conteúdo.
"""
import argparse
import base64
import calendar
import datetime as dt
import html
import json
import re
import sqlite3
import sys
import unicodedata
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
RAIZ = SKILL.parents[2]
LOCAL = RAIZ / "local" / "painel"
WA_BANCO = RAIZ / "local" / "whatsapp" / "mensagens.sqlite3"
WA_GRUPOS = RAIZ / "local" / "whatsapp" / "grupos.json"

DIAS_SEM_AULA = 14      # aluno ativo sem aula registrada há mais que isso vira alerta (config.json: dias_sem_aula)
JANELA_TAREFA = 14      # aula sem tarefa mais antiga que isso deixa de cobrar
JANELA_WA = 30          # dias olhados no WhatsApp
ESPERA_ALERTA_H = 24    # aluno esperando resposta há mais que isso vira alerta
DIAS_AGENDA = 30        # agenda dos alunos: próximos N dias
DIAS_CURSOS = 60        # datas dos cursos: próximos N dias

DATA_RE = r"\d{4}-\d{2}-\d{2}|\d{1,2}/\d{1,2}(?:/\d{2,4})?"

# Mensagem do aluno que não pede resposta (agradecimento, ok, cumprimento), em português e espanhol.
ACK = {"ok", "okay", "oki", "blz", "beleza", "certo", "ta", "ta bom", "perfeito", "combinado", "obrigado", "obrigada",
       "obg", "brigado", "brigada", "muito obrigado", "muito obrigada", "valeu", "vlw", "show", "top", "otimo",
       "entendi", "entendido", "de nada", "bom dia", "boa tarde", "boa noite", "sim", "isso", "isso mesmo", "certinho",
       "ok obrigado", "ok obrigada", "obrigado prof", "obrigada prof", "obrigado professora", "obrigada professora",
       "gracias", "muchas gracias", "vale", "perfecto", "listo", "genial", "claro", "si", "hola", "buenos dias",
       "buenas tardes", "buenas noches", "de nada", "hasta luego", "chau", "chao"}


def e(t):
    return html.escape(str(t if t is not None else ""), quote=True)


def br(d, ano=False):
    if not d:
        return "?"
    d = dt.date.fromisoformat(str(d)[:10])
    return d.strftime("%d/%m/%Y" if ano else "%d/%m")


def reais(v):
    return "R$ " + f"{v:,.0f}".replace(",", ".")


def horas(h):
    if h is None:
        return "sem dados"
    if h < 1:
        return f"{max(1, round(h * 60))} min"
    if h < 48:
        return f"{h:.1f} h".replace(".", ",")
    return f"{h / 24:.1f} dias".replace(".", ",")


def quando(dias):
    if dias < 0:
        return f"há {-dias} dia" + ("" if dias == -1 else "s")
    if dias == 0:
        return "hoje"
    if dias == 1:
        return "amanhã"
    return f"em {dias} dias"


def ler_json(arq, padrao):
    try:
        return json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else padrao
    except (OSError, ValueError):
        return padrao


def norm(s):
    s = unicodedata.normalize("NFKD", s or "").encode("ascii", "ignore").decode().lower()
    return " ".join(re.sub(r"[^a-z0-9 ]+", " ", s).split())


def numero_valor(v):
    try:
        return float(v or 0)
    except (TypeError, ValueError):
        return 0.0


def data_livre(txt, hoje):
    """'30/10', '30/10/2026' ou '2026-10-30' -> date. Sem ano: o 30/10 mais próximo (até 60 dias para trás)."""
    txt = (txt or "").strip()
    try:
        return dt.date.fromisoformat(txt[:10])
    except ValueError:
        pass
    m = re.match(r"(\d{1,2})/(\d{1,2})(?:/(\d{2,4}))?", txt)
    if not m:
        return None
    d, mes, ano = int(m.group(1)), int(m.group(2)), m.group(3)
    try:
        if ano:
            return dt.date(int(ano) + (2000 if len(ano) == 2 else 0), mes, d)
        cand = dt.date(hoje.year, mes, d)
        return cand if cand >= hoje - dt.timedelta(days=60) else dt.date(hoje.year + 1, mes, d)
    except ValueError:
        return None


def primeira_data(txt, hoje):
    m = re.search(DATA_RE, txt or "")
    return data_livre(m.group(0), hoje) if m else None


def campo(texto, nome):
    m = re.search(rf"^\*\*{re.escape(nome)}:\*\*[ \t]*(.*)$", texto, flags=re.M)
    v = (m.group(1).strip() if m else "")
    return "" if v.startswith(("[", "(")) else v


def secao(texto, titulo):
    m = re.search(rf"^## {re.escape(titulo)}\s*$(.*?)(?=^## |\Z)", texto, flags=re.M | re.S)
    return m.group(1).strip() if m else ""


def datas_em(pasta):
    """Datas AAAA-MM-DD no nome dos itens de uma pasta (aulas/2026-12-03/, exercicios/fala-2026-12-03/...)."""
    out = set()
    if pasta.is_dir():
        for p in pasta.iterdir():
            m = re.search(r"\d{4}-\d{2}-\d{2}", p.name)
            if m:
                try:
                    out.add(dt.date.fromisoformat(m.group(0)))
                except ValueError:
                    pass
    return out


def ler_combinados(texto, hoje):
    """Itens de '## Tarefas e combinados': '- [ ] O que fazer · Quem · até 30/10/2026'.
    Feito: '- [x] O que fazer · Quem · até 30/10/2026 · feito 29/10/2026'."""
    abertos, feitos = [], []
    for marca, txt in re.findall(r"^- \[( |x|X)\] (.+)$", secao(texto, "Tarefas e combinados"), flags=re.M):
        partes = [p.strip() for p in txt.split(" · ")]
        if not partes[0] or partes[0].startswith("("):
            continue
        c = {"texto": partes[0], "quem": "", "ate": None, "feito": None}
        for p in partes[1:]:
            low = p.lower()
            if low.startswith(("até ", "ate ")):
                c["ate"] = data_livre(p[4:], hoje)
            elif low.startswith("feito"):
                c["feito"] = data_livre(p[5:].strip(), hoje)
            elif p:
                c["quem"] = p
        (abertos if marca == " " else feitos).append(c)
    return abertos, feitos


def ler_historico(texto):
    """Linhas de '## Histórico': 'AAAA-MM-DD, o que aconteceu' (com ou sem '- '). Mais recente primeiro."""
    out = []
    for d, t in re.findall(r"^(?:- )?(\d{4}-\d{2}-\d{2})[\s,:·-]+(.+)$", secao(texto, "Histórico"), flags=re.M):
        try:
            out.append((dt.date.fromisoformat(d), t.strip()))
        except ValueError:
            pass
    return sorted(out, key=lambda x: x[0], reverse=True)


def ler_aluno(pasta, hoje):
    t = (pasta / "contexto.md").read_text(encoding="utf-8") if (pasta / "contexto.md").exists() else ""
    aulas = datas_em(pasta / "aulas")
    exerc = datas_em(pasta / "exercicios")
    ultima = max((d for d in aulas if d <= hoje), default=None)
    m = re.search(r"\d+", campo(t, "Aulas restantes no pacote"))
    abertos, feitos = ler_combinados(t, hoje)
    data_obj_txt = campo(t, "Prazo ou data importante")
    return {
        "slug": pasta.name,
        "nome": campo(t, "Como chamar") or campo(t, "Nome") or pasta.name.replace("-", " ").title(),
        "nome_completo": campo(t, "Nome"),
        "status": (campo(t, "Status") or "ativo").lower(),
        "desde": primeira_data(campo(t, "Desde"), hoje),
        "formato": campo(t, "Formato"),
        "variante": campo(t, "Variante do espanhol"),
        "nivel": campo(t, "Nível"),
        "horario": campo(t, "Dia e horário das aulas"),
        "tem_whatsapp": bool(campo(t, "WhatsApp")),
        "objetivo": campo(t, "Para que ele quer o espanhol"),
        "data_obj_txt": data_obj_txt,
        "data_obj": primeira_data(data_obj_txt, hoje),
        "pacote": campo(t, "Pacote"),
        "restantes": int(m.group(0)) if m else None,
        "vence": primeira_data(campo(t, "Vence em"), hoje),
        "pagamento": norm(campo(t, "Pagamento")),
        "combinados": abertos,
        "feitos": feitos,
        "historico": ler_historico(t),
        "ultima_aula": ultima,
        "tarefa_ok": ultima is None or any(d >= ultima for d in exerc),
        "n_aulas": len(aulas),
    }


def ler_curso(pasta, hoje):
    t = (pasta / "contexto.md").read_text(encoding="utf-8") if (pasta / "contexto.md").exists() else ""
    datas = []
    for linha in secao(t, "Datas").splitlines():
        linha = linha.strip().lstrip("-* ").strip()
        if not linha or linha.startswith("("):
            continue
        d = primeira_data(linha, hoje)
        if not d:
            continue
        txt = re.sub(DATA_RE, "", linha, count=1)
        txt = re.sub(r"\s+(em|no dia|dia)\s*$", "", txt.strip(" -:·,()")).strip(" -:·,()")
        datas.append((d, txt or "data marcada"))
    return {
        "slug": pasta.name,
        "nome": campo(t, "Nome") or pasta.name.replace("-", " ").title(),
        "tipo": campo(t, "Tipo"),
        "status": norm(campo(t, "Status")),
        "status_txt": campo(t, "Status"),
        "plataforma": campo(t, "Plataforma"),
        "datas": sorted(datas),
    }


def empresa():
    arq = RAIZ / "_contexto" / "empresa.md"
    t = arq.read_text(encoding="utf-8") if arq.exists() else ""
    return {"nome": campo(t, "Nome")}


def logo():
    arq = RAIZ / "marca" / "logos" / "logo.png"
    if not arq.exists():
        return ""
    return f'<img class="logo" src="data:image/png;base64,{base64.b64encode(arq.read_bytes()).decode()}" alt="">'


def pag_aberto(a):
    return a["pagamento"].startswith(("atras", "pend"))


def avulsa(a):
    return "avuls" in norm(a["pacote"])


# ---------------------------------------------------------------- WhatsApp

def eh_ack(tipo, texto):
    if tipo == "figurinha":
        return True
    if tipo != "texto":
        return False
    t = norm(texto)
    return not t or t in ACK or len(t) <= 2


def numero(jid):
    return (jid or "").split("@")[0].split(":")[0]


def whatsapp(cfg, agora):
    """Quem espera resposta e o tempo médio de resposta por aluno. None se o WhatsApp não está conectado aqui."""
    if not WA_BANCO.exists() or not WA_GRUPOS.exists():
        return None
    grupos = ler_json(WA_GRUPOS, {})
    equipe = {numero(str(n)) for n in cfg.get("numeros_equipe", [])}
    desde = int((agora - dt.timedelta(days=JANELA_WA)).timestamp())
    db = sqlite3.connect(f"file:{WA_BANCO.as_posix()}?mode=ro", uri=True)
    por = {}
    try:
        for jid, g in grupos.items():
            dono = g.get("aluno") or g.get("cliente")
            if not g.get("incluir") or not dono:
                continue
            d = por.setdefault(dono, {"tempos": [], "esperando_desde": None})
            espera = None
            rows = db.execute("SELECT remetente, de_mim, ts, tipo, texto FROM mensagens "
                              "WHERE chat=? AND ts>=? AND tipo!='reacao' ORDER BY ts", (jid, desde))
            for rem, mim, ts, tipo, txt in rows:
                if mim or numero(rem) in equipe:
                    if espera is not None:
                        d["tempos"].append((ts - espera) / 3600)
                        espera = None
                    continue
                if espera is None and not eh_ack(tipo, txt):
                    espera = ts
            if espera is not None:
                d["esperando_desde"] = min(espera, d["esperando_desde"] or espera)
    finally:
        db.close()
    for d in por.values():
        tempos = d.pop("tempos")
        d["respostas"] = len(tempos)
        d["media_h"] = sum(tempos) / len(tempos) if tempos else None
        d["esperando_h"] = (agora.timestamp() - d["esperando_desde"]) / 3600 if d["esperando_desde"] else None
    return por


# ---------------------------------------------------------------- diagnóstico

ROTULO_FALTA = {
    "setup": "Configurar o negócio (diga /setup)",
    "sem_alunos": "Cadastrar os alunos ativos (diga \"novo aluno\")",
    "pagamento": "Marcar como está o pagamento de cada aluno",
    "pacote": "Dizer qual é o pacote de cada aluno",
    "vencimento": "Dizer quando vence o pacote de cada aluno",
    "aulas_restantes": "Dizer quantas aulas restam no pacote de cada aluno",
    "valor_mensal": "Informar quanto cada aluno paga por mês",
    "sem_cursos": "Cadastrar os cursos que você vende",
    "whatsapp": "Conectar o WhatsApp para ver quem espera resposta",
    "vendas_curso": "Informar quanto os cursos venderam no mês",
}


def diagnostico(alunos, cursos, emp, fin, wa, hoje):
    """O que falta para o painel ficar completo, na ordem em que vale perguntar. Cada item traz a pergunta pronta."""
    faltas = []
    if not emp["nome"]:
        faltas.append({"tipo": "setup", "pergunta": "O seu negócio ainda não foi configurado aqui. Vamos rodar o /setup agora? Leva uns 10 minutos."})
    if not alunos:
        faltas.append({"tipo": "sem_alunos", "pergunta": "Ainda não tem nenhum aluno cadastrado. Me manda o nome e um resumo do primeiro aluno ativo que eu cadastro (dá pra mandar vários de uma vez)."})
    ativos = [a for a in alunos if not a["pausado"]]
    for a in ativos:
        if not a["pagamento"]:
            faltas.append({"tipo": "pagamento", "aluno": a["slug"], "campo": "Pagamento",
                           "pergunta": f"O pagamento de {a['nome']} está em dia, pendente ou atrasado?"})
    for a in ativos:
        if not a["pacote"]:
            faltas.append({"tipo": "pacote", "aluno": a["slug"], "campo": "Pacote",
                           "pergunta": f"Como é o pacote de {a['nome']}? (ex.: 8 aulas por mês, mensal, trimestral ou avulsa)"})
    for a in ativos:
        if a["pacote"] and not avulsa(a) and not a["vence"]:
            faltas.append({"tipo": "vencimento", "aluno": a["slug"], "campo": "Vence em",
                           "pergunta": f"Até quando vale o pacote de {a['nome']}? Só a data, ex.: 15/01/2027."})
    for a in ativos:
        if a["restantes"] is None and re.search(r"\d+\s*aula", norm(a["pacote"])):
            faltas.append({"tipo": "aulas_restantes", "aluno": a["slug"], "campo": "Aulas restantes no pacote",
                           "pergunta": f"Quantas aulas ainda restam no pacote de {a['nome']}? Só o número, ex.: 5."})
    for a in ativos:
        if a["slug"] not in fin:
            faltas.append({"tipo": "valor_mensal", "aluno": a["slug"],
                           "pergunta": f"Quanto {a['nome']} paga por mês pelas aulas? Só o número, ex.: 600. "
                                       f"Se o pacote não for mensal, diga o valor e o período (ex.: 1500 por trimestre). "
                                       f"Se não paga, responda \"não\"."})
    if not cursos:
        faltas.append({"tipo": "sem_cursos", "opcional": True,
                       "pergunta": "Quer ver os seus cursos no painel também? Me manda o nome de cada curso que você vende, onde ele está à venda (Hotmart, Kiwify...) e se está aberto, em lançamento ou fechado."})
    if wa is None and any(a["tem_whatsapp"] for a in alunos):
        faltas.append({"tipo": "whatsapp", "opcional": True,
                       "pergunta": "Quer ver no painel quais alunos estão esperando resposta no WhatsApp? Pra isso eu conecto o seu WhatsApp (só leitura, fica só neste computador). Leva 2 minutos com o celular na mão."})
    mes = hoje.strftime("%Y-%m")
    vendas = fin.get("cursos", {}) if isinstance(fin.get("cursos"), dict) else {}
    for c in cursos:
        v = vendas.get(c["slug"], {})
        if c["status"] in ("a venda", "em lancamento") and v.get("acompanhar") is not False and mes not in v:
            faltas.append({"tipo": "vendas_curso", "curso": c["slug"], "opcional": True,
                           "pergunta": f"Quanto o curso {c['nome']} vendeu neste mês até agora? Só o número, ex.: 3200. "
                                       f"Se não quiser acompanhar as vendas dele aqui, responda \"não\"."})
    return faltas


# ---------------------------------------------------------------- montagem

def nivel(score):
    if score >= 80:
        return "Urgente", "bad"
    if score >= 50:
        return "Atenção", "warn"
    if score >= 25:
        return "Acompanhar", "accent"
    return "Em dia", "good"


def prioridade(a, hoje, dias_sem_aula):
    motivos = []
    if a["pagamento"].startswith("atras"):
        motivos.append((90, "Pagamento atrasado"))
    elif a["pagamento"].startswith("pend"):
        motivos.append((55, "Pagamento pendente"))
    if a["alertas"]:
        motivos.append((55, a["alertas"][0]))
    esp = a["wa"]["esperando_h"] if a["wa"] else None
    if esp and esp >= ESPERA_ALERTA_H:
        motivos.append((70 if esp >= 72 else 55, f"Esperando resposta no WhatsApp há {horas(esp)}"))
    if a["pausado"]:
        return max(motivos) if motivos else (10, "Pausado")

    if a["ultima_aula"] and not a["tarefa_ok"]:
        dias = (hoje - a["ultima_aula"]).days
        if dias <= JANELA_TAREFA:
            motivos.append((80 if dias <= 3 else 60, f"Gerar a tarefa da aula de {br(a['ultima_aula'])}"))
    if a["vence"]:
        falta = (a["vence"] - hoje).days
        if falta < 0:
            motivos.append((85, f"Pacote venceu em {br(a['vence'])}: combinar a renovação"))
        elif falta <= 7:
            motivos.append((65 if falta <= 3 else 58, f"Pacote vence {quando(falta)} ({br(a['vence'])}): combinar a renovação"))
        elif falta <= 14:
            motivos.append((35, f"Pacote vence em {br(a['vence'])}"))
    if a["restantes"] is not None:
        if a["restantes"] <= 0:
            motivos.append((75, "Pacote sem aulas restantes: combinar a renovação"))
        elif a["restantes"] <= 2:
            n = a["restantes"]
            motivos.append((50, f"Resta{'m' if n > 1 else ''} {n} aula{'s' if n > 1 else ''} no pacote"))
    for c in a["combinados"]:
        if c["ate"] and c["ate"] < hoje:
            motivos.append((70, f"Combinado atrasado desde {br(c['ate'])}: {c['texto']}"))
        elif c["ate"] and (c["ate"] - hoje).days <= 2:
            motivos.append((52, f"Combinado para {quando((c['ate'] - hoje).days)}: {c['texto']}"))
    if a["data_obj"]:
        falta = (a["data_obj"] - hoje).days
        if 0 <= falta <= 30:
            txt = a["data_obj_txt"] if len(a["data_obj_txt"]) <= 70 else a["data_obj_txt"][:67] + "..."
            motivos.append((55 if falta <= 14 else 35, f"Data importante {quando(falta)}: {txt}"))
    if a["ultima_aula"] and (hoje - a["ultima_aula"]).days > dias_sem_aula:
        motivos.append((40, f"Sem aula registrada há {(hoje - a['ultima_aula']).days} dias"))
    return max(motivos) if motivos else (0, "Em dia")


def proxima_data(a):
    ds = [d for d in (a["vence"], a["data_obj"]) if d] + [c["ate"] for c in a["combinados"] if c["ate"]]
    return min(ds).isoformat() if ds else "9999"


def coletar(hoje, agora):
    notas = ler_json(LOCAL / "notas.json", {})
    fin = ler_json(LOCAL / "financeiro.json", {})
    cfg = ler_json(LOCAL / "config.json", {})
    dias_sem_aula = int(cfg.get("dias_sem_aula") or DIAS_SEM_AULA)
    emp = empresa()
    try:
        wa = whatsapp(cfg, agora)
    except sqlite3.Error:
        wa = None

    alunos = []
    pasta_alunos = RAIZ / "alunos"
    for pasta in sorted(pasta_alunos.iterdir()) if pasta_alunos.is_dir() else []:
        if not pasta.is_dir() or pasta.name.startswith(("_", ".")):
            continue
        a = ler_aluno(pasta, hoje)
        if a["status"].startswith("encerr"):
            continue
        a["pausado"] = a["status"].startswith("paus")
        a["alertas"] = notas.get(a["slug"], {}).get("alertas", [])
        a["mensal"] = numero_valor((fin.get(a["slug"]) or {}).get("mensal")) if a["slug"] != "cursos" else 0.0
        a["wa"] = (wa or {}).get(a["slug"])
        a["score"], a["motivo"] = prioridade(a, hoje, dias_sem_aula)
        alunos.append(a)
    alunos.sort(key=lambda a: (a["pausado"] and a["score"] < 50, -a["score"], proxima_data(a), a["nome"]))

    cursos = []
    pasta_cursos = RAIZ / "cursos"
    for pasta in sorted(pasta_cursos.iterdir()) if pasta_cursos.is_dir() else []:
        if pasta.is_dir() and not pasta.name.startswith(("_", ".")):
            cursos.append(ler_curso(pasta, hoje))
    return alunos, cursos, emp, cfg, fin, wa


def agenda_alunos(alunos, hoje):
    """Datas dos alunos ativos nos próximos DIAS_AGENDA dias, e o que já venceu sem ser resolvido."""
    itens = []
    limite = hoje + dt.timedelta(days=DIAS_AGENDA)
    for a in alunos:
        if a["pausado"]:
            continue
        if a["vence"] and a["vence"] <= limite:
            itens.append((a["vence"], a["nome"], f"Vence o pacote ({a['pacote'] or 'sem pacote informado'})"))
        if a["data_obj"] and hoje <= a["data_obj"] <= limite:
            itens.append((a["data_obj"], a["nome"], f"Data importante: {a['data_obj_txt']}"))
        for c in a["combinados"]:
            if c["ate"] and c["ate"] <= limite:
                quem = f" ({c['quem']})" if c["quem"] else ""
                itens.append((c["ate"], a["nome"], f"Combinado: {c['texto']}{quem}"))
    return sorted(itens, key=lambda x: (x[0], x[1]))


def eventos_cursos(cursos, hoje, dias):
    itens = []
    for c in cursos:
        if c["status"].startswith("fechado"):
            continue
        for d, txt in c["datas"]:
            if hoje <= d <= hoje + dt.timedelta(days=dias):
                itens.append((d, c["nome"], txt))
    return sorted(itens)


def indicadores(alunos, cursos, fin, wa, hoje):
    mes = hoje.strftime("%Y-%m")
    fim_mes = hoje.replace(day=calendar.monthrange(hoje.year, hoje.month)[1])
    ativos = [a for a in alunos if not a["pausado"]]
    renovados = [a for a in alunos if any(d.strftime("%Y-%m") == mes and "renov" in norm(t) for d, t in a["historico"])]
    a_renovar = [a for a in ativos if a not in renovados and (
        (a["vence"] and a["vence"] <= fim_mes) or (a["restantes"] is not None and a["restantes"] <= 0))]
    tarefas = [a for a in ativos if a["ultima_aula"] and not a["tarefa_ok"]
               and (hoje - a["ultima_aula"]).days <= JANELA_TAREFA]
    vencendo = [a for a in ativos if (a["vence"] and a["vence"] <= hoje + dt.timedelta(days=7))
                or (a["restantes"] is not None and a["restantes"] <= 0)]
    comb_atras = [(a, c) for a in ativos for c in a["combinados"] if c["ate"] and c["ate"] < hoje]
    vendas = fin.get("cursos", {}) if isinstance(fin.get("cursos"), dict) else {}
    vendas_mes = {c["slug"]: numero_valor(vendas.get(c["slug"], {}).get(mes)) for c in cursos
                  if mes in vendas.get(c["slug"], {})}
    com_valor = [a for a in ativos if a["mensal"] > 0]
    receita = sum(a["mensal"] for a in ativos)

    formatos = {}
    for a in ativos:
        f = formatos.setdefault(a["formato"] or "Sem formato informado",
                                {"alunos": 0, "restantes": None, "em_aberto": 0, "mensal": 0.0})
        f["alunos"] += 1
        if a["restantes"] is not None:
            f["restantes"] = (f["restantes"] or 0) + a["restantes"]
        f["em_aberto"] += pag_aberto(a)
        f["mensal"] += a["mensal"]

    return {
        "ativos": len(ativos),
        "pausados": len(alunos) - len(ativos),
        "novos_mes": sum(1 for a in alunos if a["desde"] and a["desde"].strftime("%Y-%m") == mes),
        "renovados_mes": len(renovados),
        "a_renovar_mes": len(a_renovar),
        "fim_mes": fim_mes,
        "tarefas_a_gerar": len(tarefas),
        "pagamentos_atrasados": sum(1 for a in alunos if a["pagamento"].startswith("atras")),
        "pagamentos_pendentes": sum(1 for a in alunos if a["pagamento"].startswith("pend")),
        "pacotes_vencendo": len(vencendo),
        "combinados_abertos": sum(len(a["combinados"]) for a in ativos),
        "combinados_atrasados": len(comb_atras),
        "receita_aulas": receita,
        "alunos_com_valor": len(com_valor),
        "alunos_sem_valor": sum(1 for a in ativos if a["slug"] not in fin),
        "media_por_aluno": receita / len(com_valor) if com_valor else None,
        "cursos_venda": sum(1 for c in cursos if c["status"] == "a venda"),
        "cursos_lancamento": sum(1 for c in cursos if c["status"] == "em lancamento"),
        "cursos_criacao": sum(1 for c in cursos if c["status"] == "em criacao"),
        "vendas_cursos_mes": sum(vendas_mes.values()) if vendas_mes else None,
        "wa": wa is not None,
        "esperando_resposta": sum(1 for a in alunos if a["wa"] and (a["wa"]["esperando_h"] or 0) >= ESPERA_ALERTA_H),
        "_renovados": renovados,
        "_a_renovar": a_renovar,
        "_vendas_mes": vendas_mes,
        "_formatos": dict(sorted(formatos.items(), key=lambda kv: (-kv[1]["alunos"], kv[0]))),
    }


def acoes(alunos, cursos, faltas, hoje):
    """Até 3 coisas para fazer agora: o urgente (alunos e datas de curso), depois o que falta preencher, depois o resto."""
    cand = [(a["score"], f'{a["nome"]}: {a["motivo"]}') for a in alunos if a["score"] >= 50]
    for d, nome, txt in eventos_cursos(cursos, hoje, 7):
        falta = (d - hoje).days
        cand.append((75 if falta <= 2 else 58, f"{nome}: {txt} {quando(falta)} ({br(d)})"))
    cand.sort(key=lambda x: -x[0])
    lista = [t for _, t in cand][:3]
    for tipo in dict.fromkeys(f["tipo"] for f in faltas if not f.get("opcional")):
        if len(lista) >= 2:
            break
        lista.append(ROTULO_FALTA[tipo])
    lista += [f'{a["nome"]}: {a["motivo"]}' for a in alunos if 25 <= a["score"] < 50][:max(0, 3 - len(lista))]
    return lista or ["Nada urgente. Bom momento para preparar a próxima aula ou um conteúdo para os cursos."]


def montar(so_diagnostico=False):
    agora = dt.datetime.now()
    hoje = agora.date()
    alunos, cursos, emp, cfg, fin, wa = coletar(hoje, agora)
    faltas = diagnostico(alunos, cursos, emp, fin, wa, hoje)
    if so_diagnostico:
        print(json.dumps(faltas, ensure_ascii=False, indent=1))
        return
    k = indicadores(alunos, cursos, fin, wa, hoje)
    fazer = acoes(alunos, cursos, faltas, hoje)
    agenda = agenda_alunos(alunos, hoje)
    datas_cursos = eventos_cursos(cursos, hoje, DIAS_CURSOS)

    (RAIZ / "painel").mkdir(exist_ok=True)
    resumo = {
        "gerado_em": agora.isoformat(timespec="minutes"),
        "fazer_agora": fazer,
        "faltas": faltas,
        "indicadores": {n: v for n, v in k.items() if not n.startswith("_")},
        "alunos": [{"slug": a["slug"], "nome": a["nome"], "prioridade": nivel(a["score"])[0], "motivo": a["motivo"],
                    "ultima_aula": a["ultima_aula"], "tarefa_gerada": a["tarefa_ok"], "pausado": a["pausado"]}
                   for a in alunos],
        "agenda": [{"data": d, "aluno": n, "o_que": t} for d, n, t in agenda],
        "datas_cursos": [{"data": d, "curso": n, "o_que": t} for d, n, t in datas_cursos],
    }
    (RAIZ / "painel" / "status.json").write_text(json.dumps(resumo, ensure_ascii=False, indent=1, default=str), encoding="utf-8")
    (RAIZ / "painel" / "index.html").write_text(render(alunos, cursos, k, fazer, faltas, agenda, datas_cursos, emp, agora),
                                                encoding="utf-8")

    receita = reais(k["receita_aulas"]) + "/mês" if k["alunos_com_valor"] else "sem valores registrados"
    print(f"Painel: {RAIZ / 'painel' / 'index.html'}")
    def n(v, um, varios):
        return f"{v} {um if v == 1 else varios}"
    print(f"{n(k['ativos'], 'aluno ativo', 'alunos ativos')} · {n(k['tarefas_a_gerar'], 'tarefa a gerar', 'tarefas a gerar')} · "
          f"{n(k['pagamentos_atrasados'] + k['pagamentos_pendentes'], 'pagamento em aberto', 'pagamentos em aberto')} · "
          f"{n(k['pacotes_vencendo'], 'pacote vencendo', 'pacotes vencendo')} · "
          f"{n(k['renovados_mes'], 'renovação no mês', 'renovações no mês')} · receita das aulas {receita}")
    print("\nO QUE FAZER AGORA")
    for i, x in enumerate(fazer, 1):
        print(f"  {i}. {x}")
    print("\nFILA")
    for a in alunos[:5]:
        print(f"  {nivel(a['score'])[0]:<10} {a['nome']}: {a['motivo']}")
    if faltas:
        obrig = sum(1 for f in faltas if not f.get("opcional"))
        print(f"\nFALTA PREENCHER: {n(obrig, 'item', 'itens')} e {n(len(faltas) - obrig, 'opcional', 'opcionais')}. "
              "As perguntas saem com --diagnostico.")


# ---------------------------------------------------------------- HTML

TOM_PAGAMENTO = {"em dia": "good", "pendente": "warn", "atrasado": "bad"}


def pill_data(d, hoje, prefixo=""):
    falta = (d - hoje).days
    tom = "bad" if falta < 0 else "warn" if falta <= 7 else "muted"
    return f'<span class="pill {tom}">{e(prefixo)}{br(d)}</span>'


def card(a, hoje):
    rot, tom = nivel(a["score"])
    if a["pausado"] and a["score"] < 50:
        rot, tom = "Pausado", "muted"
    linhas = []
    if a["horario"]:
        linhas.append(f'<div class="row"><span class="k">Aulas</span><span class="v">{e(a["horario"])}</span></div>')
    if a["ultima_aula"]:
        tarefa = ('<span class="pill good">tarefa feita</span>' if a["tarefa_ok"]
                  else '<span class="pill bad">sem tarefa</span>')
        dias = (hoje - a["ultima_aula"]).days
        linhas.append(f'<div class="row"><span class="k">Última aula</span><span class="v"><b>{br(a["ultima_aula"])}</b> · '
                      f'{quando(-dias) if dias else "hoje"} {tarefa}</span></div>')
    pac = []
    if a["pacote"]:
        pac.append(e(a["pacote"]))
    if a["restantes"] is not None:
        pac.append(f'{a["restantes"]} aula{"s" if a["restantes"] != 1 else ""} restante{"s" if a["restantes"] != 1 else ""}')
    if pac or a["vence"]:
        venc = pill_data(a["vence"], hoje, "vence ") if a["vence"] else ""
        linhas.append(f'<div class="row"><span class="k">Pacote</span><span class="v">{" · ".join(pac)}{venc}</span></div>')
    if a["pagamento"]:
        p = a["pagamento"]
        linhas.append(f'<div class="row"><span class="k">Pagamento</span><span class="v">'
                      f'<span class="pill first {TOM_PAGAMENTO.get(p, "muted")}">{e(p)}</span></span></div>')
    if a["objetivo"] or a["data_obj_txt"]:
        obj = e(a["objetivo"])
        if a["data_obj"] and a["data_obj"] >= hoje:
            obj += f' {pill_data(a["data_obj"], hoje)}'
        elif a["data_obj_txt"]:
            obj += f' <span class="muted">· {e(a["data_obj_txt"])}</span>'
        linhas.append(f'<div class="row"><span class="k">Objetivo</span><span class="v">{obj}</span></div>')
    for c in a["combinados"][:3]:
        quem = f' · {e(c["quem"])}' if c["quem"] else ""
        data = pill_data(c["ate"], hoje, "até ") if c["ate"] else ""
        linhas.append(f'<div class="row"><span class="k">Combinado</span><span class="v">{e(c["texto"])}{quem}{data}</span></div>')
    if len(a["combinados"]) > 3:
        linhas.append(f'<div class="row"><span class="k">Combinados</span><span class="v">mais {len(a["combinados"]) - 3} em aberto</span></div>')
    if a["wa"]:
        w = a["wa"]
        esp = w["esperando_h"] or 0
        partes = []
        if esp >= 1:
            partes.append(f"esperando resposta há {horas(esp)}")
        if w["media_h"] is not None:
            partes.append(f'resposta média {horas(w["media_h"])}')
        if partes:
            cor = "bad-t" if esp >= 72 else "warn-t" if esp >= ESPERA_ALERTA_H else ""
            linhas.append(f'<div class="row"><span class="k">WhatsApp</span><span class="v {cor}">{e(" · ".join(partes))}</span></div>')
    for al in a["alertas"]:
        linhas.append(f'<div class="row"><span class="k">Alerta</span><span class="v">{e(al)}</span></div>')
    if a["historico"]:
        d, t = a["historico"][0]
        linhas.append(f'<div class="row"><span class="k">Último registro</span><span class="v">{br(d)} · {e(t)}</span></div>')
    sub = " · ".join(x for x in (a["nivel"], a["variante"], a["formato"]) if x)
    busca = " ".join([a["nome"], a["nome_completo"], a["nivel"], a["variante"], a["formato"]]).lower()
    return f'''
    <article class="card t-{tom}" data-grupo="{e(a["formato"] or "Sem formato informado")}" data-busca="{e(busca)}">
      <header>
        <div><h3>{e(a["nome"])}</h3><p class="sub">{e(sub)}</p></div>
        <span class="badge {tom}">{rot}</span>
      </header>
      <p class="motivo">{e(a["motivo"])}</p>
      <div class="rows">{"".join(linhas) or '<p class="muted" style="margin:0;font-size:13.5px">Nada registrado ainda.</p>'}</div>
    </article>'''


def kpi(valor, rotulo, nota="", tom=""):
    nota = f"<small>{e(nota)}</small>" if nota else ""
    return f'<div class="kpi {tom}"><b>{e(valor)}</b><span>{e(rotulo)}</span>{nota}</div>'


def aba_gestao(alunos, cursos, k, datas_cursos, hoje):
    s = lambda n: "" if n == 1 else "s"
    media = f' · média {reais(k["media_por_aluno"])}' if k["media_por_aluno"] else ""
    receita_nota = (f'{k["alunos_com_valor"]} aluno{s(k["alunos_com_valor"])} com valor{media}'
                    + (f' · {k["alunos_sem_valor"]} sem valor registrado' if k["alunos_sem_valor"] else ""))
    vendas = reais(k["vendas_cursos_mes"]) if k["vendas_cursos_mes"] is not None else "-"
    vendas_nota = ("registradas neste computador" if k["vendas_cursos_mes"] is not None
                   else "diga quanto os cursos venderam e o painel soma")
    atras, pend = k["pagamentos_atrasados"], k["pagamentos_pendentes"]
    cards = "".join([
        kpi(k["ativos"], "Alunos ativos", f'{k["pausados"]} pausado{s(k["pausados"])} · {k["novos_mes"]} novo{s(k["novos_mes"])} no mês'),
        kpi(k["renovados_mes"], "Renovações do mês", f'{k["a_renovar_mes"]} pacote{s(k["a_renovar_mes"])} para renovar até {br(k["fim_mes"])}',
            "warn" if k["a_renovar_mes"] else ""),
        kpi(reais(k["receita_aulas"]) if k["alunos_com_valor"] else "-", "Receita das aulas / mês", receita_nota),
        kpi(atras + pend, "Pagamentos em aberto", f'{atras} atrasado{s(atras)} · {pend} pendente{s(pend)}',
            "bad" if atras else "warn" if pend else ""),
        kpi(k["cursos_venda"] + k["cursos_lancamento"], "Cursos à venda",
            f'{k["cursos_lancamento"]} em lançamento · {k["cursos_criacao"]} em criação'),
        kpi(vendas, "Vendas dos cursos no mês", vendas_nota),
    ])

    def item(a, texto):
        return f'<li><span class="nome">{e(a["nome"])}</span>: {texto}</li>'

    blocos = [
        ("Pagamentos em aberto", "".join(item(a, e(a["pagamento"])) for a in alunos if pag_aberto(a))),
        ("Pacotes para renovar no mês", "".join(
            item(a, f'vence {br(a["vence"])}' if a["vence"] else "sem aulas restantes") for a in k["_a_renovar"])),
        ("Renovados no mês", "".join(item(a, e(next(t for d, t in a["historico"] if "renov" in norm(t))))
                                     for a in k["_renovados"])),
        (f"Datas dos cursos (próximos {DIAS_CURSOS} dias)", "".join(
            f'<li><b>{br(d)}</b> · {e(n)}: {e(t)}</li>' for d, n, t in datas_cursos)),
    ]
    caixas = "".join(f'<div class="box"><h3>{t}</h3><ul>{lis}</ul></div>' for t, lis in blocos if lis)

    linhas = []
    maior = max([f["alunos"] for f in k["_formatos"].values()] + [1])
    for nome, f in k["_formatos"].items():
        aberto = f' <span class="pill bad">{f["em_aberto"]}</span>' if f["em_aberto"] else "0"
        linhas.append(
            f'<tr><td><span class="nome">{e(nome)}</span><div class="bar"><i style="width:{round(100 * f["alunos"] / maior)}%"></i></div></td>'
            f'<td class="num">{f["alunos"]}</td><td class="num">{"-" if f["restantes"] is None else f["restantes"]}</td><td class="num">{aberto}</td>'
            f'<td class="num">{reais(f["mensal"]) if f["mensal"] else "-"}</td></tr>')
    formatos = "".join(linhas) or '<tr><td colspan="5" class="muted">Nenhum aluno ativo.</td></tr>'

    linhas = []
    for c in cursos:
        prox = next((d for d, _ in c["datas"] if d >= hoje), None)
        prox_txt = next((t for d, t in c["datas"] if d >= hoje), "")
        venda = k["_vendas_mes"].get(c["slug"])
        linhas.append(
            f'<tr><td><span class="nome">{e(c["nome"])}</span></td><td>{e(c["tipo"]) or "-"}</td>'
            f'<td>{e(c["status_txt"]) or "-"}</td><td>{e(c["plataforma"]) or "-"}</td>'
            f'<td>{f"<b>{br(prox)}</b> · {e(prox_txt)}" if prox else "-"}</td>'
            f'<td class="num">{reais(venda) if venda is not None else "-"}</td></tr>')
    tab_cursos = "".join(linhas) or '<tr><td colspan="6" class="muted">Nenhum curso cadastrado em cursos/.</td></tr>'

    return f'''
  <section class="kpis six">{cards}</section>
  {f'<div class="boxes">{caixas}</div>' if caixas else ""}
  <h2>Alunos por formato</h2>
  <div class="tablewrap"><table>
    <thead><tr><th>Formato</th><th>Alunos ativos</th><th>Aulas restantes</th><th>Pagamento em aberto</th><th>Receita / mês</th></tr></thead>
    <tbody>{formatos}</tbody>
  </table></div>
  <h2>Cursos e produtos</h2>
  <div class="tablewrap"><table>
    <thead><tr><th>Produto</th><th>Tipo</th><th>Status</th><th>Plataforma</th><th>Próxima data</th><th>Vendas no mês</th></tr></thead>
    <tbody>{tab_cursos}</tbody>
  </table></div>'''


def render(alunos, cursos, k, fazer, faltas, agenda, datas_cursos, emp, agora):
    hoje = agora.date()
    tokens_arq = RAIZ / "marca" / "design-system" / "tokens.css"
    tokens = tokens_arq.read_text(encoding="utf-8") if tokens_arq.exists() else ""
    grupos = sorted({a["formato"] or "Sem formato informado" for a in alunos})
    filtros = "".join(f'<button class="chip" data-f="{e(g)}">{e(g)}</button>' for g in grupos) if len(grupos) > 1 else ""
    linhas_agenda = []
    for d, nome, txt in agenda:
        falta = (d - hoje).days
        tom = "bad" if falta < 0 else "warn" if falta <= 7 else "muted"
        rot = "Venceu" if falta < 0 else quando(falta).capitalize()
        linhas_agenda.append(f'<tr><td class="num">{br(d)}</td><td>{e(nome)}</td><td>{e(txt)}</td>'
                             f'<td><span class="pill first {tom}">{rot}</span></td></tr>')
    tab_agenda = "".join(linhas_agenda) or f'<tr><td colspan="4" class="muted">Nada marcado nos próximos {DIAS_AGENDA} dias.</td></tr>'
    cards = "".join(card(a, hoje) for a in alunos) or '<p class="muted">Nenhum aluno cadastrado. Diga "novo aluno" pro Claude.</p>'
    negocio = emp["nome"] or "Painel"
    fazer_html = "".join(f"<li>{e(x)}</li>" for x in fazer)
    obrig = sum(1 for f in faltas if not f.get("opcional"))
    aviso = (f'<p class="falta">{"Falta 1 informação" if obrig == 1 else f"Faltam {obrig} informações"} para o painel ficar completo. Diga <b>"completa meu painel"</b> pro Claude, que ele pergunta uma por vez.</p>'
             if obrig else "")
    atras = k["pagamentos_atrasados"]
    em_aberto = atras + k["pagamentos_pendentes"]
    return f'''<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Painel dos alunos · {e(negocio)}</title>
<style>
{tokens}
</style>
<style>
*{{box-sizing:border-box}}
body{{margin:0;background:var(--ds-bg);color:var(--ds-text);font:15px/1.55 var(--d-sans);-webkit-font-smoothing:antialiased}}
.wrap{{max-width:1180px;margin:0 auto;padding:28px 16px 64px}}
.wrap>*{{min-width:0}}
.top{{display:flex;align-items:center;justify-content:space-between;gap:16px;flex-wrap:wrap;padding-bottom:20px;border-bottom:1px solid var(--ds-border)}}
.brand{{display:flex;align-items:center;gap:12px}}
.logo{{height:36px;width:auto}}
.brand small{{display:block;font:500 11px/1.4 var(--d-mono);letter-spacing:.12em;text-transform:uppercase;color:var(--ds-text-muted)}}
h1{{margin:0;font:700 26px/1.15 var(--d-title);color:var(--ds-text-strong);letter-spacing:-.01em}}
.data{{font:500 12px var(--d-mono);color:var(--ds-text-muted)}}
.agora{{margin:22px 0 0;background:var(--ds-surface);border:1px solid var(--ds-border);border-left:4px solid var(--ds-accent);border-radius:var(--ds-radius);padding:14px 18px;box-shadow:var(--ds-shadow)}}
.agora h2{{margin:0 0 6px;font:500 11px/1.4 var(--d-mono);letter-spacing:.1em;text-transform:uppercase;color:var(--ds-text-muted)}}
.agora ol{{margin:0;padding-left:20px;display:grid;gap:4px;color:var(--ds-text-strong);font-weight:500}}
.falta{{margin:10px 0 0;font-size:13.5px;color:var(--ds-warn)}}
.tabs{{display:flex;gap:4px;margin:24px 0 0;border-bottom:1px solid var(--ds-border)}}
.tab{{padding:10px 16px;border:0;border-bottom:2px solid transparent;background:none;color:var(--ds-text-muted);font:600 14px var(--d-sans);cursor:pointer;margin-bottom:-1px}}
.tab.on{{color:var(--ds-text-strong);border-bottom-color:var(--ds-accent)}}
.kpis{{display:grid;grid-template-columns:repeat(5,1fr);gap:12px;margin:22px 0}}
.kpis.six{{grid-template-columns:repeat(3,1fr)}}
.kpi{{background:var(--ds-surface);border:1px solid var(--ds-border);border-radius:var(--ds-radius);padding:14px 16px;box-shadow:var(--ds-shadow);min-width:0}}
.kpi b{{display:block;font:600 28px/1.1 var(--d-mono);color:var(--ds-text-strong);overflow-wrap:anywhere}}
.kpi span{{font:500 11px/1.3 var(--d-mono);letter-spacing:.08em;text-transform:uppercase;color:var(--ds-text-muted)}}
.kpi small{{display:block;margin-top:6px;font-size:12.5px;color:var(--ds-text-muted)}}
.kpi.bad b{{color:var(--ds-bad)}} .kpi.warn b{{color:var(--ds-warn)}}
.boxes{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(320px,100%),1fr));gap:12px;margin-bottom:8px}}
.box{{background:var(--ds-surface);border:1px solid var(--ds-border);border-radius:var(--ds-radius);padding:14px 18px;box-shadow:var(--ds-shadow)}}
.box h3{{margin:0 0 8px;font:600 15px var(--d-sans);color:var(--ds-text-strong)}}
.box ul{{margin:0;padding-left:18px;display:grid;gap:4px;font-size:14px}}
.tools{{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin-bottom:16px}}
.tools input{{flex:1 1 220px;min-width:0;padding:9px 12px;border-radius:999px;border:1px solid var(--ds-border);background:var(--ds-surface);color:var(--ds-text);font:inherit}}
.chip{{padding:7px 12px;border-radius:999px;border:1px solid var(--ds-border);background:var(--ds-surface);color:var(--ds-text);font:500 13px var(--d-sans);cursor:pointer}}
.chip.on{{background:var(--ds-accent);border-color:var(--ds-accent);color:var(--ds-on-accent)}}
h2{{font:700 19px/1.2 var(--d-title);color:var(--ds-text-strong);margin:30px 0 12px}}
.grid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(340px,100%),1fr));gap:14px}}
.card{{background:var(--ds-surface);border:1px solid var(--ds-border);border-left:4px solid var(--ds-border);border-radius:var(--ds-radius);padding:16px 18px;box-shadow:var(--ds-shadow);display:grid;gap:10px;align-content:start}}
.card.t-bad{{border-left-color:var(--ds-bad)}} .card.t-warn{{border-left-color:var(--ds-warn)}} .card.t-accent{{border-left-color:var(--ds-accent)}} .card.t-good{{border-left-color:var(--ds-good)}}
.card header{{display:flex;justify-content:space-between;gap:12px;align-items:flex-start}}
.card h3{{margin:0;font:600 17px/1.25 var(--d-sans);color:var(--ds-text-strong)}}
.sub{{margin:2px 0 0;font-size:13px;color:var(--ds-text-muted)}}
.motivo{{margin:0;font-weight:600;color:var(--ds-text-strong);font-size:14px}}
.rows{{display:grid;gap:6px;border-top:1px solid var(--ds-border);padding-top:10px}}
.row{{display:grid;grid-template-columns:120px 1fr;gap:10px;font-size:13.5px}}
.row .k{{font:500 10.5px/1.9 var(--d-mono);letter-spacing:.06em;text-transform:uppercase;color:var(--ds-text-muted)}}
.row b,.box b{{font-family:var(--d-mono);font-weight:600;color:var(--ds-text-strong)}}
.bad-t{{color:var(--ds-bad);font-weight:600}} .warn-t{{color:var(--ds-warn);font-weight:600}}
.badge,.pill{{display:inline-block;white-space:nowrap;border-radius:999px;font:600 10.5px/1 var(--d-mono);letter-spacing:.06em;text-transform:uppercase;padding:5px 9px}}
.pill{{padding:3px 7px;margin-left:4px;font-size:10px}}
.pill.first{{margin-left:0}}
.bad{{background:var(--ds-bad-soft);color:var(--ds-bad)}} .warn{{background:var(--ds-warn-soft);color:var(--ds-warn)}}
.good{{background:var(--ds-good-soft);color:var(--ds-good)}} .accent{{background:var(--ds-surface-2);color:var(--ds-accent-ink)}}
.muted{{color:var(--ds-text-muted)}} .pill.muted,.badge.muted{{background:var(--ds-surface-2)}}
.card.t-muted{{border-left-color:var(--ds-border);opacity:.85}}
.tablewrap{{overflow-x:auto;background:var(--ds-surface);border:1px solid var(--ds-border);border-radius:var(--ds-radius);box-shadow:var(--ds-shadow)}}
table{{width:100%;border-collapse:collapse;font-size:14px;min-width:620px}}
th{{text-align:left;font:500 10.5px var(--d-mono);letter-spacing:.08em;text-transform:uppercase;color:var(--ds-text-muted);padding:12px 14px;border-bottom:1px solid var(--ds-border)}}
td{{padding:10px 14px;border-bottom:1px solid var(--ds-border);vertical-align:top}}
tr:last-child td{{border-bottom:0}}
td b{{font-family:var(--d-mono);font-weight:600;color:var(--ds-text-strong)}}
td.num{{font-family:var(--d-mono);font-weight:600;color:var(--ds-text-strong);white-space:nowrap}}
.nome{{font-weight:600;color:var(--ds-text-strong)}}
.bar{{height:4px;background:var(--ds-surface-2);border-radius:4px;margin-top:6px;max-width:180px}}
.bar i{{display:block;height:100%;background:var(--ds-accent);border-radius:4px}}
footer{{margin-top:28px;font-size:12.5px;color:var(--ds-text-muted)}}
.hide{{display:none}}
@media (max-width:760px){{.kpis,.kpis.six{{grid-template-columns:repeat(2,1fr)}}.kpis:not(.six) .kpi:last-child{{grid-column:span 2}}.grid{{grid-template-columns:1fr}}.row{{grid-template-columns:1fr;gap:0}}h1{{font-size:22px}}.kpi b{{font-size:22px}}}}
</style>
</head>
<body>
<div class="wrap">
  <div class="top">
    <div class="brand">{logo()}<div><small>{e(negocio)}</small><h1>Painel dos alunos</h1></div></div>
    <span class="data">Atualizado em {agora.strftime("%d/%m/%Y às %H:%M")}</span>
  </div>

  <section class="agora">
    <h2>O que fazer agora</h2>
    <ol>{fazer_html}</ol>
    {aviso}
  </section>

  <nav class="tabs" role="tablist">
    <button class="tab on" data-aba="alunos" role="tab">Alunos</button>
    <button class="tab" data-aba="gestao" role="tab">Gestão</button>
  </nav>

  <div id="aba-alunos">
  <section class="kpis">
    {kpi(k["tarefas_a_gerar"], "Tarefas a gerar", tom="bad" if k["tarefas_a_gerar"] else "")}
    {kpi(em_aberto, "Pagamentos em aberto", f"{atras} atrasado" + ("" if atras == 1 else "s"), "bad" if atras else "warn" if em_aberto else "")}
    {kpi(k["pacotes_vencendo"], "Pacotes vencendo", "vencidos ou em até 7 dias", "warn" if k["pacotes_vencendo"] else "")}
    {kpi(k["combinados_atrasados"], "Combinados atrasados", f'{k["combinados_abertos"]} em aberto', "warn" if k["combinados_atrasados"] else "")}
    {kpi(k["ativos"], "Alunos ativos")}
  </section>

  <div class="tools">
    <input id="busca" type="search" placeholder="Buscar aluno, nível ou formato" aria-label="Buscar">
    <button class="chip on" data-f="">Todos</button>{filtros}
  </div>

  <h2>Alunos por prioridade</h2>
  <div class="grid" id="cards">{cards}</div>

  <h2>Agenda dos alunos</h2>
  <div class="tablewrap"><table>
    <thead><tr><th>Data</th><th>Aluno</th><th>O quê</th><th>Situação</th></tr></thead>
    <tbody>{tab_agenda}</tbody>
  </table></div>
  </div>

  <div id="aba-gestao" class="hide">{aba_gestao(alunos, cursos, k, datas_cursos, hoje)}</div>

  <footer>Fontes: alunos/*/contexto.md, as pastas aulas/ e exercicios/ de cada aluno, cursos/*/contexto.md{", conversas do WhatsApp dos últimos " + str(JANELA_WA) + " dias" if k["wa"] else ""} e valores registrados só neste computador. Última aula é a pasta mais recente em aulas/; a tarefa conta como feita quando existe um arquivo em exercicios/ com a mesma data ou depois. Renovação do mês é uma linha do Histórico com "renovou" neste mês. Alunos encerrados não aparecem.</footer>
</div>
<script>
(function(){{
  var filtro = "", busca = document.getElementById("busca");
  function aplicar(){{
    var q = (busca.value || "").toLowerCase();
    document.querySelectorAll("#cards .card").forEach(function(c){{
      var ok = (!filtro || c.dataset.grupo === filtro) && (!q || c.dataset.busca.indexOf(q) > -1);
      c.classList.toggle("hide", !ok);
    }});
  }}
  document.querySelectorAll(".chip").forEach(function(b){{
    b.addEventListener("click", function(){{
      document.querySelectorAll(".chip").forEach(function(x){{ x.classList.remove("on"); }});
      b.classList.add("on"); filtro = b.dataset.f; aplicar();
    }});
  }});
  busca.addEventListener("input", aplicar);
  function abrir(aba){{
    document.querySelectorAll(".tab").forEach(function(t){{ t.classList.toggle("on", t.dataset.aba === aba); }});
    document.getElementById("aba-alunos").classList.toggle("hide", aba !== "alunos");
    document.getElementById("aba-gestao").classList.toggle("hide", aba !== "gestao");
    try {{ localStorage.setItem("painel-alunos-aba", aba); }} catch (err) {{}}
  }}
  document.querySelectorAll(".tab").forEach(function(t){{ t.addEventListener("click", function(){{ abrir(t.dataset.aba); }}); }});
  try {{ var salva = localStorage.getItem("painel-alunos-aba"); if (salva) abrir(salva); }} catch (err) {{}}
}})();
</script>
</body>
</html>
'''


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--diagnostico", action="store_true", help="o que falta preencher, em JSON, sem montar")
    a = ap.parse_args()
    montar(so_diagnostico=a.diagnostico)
