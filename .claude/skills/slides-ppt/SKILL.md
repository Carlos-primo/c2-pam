---
name: slides-ppt
description: Transforma uma apresentação HTML (slides de aula, aula ao vivo, webinar, apresentação de curso, por exemplo os de `materiais/`) em PowerPoint (.pptx) mantendo o visual (cores, fotos, cards, gráficos, degradês), as animações de entrada, a transição entre slides e o roteiro nas notas, com o texto editável. O HTML fica intacto; o PPT é uma segunda versão, com as fontes do design system para instalar. Use sempre que pedirem "transforma em PowerPoint", "versão em PPT", "exporta os slides da aula para pptx", "converte o HTML em slides do PowerPoint", "preciso desses slides no PowerPoint", "manda a aula em PPT", "abre isso no Google Apresentações" ou rodar /slides-ppt, mesmo sem dizer "HTML". Não use para criar uma apresentação do zero (isso é outra skill) nem para PDF (skill documento).
---

# Slides em PPT

Converte uma apresentação HTML de palco fixo (`#stage` de 1280x720, slides em `.slide`, roteiro em `data-notes`)
num .pptx que parece o HTML e anima como ele.

**Como o conversor pensa:** o navegador mede tudo e o PowerPoint só monta.
- O fundo de cada slide e cada bloco animado viram imagem, "fotografada" no Chrome sem o texto. Cards, ícones,
  gráficos SVG, fotos com degradê e sombras saem idênticos ao HTML.
- Todo texto vira caixa de texto nativa e editável, na mesma posição, fonte, cor, espaçamento, degradê e brilho.
- Cada bloco animado (`.rv` ou qualquer elemento com animação de entrada) entra com o mesmo atraso e duração do
  HTML: "Flutuar para dentro" quando sobe, "Esmaecer" quando só aparece e "Revelar" quando cresce.

## Formato esperado do HTML

```html
<html lang="es">
<div id="stage">                                   <!-- palco fixo, 1280x720 -->
  <section class="slide" data-notes="o que falar neste slide">...</section>
  <section class="slide">...</section>
</div>
```

- As setas do teclado trocam de slide (ou a classe `on` marca o slide atual).
- Fontes e cores vêm de `marca/design-system/tokens.css`. Ao criar slides de aula novos em HTML, siga esse formato
  e esses tokens: aí a conversão sai sem ajuste.
- Página sem palco fixo (site responsivo, página de vendas) não serve. Avise.

## Passo a passo

### 1. Achar a apresentação

- Slides de aula e de aula ao vivo ficam em `materiais/`. Se o pedido não deixar claro qual é, liste os `.html` de
  `materiais/` e pergunte.
- **Converta sempre o arquivo que está no disco.** Se o HTML mudou depois de um PPT antigo, avise que o PPT antigo
  está desatualizado.
- Veja se já existe um `.pptx` na pasta. Compare a data dele com a do HTML.
- **Nunca edite o HTML.** O pedido é uma segunda versão, não uma substituição.
- Se a apresentação pede senha ao abrir, procure uma versão aberta do HTML. Se não houver, peça a senha e passe com
  `--senha` (ver passo 3). Não grave a senha em arquivo nem a repita na conversa.

### 2. Instalar (uma vez por computador)

Precisa de Node 18 ou mais novo, Python 3 e Chrome ou Edge.

```bash
cd .claude/skills/slides-ppt/scripts
npm install --no-audit --no-fund
pip install lxml fonttools
```

- O `npm install` cria `scripts/node_modules/`, que fica fora do Git (`.gitignore` da skill). Cada computador
  instala o seu, porque uma das bibliotecas (sharp) muda de Windows para Mac.
- No Mac, use `python3` e `pip3` no lugar de `python` e `pip`.
- Se o Chrome ou o Edge estiverem num lugar diferente do padrão, defina `CHROME_PATH` com o caminho do executável.

Se `node_modules` não existir quando for converter, rode a instalação antes, sem perguntar.

### 3. Converter

```bash
SK=".claude/skills/slides-ppt"
node "$SK/scripts/converter.js" --html "materiais/<aula>/index.html" \
  --saida "<pasta temporária>/<aula>.pptx" --trabalho "<pasta temporária>/trab-<aula>"
```

