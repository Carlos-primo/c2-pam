# Seções da página

O `nova.py` já coloca no `index.html` todas as seções do tipo escolhido (`secoes-vendas.html` ou
`secoes-captura.html`), na ordem abaixo. Aqui está o que vai em cada uma, de onde vem o conteúdo e os
blocos extras. Seção sem conteúdo real sai **inteira** (do `<section>` ao `</section>`), e o item do menu
que apontava para ela também.

Regras que valem para todas:

- Cada seção abre com o cabeçalho padrão: `pg-eyebrow` (rótulo curto), `pg-h2` (título), `pg-hairline` (fio)
- Palavra-chave do título dentro de `<strong>`, num elemento com `pg-mark`, ganha o marca-texto da cor da marca.
  No máximo duas por título
- Cards irmãos que entram em cascata levam `pg-reveal` (até uns 8 por grupo)
- Fundo alternado: uma seção sim, outra não, com `pg-section-alt`. Ao apagar uma seção, conferir se a alternância continua
- Ícones só SVG (lista no fim). Nunca emoji ou seta unicode

---

## Página de vendas

| # | Seção | Vem de `cursos/<slug>/contexto.md` | Some quando |
|---|---|---|---|
| 1 | Dobra (`pg-hero`) | Promessa em uma frase, aluno ideal, garantia, acesso | nunca |
| 2 | Para quem é (`#para-quem`) | Aluno ideal, dor principal, "Para quem NÃO é" | nunca (perguntar se faltar) |
| 3 | O método (`#metodo`) | "Por que funciona", diferenciais. 3 a 5 passos | não há método claro |
| 4 | O que tem dentro (`#conteudo-curso`) | Módulos, suporte | nunca |
| 5 | A professora (`#professora`) | `_contexto/empresa.md` e o que ela contar | nunca |
| 6 | Depoimentos (`#depoimentos`) | Depoimentos autorizados | não há depoimento autorizado |
| 7 | Bônus (`#bonus`) | Bônus | não há bônus |
| 8 | Oferta (`#oferta`) | Preço, parcelado, link de checkout, plataforma | nunca |
| 9 | Garantia (`#garantia`) | Garantia | o curso não tem garantia |
| 10 | Perguntas frequentes (`#duvidas`) | Objeções e respostas | nunca (as objeções viram perguntas) |
| 11 | Chamada final | Promessa | nunca |
| | Barra fixa no celular (`pg-barra`) | Nome curto e preço parcelado | página curta |

Detalhes:

- **Dobra.** O botão leva para `#oferta` (quem chega no topo ainda não viu o preço). As duas notas embaixo do
  botão são fatos curtos: garantia, acesso, formato. Foto da professora: ver "Imagens" abaixo.
  Variação sem foto: apagar o `pg-hero__media`, trocar o `pg-split` por `pg-stack pg-center`.
- **Método.** Cada `<li>` do `pg-rail` vira um passo numerado; a linha acende com a rolagem. 3 a 5 passos.
- **Módulos.** Um `<details>` por módulo; o primeiro abre sozinho (`open`). O texto diz o que a pessoa
  **consegue fazer** no fim, não só o assunto. O callout embaixo fala do suporte que existe de verdade.
- **Depoimento.** Texto exatamente como o aluno escreveu, nome como ele autorizou. Depoimento em print
  (WhatsApp, Instagram) entra como imagem:
  ```html
  <figure class="pg-print pg-reveal">
    <!-- <img> do imagens.py --larguras 400,800 --exibe "(min-width: 900px) 340px, 90vw" -->
    <figcaption>[Nome como o aluno autorizou]</figcaption>
  </figure>
  ```
  Antes de pôr print, conferir se o nome e a foto de outras pessoas na conversa estão cobertos.
- **Oferta.** Preço em `pg-preco` (fonte mono). O parcelado vai em destaque se for assim que ela vende; o à
  vista embaixo. Preço "de/por" só se o preço cheio for real e confirmado. O botão tem `data-pg-checkout` e
  o `href` é o link de checkout da plataforma: ao clicar, a página acrescenta as UTMs (e `src`/`sck`) de quem
  chegou pelo anúncio, e dispara `InitiateCheckout` no pixel.
