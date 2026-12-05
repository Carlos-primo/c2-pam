# Catálogo de Ferramentas

Referência de APIs, CLIs e conectores que podem ser usados dentro de skills do Claude Code.
Consulte este arquivo antes de criar skills novas pra saber o que já está disponível.

**Antes de mandar dado de aluno para qualquer serviço desta lista, lembrar da LGPD:** nome, número, transcrição de aula, áudio e conversa de aluno só vão para fora do computador com o ok da professora. A exceção já combinada é o texto das frases dos exercícios falados, que vai para o serviço de voz da Microsoft (Edge TTS, skill `tarefas-pam`).

---

## Plataformas de curso e venda

O caminho que sempre funciona: exportar a planilha de vendas ou de alunos pelo painel da plataforma, salvar em `dados/` e pedir a análise ao Claude (vendas por dia de lançamento, taxa de reembolso, alunos que não acessam). Planilha com nome e e-mail de comprador é dado pessoal: fica em `dados/` só neste computador e não vai para o Git.

### Hotmart
**O que dá para tirar:** vendas, comissões, assinaturas, reembolsos e alunos da área de membros (Hotmart Club)
**API:** sim, a API de desenvolvedores da Hotmart (developers.hotmart.com), com credenciais de desenvolvedor criadas no painel da Hotmart. Também tem webhook (postback) por evento de compra. O que a API da área de membros libera (progresso de aluno): conferir na documentação
**Sem API:** relatório de vendas exportado em planilha pelo painel
**Configurar:** salvar `HOTMART_CLIENT_ID`, `HOTMART_CLIENT_SECRET` e `HOTMART_BASIC` no `.env`
**Quando usar:** número de vendas de um lançamento, quem comprou e não acessou, renovação de assinatura

### Kiwify
**O que dá para tirar:** vendas, reembolsos e alunos de cada produto
**API:** tem webhook por produto (compra aprovada, reembolso, carrinho abandonado). API para leitura de vendas: conferir com o fornecedor
**Sem API:** exportação das vendas em planilha pelo painel

### Eduzz
**O que dá para tirar:** vendas, faturas e alunos
**API:** conferir com o fornecedor (Eduzz tem área de desenvolvedores, mas a forma de acesso muda conforme o produto e o plano). Webhook de venda: conferir no painel
**Sem API:** exportação das vendas em planilha pelo painel

### Hubla
**O que dá para tirar:** vendas, assinaturas e membros da comunidade
**API:** tem webhook de eventos de venda e assinatura. API de leitura: conferir com o fornecedor
**Sem API:** exportação das vendas em planilha pelo painel

---

## Aulas gravadas e transcrição da aula

A skill `tarefas-pam` precisa da transcrição da aula. Qualquer uma destas serve:

### Fathom
**O que faz:** grava e transcreve chamadas do Meet, Zoom e Teams, com resumo
**Como usar:** conector do Fathom no Claude (claude.ai > Configurações > Conectores). Com ele ligado, a `tarefas-pam` lê a transcrição a partir do link da aula
**Atenção:** a transcrição é da ferramenta, não da professora. Erro de reconhecimento de voz não é erro do aluno

### Google Meet
**O que faz:** transcrição da reunião salva como documento no Google Drive de quem organizou
**Precisa de conta:** plano do Google Workspace com transcrição; conferir no plano da professora
**Como usar:** abrir o documento pelo conector do Google Drive ou baixar e colar no chat

### Zoom
**O que faz:** gravação na nuvem com transcrição de áudio (arquivo `.vtt`)
**Precisa de conta:** plano pago com gravação na nuvem e transcrição ligada nas configurações
**Como usar:** baixar o `.vtt` da gravação e passar o caminho para a `tarefas-pam`

---

## Voz e áudio

### Edge TTS (já usado)
**O que faz:** gera mp3 com vozes neurais da Microsoft em espanhol da Espanha e da América
**Precisa de conta:** não. Pacote Python `edge-tts`, num ambiente em `local/tts` (fora do Git)
**Usada em:** `tarefas-pam` (página de áudio dos exercícios falados)
**Atenção:** usa o serviço de leitura em voz alta do navegador Edge, sem contrato. Só o texto das frases vai para a Microsoft, nunca nome ou dado do aluno. Se o serviço mudar, o script para de gerar áudio

