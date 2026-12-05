---
name: novo-aluno
description: Cadastra um aluno novo. Pede o contexto (nível, variante do espanhol, objetivo, formato, pacote e pagamento, WhatsApp), cria a pasta em `alunos/<nome>/` com o `contexto.md` e as pastas de aulas e exercícios e, se o conector do Google Drive estiver ligado, cria a pasta do aluno no Drive, conferindo antes se já existe. Também cadastra vários alunos de uma vez a partir de uma lista. Use quando alguém disser "novo aluno", "cadastrar aluno", "adicionar aluno", "entrou aluno novo", "fechou com <aluno>", "cria a pasta do <aluno>", "cadastra meus alunos" ou rodar /novo-aluno.
---

# novo-aluno

Esta skill cria a pasta de um aluno:

```
alunos/<slug>/
  contexto.md      a fonte de verdade sobre o aluno (lida pela tarefas-pam, painel-alunos, documento e grupos-whatsapp)
  aulas/           uma pasta por aula: <AAAA-MM-DD>/transcricao.md
  exercicios/      as tarefas de casa
  documentos/      PDFs do aluno
```

A pasta `alunos/` fica só neste computador (fora do Git do kit público): é dado pessoal.

---

## Passo a passo

### 1. Perguntar o nome

> "Qual o nome do aluno?"

Montar um slug em kebab-case minúsculo, sem acento (ex.: "João Pedro Araújo" → `joao-pedro-araujo`). Se já existir
`alunos/<slug>/`, avisar e perguntar se é para atualizar o contexto ou se é outro aluno com o mesmo nome.

**Vários de uma vez:** se a professora mandar uma lista ou planilha, cadastrar um por um com o que veio, sem fazer
as perguntas para cada um, e no fim mostrar uma tabela com o que ficou faltando.

### 2. Pedir o contexto

> "Me conta do aluno do jeito que tiver (pode ser áudio transcrito ou anotação solta). O que ajuda: nível, espanhol
> da América ou da Espanha, para que ele quer o espanhol e se tem alguma data (viagem, entrevista, prova), formato
> (individual, turma, curso), dia e horário das aulas, pacote e quando vence, se o pagamento está em dia, do que ele
> gosta de falar, e o nome da conversa ou do grupo no WhatsApp. O que faltar eu pergunto depois."

### 3. Organizar e salvar

1. Criar `alunos/<slug>/` com `aulas/`, `exercicios/` e `documentos/`, e copiar `alunos/_template/contexto.md`.
2. Preencher com o que a professora enviou, **sem inventar**. Campo sem resposta fica em branco.
3. **Variante do espanhol** é o campo mais importante para a tarefa de casa. Se não veio, perguntar.
4. **Pacote e pagamento:** o tipo de pacote, aulas restantes, vencimento (`AAAA-MM-DD`) e situação (`em dia`,
   `pendente`, `atrasado`). Valor em dinheiro **não** vai no `contexto.md`: gravar só o número em
   `local/painel/financeiro.json` (`{"<slug>": {"mensal": 400}}`), que alimenta a receita do painel.
5. Combinados ("mandar o material", "remarcar a aula de quinta") vão em "Tarefas e combinados":
   `- [ ] O que fazer · Quem · até DD/MM/AAAA`.
6. Dado sensível (saúde, família, religião, problema pessoal) que apareceu: só o mínimo necessário, e se for assunto
   para não usar nos exercícios, anotar em "Assuntos a evitar".
7. Primeira linha do "Histórico": `AAAA-MM-DD, cadastro`.

### 4. Pasta no Google Drive (opcional)

A pasta-mãe dos alunos está em `_contexto/empresa.md`, na linha `**Drive (pasta de alunos):**`. Se estiver vazia e
a professora usa o Drive, perguntar o link uma vez e salvar lá.

Se o conector do Google Drive estiver ligado no Claude:
1. Procurar na pasta-mãe se já existe pasta com o mesmo nome (sem acento, sem diferenciar maiúsculas). Se existir,
   não criar: mostrar o link.
2. Com o ok, criar a pasta `[NOME] - Aluno` e, dentro dela, `01 Aulas gravadas`, `02 Materiais`, `03 Tarefas`.
3. Gravar o link na linha `**Drive:**` do `contexto.md`.

Sem o conector: pular e avisar que o link pode ser colado depois na linha `**Drive:**`.

### 5. Confirmar e fechar lacunas

Mostrar onde salvou e listar (no máximo 3) campos importantes que ficaram vazios:

> "Pronto, salvei em `alunos/<slug>/`. Ficou faltando: variante, vencimento do pacote e WhatsApp. Quer preencher agora ou deixa pra depois?"

Não travar o cadastro por causa de campos faltando.

Se já teve aula com o aluno e existe transcrição, oferecer rodar a `tarefas-pam`.

---

## Observações

- Aluno que parou: `**Status:** pausado` ou `encerrado`, com a data no "Histórico". A pasta não é apagada.
- Aluno de turma: o campo **Formato** traz o nome da turma (`turma <nome>`), igual em todos os alunos dela, para o
  painel agrupar.
- Calibrar o tom da conversa pelas `_contexto/preferencias.md`.
