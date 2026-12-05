---
name: c2pilot-aula
description: C2Pilot da aula, o copiloto ao vivo da professora nas aulas on-line de espanhol (Meet, Zoom). Escuta a aula pelo computador, transcreve no próprio computador e mostra numa janela por cima da chamada os erros do aluno na hora (o que ele disse riscado, o certo, o porquê em uma linha e a pronúncia), conta os erros que se repetem entre as aulas e guarda o que a professora corrigiu em voz alta. Ao fechar, deixa a transcrição, as correções no formato da tarefas-pam e um resumo da aula na pasta do aluno. Só Windows. Use sempre que a professora disser "abre o C2Pilot", "abre o copiloto", "copiloto da aula", "vou dar aula para <aluno>", "tenho aula com <aluno> agora", "instala o C2Pilot", "fecha a aula", "terminei a aula com <aluno>" ou rodar /c2pilot-aula.
---

# C2Pilot da aula

Copiloto ao vivo para a professora. O **microfone é a professora** (só contexto, nunca é corrigida) e o **som do
computador é o aluno** (só a fala dele é corrigida). A transcrição roda no próprio computador (o áudio não sai da
máquina). As correções vêm do Claude Code pela assinatura, sem chave de API. A janela fica por cima do Meet ou do
Zoom, com os rótulos em espanhol, porque ela pode compartilhar a tela com o aluno.

## Para quem é

Para a professora, que **não é técnica**. Por isso:

- **Nunca mostrar comando, caminho de arquivo ou mensagem de erro técnica.** Se algo der errado, dizer em uma frase
  o que aconteceu e o que ela pode fazer.
- **Uma pergunta por mensagem**, em português simples.
- **Toda resposta termina com o que fazer agora.**

## Só Windows

A captura do som do computador usa o loopback do Windows (PyAudioWPatch). **No Mac não funciona por enquanto.** Se a
professora estiver no Mac, diga: "O C2Pilot ao vivo ainda não roda no Mac. Por enquanto, ligue a transcrição do Meet,
do Zoom ou do Fathom e, depois da aula, me mande o texto que eu gero a tarefa." Aí siga direto para a skill
`tarefas-pam`.

## Arquivos

| O quê | Onde | Vai pro GitHub? |
|---|---|---|
| Programa, prompts, fontes, instalador | `.claude/skills/c2pilot-aula/` | Sim |
| Cada aula: `transcricao.md`, `correcoes.md`, `rodadas.jsonl`, `resumen.md` | `alunos/<slug>/aulas/<AAAA-MM-DD>/` | **Não** (LGPD) |
| Placar do aluno somado entre as aulas: `erros.json` e `placar.md` | `alunos/<slug>/` | **Não** |
| O que a professora corrigiu ou explicou em voz alta | `alunos/<slug>/professora-ensinou.md` | **Não** |
| Instalação (Python e transcrição) e o contexto montado da sessão | `local/c2pilot/` | Não |

O que o C2Pilot lê antes de abrir, do `contexto.md` do aluno: **Variante do espanhol** (América ou Espanha, muda as
regras da correção), **Nível** (calibra o que corrigir), **Erros que mais se repetem** e "Para que ele quer o
espanhol". Também lê o `professora-ensinou.md` e o placar do aluno, para vigiar desde o início, e a pronúncia de
`.claude/skills/tarefas-pam/references/pronuncia-seo.md`. O nome da professora vem da linha `**Nome:**` de
`_contexto/empresa.md` e entra no vocabulário da transcrição, junto com o nome do aluno.

**Currículo (opcional):** se existir `.claude/skills/c2pilot-aula/referencias/curriculo.md` ou
`materiais/curriculo.md` (uma linha por aula: nível, número, tema), o porquê cita o nível e a aula do tema, e o
resumo lista os temas para repassar. Sem o arquivo, nada muda.

O visual vem de `marca/design-system/tokens.css` (tema escuro). As fontes Inter e JetBrains Mono vêm em `fontes/`,
com as licenças.

## 1. Instalar (uma vez por computador)

Precisa de: Windows, Python 3.10 ou mais novo, a extensão do Claude Code no VS Code (já instalada, se ela está
falando com você) e **fone de ouvido**.

1. Se `local/c2pilot/.venv/Scripts/python.exe` não existe, avise: "Vou instalar o C2Pilot. Leva uns 5 minutos e
   baixa uns 2 GB." e rode `instalar.bat` da pasta da skill (em segundo plano, esperando terminar).
