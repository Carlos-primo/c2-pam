---
name: editar-video
description: Limpa a gravação bruta de um vídeo (aula gravada, aula do curso, aula ao vivo gravada, Reel, vídeo de vendas) e devolve um corte pronto para publicar. Tira os trechos que a professora marcou falando um marcador (por padrão "abacaxi azul"), apara pausas medindo o áudio de verdade, corta repetição quando pedirem e monta a troca de câmera quando ela gravou tela e rosto ao mesmo tempo. Funciona com o Palmier Pro (Mac, com tela) ou com a skill video-use (ffmpeg, sem tela, Windows ou Mac). Use quando pedirem "edita esse vídeo", "limpa a gravação", "tira os erros da aula", "corta as pausas", "tira os trechos que eu marquei", "deixa o Reel pronto", "monta a troca tela e rosto", "marcador falado" ou rodar /editar-video.
---

# Editar vídeo

Pega a gravação bruta e devolve **um vídeo limpo**: erros fora, pausas aparadas, troca de câmera montada, emendas
que não quebram a explicação.

A ideia central: **você marca o erro falando, na hora da gravação.** Errou, fala o marcador ("abacaxi azul"),
respira e refaz a frase. Não para a gravação, não anota tempo, não pensa em edição. Depois a skill acha os
marcadores na transcrição, resolve onde começa e termina cada corte e aplica.

Dois editores possíveis. A skill decide o corte, o editor executa.

| | **Palmier Pro** | **video-use** |
|---|---|---|
| O que é | editor com tela, conectado ao Claude por MCP | ffmpeg sem tela, skill de código aberto |
| Precisa | Mac + app | Windows ou Mac, `ffmpeg` |
| Unidade | quadros da fonte | segundos |
| Vantagem | você revisa com o olho e sobra um projeto editável | roda em qualquer computador, do começo ao fim |

---

## Onde ficam os vídeos

- Vídeo é pesado: **nunca dentro do repositório**. Trabalhe na pasta onde o bruto está (Downloads, Drive,
  pasta de gravações) ou em `local/videos/<AAAA-MM-DD>-<tema>/`, que fica fora do Git.
- O corte final, o `REGISTRO-CORTES.md` e a transcrição ficam na mesma pasta do bruto.
- **Aula ao vivo com aluno é dado pessoal.** Transcreva com o Whisper local. Só use AssemblyAI ou ElevenLabs
  (serviços externos) nesse vídeo se a professora autorizar ou se estiverem em `templates/ferramentas/catalogo.md`.
  Aula do curso e Reel sem aluno podem ir para o serviço externo, se houver chave.

## Configuração (primeira vez)

Se não existe `config.json` na pasta da skill, faça a configuração **conversando**, uma pergunta de cada vez.
Copie o `config.example.json` e preencha. O `config.json` fica fora do Git (cada computador tem o seu).

1. **Qual frase você fala quando erra?** Explique o critério antes de perguntar: precisa ser algo que **nunca
   aparece no conteúdo**, nem em português nem em espanhol. Numa aula de espanhol, "pato amarillo", cores, números,
   comidas e animais soltos são vocabulário de aula e cortariam trecho bom. Sugestão: **"abacaxi azul"**. É
   absurdo, tem sílabas fortes e sai parecido na transcrição em português ou em espanhol ("abacachi azul"), e a
   busca aceita essas variações. "Corta" ou "erro" são ruins: você fala sem querer. Se ela escolher um marcador
   novo, avise que só vale a partir da **próxima** gravação.
2. **Teste do marcador.** Peça uma gravação curta (10 segundos) falando uma frase, o marcador e a frase de novo.
   Transcreva e rode o `find-markers.py`. Se não achar, troque o marcador antes de gravar a aula inteira.
3. **Quantos níveis de volta?** Um marcador já resolve (volta uma frase). Dois dão controle: um para "volta pouco"
   e outro para "volta muito, às vezes o bloco inteiro" (sugestão: "girafa azul"). Mais que dois raramente vale.
4. **Idioma principal da fala:** `es` ou `pt`. Vídeo misto: o idioma em que ela fala mais.
5. **Pausas.** 0.5 agressivo (Reel), 0.6 equilibrado, 0.8 conservador. Em aula, a pausa para o aluno repetir em voz
   alta é de propósito: prefira 0.8 ou pergunte. Dá para mudar depois.
6. **Cortar repetição não marcada?** Padrão `nao`: se ela já marca o que quer fora, procurar repetição só gera
   pergunta sobre coisa que ela quis manter. Em aula, repetir é método. Só ligue se ela pedir.
7. **Editor e transcrição.** Detecte antes de perguntar (seção abaixo). Só pergunte se houver os dois ou nenhum.

Grave o `config.json` e mostre o que ficou. Da segunda vez em diante, **leia o config e não pergunte nada disso**.

## Detectar o ambiente

