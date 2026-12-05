---
name: tarefas-pam
description: Gera a tarefa de casa de espanhol depois de uma aula, pelo método da professora Pam. A partir da transcrição da aula (colada, arquivo, Meet, Zoom ou link do Fathom), lista os erros do aluno, acha as palavras e estruturas em que ele mais erra e monta exercícios de fala, de escrita e de entretenimento (obras para ouvir, ler e ver), para corrigir junto na próxima aula. Os exercícios falados viram uma página com um botão de áudio por frase (vozes nativas, normal ou lento) que pode ir para o aluno num arquivo só. Use sempre que alguém disser "tarefas pam", "/tarefas-pam", "gera a tarefa do <aluno>", "exercícios da aula de hoje", "exercícios com base nos erros", "tarefa de espanhol", "lição de casa", "exercícios para o meu aluno", "o que o <aluno> estuda até a próxima aula", "monta exercícios falados com áudio", ou colar a transcrição de uma aula.
---

# tarefas-pam

O método da Pam: pega a transcrição da conversa com o aluno, levanta os erros, vê onde ele mais erra e cria
exercícios exatamente ali. A tarefa tem três partes: **fala**, **escrita** e **entretenimento** (obras que o aluno
deveria ouvir, ler e ver). A professora corrige junto com o aluno na aula seguinte, por isso **a tarefa não traz
respostas**.

```
achar o aluno e a aula → guardar a transcrição → listar os erros → escolher as palavras foco
→ escrever a tarefa (fala, escrita, entretenimento) → montar a página de áudio → mostrar e entregar
```

## Antes de começar

**Qual aluno e qual aula.** Pergunte o nome se não veio. Leia `alunos/<slug>/contexto.md`; se o aluno não tem pasta,
ofereça a skill `novo-aluno` (dá para cadastrar só com nome, variante e nível e seguir). A aula padrão é a de hoje
ou a mais recente em `alunos/<slug>/aulas/`.

**Variante do espanhol.** Está na linha `**Variante do espanhol:**` do `contexto.md`. Se estiver vazia, pergunte e
grave. Ela muda palavras, tempos verbais, vozes e obras.
- Quando a variante é Espanha e uma correção só vale na América ("hoy hablé" × "hoy he hablado", "ustedes" ×
  "vosotros"), escreva a forma da Espanha e avise numa linha, para a professora decidir.
- O curso da escola da Pam é latino (vocabulário rio-platense). Na dúvida, siga o que ela ensinou.

**O que a professora já ensinou vale acima de tudo.** Leia `alunos/<slug>/professora-ensinou.md` (se existir) e as
referências desta skill. Nunca sugira a forma que ela trocou.

**De onde vêm os erros** (use a primeira fonte que existir):

| Fonte | Onde |
|---|---|
| Correções já feitas (o C2Pilot grava durante a aula) | `alunos/<slug>/aulas/<AAAA-MM-DD>/correcoes.md` (tabela: disse, o certo, por quê) e `resumen.md` |
| Transcrição da aula | `alunos/<slug>/aulas/<AAAA-MM-DD>/transcricao.md` |
| Transcrição colada no chat, arquivo (.txt, .docx, .vtt do Meet ou Zoom) | copie para `aulas/<data>/transcricao.md` antes de começar |
| Link do Fathom | leia pelo conector do Fathom, se estiver ligado; senão peça o texto |
| Placar de todas as aulas | `alunos/<slug>/placar.md` |

**Na transcrição, só conta a fala do aluno.** Identifique quem é a professora e quem é o aluno pelos nomes ou pelo
contexto (quem corrige, quem pergunta). A fala da professora nunca vira erro. Transcrição automática erra palavras:
só liste o erro que você tem certeza que foi do aluno, não do reconhecimento de voz. Na dúvida, deixe de fora.

