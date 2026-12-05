---
name: pagina-de-vendas
description: Cria a página de vendas de um curso (ou a página de captura de uma lista de espera ou aula gratuita) em HTML, com as cores, fontes e logo da marca da professora, leve (um arquivo HTML e imagens WebP), com botão para o checkout que leva a origem do anúncio, WhatsApp opcional, revisão no navegador (computador e celular) e o passo a passo para pôr no ar. Lê o contexto do curso, pergunta o que faltar e nunca inventa depoimento, número de alunos ou resultado. Use sempre que a professora pedir "página de vendas do curso", "landing page", "página do curso", "página de captura", "lista de espera", "página da aula gratuita", "página de inscrição", "página de obrigado", "atualiza a página do curso" ou rodar /pagina-de-vendas.
---

# Página de vendas

A professora diz qual curso e o objetivo → a skill lê o contexto, pergunta o que falta, propõe a estrutura e o
texto → monta a página → confere no navegador → mostra → ela decide como e quando publicar.

| Arquivo | Pra quê |
|---|---|
| `assets/base.html` | Esqueleto: estilo, efeitos, cabeçalho, rodapé, WhatsApp, aviso de cookies, origem do visitante |
| `assets/secoes-vendas.html` | As seções da página de vendas, na ordem, com o texto entre `[colchetes]` para trocar |
| `assets/secoes-captura.html` | As seções da página de captura (lista de espera, aula gratuita) |
| `assets/secoes.md` | O que vai em cada seção, de onde vem, quando sai, blocos extras, imagens e ícones |
| `scripts/nova.py` | Cria a pasta da página e aplica a marca (tokens, fontes, logo, favicon) |
| `scripts/imagens.py` | Compacta cada imagem em WebP com várias larguras e devolve a tag `<img>` pronta |
| `scripts/revisar.py` | Confere texto, imagens, peso, celular e tira os prints |

Requisitos: Python com `pillow` e `playwright`, e o Chrome ou o Edge instalado (`pip install pillow playwright`).

---

## 1. Juntar o conteúdo

Ler `_contexto/empresa.md`, `_contexto/preferencias.md`, `_contexto/estrategia.md`, `marca/design-guide.md` e
**`cursos/<slug>/contexto.md`**. Se o curso não tiver pasta, criar a partir de `cursos/_template/contexto.md`
com o que ela contar.

Do contexto, a página precisa de:

- **Vendas:** promessa, para quem é e para quem não é, o método, módulos, suporte, preço (à vista e parcelado),
  link de checkout, plataforma, garantia, objeções, depoimentos autorizados, bônus, foto da professora
- **Captura:** tema e promessa da aula, data e hora (com fuso), onde vai ser, para onde vai a inscrição
  (ver a tabela em `secoes.md`), foto da professora

O que faltar, perguntar **numa mensagem só**, já com uma sugestão para ela só confirmar. Também perguntar:
- **WhatsApp na página?** Se sim, o número (fica só na página dela, nunca no código da skill)
- **De onde vem o tráfego** (anúncio, bio do Instagram, e-mail): muda o tom da dobra

**Nunca inventar** depoimento, número de alunos, avaliação, resultado, preço "de", prazo de garantia, bônus ou
escassez. Sem depoimento autorizado, a seção de depoimentos sai. Sem número confirmado, nenhum número entra.

## 2. Propor no chat, antes de montar

Uma mensagem com:

1. **Estrutura:** as seções na ordem (padrão em `secoes.md`), dizendo quais saem e por quê
2. **Texto de cada seção**, escrito para o aluno ideal do curso, no tom de `preferencias.md`
3. **Imagens:** o que precisa (tabela "Imagens" do `secoes.md`). Ver antes o que já existe em `marca/` e oferecer usar

Esperar o ok ou os ajustes. Se ela já mandou tudo pronto e aprovado, seguir direto.

## 3. Montar