### Whisper local (faster-whisper)
**O que faz:** transcreve áudio no próprio computador, sem mandar nada para fora. Serve para o áudio de tarefa que o aluno manda no WhatsApp
**Precisa de conta:** não
**Como instalar:** num ambiente só deste computador: `python -m venv local/whisper` e `local/whisper/Scripts/pip install faster-whisper` (no Mac, `local/whisper/bin/pip`). Lê `.ogg` do WhatsApp sem precisar instalar o ffmpeg
**Quando usar:** transcrever a tarefa falada do aluno antes de corrigir. O modelo `small` ou `medium` com `language="es"` costuma bastar; o primeiro uso baixa o modelo
**Atenção:** a transcrição pode "corrigir" a pronúncia do aluno sem querer. Para correção de pronúncia, a professora ouve o áudio

---

## Google (conectores do Claude)

Google Drive, Gmail e Google Calendar entram como conectores do Claude (claude.ai > Configurações > Conectores). Com a mesma conta logada, o Claude Code também enxerga os conectores.

- **Google Drive:** ler material de aula, planilhas e transcrições do Meet; a `novo-aluno` pode criar a pasta do aluno
- **Gmail:** ler e rascunhar e-mail para aluno ou comprador. Enviar só com o ok da professora
- **Google Calendar:** ver os horários das aulas, achar horário livre para remarcar, criar o evento da aula

---

## WhatsApp

### neonize (local, já usado)
**O que faz:** conecta o WhatsApp da professora como um aparelho (igual ao WhatsApp Web) e baixa as mensagens dos grupos e das conversas de alunos para `local/whatsapp/`
**Precisa de conta:** não. Pacote Python `neonize`, no `.venv` da skill
**Usada em:** `grupos-whatsapp` (só leitura: não envia nada)
**Atenção:** é biblioteca da comunidade, não da Meta. O aparelho conectado aparece em WhatsApp > Aparelhos conectados e pode ser desconectado por lá

---

## Redes sociais e design

### Instagram (Meta)
**O que dá para tirar:** alcance, salvamentos, compartilhamentos e seguidores por post (só leitura)
**API:** Instagram Graph API, que exige conta profissional ligada a uma Página do Facebook e um app no Meta for Developers. Funciona, mas a configuração é trabalhosa
**Mais simples:** exportar os insights pelo Meta Business Suite em planilha e salvar em `dados/`
**Quando usar:** escolher qual Reel vira carrossel, ver o que funcionou antes de um lançamento

### Canva
**O que faz:** abre e cria designs no Canva da professora
**Como usar:** conector do Canva no Claude (claude.ai > Configurações > Conectores), se estiver disponível na conta dela. Sem conector, exportar PNG ou PDF do Canva e salvar em `materiais/` ou `conteudo/`
**Quando usar:** quando a professora já tem modelos de post no Canva e quer manter. Para carrossel novo com a marca do kit, a skill `carrossel` gera direto em HTML e PNG

---

## Criar visuais (HTML pra PNG)

### Playwright CLI
**O que faz:** Renderiza qualquer HTML em imagem PNG (carrosseis, slides, capas de aula, cards)
**Precisa de conta:** Nao, roda local
**Como instalar:**
```bash
npx playwright install chromium
```
**Como usar numa skill:**
```bash
npx playwright screenshot --viewport-size=1080,1350 --full-page "file:///caminho/slide.html" "slide.png"
```
**Tamanhos comuns:**
- Instagram feed: 1080x1350
- Instagram/TikTok story: 1080x1920
- Slide 16:9: 1920x1080
- Card quadrado: 1080x1080

### Remotion
**O que faz:** Gera videos programaticamente a partir de componentes React (animacoes, criativos de ads, intros)
**Precisa de conta:** Nao, roda local
**Como instalar:** `npx create-video@latest`
**Quando usar:** Skills que geram criativos animados, abertura de videos, anuncios em video, motion graphics simples
**Atencao:** mais complexo que Playwright. So usar quando precisar de animacao/video, nao pra imagem estatica

