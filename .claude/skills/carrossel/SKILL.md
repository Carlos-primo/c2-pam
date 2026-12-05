---
name: carrossel
description: Cria um carrossel para o Instagram a partir de um Reel (dela ou de referência) ou de um texto, ideia ou tema, pensado para quem ensina espanhol e vende cursos (erro comum, falso cognato, vocabulário, pronúncia, bastidor da aula, prova social, chamada para curso). Com link, baixa o vídeo e transcreve no próprio computador (Whisper). Escreve o roteiro no tom dela, manda o planejamento slide a slide para aprovar no chat e só depois monta os slides 1080x1350 com as cores e fontes da marca, entregando os PNGs e a legenda prontos para postar. Use sempre que alguém disser "faz um carrossel", "transforma esse Reel em carrossel", "carrossel sobre <tema>", "post em carrossel", "carrossel desse vídeo", "vira carrossel", mandar um link de Reel pedindo post, ou rodar /carrossel.
---

# carrossel

A entrada é **um link de Reel** ou **um texto** (ideia, tema, rascunho, lista de erros). A skill planeja sozinha e
**para uma vez**: manda o planejamento no chat (estilo, texto e imagem de cada slide, legenda e imagens que faltam)
e só monta os slides depois do ok.

```
link ou tema → (baixa e transcreve) → roteiro + imagens + legenda → planejamento para aprovar
→ monta os slides → confere → entrega PNGs e legenda
```

| Arquivo | Pra quê |
|---|---|
| `scripts/baixar.py` | Baixa o Reel (yt-dlp), transcreve e gera a folha de quadros. Subcomando `quadro` tira um quadro em resolução cheia |
| `scripts/transcrever.py` | Chamado pelo `baixar.py`, roda o Whisper local |
| `scripts/montar.py` | `nova "<tema>"` cria a pasta (entrada por texto). Com a pasta, lê o `roteiro.json`, gera os PNGs e a prévia e confere texto estourado e regras |
| `assets/carrossel.css` | Layout dos slides. Cor e fonte vêm de `marca/design-system/tokens.css` |
| `references/roteiro.md` | Formato do `roteiro.json`: tipos de slide, campos, marcação, fotos |
| `references/formatos.md` | Formatos que funcionam para professor de espanhol e cuidados com a língua |

Tudo fica em `conteudo/<AAAA-MM-DD>-<tema>/`: `01.png`, `02.png`..., `legenda.md`, `roteiro.json`, `img/` e, se veio
de Reel, `transcricao.md`. Vídeo, áudio, prévia e HTML ficam em `.trabalho/`, que não precisa ir para o Git.

---

## Instalação (uma vez)

Precisa de Python 3.10 ou mais novo. No Mac, troque `python` por `python3`.

```
python -m pip install playwright pillow           # sempre (monta os slides)
python -m pip install yt-dlp faster-whisper       # só para carrossel a partir de Reel
```

- **Navegador:** usa o Google Chrome ou o Edge instalados. Sem nenhum dos dois: `python -m playwright install chromium`
- **ffmpeg** (só para Reel): Windows `winget install Gyan.FFmpeg`; Mac `brew install ffmpeg` (precisa do Homebrew)
- **Whisper:** na primeira transcrição baixa o modelo `medium` (cerca de 1,5 GB) e depois roda sem internet. Em
  computador mais lento, usar `--modelo small`
- **Fontes:** vêm do Google Fonts pelo `tokens.css`. Sem internet, o slide sai com a fonte do sistema e o script avisa
  em `fontes_sem_carregar`

Se algum comando faltar, o próprio script diz o que instalar. Fazer a instalação pela pessoa, com o ok dela.

---

## 1. Entrada

**Link de Reel:**

```
python .claude/skills/carrossel/scripts/baixar.py "<link>" [--tema "<tema>"] [--idioma auto|pt|es]
```

Leva cerca de 1 min para um Reel de 1 min. Rodar em segundo plano se o vídeo for longo. Devolve a `pasta`, a
`transcricao.md` e a `folha_de_quadros`. Sem `--tema`, a pasta sai `<data>-reel-<codigo>`: depois do ok do
planejamento, renomear para `<data>-<tema>`.

- `--idioma auto` (padrão) detecta trecho a trecho, bom para vídeo que mistura português e espanhol. Se a
  transcrição vier ruim, rodar de novo com `pt` ou `es`
- `erro: nao_baixou`: post privado ou o Instagram bloqueou. Pedir o arquivo .mp4 (salvar em
  `<pasta>/.trabalho/video.mp4`) ou seguir só com o texto que a pessoa colar
- O Whisper erra nome próprio e palavra em espanhol dita no meio do português. Corrigir no roteiro, nunca copiar o erro
- **Reel de outra pessoa** é referência: usar a ideia e a estrutura, reescrever tudo com as palavras e o método da
  professora, e não usar quadros do vídeo dela nos slides

Ler a `transcricao.md` inteira e abrir a `folha_de_quadros` com o Read. Na folha, o quadro N (da esquerda para a
direita, de cima para baixo, começando em 0) é o segundo `N * intervalo_quadros_s`.

**Texto, ideia ou tema:**

```
python .claude/skills/carrossel/scripts/montar.py nova "5 erros de brasileiro no espanhol"
```

Cria a pasta vazia. Se a ideia estiver vaga, fazer no máximo uma pergunta (para quem é, qual a ação no fim) e seguir.

## 2. Ler o contexto