```
python .claude/skills/pagina-de-vendas/scripts/nova.py <slug> --tipo vendas
```

| Opção | Pra quê |
|---|---|
| `--tipo vendas` ou `captura` | Qual modelo de seções entra |
| `--whatsapp 55...` | Liga o botão flutuante e o link no rodapé. Sem ela, a página sai sem WhatsApp |
| `--wa-texto "..."` | Mensagem inicial do WhatsApp |
| `--webhook <url>`, `--depois <url>` | Captura: para onde vai a inscrição e o que abre depois (ver `secoes.md`) |
| `--nome "..."` | Nome da marca no cabeçalho e no rodapé (padrão: `**Nome:**` de `_contexto/empresa.md`) |
| `--tema claro`, `escuro` ou `auto` | Claro é o padrão. `auto` segue o celular de quem visita |

Cria `paginas/<slug>/` com `index.html`, `logo.webp`, `favicon.png` e `img/`. O slug é o curso
(`espanhol-do-zero`); página de captura leva o motivo (`espanhol-do-zero-lista`, `aula-gratuita-marco`).

**Marca.** Cores e fontes vêm de `marca/design-system/tokens.css` (copiadas para dentro do HTML), o logo de
`marca/logos/logo.png` (no tema escuro, `logo-claro.png`) e o ícone da aba de `marca/logos/selo.png`. Sem logo,
o cabeçalho mostra o nome em texto. Se a marca mudar depois (skill `design-system`), atualizar a página com:
```
python .claude/skills/pagina-de-vendas/scripts/nova.py --atualizar-marca paginas/<slug>
```
Nunca escrever cor ou fonte fixa no HTML: usar as classes `pg-*` e as variáveis `--pg-*`, que vêm dos tokens.

**Imagens**, uma chamada por imagem (salvar o que ela mandar numa pasta de trabalho antes):
```
python .claude/skills/pagina-de-vendas/scripts/imagens.py paginas/<slug> <arquivo> <nome> [opções]
```
As opções de cada imagem estão na tabela "Imagens" do `secoes.md`. A foto da dobra leva `--hero --og`
(gera também `img/og.jpg`, a imagem que aparece quando o link é compartilhado). Colar a tag `<img>` que o
script imprime dentro da moldura (`pg-photo`) e o `<link rel="preload">` no lugar do comentário `PRELOAD_HERO`.

**Preencher o `index.html`:**

| O quê | Onde |
|---|---|
| `{{TITULO}}` | Título da aba e do compartilhamento, até uns 60 caracteres |
| `{{DESCRICAO}}` | Uma frase, até uns 155 caracteres |
| `{{OG_IMAGEM}}` | `img/og.jpg` (depois de publicar, trocar pelo endereço completo) |
| `{{CHECKOUT}}` | Link de checkout do `contexto.md`, nos botões com `data-pg-checkout` |
| `{{MARCA_NOME}}` | Só se o `nova.py` não achou o nome |
| `[colchetes]` | Todo o texto das seções |

**Pixel e rastreamento** (se ela usar): colar o código no `<head>`, no lugar indicado, com `type="text/plain"
data-pg-consent-script`. Ele só carrega depois do "Entendi" do aviso de cookies (o aviso só aparece se houver
script). A página já dispara `InitiateCheckout` no clique do checkout, `Contact` no WhatsApp e `Lead` na
inscrição. O pixel da página tem que ser o mesmo da plataforma e dos anúncios.

## 4. Regras da página

1. **Um arquivo HTML** com CSS e JS dentro. Só entram de fora as fontes dos tokens e as imagens. Nada de
   biblioteca, jQuery ou construtor de página
2. **Toda imagem passa pelo `imagens.py`**: WebP, `srcset`, `width` e `height`, `loading="lazy"` fora da dobra
3. **Celular primeiro**: a maior parte de quem chega por anúncio está no celular
4. **Um objetivo por página**: vendas leva ao checkout; captura leva à inscrição. O mesmo botão se repete
5. **Texto** (`_contexto/preferencias.md`): frases curtas, sem travessão, sem emoji, sem promessa que ela não
   cumpre ("fluente em 30 dias"). Título com só a primeira letra maiúscula