---

## Publicar na web

### Cloudflare Pages API
**O que faz:** Publica arquivos HTML estaticos com link publico (paginas de vendas, paginas de audio das tarefas, materiais)
**Precisa de conta:** Sim, Cloudflare (gratis)
**Configurar:** Salvar `CLOUDFLARE_API_TOKEN` e `CLOUDFLARE_ACCOUNT_ID` no `.env`. Comando: `npx wrangler pages deploy .`
**Quando usar:** Sempre que a skill gerar um HTML que precisa ser compartilhado por link

### Cloudflare Workers (Wrangler)
**O que faz:** Codigo serverless rodando na borda da Cloudflare (APIs, webhooks, automacoes, redirects, cron jobs)
**Precisa de conta:** Sim, Cloudflare (gratis ate 100k requests/dia)
**Configurar:** Salvar `CLOUDFLARE_API_TOKEN` e `CLOUDFLARE_ACCOUNT_ID` no `.env`. Comando: `npx wrangler deploy`
**Quando usar:** Skills que precisam de backend leve sem servidor: webhook de pagamento, redirect com UTMs, cron diario, automacao que precisa de URL publica
**Diferenca pro Pages:** Pages e pra HTML estatico. Workers e pra codigo dinamico

### Vercel CLI
**O que faz:** Publica apps Next.js, Vite, React em segundos com CDN global
**Precisa de conta:** Sim, Vercel (gratis pra projetos pessoais)
**Configurar:** `npm i -g vercel` e depois `vercel login`
**Como usar numa skill:** `vercel --yes --prod` dentro da pasta do projeto
**Quando usar:** Skills que constroem ou fazem deploy de apps Next.js, dashboards, plataformas

---

## Buscar conteudo da web

### WebFetch (nativo)
**O que faz:** Le o conteudo de qualquer URL e traz como texto
**Precisa de conta:** Nao, ja vem no Claude Code
**Quando usar:** Pesquisa de referencias, ler artigos, buscar dados de sites

### WebSearch (nativo)
**O que faz:** Pesquisa no Google e traz resultados
**Precisa de conta:** Nao, ja vem no Claude Code
**Quando usar:** Quando o usuario precisa pesquisar antes de criar conteudo

### Jina Reader
**O que faz:** Converte qualquer URL em markdown limpo (melhor que WebFetch pra artigos longos)
**Precisa de conta:** Nao
**Como usar:** Acessar `https://r.jina.ai/{URL}` via WebFetch
**Quando usar:** Extrair texto de artigos, blog posts, paginas com muito HTML


## Transcrever audio

### OpenAI Whisper API
**O que faz:** Transcreve audio em texto com alta qualidade, suporta varios idiomas
**Precisa de conta:** Sim, OpenAI (pago, ~$0.006/min)
**Configurar:** Salvar `OPENAI_API_KEY` no `.env`
**Quando usar:** Transcrever audio de reuniao, podcast, video de aula do curso. Audio de aluno vai para o Whisper local (secao Voz e audio), nao para a API
**Dica:** Tem versao open-source (whisper.cpp) pra rodar local sem custo, mais lenta

### AssemblyAI
**O que faz:** Transcricao de audio com features extras: identificacao de quem falou (diarization), timestamps por palavra, sentimento, resumo automatico
**Precisa de conta:** Sim, assemblyai.com (free tier generoso)
**Configurar:** Salvar `ASSEMBLYAI_API_KEY` no `.env`
**Quando usar:** Quando precisar saber QUEM falou cada parte (entrevista, reuniao multi-pessoa), ou quiser features alem da transcricao crua

---

## Trabalhar com planilhas e dados

### Google Sheets API (gspread)
**O que faz:** Le e escreve em planilhas do Google Sheets via Python
**Precisa de conta:** Sim, conta Google + service account no Google Cloud
**Configurar:**
1. Criar service account no console.cloud.google.com
2. Habilitar Google Sheets API e Google Drive API
3. Baixar JSON da service account
4. Compartilhar a planilha com o email da service account como editor
5. Salvar caminho do JSON no `.env`
**Como usar numa skill:**
```python
import gspread
gc = gspread.service_account(filename='credenciais.json')
sheet = gc.open('Nome da Planilha').sheet1
```
**Quando usar:** Skills que leem planilha de controle, atualizam dados, geram relatorio em planilha, sincronizam dados entre sistemas

