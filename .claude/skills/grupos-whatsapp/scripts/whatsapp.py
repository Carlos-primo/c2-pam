"""Baixa as mensagens dos grupos e das conversas de alunos no WhatsApp de quem conectou e exporta em Markdown.

Tudo fica em local/whatsapp/ (fora do Git). Nada sai do computador.

O que é gravado:
  - todos os grupos do número conectado (a decisão de quais exportar fica no grupos.json)
  - conversas privadas só dos alunos: o número ou o ID que está na linha **WhatsApp:** de
    alunos/<slug>/contexto.md, ou uma conversa marcada à mão no grupos.json ("privada": true, "incluir": true)

Uso:
  python whatsapp.py sincronizar            conecta, recebe as mensagens novas e desconecta
  python whatsapp.py grupos                 lista grupos e conversas e se estão marcados pra exportar
  python whatsapp.py alunos                 confere o que a linha WhatsApp de cada aluno aponta (sem conectar)
  python whatsapp.py exportar [--dias 7]    gera os .md marcados em exportacoes/AAAA-MM-DD/
  python whatsapp.py desconectar            desloga este aparelho do WhatsApp e apaga a sessão
"""

import argparse
import json
import logging
import os
import re
import sqlite3
import sys
import threading
import time
import unicodedata
import webbrowser
from datetime import datetime, timedelta
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[4]
ALUNOS = RAIZ / "alunos"
PASTA = RAIZ / "local" / "whatsapp"
SESSAO = PASTA / "sessao.sqlite3"
BANCO = PASTA / "mensagens.sqlite3"
GRUPOS = PASTA / "grupos.json"
QR_PNG = PASTA / "qr.png"
QR_HTML = PASTA / "qr.html"
EXPORTACOES = PASTA / "exportacoes"

sys.stdout.reconfigure(encoding="utf-8")


# ---------------------------------------------------------------- banco