- Gere primeiro numa pasta temporária (o scratchpad da sessão ou a pasta temporária do sistema) e copie para o
  destino só no passo 5. O script cria, ao lado do `--saida`, a pasta `fontes/` com os .ttf usados e as licenças.
  Em `--trabalho` ficam os prints do HTML (`ref/`), as imagens (`img/`) e o `relatorio.json`.
- No final ele imprime o número de slides, de entradas animadas e de loops, e as fontes usadas. Se aparecer um
  bloco `Avisos:`, leia cada linha (ficam também no campo `avisos` do `relatorio.json`).
- **Idioma do corretor:** `--idioma es-ES` (ou `es-MX`, `es-AR`, `pt-BR`). Sem a opção, usa o `lang` do `<html>`
  ("es" vira es-ES, "pt" vira pt-BR) e, se não houver, pt-BR. Para aula de espanhol com slides em espanhol, use a
  variante da turma ou do aluno, senão o PowerPoint sublinha tudo como erro.
- Ajustes, se a apresentação fugir do padrão: `--palco "#stage"`, `--slide ".slide"`, `--grupo ".rv"` (blocos
  extras a animar), `--notas data-notes`, `--esconder "#controls,#notes,#rotate"` (interface que não vai pro PPT),
  `--sem-fontes` e `--senha "..."`.

**Google Apresentações:** se o PPT for aberto no Google (Drive), gere também uma versão com `--google` e salve como
`<aula>-google.pptx`. O Google ignora "não quebrar linha", espaçamento entre letras, degradê no texto e brilho, e
os títulos quebram ou encavalam. Com `--google`, o texto que tem esses efeitos fica na imagem (continua animando) e
o resto continua editável. Pergunte onde vão abrir o arquivo. Se não souberem, entregue as duas versões.

### 4. Conferir antes de entregar

"Rodou sem erro" não basta: um slide inteiro pode sair errado sem mensagem nenhuma. Faça as checagens:

```bash
python "$SK/scripts/qa.py" "<pasta temporária>/<aula>.pptx"
node "$SK/scripts/previa.js" --pptx "<pasta temporária>/<aula>.pptx" --trabalho "<pasta temporária>/trab-<aula>"
```

- **qa.py:** procura o que faz o PowerPoint recusar o arquivo ou estraga o texto: XML inválido, `<a:pPr>` no meio do
  parágrafo, cor-sentinela que sobrou, caractere que a fonte não tem (acento, ñ, ¿, ¡) e texto saindo do slide.
  Sai com código 1 se houver ERRO. Corrija antes de seguir.
- **previa.js:** redesenha o PPT no navegador com as fontes reais e gera `trab-<aula>/previa/comparar-NN.jpg`, com o
  HTML em cima e o PPT embaixo, mais a diferença por slide em `diferenca.json`.
  - **Abra e olhe** os slides que passaram de 1% de diferença e, por amostragem, mais 2 ou 3.
  - Procure bloco faltando, texto fora do lugar, quebra de linha diferente e foto ausente.
  - Diferença baixa mas conteúdo faltando nos dois lados (HTML e PPT) indica animação não detectada.
- **Validador oficial:** se a skill `pptx` estiver instalada, rode também o `validate.py` dela
  (`find ~/.claude -name validate.py -path "*pptx*office*" 2>/dev/null | head -1`). Se não achar, siga sem ele.

LibreOffice e PowerPoint não são necessários para a conferência.

### 5. Entregar

- **Destino padrão:** a mesma pasta do HTML, ou onde pedirem. Nome do arquivo:
  1. Se já existe um .pptx na pasta, use o mesmo nome e pergunte antes de sobrescrever. Não deixe dois .pptx da
     mesma apresentação.
  2. Se não existe, use `<nome da pasta da apresentação>.pptx`.
- **Copie a pasta `fontes/` inteira junto com o .pptx**, mesclando com a que já existir.
- **Não faça commit nem push sem perguntar.**
- Na resposta, em tópicos curtos:
  - onde está o arquivo;
  - o que veio igual: visual, animações de entrada, transição, roteiro nas notas e texto editável;
  - o que mudou (ver "Limitações"), só o que vale para essa apresentação;
  - que é preciso **instalar as fontes da pasta `fontes/`** no computador que vai apresentar (Windows: clique
    direito > Instalar; Mac: dois cliques > Instalar fonte). Sem elas, o PowerPoint troca a fonte e o visual muda.
    Para levar a outra máquina: Arquivo > Opções > Salvar > "Incorporar fontes no arquivo" (no Windows);
  - que vale **passar a apresentação uma vez no PowerPoint antes da aula**: a prévia é fiel, mas não é o PowerPoint.