- `_contexto/preferencias.md`: tom de voz e o que evitar. O carrossel é dela, na voz dela
- `_contexto/estrategia.md`: o que está em foco (lançamento, turma aberta). Puxa o tema e a chamada
- `_contexto/empresa.md`: nome, perfil do Instagram, variante do espanhol que ensina. Vira o `autor` do roteiro.
  Faltando o @, perguntar uma vez e sugerir salvar ali
- `cursos/<slug>/contexto.md`, quando o carrossel chama para um curso: promessa, para quem é, preço, datas, link.
  Tudo que for dito do curso sai daqui
- `marca/design-guide.md`: estilo e o que evitar no visual
- `references/formatos.md`: formatos e cuidados com o espanhol

## 3. Escrever o roteiro

**Estilo:** se ninguém disse, escolher pelo conteúdo e justificar no planejamento:
- `editorial`: ensina (erro e acerto, lista, regra, comparação). É o padrão para aula
- `tweet`: opinião, bastidor, história curta. Texto corrido, pouca estrutura

**Fundo:** `claro` por padrão; `escuro` quando ela pedir ou para variar o feed.

**Estrutura** (5 a 10 slides):
1. **Capa:** o gancho em até 12 palavras. Promessa ou tensão ("Você fala *embarazada* achando que é vergonha?")
2. **Miolo:** uma ideia por slide. Erro comum e falso cognato vão no tipo `troca`. Vindo de Reel, seguir a ordem do
   vídeo, cortar a enrolação da fala e manter as expressões fortes dela
3. **Último slide:** `cta` com uma ação só (ver `references/formatos.md`)

**Regras de texto** (o `montar.py` confere as três primeiras):
- Sem travessão, sem emoji, sem frase inteira em caixa alta
- Espanhol impecável: acento, ¿ e ¡, variante certa. Conferir palavra por palavra
- Nada inventado: regra sem certeza, depoimento, número de alunos ou resultado só se ela mandou
- Nada de "fluência em 7 dias", "método secreto", escassez falsa
- Título curto. Corpo com até umas 45 palavras por slide. Se não couber, dividir o slide

Salvar como `<pasta>/roteiro.json` no formato de `references/roteiro.md`.

## 4. Escolher as imagens

Na ordem de preferência:

1. **Quadro do próprio vídeo dela**: ela falando, um gesto, algo que aparece na tela.
   ```
   python .claude/skills/carrossel/scripts/baixar.py quadro <pasta> <segundo> <nome>
   ```
   Salva em `<pasta>/img/<nome>.jpg`. Reels costumam ter legenda queimada no terço de baixo: usar
   `"foto_posicao": "50% 20%"` para enquadrar o rosto. Conferir o quadro com o Read antes de usar (olho fechado,
   boca torta, borrão: escolher outro segundo)
2. **Fotos que ela mandou** ou que estão em `marca/fotos/`
3. **Pedir** (`"foto": "PEDIR: ..."`): só quando o slide precisa de algo que só ela tem (print de comentário de
   aluno, bastidor da aula, tela do curso)

Nunca imagem gerada por IA ou de banco de imagem sem ela pedir. Nem todo slide precisa de foto: texto forte sobre o
fundo funciona. Uma foto a cada 2 ou 3 slides basta.

Escrever também `<pasta>/legenda.md` no tom dela: primeira linha = gancho, 3 a 6 linhas curtas, a mesma ação do
último slide e 3 a 5 hashtags do nicho. Mesmas regras de texto do roteiro.

## 5. Mandar o planejamento para aprovar

**Não montar nenhum slide antes do ok.** Uma mensagem só no chat, nesta ordem:

1. **Origem** em uma linha: o Reel (do que fala, duração, link da `transcricao.md`) ou a ideia recebida
2. **Estilo e fundo** escolhidos e por quê, em uma linha
3. **Slide a slide**, numerado: tipo, texto exatamente como vai ficar (com a palavra em destaque indicada) e a
   imagem (quadro do vídeo no segundo X, foto tal, sem foto, ou PEDIR)
4. **Imagens que faltam**, se houver: slide, o que é, por que ajuda, formato e onde salvar
   (`<pasta>/img/slide-NN.png`). Imagem colada no chat não vira arquivo: pedir o arquivo. Dizer que o slide pode
   seguir sem ela
5. **Legenda** num bloco de código
6. Fechar com: "Aprova assim ou quer ajustar algo?"

Pedido de ajuste: alterar o `roteiro.json` e a `legenda.md` e mandar só o que mudou. Imagem recebida: trocar o
`"PEDIR: ..."` pelo caminho do arquivo.

## 6. Montar e conferir

```
python .claude/skills/carrossel/scripts/montar.py <pasta>
```

Gera `01.png`, `02.png`... e `.trabalho/previa.jpg`. Abrir a prévia com o Read e olhar slide por slide: texto em cima
de rosto, foto mal cortada, slide vazio demais, destaque em mais de uma palavra.

- `texto_estourado` ou `regras_quebradas`: corrigir o roteiro e rodar de novo. Cortar texto para caber não precisa
  de nova aprovação; mudar o sentido precisa
- `imagens_pendentes` depois do ok: perguntar se segue sem elas ou espera
- `fontes_sem_carregar`: rodar de novo com internet

## 7. Entrega

Responder com:
- O caminho da pasta e da prévia
- O que mudou em relação ao planejamento aprovado, se algo mudou
- A legenda final num bloco de código
- A oferta de gerar no outro estilo ou no outro fundo

Ela posta pelo celular ou pelo computador com os PNGs na ordem e a legenda. Se um dia quiser agendar direto daqui,
dá para ligar uma ferramenta de agendamento de posts a esta skill.