- `ffmpeg` no PATH? Sem ele nada roda. Windows: `winget install ffmpeg`. Mac: `brew install ffmpeg`.
- Python: no Windows o comando é `python`; no Mac, `python3`. Os exemplos abaixo usam `python`.
- Palmier: `claude mcp list` mostra `palmier-pro` conectado?
- video-use: `~/.claude/skills/video-use/` existe? Instalação:
  `git clone https://github.com/browser-use/video-use ~/.claude/skills/video-use` e, dentro dela, `pip install -e .`
- Transcrição: há chave no `.env` da skill (copiado do `.env.example`)? `python -c "import faster_whisper"` ou
  `python -c "import whisper"` passa? Sem nenhum: `pip install faster-whisper` (mais rápido em computador sem placa
  de vídeo; o `openai-whisper` também serve).

Achou um editor só, use e avise. Achou os dois, pergunte. Nenhum: explique as duas opções e o custo de cada uma.

---

## As 4 tarefas (nesta ordem)

Cada uma muda as coordenadas da seguinte, por isso a ordem importa.

0. **Multicâmera** (se houver 2 ou mais fontes sincronizadas): montar a troca de câmera.
1. **Marcadores**: tirar os erros marcados falando.
2. **Pausas**: aparar silêncio medindo o ÁUDIO, nunca a transcrição.
3. **Repetição**: pulada por padrão.

Nos comandos, `SK=".claude/skills/editar-video"`.

## Fase 0: mapear e transcrever

Leia `backends/palmier.md` ou `backends/video-use.md` e siga o mapeamento de lá. Depois:

```bash
# Palmier (quadros), ou a transcrição do próprio app (ver backends/palmier.md)
python "$SK/helpers/transcribe.py" bruto.mp4 --unit frames --fps 30 --idioma es -o flat.txt

# video-use (segundos)
python "$SK/helpers/transcribe.py" bruto.mp4 --unit ms --idioma es -o flat.txt
```

**Mande a transcrição para um subagente.** Aula de 30 min dá 5.000 a 6.000 palavras. Se isso entra no seu contexto,
falta espaço para decidir os cortes. O subagente devolve o caminho do arquivo. **Guarde o flat original**: tudo
depois depende dele.

> **Whisper:** o padrão é `--modelo medium`, porque tempo ruim vira corte ruim. `base` roda em ~0,1x a duração do
> vídeo, mas o tempo por palavra derrapa feio; `medium` é várias vezes mais lento e bem mais preciso. Para só LER a
> transcrição (achar assunto, escolher trecho), `--modelo base` resolve. Com Whisper, **a verificação da fase 5 é
> obrigatória**: é ela que pega o marcador que vazou.

## Fase 1: multicâmera (opcional)

Só com 2 ou mais fontes. Rode `python "$SK/helpers/check-sync.py" fonte1 fonte2`. Se reprovar, avise e edite uma
fonte só. Não tente sincronizar na marra.

Aprovado, decida a troca. É **decisão editorial**: pergunte se não for óbvio. Um padrão que funciona para tela +
rosto: rosto na abertura e no encerramento, tela quando ela mostra slide ou exercício, rosto de novo nas explicações
longas (onde a tela fica parada).

Faça a troca **coincidir com um corte de marcador** quando der: a emenda já existe ali, e a troca some.

Monte o mapa `[[início, fim, "fonte"], ...]` cobrindo `0 -> total`, sem buraco, e entregue ao editor.

## Fase 2: marcadores

```bash
python "$SK/helpers/find-markers.py" flat.txt --config "$SK/config.json" --fps 30
```

Cada grupo (cluster) = um corte. Para resolver cada um:

- **Início do corte = o `endFrame` da última palavra boa ANTES do erro.** Não o início dela. O `find-markers.py` já
  dá o número certo, rotulado, mas no TEXTO do contexto as palavras aparecem como `palavra@início`, e usar esse
  início come a última palavra boa. É o erro mais comum e só aparece no vídeo final.
- **Fim do corte = o início da primeira palavra boa da retomada.** A frase refeita quase sempre repete as palavras
  de antes do erro. Corte onde elas batem.
- **Volta longa volta MAIS.** Às vezes o bloco inteiro. Se um conteúdo **reaparece depois** (ela explica de novo),
  estenda o corte para cobrir a primeira passada toda. Confirme procurando a frase repetida no flat. Caso clássico:
  o encerramento refeito do zero, em que só a última tentativa fica.
- **Sempre corte em fim de frase.**

**Marcador de erro ou marcador no conteúdo?** Se o vídeo FALA do marcador (ela explica o método de gravação) ou fala
direto com quem edita ("essa parte é exemplo, não corta"), o marcador faz parte do conteúdo e **fica**. Só o
contexto palavra a palavra resolve isso, então leia. O `find-markers.py` lista SUSPEITAS para isso.

**Mostre o plano antes de cortar.** Tabela: tempo, tipo, o que sai, como fica a emenda. Corte errado só aparece
depois de renderizar, e refazer custa mais que perguntar.

## Fase 3: pausas

