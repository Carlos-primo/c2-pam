---
name: setup
description: Configura o workspace da professora pela primeira vez. Faz uma entrevista rápida (aulas e formatos, alunos, variante do espanhol, cursos e plataformas, onde as aulas acontecem, redes, tom de voz, foco atual), preenche `_contexto/empresa.md`, `_contexto/preferencias.md` e `_contexto/estrategia.md` e protege os dados dos alunos (o kit veio de um repositório público). Use quando a pessoa rodar /setup, mencionar "configurar o sistema", "primeira vez", "preencher contexto" ou "configuração inicial".
---

# /setup: configuração inicial do workspace

Esta skill é executada uma vez, na primeira entrada no workspace. Faz uma entrevista curta e preenche os arquivos de contexto.

---

## Passo 0: proteger os dados (o kit é público)

```bash
git remote get-url origin
```

- Se apontar para o repositório público do kit (`c2-pam`), explicar:
  > "Esse repositório é o kit público, de onde você baixou as skills. Teus dados e os dos teus alunos ficam só neste
  > computador e nunca vão para lá. Se quiser backup no GitHub, eu te ajudo a criar um repositório **privado** teu."
- Perguntar se pode desvincular agora (`git remote rename origin kit`): assim um `git push` nunca manda nada para o
  kit, e dá para buscar atualizações das skills com `git pull kit main`.
- Se ela quiser o repositório privado: criar em github.com/new (marcar **Private**), depois
  `git remote add origin <link>` e gravar o link na linha `**Repositório:**` de `empresa.md`.
- A pasta `alunos/` fica fora do Git pelo `.gitignore`. Só num repositório privado dela, e se ela pedir, dá para
  tirar essa linha.

---

## Antes de começar

1. Cumprimentar e explicar:

   > "Vou te fazer algumas perguntas rápidas pra configurar o sistema pro teu negócio. Leva uns 10 minutos. Depois
   > disso, todo trabalho aqui já chega com contexto: teus alunos, teus cursos, tua marca e o teu jeito de ensinar."

2. **Uma pergunta por vez.** Esperar a resposta e só depois passar pra próxima.

3. Ler `_contexto/*.md` antes. Se algo já estiver respondido, pular.

---

## Bloco 1: o negócio

### Pergunta 1: perfil

> "Você trabalha **sozinha** ou tem **equipe** (outros professores, suporte, editor de vídeo, social media)?"

Ler o perfil correspondente como referência interna (sem mostrar):
- sozinha → `templates/perfis/agents-md-professora-solo.md`
- equipe → `templates/perfis/agents-md-escola.md`

### Pergunta 2: nome

> "Qual o nome que você usa profissionalmente, e o da escola ou marca, se tiver?"

### Pergunta 3: formatos

> "Como você ensina hoje? (aula individual, turma ao vivo, curso gravado, mentoria, comunidade) E quantos alunos ativos tem em cada formato?"

### Pergunta 4: variante

> "Você ensina o espanhol de qual região? América Latina, Espanha ou as duas, conforme o aluno?"

Explicar que cada aluno tem a variante dele no cadastro, e que isso muda as frases, os áudios e as obras das tarefas.

### Pergunta 5: método

> "Você tem um método ou material próprio? (currículo de aulas, apostilas, sistema de pronúncia) Se quiser, pode me mandar os arquivos depois e eu uso como referência."

Se ela tiver um sistema de pronúncia diferente do que está em `.claude/skills/tarefas-pam/references/pronuncia-seo.md`,
anotar e oferecer ajustar a referência depois. Manual e apostila completos são material dela: guardar em
`materiais/` só se o repositório não for público.

### Pergunta 6: aulas

> "Onde as aulas acontecem (Meet, Zoom, outro)? Elas ficam gravadas ou transcritas (por exemplo, pela transcrição do Meet ou pelo Fathom)?"

Explicar que a tarefa de casa sai da transcrição: quanto mais fácil ela chegar, melhor.

---

## Bloco 2: cursos e vendas

### Pergunta 7: produtos

> "Quais cursos ou produtos você vende hoje? Nome, preço e onde vende (Hotmart, Kiwify, Eduzz, Hubla, outra)."

Para cada produto, oferecer criar `cursos/<slug>/contexto.md` a partir de `cursos/_template/contexto.md` (pode ser
depois, com calma).

### Pergunta 8: redes

> "Quais redes você usa para divulgar (Instagram, YouTube, TikTok)? Me passa o @ principal."

### Pergunta 9: equipe (só se tiver equipe)

> "Quem trabalha com você? Nome e função de cada pessoa."

### Pergunta 10: Google Drive

> "Os materiais dos alunos ficam no Google Drive? Se sim, me passa o link da pasta onde ficam as pastas dos alunos."

---

## Bloco 3: comunicação

### Pergunta 11: tom de voz

> "Como você gosta de falar com os alunos e com o público? (próxima, divertida, didática, direta) E com que idioma: português, espanhol ou misturando?"

### Pergunta 12: o que evitar

> "Tem alguma palavra, estilo ou assunto que você **não** quer ver no que eu escrever? (ex.: emojis, textos longos, gírias, algum tema)"

---

## Bloco 4: foco atual

### Pergunta 13: prioridade

> "O que é prioridade pra você nos próximos 30 a 60 dias? (ex.: organizar os alunos, lançar um curso, abrir turma, postar com constância, tirar a tarefa de casa do papel)"

### Pergunta 14: datas (opcional)

> "Tem algum lançamento, turma ou data importante pra registrar?"

---

## Salvar

Mostrar um **resumo curto** das respostas e perguntar:

> "Tudo certo? Salvo assim ou quer ajustar algo?"

Com o ok, preencher (sem reformatar a estrutura dos arquivos):

- `_contexto/empresa.md`: todos os campos da estrutura atual
- `_contexto/preferencias.md`: tom de voz, idioma, o que evitar (somar às linhas que já estão lá), estilo
- `_contexto/estrategia.md`: fase (inferida), prioridade principal, o que pode esperar, contexto com prazo (datas sempre absolutas)

Se ela tiver um repositório privado ligado, perguntar se pode fazer o commit (`chore: contexto inicial`). Se o
`origin` ainda for o kit público, **não** fazer commit nem push.

---

## Próximos passos (mostrar ao final)

> "Pronto, o sistema está configurado. Próximos passos, na ordem que eu sugiro:
> 1. **Identidade visual:** diga "cria meu design system" pra montar cores, fontes e logo de tudo que é visual.
> 2. **Alunos:** diga "novo aluno" pra cada aluno ativo (dá pra mandar vários de uma vez).
> 3. **Tarefa de casa:** depois da próxima aula, cole a transcrição e diga "gera a tarefa do <aluno>".
> 4. **Cursos:** diga "cadastra meu curso <nome>" pra cada produto; depois dá pra pedir a página de vendas e os carrosséis.
> 5. **Painel:** diga "atualiza meu painel" pra ver os alunos por prioridade e os números do negócio.
> 6. **WhatsApp (opcional):** diga "puxa os grupos do WhatsApp" pra ver o que ficou sem resposta com alunos e turmas."

---

## Regras

0. **Instrução nova vai no `AGENTS.md`, nunca no `CLAUDE.md`.**
1. **Uma pergunta por vez.**
2. **Não inventar respostas.** Campo sem resposta fica vazio ou `[a definir]`.
3. **Sem emojis** nas perguntas.
4. **Confirmar antes de salvar.**
5. **Datas relativas viram absolutas** (usar a data de hoje como referência).
6. **Nada de dado do negócio ou de aluno vai para o kit público.**