- **Garantia.** O número no selo é o prazo. O texto repete a regra da plataforma, sem prometer mais.
- **Perguntas.** 5 a 8. Começar pelas objeções do `contexto.md`; completar com as de sempre de curso online:
  acesso (por quanto tempo, celular), nível necessário, variante do espanhol (América ou Espanha), certificado,
  suporte, formas de pagamento, como pedir reembolso. Só responder o que está confirmado.
- **Barra fixa.** Aparece no celular depois da dobra e some quando a oferta está na tela. Se a página for curta,
  apagar o bloco.

Número real (alunos, avaliações) que a professora confirmou pode entrar com efeito de contagem:
```html
<div class="pg-stack pg-stack-tight pg-center">
  <span class="pg-preco pg-countup">[1.240]</span>
  <span class="pg-caption">[alunos desde 2021]</span>
</div>
```

Vídeo de vendas (YouTube ou Vimeo): dentro de uma moldura 16:9, logo abaixo da dobra ou no lugar da foto.
```html
<div class="pg-photo pg-ratio-16-9"><iframe class="pg-cover" src="https://www.youtube-nocookie.com/embed/[ID]" title="[Título do vídeo]" loading="lazy" allow="encrypted-media; picture-in-picture" allowfullscreen style="border:0"></iframe></div>
```

---

## Página de captura (lista de espera, aula gratuita)

| # | Seção | O quê |
|---|---|---|
| 1 | Dobra com formulário (`#inscricao`) | Promessa da aula, data e hora absolutas, onde vai ser, formulário |
| 2 | O que vai aprender (`#aprender`) | 3 temas da aula |
| 3 | A professora | Curta: foto quadrada e duas frases |
| 4 | Chamada final | Convite e data, botão para `#inscricao` |

**Para onde vai a inscrição** (perguntar à professora):

| Caso | Como fica |
|---|---|
| Ferramenta de e-mail ou automação com webhook (recebe POST em JSON) | `--webhook <url>`. O formulário envia nome, e-mail, WhatsApp, origem e UTMs |
| Grupo de WhatsApp ou Telegram da lista | `--depois <link do grupo>`: depois de enviar, abre o grupo |
| Sem ferramenta e sem grupo | `--whatsapp <número>`: o formulário abre o WhatsApp dela com o nome da pessoa |
| Só um botão para o grupo, sem formulário | trocar o `<form>` por `<a class="pg-btn pg-btn-primary pg-btn-lg pg-btn-full" href="[link do grupo]">[Entrar no grupo]</a>` |
| A ferramenta dá um formulário pronto (código para colar) | colar o código no lugar do `<form>` e conferir no print se ficou legível |

Campos: pedir só o que ela vai usar. Lista de espera costuma ser nome e e-mail, ou nome e WhatsApp.
O `name` de cada campo vira a chave no webhook. Apagar o `label` e o `input` do campo que sair.

Lista de espera de curso fechado: trocar o rótulo para "Lista de espera", a data da aula pela data prevista de
abertura (se houver) e o texto de confirmação para "Você vai ser avisado quando abrir".

**Página de obrigado** (opcional): `nova.py <slug>-obrigado --tipo captura`, apagar a dobra com formulário e
deixar só um título ("Inscrição confirmada"), o próximo passo e o botão do grupo. Usar o link dela no `--depois`.

---

## Imagens

| Imagem | Formato pedido | Comando (`imagens.py <pasta> <arquivo> <nome> ...`) |
|---|---|---|
| Dobra: foto da professora | Vertical, rosto e ombros, luz boa, 1080 px ou mais | `--hero --og --recorte 4:5 --topo --larguras 480,720,1080 --exibe "(min-width: 900px) 460px, 90vw" --classe pg-cover --alt "[Nome], professora de espanhol"` |
| Seção da professora | Vertical (vendas) ou quadrada (captura), outra foto se tiver | `--recorte 4:5 --topo --larguras 480,840 --exibe "(min-width: 900px) 420px, 90vw" --classe pg-cover` (captura: `--recorte 1:1`) |
| Print de depoimento | Print sem corte, com autorização | `--larguras 400,800 --exibe "(min-width: 900px) 340px, 90vw"` |
| Foto pequena no depoimento | Quadrada, autorizada | `--recorte 1:1 --topo --larguras 96 --exibe 48px` |

