---
name: design-system
description: Cria ou atualiza o design system da professora ou da escola de espanhol (cores, fontes, logo e regras visuais) e grava nos arquivos que todas as skills visuais usam, marca/design-system/tokens.css e marca/design-guide.md. Entrevista a professora, propõe 2 ou 3 direções visuais, confere o contraste, prepara os logos e mostra como ficam um documento e o painel antes de fechar. Use sempre que ela disser "cria meu design system", "identidade visual", "minha marca", "quero mudar as cores", "trocar a fonte", "colocar meu logo", "deixar os materiais com a minha cara", "padronizar carrossel e página de vendas" ou rodar /design-system.
---

# design-system

Toda skill visual do kit lê **um arquivo só**: `marca/design-system/tokens.css`.
- `documento` (informe do aluno, plano de estudos, certificado, material de aula) usa as variáveis `--p-*` (papel), `--c-*` (capa escura) e `--d-*` (fontes)
- `painel-alunos` usa as variáveis `--ds-*` (tela, tema claro e escuro)
- `carrossel`, `pagina-de-vendas` e `slides-ppt` usam as cores de tela (`--ds-*`) e as fontes (`--d-*`)
- a página de áudio da `tarefas-pam` é escura e própria: só a cor de destaque entra, pelo `--cor` do script (usar a versão clara do destaque)

O repositório vem com um **padrão neutro** (azul-tinta, um toque terracota, títulos com serifa). Esta skill troca esse padrão pela marca da professora. **Os nomes das variáveis nunca mudam, só os valores.**

## 1. Juntar as referências

Pedir numa mensagem só:

> "Pra montar a tua identidade visual, me manda o que tiver:
> 1. **Logo** (PNG com fundo transparente, se tiver; se for só o símbolo, manda também)
> 2. **Cores** que você já usa (Instagram, capa dos cursos, apresentação) ou que gosta
> 3. **Instagram, site ou página de vendas** atual
> 4. **3 palavras** de como a marca deve parecer para o aluno (ex.: acolhedora, divertida, elegante, energética, próxima)
> 5. O que **não** quer de jeito nenhum (cor, estilo, fonte, clichê)
>
> Se não tiver nada disso ainda, sem problema: eu proponho caminhos a partir das 3 palavras."

Se mandar Instagram, site ou página, olhar (WebFetch) para tirar cores e o estilo atual. Se mandar um logo, tirar dele a cor principal.

## 2. Propor 2 ou 3 direções

Cada direção em poucas linhas, no chat:

- **Nome** (ex.: "Acolhedora", "Vibrante", "Editorial")
- **Cores:** tinta (texto), destaque (para texto e botão), sinal (linhas e detalhes), fundo
- **Fontes:** título e texto (só Google Fonts), mais a mono para números
- **Sensação** em uma frase, e como fica num carrossel e numa página de vendas

Referências de combinação que funcionam em educação, espanhol e infoproduto (ponto de partida, não regra):

| Direção | Título | Texto | Cores |
|---|---|---|---|
| Acolhedora | Fraunces, Lora | Nunito Sans, Work Sans | terracota, oliva ou laranja tostado, fundo areia |
| Vibrante | Bricolage Grotesque, Outfit, Poppins | DM Sans, Inter | violeta, coral ou azul forte com um amarelo de detalhe, fundo branco |
| Editorial | Playfair Display, Source Serif 4 | Inter, Source Sans 3 | azul-tinta ou verde-escuro com um vermelho ou mostarda discreto, fundo marfim |

Exemplos completos em `templates/marca/exemplos/`.

Esperar a escolha. Ajustes ("mais alegre", "sem laranja") entram antes de gravar.

Cuidado com fonte larga ou decorativa no título: no PDF e no slide ela estoura a linha. Fonte cursiva só em detalhe, nunca no texto.

## 3. Gravar os tokens

Editar `marca/design-system/tokens.css` mantendo a estrutura:
1. Linha `@import` com as fontes escolhidas (Google Fonts), **sempre a primeira linha**
2. `--d-sans`, `--d-title`, `--d-mono`
3. Tela clara (`--ds-*`), papel (`--p-*`) e capa escura (`--c-*`)
4. Tela escura, nos **dois** blocos (`@media (prefers-color-scheme: dark)` e `:root[data-theme="dark"]`), com os mesmos valores

Regras de cor:
- `--p-accent-ink` e `--ds-accent-ink` são a cor de destaque **para texto**: escura o bastante para ler no branco
- `--p-signal` e `--ds-signal` são a cor da marca para barra, ponto, linha e sublinhado, nunca para texto. Amarelo e laranja claro moram aqui
- Verde, âmbar e vermelho (`good`, `warn`, `bad`) são cores de status (aluno em dia, renovação perto, pagamento atrasado): podem ser ajustados ao tom da marca, mas continuam verde, âmbar e vermelho
- No tema escuro, os `*-soft` são `rgba()` da própria cor com 10% a 14% de opacidade

## 4. Conferir o contraste

```bash
python .claude/skills/design-system/scripts/contraste.py
```

Todo par precisa ficar em pelo menos 4,5:1. Se algum ficar `BAIXO`, escurecer o texto ou clarear o fundo e rodar de novo.

## 5. Logos

```bash
python .claude/skills/design-system/scripts/logos.py <logo.png> [--simbolo <simbolo.png>]
```

Gera `marca/logos/logo.png`, `logo-claro.png` (branco, para fundo escuro) e `selo.png`. Se o logo tiver muitas cores e a versão branca ficar estranha, pedir à professora uma versão monocromática.

## 6. Mostrar como ficou

1. Gerar a prévia de dois modelos da skill `documento` (os modelos ficam em `.claude/skills/documento/templates/`; escolher um com capa e um sem, ex.: plano de estudos e informe do aluno):
   ```bash
   python .claude/skills/documento/scripts/gerar_documento.py .claude/skills/documento/templates/<modelo>.html --png <scratchpad>/previa-<modelo>.png
   ```
2. Rodar `python .claude/skills/painel-alunos/scripts/montar.py` e abrir o `painel/index.html`.
3. Se a professora já usa carrossel ou página de vendas, gerar também um slide de exemplo pela skill `carrossel` (só a prévia, sem publicar).
4. Olhar as imagens antes de mostrar. Se algo ficar ruim (fonte larga que estoura a folha, cor que some), ajustar.
5. Mostrar para a professora e perguntar se aprova.

Os modelos de documento usam nomes fictícios. Para a prévia ficar com a cara da marca, trocar temporariamente o nome numa cópia do modelo no scratchpad, nunca no modelo.

## 7. Registrar

Com a aprovação, preencher `marca/design-guide.md` (cores com o hex e o uso, fontes, estilo, redes e páginas, o que evitar, logos) e perguntar se pode fazer o commit:

```
feat(marca): design system da professora
```

## Regras

- Nunca editar cor no `doc-system.css`, no `montar.py` nem no HTML de uma skill: só no `tokens.css`.
- Fonte só do Google Fonts (o PDF, o painel e as páginas carregam de lá). Fonte paga ou local não funciona no PDF de outro computador.
- Não copiar a identidade de outra professora, escola ou curso. Referência de estilo pode, cópia de logo, nome ou paleta exata não.
- Nada de clichê de "espanhol": bandeira, sombrero, touro e castanhola só se a professora pedir.
- Se a professora quiser um design system mais completo (componentes, site, apresentações), dá para criar um Artifact do tipo Design System no claude.ai a partir destes mesmos tokens. Os arquivos do repositório continuam sendo a fonte de verdade.