6. **Prova só real**: depoimento autorizado, número confirmado. Escassez só se for verdade (data ou vaga real)
7. **Acessibilidade**: `alt` em toda foto com conteúdo, um `h1` só, botões com texto que diz o que acontece

## 5. Revisar

```
python .claude/skills/pagina-de-vendas/scripts/revisar.py paginas/<slug> --prints <pasta temporária>/prints-<slug>
```

Corrigir tudo o que sair como PROBLEMA (marcador ou `[colchete]` sobrando, checkout sem link, travessão,
rolagem lateral no celular, erro no console). Olhar as folhas de contato (`desktop-N.jpg`, `celular-N.jpg`) com
o Read: texto cortado, foto mal recortada, seção vazia, botão escondido, contraste ruim.

Meta: até 15 requisições, até 600 KB, CLS 0, sem rolagem lateral no celular.

## 6. Mostrar

Mandar os prints da primeira tela (`desktop-dobra.jpg` e `celular-dobra.jpg`) e um link local para ela navegar:
rodar em segundo plano `python -m http.server 8765 --directory paginas/<slug>` e mandar `http://localhost:8765/`.
Ajustar o que ela pedir e revisar de novo.

## 7. Pôr no ar (só com o ok dela)

A skill **não publica sozinha**. A página só vai ao ar quando a professora aprovar, e pelo caminho que ela
escolher. Opções, da mais simples para a mais completa:

| Caminho | Como | Bom para |
|---|---|---|
| **Netlify Drop** | Entrar em `app.netlify.com/drop` e arrastar a pasta `paginas/<slug>`. Sem conta, o site é temporário; com a conta grátis, fica no ar, ganha um endereço `.netlify.app` e aceita domínio próprio. Para atualizar, arrastar a pasta de novo na aba "Deploys" do site | Começar rápido, sem hospedagem |
| **Hospedagem própria** | No painel da hospedagem do site dela (gerenciador de arquivos ou FTP), criar a pasta `<slug>` dentro da pasta pública do site e enviar todo o conteúdo de `paginas/<slug>/`. Endereço: `seudominio.com.br/<slug>/` | Quem já tem site e domínio |
| **GitHub Pages** | Criar um repositório **público e separado**, só para as páginas (nunca o repositório deste workspace). Enviar os arquivos, e em Settings > Pages escolher "Deploy from a branch", `main`, pasta raiz. Endereço: `<usuario>.github.io/<repositorio>/` | Quem já usa GitHub; aceita domínio próprio |
| **Plataforma do curso** | Se o construtor de páginas da plataforma tiver um bloco de HTML personalizado, dá para colar o `index.html`, mas em geral as imagens não sobem junto: elas precisam estar em outro endereço. Conferir na plataforma antes. Se não der, publicar por um dos caminhos acima e cadastrar o link como página de vendas do produto | Quem quer tudo na plataforma |

Antes de publicar: abrir de novo no celular, clicar no botão de checkout e conferir se vai para o produto certo.

Depois de publicar:
1. Trocar `img/og.jpg` no `og:image` pelo endereço completo (`https://.../img/og.jpg`) e publicar de novo, para a
   foto aparecer quando o link for compartilhado no WhatsApp
2. Testar o link com `?utm_source=teste` no fim e conferir se o checkout recebeu o `utm_source=teste`
3. Página de teste ou rascunho no ar: pôr `<meta name="robots" content="noindex, nofollow">` no `<head>`
4. Anotar o endereço em `cursos/<slug>/contexto.md`, na linha `**Página de vendas:**`, e o dia no `## Histórico`

Atualizar a página é editar o `index.html`, revisar e publicar de novo pelo mesmo caminho.
