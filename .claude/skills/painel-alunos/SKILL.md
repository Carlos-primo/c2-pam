---
name: painel-alunos
description: Monta o painel do negócio da professora, uma página única com duas abas. Alunos traz todos os alunos por prioridade (aula dada sem tarefa, pagamento atrasado, pacote vencendo ou sem aulas, combinado atrasado, data importante do aluno chegando, aluno sumido), a agenda dos alunos, filtro por formato e busca. Gestão traz os números do negócio (alunos ativos, renovações do mês, receita das aulas por mês, pagamentos em aberto, cursos à venda, vendas dos cursos no mês, datas de lançamento e de turma). No topo vem a lista "o que fazer agora". A skill conduz quem usa: pergunta uma coisa por vez o que falta, anota aula dada, renovação, pagamento e combinados, e agenda o painel para abrir sozinho toda manhã. Use sempre que a professora disser "atualiza meu painel", "atualiza o painel", "painel dos alunos", "como estão meus alunos", "status dos alunos", "o que é prioridade hoje", "visão geral", "quem está devendo", "quem precisa renovar", "pacotes vencendo", "de quem falta a tarefa", "quanto entra por mês", "receita das aulas", "como estão os cursos", "quando abre a turma", "completa meu painel", "dei aula pro", "fulano renovou", "fulano pagou", "anota um combinado", "agenda o painel" ou rodar /painel-alunos. Para gerar a tarefa de uma aula, a skill é tarefas-pam.
---

# painel-alunos

Contexto dos alunos + aulas + tarefas + cursos + valores → `painel/index.html`, uma página que abre direto no navegador, com tema claro e escuro, no celular e no desktop.

O visual é fixo e mora no script. **Nunca escrever o HTML à mão nem mudar o layout por rodada:** o trabalho da skill é deixar as fontes de dados em dia e rodar `montar.py`. Cor e fonte vêm de `marca/design-system/tokens.css` (skill `design-system`).

## Para quem é

Para a professora, que **não é técnica e não vai corrigir o Claude no meio do caminho**. Por isso:

- **A skill conduz.** Ela não precisa saber o que falta: o script diz (`--diagnostico`) e o Claude pergunta.
- **Uma pergunta por mensagem**, em português simples, já com o formato da resposta ("só o número, ex.: 600"). Esperar a resposta, gravar e só então fazer a próxima.
- **No máximo 3 perguntas por rodada.** O resto fica para a próxima vez, e o painel avisa ("Faltam N informações").
- **Nunca mostrar comando, caminho de arquivo, JSON ou mensagem de erro técnica.** Se algo der errado, dizer em uma frase o que aconteceu e o que ela pode fazer ("O WhatsApp desconectou. Quer conectar de novo? Leva 2 minutos com o celular na mão.").
- **Toda resposta termina com o que fazer agora e com a próxima frase que ela pode dizer** (ver "Entregar").
- Na dúvida entre perguntar e seguir, seguir com o padrão mais seguro e dizer o que foi assumido.

## De onde vem cada coisa

