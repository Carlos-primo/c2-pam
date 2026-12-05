"""Agenda o painel para se atualizar e abrir sozinho todo dia, sem o Claude (não gasta tokens).

Uso (da raiz do workspace):

  python .claude/skills/painel-alunos/scripts/agendar.py [--hora 07:30] [--sem-abrir]   cria ou troca o agendamento
  python .claude/skills/painel-alunos/scripts/agendar.py --mostrar                     mostra o que seria feito, sem agendar
  python .claude/skills/painel-alunos/scripts/agendar.py --remover                     apaga o agendamento

No Windows usa o Agendador de Tarefas (roda quando o computador ligar, se estava desligado na hora).
Grava local/painel/atualizar.cmd (sincroniza o WhatsApp, se estiver conectado, e monta o painel)
e anota em local/painel/config.json que o painel está agendado.
"""
import argparse
import json
import platform
import subprocess
import sys
from pathlib import Path

SKILL = Path(__file__).resolve().parents[1]
RAIZ = SKILL.parents[2]
LOCAL = RAIZ / "local" / "painel"
TAREFA = "Painel dos alunos"
WA_PY = RAIZ / ".claude" / "skills" / "grupos-whatsapp" / ".venv" / "Scripts" / "python.exe"
WA = RAIZ / ".claude" / "skills" / "grupos-whatsapp" / "scripts" / "whatsapp.py"


def cmd_texto(abrir):
    linhas = ["@echo off", f'cd /d "{RAIZ}"']
    if WA_PY.exists() and (RAIZ / "local" / "whatsapp" / "sessao.sqlite3").exists():
        linhas.append(f'"{WA_PY}" "{WA}" sincronizar --limite 180 > "{LOCAL / "ultima-sync.log"}" 2>&1')
    linhas.append(f'"{sys.executable}" "{SKILL / "scripts" / "montar.py"}" > "{LOCAL / "ultima-montagem.log"}" 2>&1')
    if abrir:
        linhas.append(f'start "" "{RAIZ / "painel" / "index.html"}"')
    return "\r\n".join(linhas) + "\r\n"


def powershell(script):
    return subprocess.run(["powershell", "-NoProfile", "-Command", script], capture_output=True, text=True)


def gravar_config(**kv):
    arq = LOCAL / "config.json"
    cfg = json.loads(arq.read_text(encoding="utf-8")) if arq.exists() else {}
    cfg.update(kv)
    arq.write_text(json.dumps(cfg, ensure_ascii=False, indent=2), encoding="utf-8")


def main():
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--hora", default="07:30")
    ap.add_argument("--sem-abrir", action="store_true", help="só atualiza, não abre o navegador")
    ap.add_argument("--mostrar", action="store_true")
    ap.add_argument("--remover", action="store_true")
    a = ap.parse_args()

    if platform.system() != "Windows":
        print("ERRO: o agendamento automático deste script é só para Windows. No Mac, peça ao Claude para criar um "
              "agendamento no launchd que rode: python3 .claude/skills/painel-alunos/scripts/montar.py")
        sys.exit(1)

    arq_cmd = LOCAL / "atualizar.cmd"
    if a.remover:
        r = powershell(f"Unregister-ScheduledTask -TaskName '{TAREFA}' -Confirm:$false")
        if LOCAL.exists():
            gravar_config(agendado=None)
        print("Agendamento removido." if r.returncode == 0 else f"Não havia agendamento ({r.stderr.strip()[:200]})")
        return

    texto = cmd_texto(not a.sem_abrir)
    script = (f"$a = New-ScheduledTaskAction -Execute 'cmd.exe' -Argument '/c \"\"{arq_cmd}\"\"'; "
              f"$t = New-ScheduledTaskTrigger -Daily -At '{a.hora}'; "
              "$s = New-ScheduledTaskSettingsSet -StartWhenAvailable -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries "
              "-ExecutionTimeLimit (New-TimeSpan -Minutes 15); "
              f"Register-ScheduledTask -TaskName '{TAREFA}' -Action $a -Trigger $t -Settings $s -Force | Out-Null")
    if a.mostrar:
        print(f"Arquivo {arq_cmd}:\n{texto}\nAgendador do Windows:\n{script}")
        return

    LOCAL.mkdir(parents=True, exist_ok=True)
    arq_cmd.write_text(texto, encoding="utf-8")
    r = powershell(script)
    if r.returncode != 0:
        print(f"ERRO ao agendar: {r.stderr.strip()[:400]}")
        sys.exit(1)
    gravar_config(agendado={"hora": a.hora, "abre_navegador": not a.sem_abrir})
    print(f"Agendado: todo dia às {a.hora} o painel se atualiza{' e abre no navegador' if not a.sem_abrir else ''}.")
    print("Se o computador estiver desligado nessa hora, roda assim que ligar.")


if __name__ == "__main__":
    main()
