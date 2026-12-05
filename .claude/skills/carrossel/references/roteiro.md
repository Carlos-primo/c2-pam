# roteiro.json

O `montar.py` lê `<pasta>/roteiro.json` e gera um PNG 1080x1350 por slide.

## Estrutura

```json
{
  "estilo": "editorial",
  "fundo": "claro",
  "tema": "Falsos cognatos",
  "autor": {"nome": "Nome da professora", "perfil": "perfil.no.instagram", "foto": "marca/fotos/perfil.jpg"},
  "slides": [ ... ]
}
```

| Campo | O quê |
|---|---|
| `estilo` | `editorial` (padrão) ou `tweet` |
| `fundo` | `claro` (padrão, tokens `--ds-*` da tela clara) ou `escuro` (tokens `--c-*` da capa escura) |
| `tema` | Eyebrow de todos os slides (mono, maiúsculo, cor de destaque). Cada slide pode trocar com `eyebrow`. Vazio: sem eyebrow |
| `autor` | `nome`, `perfil` (o @ sem a arroba), `foto` (opcional) e `verificado` (selo no estilo tweet). Vem de `_contexto/empresa.md`. Sem `foto`, o avatar vira as iniciais do nome. Sem `perfil`, o rodapé fica sem assinatura |
| `texto_arraste` | Opcional. Texto do "Arraste" no rodapé (ex.: `"Desliza"`) |

Logo: se existir `marca/logos/logo.png` (fundo claro) ou `marca/logos/logo-claro.png` (fundo escuro), ele entra no
rodapé do último slide e no topo do slide `cta`. Sem logo, o `cta` mostra o avatar e o nome.

## Marcação no texto

- `*palavra*` pinta a palavra na cor de destaque. **Uma por slide, no máximo**, só na palavra-chave
- `**trecho**` deixa em negrito
- Linha em branco (`\n\n`) separa parágrafos

## Fotos

Todo slide que aceita foto usa os mesmos campos:

| Campo | O quê |
|---|---|
| `foto` | Caminho relativo à pasta do carrossel (`img/quadro.jpg`) ou à raiz do workspace (`marca/fotos/...`). Ou `"PEDIR: descrição"` quando a imagem ainda não existe |
| `foto_posicao` | `object-position` do recorte, ex. `"50% 20%"` para subir o enquadramento |
| `pb` | `true` para deixar a foto em preto e branco |

`"PEDIR: ..."` vira um espaço tracejado no slide e entra em `imagens_pendentes` na saída do script.
A descrição tem de dizer exatamente o que mandar (ex.: "print do comentário da aluna, tela inteira").

## Slides do estilo editorial

| `tipo` | Campos | Quando usar |
|---|---|---|
| `capa` | `titulo`, `subtitulo`, `foto`, `foto_modo` (`fundo` foto inteira, `recorte` PNG sem fundo, `card` foto em quadro) | Slide 1. Título = gancho |
| `texto` | `titulo`, `corpo`, `foto` (vira card abaixo do texto) | Explicação, contexto, história |
| `lista` | `titulo`, `itens` (3 a 5) | Passo a passo, vocabulário, checklist |
| `troca` | `titulo`, `errado`, `certo`, `explicacao`, `rotulo_errado` (padrão "Não diga"), `rotulo_certo` (padrão "Diga") | Erro comum, falso cognato, tradução literal. Um erro por slide |
| `numero` | `valor` (ex. `"300 alunos"`), `legenda`, `corpo`, `fonte` | Número real que a professora confirmou. Sem fonte, não usar |
| `frase` | `frase`, `assinatura` | Frase de efeito, ditado, expressão idiomática |
| `imagem` | `foto` (inteira), `titulo`, `corpo` | Bastidor da aula, print de aluno (com autorização) |
| `cta` | `titulo`, `corpo`, `acao` (pílula, ex. `"Comenta QUIERO"`) | Último slide, sempre |

## Slides do estilo tweet

Todos iguais: `texto` (obrigatório), `foto` (opcional, vira card abaixo) e `acao` (opcional, só no último).
O perfil (avatar, nome, @) aparece no topo de cada slide. Texto curto: até umas 45 palavras por slide.

## Ajuste automático do texto

O script cresce o texto até 1,3x quando o slide tem pouco conteúdo e reduz até 0,76x quando ele não cabe.
Se ainda assim não couber, o slide aparece em `texto_estourado`: cortar texto ou dividir em dois slides.

## Exemplo

```json
{
  "estilo": "editorial",
  "fundo": "claro",
  "tema": "Falsos cognatos",
  "autor": {"nome": "Nome da professora", "perfil": "perfil.no.instagram"},
  "slides": [
    {"tipo": "capa", "titulo": "3 palavras que todo brasileiro *erra* no espanhol", "subtitulo": "A terceira aparece em quase toda aula."},
    {"tipo": "troca", "titulo": "Falso cognato", "errado": "Estoy muy embarazada con esta situación.",
     "certo": "Estoy muy *avergonzada* con esta situación.", "explicacao": "**Embarazada** é grávida. Para vergonha, use avergonzada."},
    {"tipo": "cta", "titulo": "Quer treinar isso na prática?", "corpo": "Comenta **QUIERO** que eu te mando o link da próxima turma.", "acao": "Comenta QUIERO"}
  ]
}
```