## Fontes

- `assets/fontes/` traz Inter, Source Serif 4 e JetBrains Mono, as fontes do `tokens.css` padrão. As três têm
  licença SIL Open Font License (OFL): podem ser distribuídas junto do PPT. As licenças estão na mesma pasta.
- `fontes.json` liga família e peso do CSS ao nome que o PowerPoint usa e ao arquivo.
- **Trocou a fonte do design system?** Baixe os .ttf estáticos da fonte nova (de preferência OFL, do Google Fonts
  ou do site do autor), coloque em `assets/fontes/` com a licença (`LICENSE-<Fonte>.txt`) e registre no
  `fontes.json`. Use o nome da família como o Windows mostra ao instalar. Fonte fora do `fontes.json` gera aviso:
  o PPT sai com o nome dela, mas sem arquivo para entregar.

## Limitações (o que não passa para o PPT)

- **Efeitos de mouse** (hover, dicas em gráfico, cliques, quiz interativo): não existem no PowerPoint.
- **Áudio e vídeo embutidos no HTML:** não vão para o PPT. Insira à mão no PowerPoint, se precisar.
- **Gráficos e ícones** viram imagem: ficam idênticos, mas o número do gráfico não é editável.
- **Loops grandes** (um halo que "respira") ficam parados. Só o ponto pequeno que pisca vira loop.
- **Barra de progresso:** aparece no tamanho certo em cada slide, mas não desliza.
- **Desfoque de fundo** (backdrop-filter): some.
- **Entradas feitas com `transition`** (e não `animation`): o elemento aparece já no lugar, sem animar.

## Erros que já aconteceram (e como a skill evita)

1. **Texto com trechos de estilos diferentes** (ex.: "Hoy **he** comido"). O pptxgenjs grava `<a:pPr>` no meio do
   parágrafo e o PowerPoint acusa arquivo corrompido. O conversor corrige e o `qa.py` confere.
2. **Texto marcado como inglês**, com o corretor sublinhando tudo. O conversor troca pelo idioma de `--idioma`.
3. **Bloco animado sumindo do PPT.** Desligar as animações para fotografar devolve os elementos ao estado inicial,
   invisível. O conversor acelera as animações para 1 ms e fotografa o estado final, em qualquer classe.
4. **Slide errado na foto:** a transição ainda mostrava o slide anterior. O conversor espera a transição acabar.
5. **HTML editado depois do PPT pronto.** Sempre converta o arquivo atual e, se o HTML mudou, ofereça gerar de novo.
6. **Fontes que o PowerPoint não tem:** Inter, Source Serif 4 e JetBrains Mono não vêm no Windows nem no Mac. A
   skill entrega os .ttf em `fontes/` e a entrega pede para instalar.
7. **.webp, máscara, filtro e degradê de CSS:** o PowerPoint não lê. Tudo isso vira imagem renderizada pelo Chrome.
8. **Caixa de texto saindo da borda do slide:** o conversor limita a largura e o `qa.py` aponta.
9. **Prévia com fonte errada:** página montada em memória não carrega fonte local. A prévia grava o HTML em arquivo.
10. **"Slides deformados" no Google Apresentações:** o PPT estava certo para o PowerPoint, mas foi aberto no Google,
    e os títulos quebraram em duas linhas e se sobrepuseram. A prévia não pega isso. A correção é o `--google`.
11. **Título serifado mais largo no PPT.** O Google Fonts entrega a Source Serif 4 com tamanho ótico automático, que
    desenha título grande mais estreito. O PowerPoint só tem o .ttf estático. O conversor desliga o tamanho ótico
    antes de medir, e HTML e PPT ficam iguais.
12. **Arquivo que não abre pelo Drive.** Entradas de pasta dentro do .pptx atrapalham serviços na nuvem. O conversor
    tira essas entradas.

## Arquivos da skill

- `scripts/converter.js`: o conversor (medição, fotos, montagem e pós-processamento).
- `scripts/comum.js`: navegador, mapa de fontes e XML das animações, usado pelos dois scripts.
- `scripts/previa.js`: prévia lado a lado e diferença por slide.
- `scripts/qa.py`: checagens que bloqueiam a entrega.
- `scripts/package.json`: versões travadas das bibliotecas.
- `assets/fontes/`: fontes OFL, licenças e `fontes.json`.