---

## Trabalhar com codigo e Git

### gh CLI / GitHub API
**O que faz:** Interage com GitHub direto do terminal: criar PRs, releases, issues, ver checks de CI, gerenciar repos
**Precisa de conta:** Sim, GitHub (gratis)
**Como instalar:**
```bash
brew install gh
gh auth login
```
**Como usar numa skill:**
```bash
gh pr create --title "..." --body "..."
gh pr list
gh release create v1.0.0
```
**Quando usar:** Skills que automatizam fluxo de Git: abrir PR depois de uma feature, criar release, comentar em issue, listar PRs pendentes

---

## Conectar com plataformas (MCPs)

MCPs sao conectores que dao acesso direto a plataformas dentro do Claude Code.
O Claude passa a usar esses conectores automaticamente quando fizer sentido.

Pra verificar quais MCPs ja estao instalados: `claude mcp list`
Pra remover um MCP: `claude mcp remove nome-do-mcp`

Google Drive, Gmail, Google Calendar, Fathom e Canva estão nas seções acima, como conectores do Claude.

### Notion
**O que faz:** Acessa projetos, bases de dados, briefings e tarefas do Notion
**Precisa de conta:** Sim, API key em notion.so/my-integrations
**Como instalar:**
```bash
claude mcp add notion -- npx -y @notionhq/notion-mcp-server
```
**Quando usar:** Skills que precisam ler/escrever tarefas, base de alunos, planejamento de conteúdo

### context7
**O que faz:** Busca documentacao atualizada de bibliotecas, frameworks, SDKs e APIs (React, Next.js, Prisma, Tailwind, etc)
**Precisa de conta:** Nao
**Como instalar:**
```bash
claude mcp add context7 -- npx -y @upstash/context7-mcp
```
**Quando usar:** Sempre que a skill envolver codigo com biblioteca ou framework. Evita que o Claude use info desatualizada do treinamento

### GitHub
**O que faz:** Acessa repos, PRs, issues, codigo e historico de commits direto do Claude
**Precisa de conta:** Sim, GitHub Personal Access Token
**Quando usar:** Skills que leem ou comentam em PRs, buscam codigo em repos, automatizam fluxo de Git. Complementa o `gh CLI`

### Trello
**O que faz:** Le e atualiza boards, listas e cards do Trello via API
**Precisa de conta:** Sim, Trello API key + token
**Configurar:** Salvar `TRELLO_KEY` e `TRELLO_TOKEN` no `.env`
**Quando usar:** Skills que leem briefing de card, atualizam status, criam card a partir de uma demanda. Útil se a professora organiza conteúdo ou lançamento num board

### N8N
**O que faz:** Dispara automacoes e workflows do N8N
**Precisa de conta:** Sim, instancia N8N + API key
**Como instalar:**
```bash
claude mcp add n8n -- npx -y n8n-mcp
```
**Quando usar:** Skills que precisam disparar automacoes externas

### Supabase
**O que faz:** Banco de dados e backend completo
**Precisa de conta:** Sim, projeto Supabase
**Quando usar:** Skills que precisam guardar dados, autenticacao, backend

### Telegram
**O que faz:** Envia e recebe mensagens via bot do Telegram
**Precisa de conta:** Sim, bot token do BotFather
**Quando usar:** Skills de notificacao, comunicacao automatica

---

## Como adicionar ferramentas novas

Se voce usa uma API ou ferramenta que nao esta nessa lista, adicione aqui seguindo o formato:

```markdown
### Nome da Ferramenta
**O que faz:** [descricao em uma frase]
**Precisa de conta:** [Sim/Nao]
**Configurar:** [o que salvar no .env, se aplicavel]
**Como usar numa skill:** [comando ou instrucao]
**Quando usar:** [em que tipo de skill faz sentido]
```