Sem foto da professora, usar a variação sem foto da dobra. Banco de imagem e foto gerada por IA não entram.

---

## Ícones (Lucide, traço 2)

Embrulho: `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">[miolo]</svg>`.
Mais ícones em `marca/icones/` (abrir o SVG e copiar o miolo).

| Ícone | Miolo |
|---|---|
| arrow-right | `<path d="M5 12h14M12 5l7 7-7 7"/>` |
| check | `<path d="M20 6 9 17l-5-5"/>` |
| x | `<path d="M18 6 6 18M6 6l12 12"/>` |
| chevron-down | `<path d="m6 9 6 6 6-6"/>` |
| message-circle | `<path d="M7.9 20A9 9 0 1 0 4 16.1L2 22Z"/>` |
| mic | `<path d="M12 2a3 3 0 0 0-3 3v7a3 3 0 0 0 6 0V5a3 3 0 0 0-3-3Z"/><path d="M19 10v2a7 7 0 0 1-14 0v-2M12 19v3"/>` |
| book-open | `<path d="M2 3h6a4 4 0 0 1 4 4v14a3 3 0 0 0-3-3H2zM22 3h-6a4 4 0 0 0-4 4v14a3 3 0 0 1 3-3h7z"/>` |
| headphones | `<path d="M3 14h3a2 2 0 0 1 2 2v3a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2v-7a9 9 0 0 1 18 0v7a2 2 0 0 1-2 2h-1a2 2 0 0 1-2-2v-3a2 2 0 0 1 2-2h3"/>` |
| video | `<path d="m22 8-6 4 6 4V8Z"/><rect width="14" height="12" x="2" y="6" rx="2"/>` |
| users | `<path d="M17 21v-2a4 4 0 0 0-4-4H5a4 4 0 0 0-4 4v2"/><circle cx="9" cy="7" r="4"/><path d="M23 21v-2a4 4 0 0 0-3-3.87M16 3.13a4 4 0 0 1 0 7.75"/>` |
| calendar | `<rect width="18" height="18" x="3" y="4" rx="2"/><path d="M16 2v4M8 2v4M3 10h18"/>` |
| clock | `<circle cx="12" cy="12" r="10"/><path d="M12 6v6l4 2"/>` |
| globe | `<circle cx="12" cy="12" r="10"/><path d="M2 12h20M12 2a15.3 15.3 0 0 1 4 10 15.3 15.3 0 0 1-4 10 15.3 15.3 0 0 1-4-10 15.3 15.3 0 0 1 4-10z"/>` |
| award | `<circle cx="12" cy="8" r="6"/><path d="M15.48 12.89 17 22l-5-3-5 3 1.52-9.11"/>` |
| shield-check | `<path d="M20 13c0 5-3.5 7.5-7.66 8.95a1 1 0 0 1-.67-.01C7.5 20.5 4 18 4 13V6a1 1 0 0 1 1-1c2 0 4.5-1.2 6.24-2.72a1.17 1.17 0 0 1 1.52 0C14.51 3.81 17 5 19 5a1 1 0 0 1 1 1z"/><path d="m9 12 2 2 4-4"/>` |
| lock | `<rect width="18" height="11" x="3" y="11" rx="2"/><path d="M7 11V7a5 5 0 0 1 10 0v4"/>` |
| gift | `<rect x="3" y="8" width="18" height="4" rx="1"/><path d="M12 8v13M19 12v7a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2v-7M7.5 8a2.5 2.5 0 0 1 0-5C11 3 12 8 12 8s1-5 4.5-5a2.5 2.5 0 0 1 0 5"/>` |