| No painel | Fonte | Quem mantém |
|---|---|---|
| Nome, status, formato, nível, variante, horário | `alunos/<slug>/contexto.md` (**Nome**, **Como chamar**, **Status**, **Formato**, **Nível**, **Variante do espanhol**, **Dia e horário das aulas**) | `novo-aluno` e esta skill |
| Pacote | **Pacote**, **Aulas restantes no pacote**, **Vence em** | `novo-aluno` e esta skill |
| Pagamento | **Pagamento** (`em dia`, `pendente` ou `atrasado`) | esta skill |
| Data importante | **Prazo ou data importante** (a primeira data escrita na linha, `DD/MM/AAAA` ou `AAAA-MM-DD`) | `novo-aluno` e esta skill |
| Combinados | seção "Tarefas e combinados" (formato abaixo) | esta skill e `tarefas-pam` |
| Renovações e último registro | seção "Histórico" (`AAAA-MM-DD, o que aconteceu`) | esta skill |
| Última aula | a pasta mais recente em `alunos/<slug>/aulas/<AAAA-MM-DD>/` | `tarefas-pam` |
| Tarefa da aula gerada | existe `exercicios/<AAAA-MM-DD>.md` ou `exercicios/fala-<AAAA-MM-DD>/` com a data da última aula ou depois | `tarefas-pam` |
| Cursos | `cursos/<slug>/contexto.md` (**Nome**, **Tipo**, **Status**, **Plataforma** e a seção "Datas") | esta skill e quem cuida dos cursos |
| Receita das aulas e vendas dos cursos | `local/painel/financeiro.json` (só neste computador, formato abaixo) | esta skill, perguntando |
| Quem espera resposta no WhatsApp | `local/whatsapp/` (skill `grupos-whatsapp`), últimos 30 dias | `grupos-whatsapp` sincroniza |
| Alertas soltos | `local/painel/notas.json`: `{"<slug>": {"alertas": ["..."]}}` | esta skill, com ok |
| Ajustes | `local/painel/config.json`: `dias_sem_aula` (padrão 14), `numeros_equipe` (quem mais responde os alunos no WhatsApp), `agendado` | esta skill |

Aluno com **Status** `encerrado` não aparece. Aluno `pausado` aparece no fim da fila e só sobe se tiver pagamento em aberto ou alerta. **Valor em dinheiro nunca vai para o `contexto.md` nem para o Git:** só para `local/painel/financeiro.json`.

### Formato dos combinados

Na seção `## Tarefas e combinados` do `contexto.md`, um por linha, com ` · ` (ponto médio entre espaços) separando as partes:

```
- [ ] Mandar a lista de músicas · professora · até 12/12/2026
- [x] Ler o capítulo 2 · aluno · até 05/12/2026 · feito 04/12/2026
```

Quem e data são opcionais. Combinado feito **não é apagado**: vira `[x]` com `· feito DD/MM/AAAA`.

### Formato do financeiro

```json
{
  "<slug-do-aluno>": {"mensal": 600},
  "cursos": {"<slug-do-curso>": {"2026-12": 3200}}
}
```

- `mensal` é o que o aluno paga por mês pelas aulas. Pacote trimestral de 1500 vira `500`. Aluno que não paga valor fixo fica `0`, para não perguntar de novo.
- Em `cursos`, cada mês (`AAAA-MM`) guarda o que o curso vendeu no mês. Curso que ela não quer acompanhar fica `{"acompanhar": false}`.

### Datas dos cursos

Na seção `## Datas` do `contexto.md` do curso, uma data por linha (o texto em volta vira a descrição):

```
- 10/01/2027 · abertura do carrinho
- 2027-01-17: fechamento do carrinho
- 20/01/2027 · primeira aula ao vivo da turma
```

Curso com **Status** `fechado` não entra na agenda. Datas nos próximos 7 dias sobem para "o que fazer agora".

## Prioridade dos alunos

Cada aluno recebe o motivo mais grave:

| Peso | Motivo | Selo |
|---|---|---|
| 90 | Pagamento atrasado | Urgente |
| 85 | Pacote venceu | Urgente |
| 80 | Aula dada há até 3 dias sem tarefa gerada | Urgente |
| 75 | Pacote sem aulas restantes | Atenção |
| 70 | Combinado atrasado, ou esperando resposta no WhatsApp há 3 dias ou mais | Atenção |
| 65 / 58 | Pacote vence em até 3 / até 7 dias | Atenção |
| 60 | Aula dada há 4 a 14 dias sem tarefa gerada | Atenção |
| 55 | Pagamento pendente, data importante em até 14 dias, esperando resposta há mais de 24 h, ou alerta | Atenção |
| 52 | Combinado vence em até 2 dias | Atenção |
| 50 | Restam 1 ou 2 aulas no pacote | Atenção |
| 40 | Sem aula registrada há mais de 14 dias (só para quem já tem aula registrada) | Acompanhar |
| 35 | Pacote vence em até 14 dias, ou data importante em até 30 dias | Acompanhar |
| 10 / 0 | Pausado / nada pendente | Em dia |