def abrir_banco():
    PASTA.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(BANCO, check_same_thread=False)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS mensagens (
            chat TEXT, id TEXT, remetente TEXT, nome TEXT, de_mim INTEGER,
            ts INTEGER, tipo TEXT, texto TEXT, resposta_a_id TEXT, resposta_a_quem TEXT,
            resposta_a_texto TEXT, PRIMARY KEY (chat, id));
        CREATE INDEX IF NOT EXISTS idx_msg_ts ON mensagens(chat, ts);
        CREATE TABLE IF NOT EXISTS nomes (jid TEXT PRIMARY KEY, nome TEXT);
        CREATE TABLE IF NOT EXISTS chats (jid TEXT PRIMARY KEY, nome TEXT);
        -- Referência dos arquivos e áudios (a mensagem original serializada), para
        -- baixar depois com client.download_any. O arquivo em si não é baixado aqui.
        CREATE TABLE IF NOT EXISTS midias (
            chat TEXT, id TEXT, tipo TEXT, arquivo TEXT, ts INTEGER, proto BLOB,
            baixado_em INTEGER, PRIMARY KEY (chat, id));
    """)
    return db


def ler_grupos():
    if GRUPOS.exists():
        return json.loads(GRUPOS.read_text(encoding="utf-8"))
    return {}


def salvar_grupos(grupos):
    PASTA.mkdir(parents=True, exist_ok=True)
    GRUPOS.write_text(json.dumps(grupos, ensure_ascii=False, indent=2), encoding="utf-8")


def novo_registro(nome, privada=False):
    """Formato de cada conversa no grupos.json.
    tipo: "aluno" (grupo ou conversa de um aluno), "turma" (grupo de uma turma ao vivo),
          "comunidade" (grupo ou comunidade de alunos de um curso) ou null.
    aluno: pasta em alunos/ (slug). curso: pasta em cursos/ (slug), para turma e comunidade."""
    g = {"nome": nome, "incluir": None, "tipo": None, "aluno": None, "curso": None}
    if privada:
        g["privada"] = True
    return g


# ---------------------------------------------------------------- alunos

RE_GRUPO = re.compile(r"\d[\d-]*@g\.us")
RE_PRIVADO = re.compile(r"\d+@(?:s\.whatsapp\.net|lid)")
RE_FONE = re.compile(r"(\+?)\s*(\d[\d\s().-]{7,}\d)")


def _variantes_br(numero):
    """Celular do Brasil pode estar no WhatsApp com ou sem o 9 da frente: devolve as duas formas."""
    if numero.startswith("55") and len(numero) == 13 and numero[4] == "9":
        return [numero, numero[:4] + numero[5:]]
    if numero.startswith("55") and len(numero) == 12 and numero[4] in "6789":
        return [numero, numero[:4] + "9" + numero[4:]]
    return [numero]


def _campo(texto, rotulo):
    m = re.search(rf"^\*\*{re.escape(rotulo)}:\*\*[ \t]*(.*)$", texto, re.M)
    return m.group(1).strip() if m else ""


def ler_alunos():
    """Lê alunos/<slug>/contexto.md e devolve, por aluno, o que a linha **WhatsApp:** aponta.
    [{slug, nome, status, linha, grupos: [jid], privadas: {jid do telefone: [variantes e lids]}}]
    Número sem '+' com 10 ou 11 dígitos é tratado como do Brasil (DDD + número)."""
    alunos = []
    if not ALUNOS.exists():
        return alunos
    for ctx in sorted(ALUNOS.glob("*/contexto.md")):
        slug_aluno = ctx.parent.name
        if slug_aluno.startswith("_"):
            continue
        texto = ctx.read_text(encoding="utf-8", errors="replace")
        titulo = re.search(r"^#\s*Aluno:\s*(.+)$", texto, re.M)
        nome = _campo(texto, "Nome") or (titulo.group(1).strip() if titulo else slug_aluno)
        linha = _campo(texto, "WhatsApp")
        grupos = RE_GRUPO.findall(linha)
        privadas = {}
        for jid in RE_PRIVADO.findall(linha):
            privadas.setdefault(jid, [])
        resto = RE_PRIVADO.sub(" ", RE_GRUPO.sub(" ", linha))
        for mais, bruto in RE_FONE.findall(resto):
            numero = re.sub(r"\D", "", bruto)
            if not mais and len(numero) in (10, 11):
                numero = "55" + numero
            if len(numero) < 10:
                continue
            formas = [f"{n}@s.whatsapp.net" for n in _variantes_br(numero)]
            privadas.setdefault(formas[0], []).extend(formas[1:])
        alunos.append({"slug": slug_aluno, "nome": nome, "status": _campo(texto, "Status"),
                       "linha": linha, "grupos": grupos, "privadas": privadas})
    return alunos


def contatos_marcados(grupos=None, alunos=None):
    """Conversas privadas que podem ser gravadas: {jid, variante ou lid: jid do telefone}.
    Vêm da linha WhatsApp dos alunos e das conversas marcadas à mão no grupos.json.
    Conversa com "incluir": false no grupos.json fica de fora, mesmo que esteja no contexto do aluno."""
    grupos = ler_grupos() if grupos is None else grupos
    alunos = ler_alunos() if alunos is None else alunos
    alias = {}

    def juntar(canon, extras):
        alias[canon] = canon
        for x in extras:
            alias.setdefault(x, canon)

    for jid, g in grupos.items():
        if g.get("privada") and g.get("incluir") is True:
            juntar(jid, g.get("lids", []))
    for a in alunos:
        for canon, extras in a["privadas"].items():
            g = grupos.get(canon) or {}
            if g.get("incluir") is False:
                continue
            juntar(canon, extras + g.get("lids", []))
    return alias


# ---------------------------------------------------------------- conteúdo

def _limpa_jid(jid: str) -> str:
    """'5511999@s.whatsapp.net' / '5511999:12@s.whatsapp.net' -> '5511999@s.whatsapp.net'."""
    if not jid:
        return ""
    user, _, server = jid.partition("@")
    return f"{user.split(':')[0]}@{server}"


def _jid_str(j) -> str:
    return _limpa_jid(f"{j.User}@{j.Server}") if j and j.User else ""


def _ts(v) -> int:
    v = int(v or 0)
    return v // 1000 if v > 10**12 else v


def conteudo(m):
    """Devolve (tipo, texto, contextInfo) de uma waE2E.Message. tipo=None: ignorar."""
    if m is None:
        return None, "", None
    # embrulhos
    for campo in ("ephemeralMessage", "viewOnceMessage", "viewOnceMessageV2",
                  "viewOnceMessageV2Extension", "documentWithCaptionMessage", "editedMessage"):
        if m.HasField(campo):
            return conteudo(getattr(m, campo).message)

    if m.conversation:
        return "texto", m.conversation, None
    if m.HasField("extendedTextMessage"):
        e = m.extendedTextMessage
        return "texto", e.text, e.contextInfo
    if m.HasField("imageMessage"):
        e = m.imageMessage
        return "imagem", f"[imagem] {e.caption}".strip(), e.contextInfo
    if m.HasField("videoMessage"):
        e = m.videoMessage
        return "video", f"[vídeo {e.seconds}s] {e.caption}".strip(), e.contextInfo
    if m.HasField("ptvMessage"):
        return "video", f"[vídeo redondo {m.ptvMessage.seconds}s]", m.ptvMessage.contextInfo
    if m.HasField("audioMessage"):
        e = m.audioMessage
        s = e.seconds
        return "audio", f"[áudio {s // 60}:{s % 60:02d}, não transcrito]", e.contextInfo
    if m.HasField("documentMessage"):
        e = m.documentMessage
        return "documento", f"[arquivo: {e.fileName or e.title}] {e.caption}".strip(), e.contextInfo
    if m.HasField("contactMessage"):
        return "contato", f"[contato: {m.contactMessage.displayName}]", m.contactMessage.contextInfo
    if m.HasField("locationMessage"):
        return "local", "[localização]", m.locationMessage.contextInfo
    for campo in ("pollCreationMessage", "pollCreationMessageV2", "pollCreationMessageV3",
                  "pollCreationMessageV4", "pollCreationMessageV5", "pollCreationMessageV6"):
        if m.HasField(campo):
            e = getattr(m, campo)
            opcoes = " / ".join(o.optionName for o in e.options)
            return "enquete", f"[enquete] {e.name} ({opcoes})", e.contextInfo
    if m.HasField("eventMessage"):
        return "evento", f"[evento] {m.eventMessage.name}", m.eventMessage.contextInfo
    if m.HasField("reactionMessage"):
        return "reacao", m.reactionMessage.text, None
    if m.HasField("stickerMessage"):
        return "figurinha", "[figurinha]", m.stickerMessage.contextInfo
    return None, "", None


def _nome_arquivo(m):
    """Nome do arquivo de um documento (ou None para áudio), olhando dentro dos embrulhos."""
    for campo in ("ephemeralMessage", "viewOnceMessage", "viewOnceMessageV2",
                  "viewOnceMessageV2Extension", "documentWithCaptionMessage", "editedMessage"):
        if m.HasField(campo):
            return _nome_arquivo(getattr(m, campo).message)
    if m.HasField("documentMessage"):
        return m.documentMessage.fileName or m.documentMessage.title or None
    return None


def resumo_citacao(ctx):
    if ctx is None or not ctx.stanzaID:
        return None, None, None
    _, texto, _ = conteudo(ctx.quotedMessage) if ctx.HasField("quotedMessage") else (None, "", None)
    return ctx.stanzaID, _limpa_jid(ctx.participant), (texto or "")[:200]


class Gravador:
    def __init__(self, db, contatos=None):
        self.db = db
        self.lock = threading.Lock()
        self.novas = 0
        self.contatos = contatos or {}  # conversas privadas de alunos: {jid, variante ou lid: jid do telefone}
        self.lids_novos = {}  # jid do telefone -> lids vistos nesta rodada

    def privado(self, chat, alts=()):
        """Jid do telefone se a conversa privada for de aluno; senão None. Aprende o lid quando aparece."""
        for j in (chat, *alts):
            canon = self.contatos.get(j)
            if canon:
                if chat.endswith("@lid") and chat not in self.contatos:
                    self.contatos[chat] = canon
                    self.lids_novos.setdefault(canon, set()).add(chat)
                return canon
        return None

    def nome(self, jid, nome):
        if jid and nome:
            with self.lock:
                self.db.execute("INSERT OR REPLACE INTO nomes VALUES (?, ?)", (_limpa_jid(jid), nome))

    def chat(self, jid, nome):
        if jid and nome and jid.endswith("@g.us"):
            with self.lock:
                self.db.execute("INSERT OR REPLACE INTO chats VALUES (?, ?)", (jid, nome))

    def mensagem(self, chat, msg_id, remetente, nome, de_mim, ts, m, alts=()):
        if not chat or not msg_id:
            return
        if not chat.endswith("@g.us"):
            canon = self.privado(chat, alts)
            if not canon:
                return  # conversa privada que não é de aluno: nem entra no banco
            chat = canon
            if not de_mim:
                remetente = canon
        tipo, texto, ctx = conteudo(m)
        if tipo is None or (tipo == "reacao" and not texto):
            return
        rid, rquem, rtexto = resumo_citacao(ctx)
        with self.lock:
            cur = self.db.execute(
                "INSERT OR IGNORE INTO mensagens VALUES (?,?,?,?,?,?,?,?,?,?,?)",
                (chat, msg_id, _limpa_jid(remetente), nome or "", int(bool(de_mim)), _ts(ts),
                 tipo, texto, rid, rquem, rtexto))
            self.novas += cur.rowcount
            if tipo in ("documento", "audio"):
                self.db.execute(
                    "INSERT OR IGNORE INTO midias (chat, id, tipo, arquivo, ts, proto) VALUES (?,?,?,?,?,?)",
                    (chat, msg_id, tipo, _nome_arquivo(m), _ts(ts), m.SerializeToString()))
        self.nome(remetente, nome)

    def commit(self):
        with self.lock:
            self.db.commit()


# ---------------------------------------------------------------- sincronizar

def sincronizar(args):
    logging.disable(logging.WARNING)  # o neonize é muito verboso
    import segno
    from neonize.client import NewClient
    from neonize.events import (ConnectedEv, HistorySyncEv, LoggedOutEv, MessageEv,
                                OfflineSyncCompletedEv, PairStatusEv)

    db = abrir_banco()
    atualizar_grupos(db)  # garante no grupos.json as conversas dos alunos antes de conectar
    grav = Gravador(db, contatos_marcados())
    estado = {"ultimo_evento": time.time(), "conectado": False, "offline_ok": False,
              "deslogado": False, "qr_aberto": False, "historico": 0}

    def tocar():
        estado["ultimo_evento"] = time.time()

    client = NewClient(str(SESSAO))

    def on_qr(_, data: bytes):
        segno.make_qr(data).save(str(QR_PNG), scale=8, border=4)
        if not estado["qr_aberto"]:
            QR_HTML.write_text(
                "<!doctype html><meta charset=utf-8><title>WhatsApp QR</title>"
                "<body style='font-family:sans-serif;text-align:center;padding:40px'>"
                "<h2>WhatsApp &gt; Aparelhos conectados &gt; Conectar um aparelho</h2>"
                "<img id=q src='qr.png' style='width:360px'><p>O código se renova sozinho.</p>"
                "<script>setInterval(()=>q.src='qr.png?'+Date.now(),2000)</script>",
                encoding="utf-8")
            webbrowser.open(QR_HTML.as_uri())
            estado["qr_aberto"] = True
            print("QR Code aberto no navegador. Escaneie com o WhatsApp do número que fala com os alunos.", flush=True)
        tocar()

    client.qr(on_qr)

    @client.event(PairStatusEv)
    def _(_, ev):
        print("Aparelho pareado. Recebendo histórico (pode levar alguns minutos)...", flush=True)
        tocar()

    @client.event(ConnectedEv)
    def _(_, ev):
        estado["conectado"] = True
        print("Conectado.", flush=True)
        tocar()

    @client.event(OfflineSyncCompletedEv)
    def _(_, ev):
        estado["offline_ok"] = True
        tocar()

    @client.event(LoggedOutEv)
    def _(_, ev):
        estado["deslogado"] = True

    @client.event(MessageEv)
    def _(_, ev):
        src = ev.Info.MessageSource
        grav.mensagem(_jid_str(src.Chat), ev.Info.ID, _jid_str(src.Sender), ev.Info.Pushname,
                      src.IsFromMe, ev.Info.Timestamp, ev.Message,
                      alts=(_jid_str(src.SenderAlt), _jid_str(src.RecipientAlt)))
        tocar()

    @client.event(HistorySyncEv)
    def _(_, ev):
        d = ev.Data
        for p in d.pushnames:
            grav.nome(p.ID, p.pushname)
        for conv in d.conversations:
            chat = conv.ID
            alts = (_limpa_jid(conv.pnJID), _limpa_jid(conv.lidJID))
            if chat.endswith("@g.us"):
                grav.chat(chat, conv.name or conv.displayName)
            elif not grav.privado(chat, alts):
                continue  # conversa privada que não é de aluno
            for hm in conv.messages:
                w = hm.message
                remetente = w.participant or w.key.participant or ("" if w.key.fromMe else chat)
                grav.mensagem(chat, w.key.ID, remetente, w.pushName, w.key.fromMe,
                              w.messageTimestamp, w.message, alts=alts)
                estado["historico"] += 1
        grav.commit()
        tocar()

    t = threading.Thread(target=client.connect, daemon=True)
    t.start()

    inicio = time.time()
    # Pareamento novo (QR na tela) recebe o histórico inicial: espera mais.
    limite_normal, limite_qr = (args.limite or 300), (args.limite or 560)
    try:
        while True:
            time.sleep(1)
            if estado["deslogado"]:
                print("ERRO: o WhatsApp desconectou este aparelho. Rode 'sincronizar' de novo pra gerar outro QR.")
                SESSAO.unlink(missing_ok=True)
                break
            if not estado["conectado"] and not estado["qr_aberto"] and time.time() - inicio > 60:
                print("ERRO: não conseguiu conectar em 60s. Confira a internet e tente de novo.")
                break
            ocioso = args.ocioso or (60 if estado["qr_aberto"] else 20)
            limite = limite_qr if estado["qr_aberto"] else limite_normal
            parado = time.time() - estado["ultimo_evento"]
            if estado["conectado"] and parado > ocioso and (estado["offline_ok"] or parado > ocioso * 2):
                break
            if time.time() - inicio > limite:
                if not estado["conectado"]:
                    print("ERRO: o QR Code não foi escaneado a tempo.")
                break
    except KeyboardInterrupt:
        pass

    if estado["conectado"]:
        try:
            grupos_wa = client.get_joined_groups()
            for g in grupos_wa:
                grav.chat(_jid_str(g.JID), g.GroupName.Name)
        except Exception as e:  # noqa: BLE001
            print(f"Aviso: não consegui listar os grupos ({e}).")
    grav.commit()
    QR_PNG.unlink(missing_ok=True)
    QR_HTML.unlink(missing_ok=True)
    if not estado["conectado"] and estado["qr_aberto"]:
        SESSAO.unlink(missing_ok=True)  # pareamento não concluído: a próxima rodada começa do zero

    novos = atualizar_grupos(db)
    guardar_lids(grav)
    db.close()
    print(f"Mensagens novas gravadas: {grav.novas}")
    if novos:
        print(f"Grupos novos sem decisão (incluir null): {len(novos)}")
    encerrar(client, t, 0 if estado["conectado"] else 1)


def guardar_lids(grav):
    """Guarda o lid das conversas privadas de alunos pra reconhecer nas próximas rodadas."""
    if not grav.lids_novos:
        return
    grupos = ler_grupos()
    for canon, lids in grav.lids_novos.items():
        if canon in grupos:
            grupos[canon]["lids"] = sorted(set(grupos[canon].get("lids", [])) | lids)
    salvar_grupos(grupos)


def encerrar(client, t, codigo):
    """Fecha a conexão do neonize e sai. O worker do neonize às vezes não devolve o controle
    (principalmente durante o QR), então o processo é encerrado à força."""
    try:
        client.stop()
    except Exception:  # noqa: BLE001
        pass
    t.join(5)
    sys.stdout.flush()
    os._exit(codigo)


def atualizar_grupos(db, alunos=None):
    """Garante que todo grupo conhecido e toda conversa de aluno estão no grupos.json.
    Devolve os grupos recém-adicionados (os que ainda precisam de decisão)."""
    grupos = ler_grupos()
    alunos = ler_alunos() if alunos is None else alunos
    novos = []
    for jid, nome in db.execute("SELECT jid, nome FROM chats"):
        if jid not in grupos:
            grupos[jid] = novo_registro(nome)
            novos.append(jid)
        elif nome and grupos[jid]["nome"] != nome:
            grupos[jid]["nome"] = nome
    # Conversa privada de aluno entra já marcada: a linha WhatsApp do contexto.md é a decisão.
    for a in alunos:
        for canon in a["privadas"]:
            g = grupos.get(canon)
            if g is None:
                g = grupos[canon] = novo_registro(a["nome"], privada=True)
                g.update({"incluir": True, "tipo": "aluno", "aluno": a["slug"]})
            elif g.get("incluir") is not False and not g.get("aluno"):
                g.update({"tipo": "aluno", "aluno": a["slug"]})
    for (jid,) in db.execute("SELECT DISTINCT chat FROM mensagens"):
        if jid not in grupos:
            grupos[jid] = novo_registro(jid, privada=not jid.endswith("@g.us"))
            novos.append(jid)
    salvar_grupos(grupos)
    return novos


# ---------------------------------------------------------------- grupos e alunos

def _sugestoes(alunos):
    """{jid do grupo: slug do aluno} para os grupos citados na linha WhatsApp de algum aluno."""
    return {jid: a["slug"] for a in alunos for jid in a["grupos"]}


def listar_grupos(args):
    db = abrir_banco()
    alunos = ler_alunos()
    atualizar_grupos(db, alunos)
    grupos = ler_grupos()
    sugestao = _sugestoes(alunos)
    ultimas = dict(db.execute("SELECT chat, MAX(ts) FROM mensagens GROUP BY chat"))
    rot = {True: "SIM", False: "não", None: "??"}
    linhas = sorted(grupos.items(), key=lambda kv: -(ultimas.get(kv[0]) or 0))
    for jid, g in linhas:
        ult = ultimas.get(jid)
        ult = datetime.fromtimestamp(ult).strftime("%d/%m/%y") if ult else "--"
        vinculo = f"tipo={g.get('tipo')} aluno={g.get('aluno')} curso={g.get('curso')}"
        extra = " | conversa privada" if g.get("privada") else ""
        if jid in sugestao and not g.get("aluno"):
            extra += f" | sugestão: aluno={sugestao[jid]} (citado no contexto.md)"
        print(f"[{rot[g.get('incluir')]:>3}] {ult}  {g['nome']}  | {vinculo}  | {jid}{extra}")
    print(f"\n{len(grupos)} conversas. Decida os '??' editando {GRUPOS}")


def listar_alunos(args):
    """Mostra, sem conectar, o que a linha WhatsApp de cada aluno aponta e se já tem mensagem."""
    alunos = ler_alunos()
    if not alunos:
        print("Nenhum aluno cadastrado em alunos/ (só o _template).")
        return
    grupos = ler_grupos()
    ultimas = {}
    if BANCO.exists():
        db = sqlite3.connect(BANCO)
        ultimas = dict(db.execute("SELECT chat, MAX(ts) FROM mensagens GROUP BY chat"))
        db.close()

    def ult(jid):
        ts = ultimas.get(jid)
        return datetime.fromtimestamp(ts).strftime("%d/%m/%y") if ts else "sem mensagem"

    sem = []
    for a in alunos:
        alvos = [(j, "grupo") for j in a["grupos"]] + [(j, "conversa") for j in a["privadas"]]
        if not alvos:
            sem.append(a)
            continue
        print(f"{a['slug']} ({a['nome']}, {a['status'] or 'sem status'})")
        for jid, tipo in alvos:
            g = grupos.get(jid, {})
            marca = {True: "SIM", False: "não", None: "??"}[g.get("incluir")]
            print(f"  [{marca:>3}] {tipo}: {jid} · última: {ult(jid)}")
    if sem:
        print("\nSem número nem ID na linha **WhatsApp:** do contexto.md:")
        for a in sem:
            print(f"  {a['slug']} ({a['nome']}): \"{a['linha'] or 'vazia'}\"")


# ---------------------------------------------------------------- exportar

def slug(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode()
    return re.sub(r"[^a-zA-Z0-9]+", "-", s).strip("-").lower()[:60] or "grupo"


DIAS = ["seg", "ter", "qua", "qui", "sex", "sáb", "dom"]


def vinculo(g):
    """Texto curto de a quem a conversa pertence: 'aluno joao', 'turma (curso x)'..."""
    tipo = g.get("tipo")
    if tipo == "aluno" or (g.get("aluno") and not tipo):
        return f"aluno {g.get('aluno') or '(sem pasta)'}"
    if tipo in ("turma", "comunidade"):
        return f"{tipo} ({'curso ' + g['curso'] if g.get('curso') else 'sem pasta de curso'})"
    return "(sem vínculo)"


def exportar(args):
    db = abrir_banco()
    atualizar_grupos(db)
    grupos = ler_grupos()
    nomes = dict(db.execute("SELECT jid, nome FROM nomes"))

    fim = datetime.now()
    inicio = datetime.fromisoformat(args.desde) if args.desde else fim - timedelta(days=args.dias)
    pasta = EXPORTACOES / fim.strftime("%Y-%m-%d")
    pasta.mkdir(parents=True, exist_ok=True)
    for f in pasta.glob("*.md"):
        if f.name != "pendencias.md":
            f.unlink()

    def quem(remetente, nome, de_mim):
        if de_mim:
            return "Você"
        n = nome or nomes.get(remetente) or ""
        num = remetente.split("@")[0]
        return f"{n} ({num})" if n else num

    indice = []
    pendentes = [g["nome"] for g in grupos.values() if g.get("incluir") is None]
    for jid, g in grupos.items():
        if not g.get("incluir"):
            continue
        rows = db.execute(
            "SELECT id, remetente, nome, de_mim, ts, tipo, texto, resposta_a_id, resposta_a_quem, resposta_a_texto "
            "FROM mensagens WHERE chat=? AND ts>=? ORDER BY ts", (jid, int(inicio.timestamp()))).fetchall()
        ultima = db.execute(
            "SELECT remetente, nome, de_mim, ts, texto FROM mensagens WHERE chat=? AND tipo!='reacao' "
            "ORDER BY ts DESC LIMIT 1", (jid,)).fetchone()
        privada = bool(g.get("privada"))
        arquivo = f"{'conversa-' if privada else ''}{slug(g['nome'])}.md"
        nome_tab = g["nome"].replace("|", "/")
        tipo_conv = "conversa privada" if privada else "grupo"
        linhas = [f"# {g['nome']}", "",
                  f"{tipo_conv.capitalize()} · {vinculo(g)} · "
                  f"Período: {inicio:%d/%m} a {fim:%d/%m} · {len(rows)} mensagens", ""]
        dia_atual = None
        for (mid, rem, nome, de_mim, ts, tipo, texto, rid, rquem, rtexto) in rows:
            dt = datetime.fromtimestamp(ts)
            if dt.date() != dia_atual:
                dia_atual = dt.date()
                linhas += ["", f"## {DIAS[dt.weekday()]} {dt:%d/%m}", ""]
            autor = quem(rem, nome, de_mim)
            if tipo == "reacao":
                linhas.append(f"- {dt:%H:%M} {autor} reagiu {texto} (msg {rid or ''})".rstrip())
                continue
            cit = ""
            if rid:
                alvo = quem(rquem, None, False) if rquem else "?"
                cit = f" ↪ respondendo {alvo}: \"{(rtexto or '').replace(chr(10), ' ')[:120]}\""
            texto = (texto or "").replace("\n", "\n    ")
            linhas.append(f"- {dt:%H:%M} **{autor}**{cit}: {texto}")
        (pasta / arquivo).write_text("\n".join(linhas) + "\n", encoding="utf-8")

        if ultima:
            u_rem, u_nome, u_mim, u_ts, u_txt = ultima
            dias = (fim - datetime.fromtimestamp(u_ts)).days
            u_txt = (u_txt or "").replace("\n", " ").replace("|", "/")[:80]
            indice.append((u_ts, f"| [{nome_tab}]({arquivo}) | {tipo_conv} | {vinculo(g)} | {len(rows)} | "
                                 f"{datetime.fromtimestamp(u_ts):%d/%m %H:%M} ({dias}d) | "
                                 f"{quem(u_rem, u_nome, u_mim)} | {u_txt} |"))
        else:
            indice.append((0, f"| [{nome_tab}]({arquivo}) | {tipo_conv} | {vinculo(g)} | 0 | - | - | - |"))

    idx = [f"# WhatsApp dos alunos · {inicio:%d/%m} a {fim:%d/%m}", "",
           "| Conversa | Tipo | De quem | Msgs no período | Última msg | Quem mandou a última | Trecho |",
           "|---|---|---|---|---|---|---|"]
    idx += [linha for _, linha in sorted(indice, reverse=True)]
    if pendentes:
        idx += ["", f"Conversas ainda sem decisão (não exportadas): {len(pendentes)}"]
    (pasta / "_indice.md").write_text("\n".join(idx) + "\n", encoding="utf-8")

    ultima_sync = db.execute("SELECT MAX(ts) FROM mensagens").fetchone()[0]
    print(f"Exportadas {len(indice)} conversas em {pasta}")
    if ultima_sync:
        print(f"Mensagem mais recente no banco: {datetime.fromtimestamp(ultima_sync):%d/%m %H:%M}")
    if pendentes:
        print(f"Conversas sem decisão: {len(pendentes)} (rode 'grupos')")


# ---------------------------------------------------------------- desconectar

def desconectar(args):
    logging.disable(logging.WARNING)
    from neonize.client import NewClient
    from neonize.events import ConnectedEv
    if not SESSAO.exists():
        print("Não há sessão salva.")
        return
    client = NewClient(str(SESSAO))
    pronto = threading.Event()
    client.event(ConnectedEv)(lambda c, e: pronto.set())
    t = threading.Thread(target=client.connect, daemon=True)
    t.start()
    if pronto.wait(60):
        client.logout()
        print("Aparelho desconectado do WhatsApp.")
    SESSAO.unlink(missing_ok=True)
    print("Sessão local apagada. As mensagens já baixadas continuam em", BANCO)
    encerrar(client, t, 0)


def main():
    ap = argparse.ArgumentParser(description="WhatsApp dos alunos: sincroniza, lista e exporta (tudo local).")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("sincronizar", help="conecta, recebe as mensagens novas e desconecta")
    s.add_argument("--limite", type=int, help="tempo máximo em segundos")
    s.add_argument("--ocioso", type=int, help="segundos sem novidade pra encerrar")
    sub.add_parser("grupos", help="lista grupos e conversas e se estão marcados pra exportar")
    sub.add_parser("alunos", help="confere o que a linha WhatsApp de cada aluno aponta (sem conectar)")
    e = sub.add_parser("exportar", help="gera os .md em local/whatsapp/exportacoes/AAAA-MM-DD/")
    e.add_argument("--dias", type=int, default=7)
    e.add_argument("--desde", help="AAAA-MM-DD (substitui --dias)")
    sub.add_parser("desconectar", help="desloga este aparelho do WhatsApp e apaga a sessão")
    a = ap.parse_args()
    return {"sincronizar": sincronizar, "grupos": listar_grupos, "alunos": listar_alunos,
            "exportar": exportar, "desconectar": desconectar}[a.cmd](a) or 0


if __name__ == "__main__":
    sys.exit(main())