2. Se o Python não estiver instalado, diga como instalar em linguagem simples (site python.org, marcar "Add to
   PATH") e pare.
3. Com placa de vídeo NVIDIA, a transcrição é quase instantânea e aparece se escrevendo ao vivo. Sem ela, roda no
   processador com um modelo menor: funciona, com uns segundos de atraso. Diga qual é o caso desse computador.

## 2. Antes da aula

1. **Qual aluno.** Se veio na frase ("vou dar aula para a Ana"), ache a pasta em `alunos/`. Se não veio, pergunte.
   Se o aluno não tem pasta, ofereça a `novo-aluno` (dá para cadastrar só com nome, variante e nível).
2. Se a linha **Variante do espanhol** do `contexto.md` estiver vazia, pergunte ("América ou Espanha?") e grave.
   Sem ela, o C2Pilot usa América.
3. Lembre, em duas linhas:
   - **Usar fone.** Sem fone, o microfone capta o aluno pelo alto-falante e a fala dele vira fala da professora.
   - **Avisar o aluno no começo** que a aula é transcrita para gerar a tarefa de casa.

## 3. Abrir

Rode o `iniciar.bat` da pasta da skill sem esperar ele fechar:
`cmd /c start "" "<pasta da skill>\iniciar.bat" --aluno <slug>`

Sem `--aluno`, abre a lista de alunos para ela escolher. Opções úteis: `--vocab "Nome, lugar, termo"` (nomes que a
transcrição costuma errar), `--variante america|espanha` (só se for diferente do contexto), `--modelo opus` (mais
caro no limite do plano; o padrão é sonnet), `--segurar 8` (se ela achar que o card troca rápido demais),
`--sem-ao-vivo` (se o computador pesar).

Explique a janela em 4 linhas:
- **Corrección**: o que o aluno disse (riscado), **lo correcto**, o porquê e a pronúncia quando o som não existe em
  português. Ela decide se corrige na hora. "Habló en portugués" quando ele fala português.
- **Errores que repite**: o placar da aula, com o total das aulas anteriores. Ponto vermelho a partir da 2ª vez.
- **Caixa de baixo**: ela digita uma dúvida ("¿cómo se dice cílios?") e aperta Enter.
- **Pausar** para de ouvir (nada é transcrito). **Terminar** salva tudo.

## 4. Durante a aula

- Quando ela corrige o aluno ou explica uma regra em voz alta ("decimos un helado", "se dice..."), o C2Pilot guarda
  em `professora-ensinou.md` e, dali em diante, nunca sugere o contrário. Na janela aparece "Guardado lo que
  corregiste".
- "Sí", "ok" e "m-hmm" do aluno não chamam o Claude. Fala em português conta como erro.

## 5. Depois da aula

Quando ela disser que a aula acabou ("fecha a aula", "terminei com a Ana"): se a janela ainda estiver aberta, peça
para clicar em **Terminar** (é o que salva). Depois:

1. Leia `alunos/<slug>/aulas/<hoje>/resumen.md` e diga em 3 linhas como foi: erros que se repetem, quantas vezes
   falou português, o que ela corrigiu.
2. Ofereça a tarefa de casa: rode a skill `tarefas-pam` para esse aluno e essa aula. Ela lê `correcoes.md` (tabela
   dijo, lo correcto, por qué), `transcricao.md` e `placar.md`.
3. A `tarefas-pam` atualiza a linha **Erros que mais se repetem** do `contexto.md`, que o C2Pilot lê na próxima aula.

Se o aluno pedir para não ser transcrito, ou quando a aula não precisar mais da transcrição, ofereça apagar
`transcricao.md` e `rodadas.jsonl` daquela aula (as correções e o placar podem ficar).

## Testar sem aula

`iniciar.bat --aluno <slug> --simular falas.txt` lê um arquivo com linhas `P: ...` (professora) e `A: ...` (aluno),
uma a cada 4 segundos (`--simular-intervalo`), e passa pelo mesmo caminho da transcrição, sem áudio nem Whisper.
Serve para conferir correção, arquivos e placar. Use um aluno de teste e apague a pasta dele depois.

## Problemas comuns

| Sintoma | O que dizer |
|---|---|
| A janela abre mas nada aparece na transcrição | "Confere se o fone está conectado e se o som da aula está saindo nele." O C2Pilot escuta todas as saídas de som, inclusive fone ligado depois. |
| A fala do aluno aparece como "Profesora" | Está sem fone: o microfone capta o alto-falante. Usar fone. |
| Vídeo ou música tocados na aula viram fala do aluno | Tudo que sai no som do computador é "aluno". Clicar em **Pausar** enquanto toca e em **Seguir** depois. |
| "No encontré el Claude Code" | Instalar a extensão do Claude Code no VS Code e entrar com a conta. |
| Correção demorando mais de 15 s | Internet lenta ou limite do plano perto do fim. Se for o computador, abrir com `--sem-ao-vivo`. |
| A correção contradiz o que ela ensina | Perguntar a regra e gravar em `alunos/<slug>/professora-ensinou.md` (vale para a próxima aula). Se vale para todos os alunos, gravar nas referências da `tarefas-pam`. |
| Está no Mac | Ver "Só Windows" acima. |