Empate: a data mais próxima (vencimento, data importante ou combinado) vem primeiro.

## Comandos

`PY` é o Python do sistema (`python` no Windows, `python3` no Mac). Rodar da raiz do workspace.

```bash
PY .claude/skills/painel-alunos/scripts/montar.py                  # monta o painel e imprime "o que fazer agora"
PY .claude/skills/painel-alunos/scripts/montar.py --diagnostico    # o que falta, com a pergunta pronta (JSON)
PY .claude/skills/painel-alunos/scripts/agendar.py [--hora 07:30]  # agenda o painel (Windows)
PY .claude/skills/painel-alunos/scripts/agendar.py --remover       # tira o agendamento
```

## Passo a passo: "atualiza meu painel"

### 1. Conferir o que falta

Rodar `montar.py --diagnostico`.

- Se vier `setup`: dizer que antes do painel é preciso configurar o negócio e oferecer rodar o `/setup` agora. Parar aqui se ela não quiser.
- Se vier `sem_alunos`: oferecer cadastrar os alunos ativos com a skill `novo-aluno` ("Me manda o nome e um resumo de cada aluno ativo, pode ser vários de uma vez"). Montar o painel mesmo assim.

### 2. Trazer o que é novo (sem perguntar)

- **WhatsApp:** se existir `local/whatsapp/sessao.sqlite3`, rodar a sincronização da skill `grupos-whatsapp` (passo 1 dela, timeout 600000). Se der erro de sessão, não travar: seguir sem atualizar e, no fim, oferecer reconectar.

### 3. Montar

Rodar `montar.py`. A saída traz o resumo, **O QUE FAZER AGORA**, a fila e quantas informações faltam.

### 4. Completar o que falta (até 3 perguntas)

Se ela pediu "completa meu painel", ou se o diagnóstico tem itens obrigatórios, fazer as perguntas do `--diagnostico` na ordem, **uma por mensagem**, usando o texto do campo `pergunta`. Com cada resposta:

| `tipo` | Onde gravar |
|---|---|
| `pagamento` | Linha **Pagamento** do `contexto.md` do aluno: `em dia`, `pendente` ou `atrasado` |
| `pacote` | Linha **Pacote** (ex.: `8 aulas por mês`, `mensal`, `trimestral`, `avulsa`) |
| `vencimento` | Linha **Vence em**, no formato `AAAA-MM-DD` |
| `aulas_restantes` | Linha **Aulas restantes no pacote**, só o número |
| `valor_mensal` | `local/painel/financeiro.json`, `{"<slug>": {"mensal": 600}}`. Converter para o valor por mês se ela disser outro período. "Não" grava `0`. Nunca no `contexto.md` |
| `sem_cursos` (opcional) | Criar `cursos/<slug>/contexto.md` a partir de `cursos/_template/contexto.md` para cada curso, preenchendo só o que ela disse (**Nome**, **Tipo**, **Status**, **Plataforma**, datas) |
| `whatsapp` (opcional) | Só se ela disser sim: seguir a skill `grupos-whatsapp` (instalação, passos 1 e 2) e voltar para o passo 3 |
| `vendas_curso` (opcional) | `local/painel/financeiro.json` > `cursos` > `<slug>` > `"AAAA-MM"` do mês atual. "Não" grava `{"acompanhar": false}` |

Perguntas opcionais só entram depois das obrigatórias e só uma por rodada. Se ela disser "depois" ou "não sei", passar para a próxima e não insistir na mesma rodada. Depois das respostas, rodar `montar.py` de novo.

### 5. Entregar

1. Abrir o painel no navegador: `start "" painel/index.html` no Windows, `open painel/index.html` no Mac.
2. Responder no chat neste formato, curto, sem caminho de arquivo:

```
Painel atualizado e aberto no navegador.

**O que fazer agora**
1. <item 1 da saída>
2. <item 2>
3. <item 3>

**Hoje:** <N> alunos ativos · <N> tarefas a gerar · <N> pagamentos em aberto · <N> pacotes vencendo · <N> renovações no mês · <R$ X>/mês das aulas

Você pode me dizer: "dei aula pro ...", "... renovou", "... pagou", "anota um combinado" ou "completa meu painel".
```