**Onde salvar:**
- `alunos/<slug>/aulas/<data>/correcoes.md`: a tabela de erros da aula (se ainda não existir).
- `alunos/<slug>/placar.md`: erros acumulados de todas as aulas, com quantas vezes cada um apareceu.
- `alunos/<slug>/exercicios/<data>.md`: a tarefa completa.
- `alunos/<slug>/exercicios/fala-<data>/`: a página dos exercícios falados (`index.html`, `audio/`, `fala.json`).

## 1. Listar os erros

Junte as correções da aula com o placar acumulado e conte quantas vezes cada erro apareceu.
- **Tabela de erros**, do mais repetido para o menos: "Dijo | Lo correcto | Veces". Fala em português no meio do
  espanhol conta como erro e entra em primeiro lugar quando aparece muito.
- **Estruturas que se repetem**: agrupe os erros por tema (ir **a** + infinitivo, para que + subjuntivo, lugar do
  pronome, un/uno, muy/mucho, expressões fixas, hablar × decir...). É aqui que o aluno ganha mais: um exercício de
  estrutura corrige vários erros de uma vez.
- **Palavras foco**: 6 a 8 palavras ou expressões em que ele mais erra. Elas aparecem em todos os exercícios.

Atualize a linha `**Erros que mais se repetem:**` do `contexto.md` (só os 3 a 5 principais). O `placar.md`:
se existir `alunos/<slug>/erros.json`, quem mantém é o C2Pilot (refaz a cada aula): só leia. Sem C2Pilot,
atualize o `placar.md` você.

## 2. Escrever a tarefa

Em espanhol, porque a professora lê e corrige junto. Frases curtas, do dia a dia e do mundo do aluno (trabalho,
viagens, o que ele contou na aula, os "Assuntos que rendem conversa" do `contexto.md`). Use as frases que o próprio
aluno errou: ele reconhece e lembra. Calibre a dificuldade pelo **Nível** do `contexto.md`.

Fora da tarefa: política, religião, os "Assuntos a evitar" do `contexto.md` e qualquer assunto pessoal ou sensível
que apareceu na conversa. A tarefa vai para o aluno e pode ir para a tela durante a aula.

Estrutura do arquivo (adapte as quantidades ao que a aula rendeu):

```markdown
# Ejercicios de <aluno> · clase del <DD/MM/AAAA>
(uma linha: de onde vieram os erros, sem respostas, corregimos juntos en la próxima clase)

## 1. Mis errores
(tabela de erros · tabela de estruturas · "Las palabras foco")

## 2. Ejercicios de habla (con <professora>)
2.1 Dilo tres veces: 6 a 8 frases certas com as palavras foco
2.2 Pronunciación: 3 a 5 palavras da aula com transcrição SEO e o alerta
2.3 Responde con "Creo que...": 4 a 6 perguntas que obrigam a usar as palavras foco
2.4 Palabras prohibidas: falar 2 minutos; a professora marca cada palavra errada que escapar
2.5 Um minuto falando de um tema dele, com uma lista de palavras obrigatórias

## 3. Ejercicios de escritura
3.1 Completa (10) · 3.2 Corrige la frase (frases dele) · 3.3 Traduce al español (frases do dia a dia dele)
· 3.4 um exercício da estrutura que mais falhou · 3.5 mensagem curta usando as palavras foco

## 4. Entretenimiento
(tabela: obra | qué es | por qué te sirve | ejercicio), da variante certa

## 5. Para la próxima clase
(2 ou 3 combinados)
```

**Pronúncia:** use o sistema SEO da escola (`references/pronuncia-seo.md`). Transcreva só quando tiver certeza.
Na variante Espanha, quando a palavra tem Z, CE ou CI, avise que na Espanha esse som sai com a língua entre os dentes.

**Entretenimento:** escolha em `references/obras.md`, da variante do aluno. Só obra que você sabe que existe e é da
variante certa; não diga que uma obra "tem muito" de uma palavra sem ter conferido. O exercício é anotar quando a
palavra aparece.