```bash
DUR=$(ffprobe -v error -show_entries format=duration -of csv=p=0 bruto.mp4)
bash "$SK/helpers/detect-silences.sh" bruto.mp4 -30 0.35 sil.txt
python "$SK/helpers/silences-to-ranges.py" sil.txt --limiar 0.6 --fps 30 --max "$DUR"
# --max é a duração em SEGUNDOS. Todo parâmetro de tempo é em segundos;
# só a saída muda de unidade (--unit frames para o Palmier, --unit s para o video-use).
```

**Nunca meça pausa pela transcrição.** O tempo da transcrição é uma estimativa, não uma medida do áudio: erra para
os dois lados e muda de motor para motor. O `silencedetect` do ffmpeg lê o áudio de verdade.

O `--merge-gap` (padrão 0.15) junta silêncios que o ffmpeg partiu por causa de um estalo ou respiração no meio da
pausa. **Não aumente sem pensar:** o script só vê os tempos, não ouve, e juntar por cima de fala APAGA a palavra sem
avisar. Medido num vídeo real de 12 min: 0.7 comia 21 palavras, 0.3 comia 3, 0.15 nenhuma.

Cuidado em aula: pausa longa pode ser ela esperando o aluno repetir, escrevendo no quadro ou mostrando um slide em
silêncio. Em vídeo com muita tela ou exercício, conservador é mais seguro que agressivo.

## Fase 4: repetição (pulada por padrão)

Só roda se `config.redundancia` for `perguntar` ou se ela pedir na hora ("tá repetindo alguma coisa?").

Quando rodar: mande para um subagente a transcrição **final** (depois dos cortes, com tempo) para listar repetição
de sentido distante e quase igual. Ele devolve rótulo, ocorrências com tempo e qual manter. **Mostre e ela decide.**
Em aula, repetir a mesma estrutura é método: nunca corte repetição sozinho.

## Fase 5: aplicar, verificar, exportar

1. **Junte os cortes** (marcadores + pausas + repetição aprovada) numa lista só, ordenada e sem sobreposição. O
   editor recebe tudo numa chamada. Para o video-use, converta com `ranges-to-keep.py`.
2. **Verifique.** Palmier: transcrição real da timeline. video-use: transcreva de novo o resultado. Nos dois: rode o
   `find-markers.py` de novo e confirme **zero marcador restante**, e leia as emendas. O marcador vaza: quando cola
   numa palavra que fica, o som começa antes do tempo que a transcrição mostra e sobra um pedaço audível. Só a
   verificação pega.
3. **Tempos para ela conferir:** as trocas de câmera e as emendas maiores. Ela aponta o que ficou torto e você
   ajusta só ali. Com multicâmera, peça para conferir a sincronia da boca numa troca: só o olho garante.
4. **Exporte** pelo editor. Confira com `ffprobe` (duração e `nb_frames`): às vezes o render termina curto e corta o
   fim no meio da frase.
5. **Registro.** Um `REGISTRO-CORTES.md` na pasta do vídeo: os cortes (tempo, tipo, o que saiu), as trocas de
   câmera, duração antes e depois, e a transcrição do vídeo já cortado. Ela serve para legenda, título, descrição
   do Reel, resumo da aula ou carrossel (skill `carrossel`).

---

## Cuidados

- **Corte no FIM da palavra, não no início.** É o erro que mais come palavra boa.
- **Verifique pela transcrição real, não pela reconstrução.** A reconstrução acusa palavra comida que está lá.
- **Marcador vaza na emenda.** Sempre verifique o resultado.
- **Não meça pausa pela transcrição.** Sempre `silencedetect` no áudio.
- **Volta longa volta mais** do que parece. Procure conteúdo repetido.
- **Marcador no conteúdo fica.** Leia o contexto antes de cortar.
- **Transcrição grande estoura o contexto.** Sempre por subagente, sempre em arquivo.
- **Não transcreva de novo uma fonte que não mudou.** Os helpers guardam cache. Use o cache.

## Referência rápida

| Item | Valor |
|---|---|
| Marcadores | no `config.json`, com busca tolerante (toda transcrição erra o marcador) |
| Início do corte | `endFrame` da última palavra boa (NÃO o `@início` do contexto) |
| Fim do corte | `startFrame` da 1ª palavra boa da retomada |
| Grupo | marcadores a até 12 palavras = 1 corte (`--gap` para mudar) |
| Pausas | `silencedetect=noise=-30dB:d=0.35`, limiar 0.6 s, merge-gap 0.15 s |
| Repetição | pulada por padrão |
| Aplicar | lista ordenada sem sobreposição, 1 chamada |
| Verificar | `find-markers.py` no resultado, zero marcador restante |
| Ordem | mapear -> multicâmera -> marcadores -> pausas -> (repetição) -> aplicar -> verificar -> exportar |

## Créditos

Adaptada de **Editar Video Ratos**, da [Ratos de IA](https://ratosdeia.com.br), licença
[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Alterações e detalhes no `README.md`; licença no `LICENSE`.
O editor sem tela usa a skill [video-use](https://github.com/browser-use/video-use), da Browser Use (MIT).