3. Se o primeiro item for uma tarefa a gerar, oferecer na hora: "Quer que eu gere a tarefa da aula de <aluno> agora?" (skill `tarefas-pam`).
4. **Agendamento (oferecer uma vez):** se `local/painel/config.json` não tiver `agendado` nem `agendamento_recusado`, perguntar no fim: "Quer que o painel se atualize e abra sozinho todo dia às 7h30, sem precisar me pedir?". Sim: rodar `agendar.py` (outra hora, se ela pedir). Não: gravar `"agendamento_recusado": true` no `config.json` e não perguntar mais.
5. **Compartilhar (só se pedirem):** publicar como Artifact **privado** no claude.ai, com o arquivo `painel/index.html`, e entregar o link. Avisar que a página tem nome de aluno e valores: não mandar para aluno nem postar. Nunca publicar em site aberto.

## Atalhos do dia a dia

Pedidos curtos que a skill resolve sem rodar o fluxo inteiro. Converter data relativa ("sexta", "dia 15") em data absoluta. Se o nome bater com dois alunos, perguntar qual. Depois de cada um, rodar `montar.py` e responder em uma linha com o que mudou e o próximo item de "o que fazer agora".

| Ela diz | O que fazer |
|---|---|
| "dei aula pro X hoje" | **Aulas restantes no pacote** menos 1 (se o número existir) e linha no Histórico `AAAA-MM-DD, aula dada`. Se não houver pasta da aula em `aulas/`, oferecer gerar a tarefa com a `tarefas-pam` |
| "X renovou" / "X renovou o pacote de 8 aulas" | **Aulas restantes** = o novo pacote, **Vence em** = a nova data (perguntar se ela não disse), linha no Histórico `AAAA-MM-DD, renovou: <pacote>` (é ela que conta como renovação do mês). Perguntar se já pagou e, se o valor mudou, atualizar o `financeiro.json` |
| "X pagou" | **Pagamento:** `em dia` e linha no Histórico `AAAA-MM-DD, pagou` |
| "X está devendo" / "X não pagou" | **Pagamento:** `pendente` (ou `atrasado`, se já passou do combinado) |
| "anota um combinado: mandar a música pro X até sexta" | Acrescentar a linha em "Tarefas e combinados" no formato acima. Mostrar a linha gravada |
| "mandei / fiz o combinado X" | Marcar `[x]` e acrescentar `· feito DD/MM/AAAA` (hoje). Se vários combinam, listar e perguntar qual |
| "X vai pausar" / "X voltou" | **Status:** `pausado` / `ativo` e linha no Histórico |
| "X saiu" / "encerrei com X" | **Status:** `encerrado` e linha no Histórico (o aluno sai do painel). Confirmar antes |
| "X agora paga 700 por mês" | Atualizar `local/painel/financeiro.json` |
| "o curso X vendeu 3.200 este mês" | `financeiro.json` > `cursos` > `<slug>` > mês atual |
| "a turma X abre dia 10" / "o carrinho fecha dia 17" | Linha na seção "Datas" do `contexto.md` do curso |
| "quanto entra por mês?" / "quem está devendo?" | Rodar `montar.py` e responder com os números, sem abrir o navegador |
| "agenda o painel" / "para de abrir o painel sozinho" | `agendar.py` / `agendar.py --remover` |

## Regras

- O painel é interno. Não mandar para aluno.
- `painel/index.html`, `painel/status.json` e tudo em `local/` ficam fora do Git: são refeitos a cada rodada ou são dados pessoais.
- Valores em dinheiro só em `local/painel/financeiro.json`. Nunca no `contexto.md`, nunca em commit.
- "Esperando resposta no WhatsApp" é uma pista, não uma cobrança: a conversa pode ter seguido na aula ou por outro canal.
- Visual novo (outra cor, outra fonte): mudar os tokens com a skill `design-system`, não o script.