## 3. Página dos exercícios falados

O aluno ouve cada frase e repete. A página tem um botão de áudio por frase, duas vozes nativas, velocidade normal ou
lenta, "Practicar seguido" (toca, espera ele repetir, passa para a próxima), cronômetros e contadores para a
professora marcar na aula.

1. Escreva `fala.json` com as frases dos exercícios 2.1 a 2.5, no formato de `assets/exemplo-fala.json`:
   - `dilo`, `pronuncia` (`audio` é o que a voz fala: a palavra e uma frase curta com ela), `preguntas`
     (`inicios` e `itens`), `prohibidas` (`no`, `si`, `ejemplo`), `pitch` (`obligatorias` e um `modelo`).
   - Cada `id` é único na página inteira (d1, p1, q1, f1, t1...). `chave` é única por aula e aluno
     (ex.: `habla-ana-2026-12-05`), porque é onde o navegador guarda as marcas.
   - Seção sem conteúdo pode ficar de fora: a página esconde.
2. Gere os áudios e a página. Precisa do pacote `edge-tts`, num ambiente só deste computador em `local/tts`
   (crie na primeira vez):
   ```bash
   # Windows
   python -m venv local/tts && local/tts/Scripts/pip install edge-tts
   local/tts/Scripts/python .claude/skills/tarefas-pam/scripts/montar_fala.py fala.json alunos/<slug>/exercicios/fala-<data> --variante america --embutir
   # Mac
   python3 -m venv local/tts && local/tts/bin/pip install edge-tts
   local/tts/bin/python .claude/skills/tarefas-pam/scripts/montar_fala.py fala.json alunos/<slug>/exercicios/fala-<data> --variante america --embutir
   ```
   - `--variante`: `america` (Dalia, México, e Tomás, Argentina) ou `espanha` (Elvira e Álvaro).
   - `--embutir`: põe os áudios dentro do `index.html`. Fica um arquivo só (uns 1 a 2 MB) que o aluno abre no
     celular ou no computador. Use sempre que a página for para o aluno.
   - `--cor #RRGGBB`: troca o ciano dos botões pela cor de destaque da marca (`marca/design-guide.md`). A página é
     escura: use uma cor clara e viva; o script avisa se a cor for escura demais.
   - `--refazer`: gera de novo áudios que já existem (depois de mudar uma frase).
   - Só o texto das frases vai para o serviço de voz da Microsoft. Nome e dados do aluno não vão.
3. Se a ferramenta de publicar artifacts do Claude existir nesta sessão, dá para publicar a pasta como página
   (`index.html` e cada `audio/*.mp3` com o mesmo caminho, título "Ejercicios de habla <DD/MM>", ícone `audio`)
   e mandar o link. Sem ela, o arquivo embutido basta.

## 4. Entregar

Mostre no chat a tarefa inteira, o caminho do arquivo e da página, e diga numa linha o que você não conferiu (por
exemplo, a frequência das palavras nas obras ou um trecho confuso da transcrição).

Ofereça, sem fazer sozinho:
- **PDF da tarefa** com a marca, pela skill `documento` (modelo de material de aula).
- **Mensagem para o aluno** pronta para o WhatsApp, curta, no tom de `_contexto/preferencias.md`, com o que fazer
  até a próxima aula e o arquivo da página em anexo. Só é enviada pela professora (ou com o ok dela).
- Registrar no `contexto.md` do aluno, em "Histórico": `AAAA-MM-DD, aula: <tema>; tarefa gerada`, e descontar
  uma aula em `**Aulas restantes no pacote:**` (se o campo tiver número). O painel usa as duas coisas.

Quando a professora corrigir algo da tarefa ("com ele é vosotros", "essa palavra eu ensino diferente"), pergunte se
salva em `alunos/<slug>/professora-ensinou.md` (vale só para o aluno) ou nas referências desta skill (vale para todos).
