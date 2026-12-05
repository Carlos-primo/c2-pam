# C2 Pam

Espaço de trabalho no **Claude Code** para professora de espanhol que também vende cursos na internet. O Claude já
chega sabendo quem são teus alunos, em que cada um erra, quais cursos você vende e qual é a tua marca.

O coração do kit é a **tarefa de casa pelo método da Pam**: depois da aula, você cola a transcrição e recebe os erros
do aluno, as palavras foco, exercícios de fala, escrita e entretenimento, e uma página com o áudio de cada frase
(vozes nativas, normal ou lento) para mandar ao aluno.

Montado a partir do framework [ClaudePRO](https://github.com/cassiorox/ClaudePRO), adaptado para professora e infoprodutora.

---

## Como instalar (uma vez, no teu computador)

**1. Programas**
- [VS Code](https://code.visualstudio.com/) com a extensão do **Claude Code** (precisa de uma conta paga do Claude)
- [Git](https://git-scm.com/downloads)
- [Python 3.10 ou mais novo](https://www.python.org/downloads/) (no Windows, marcar **"Add python.exe to PATH"** na instalação)
- [Node.js LTS](https://nodejs.org/) (só para os slides em PowerPoint e para conferir páginas no navegador)
- Google Chrome ou Microsoft Edge (para gerar os PDFs)

**2. Baixar o kit.** No VS Code, abra o terminal (menu Terminal > Novo terminal) e cole:
```bash
git clone https://github.com/Carlos-primo/c2-pam.git "C2 Pam"
code "C2 Pam"
```

**3. Configurar.** Na janela nova do VS Code, abra o Claude Code (ícone do Claude) e digite:
```
/setup
```

O Claude faz umas perguntas (alunos, variante do espanhol, cursos, plataformas, tom de voz) e configura tudo.
Leva uns 10 minutos. Se travar em algum programa, peça ajuda ao próprio Claude: "me ajuda a instalar o Python".

---

## O dia a dia

| Você diz | O que acontece |
|---|---|
| "novo aluno" | Cadastra o aluno: nível, variante, objetivo, pacote, WhatsApp |
| "vou dar aula para a Ana" | Abre o C2Pilot: durante a aula, uma janela mostra o que o aluno errou e o certo (só Windows) |
| "gera a tarefa da Ana" + a transcrição da aula | Erros, palavras foco, exercícios e a página de áudio (skill `tarefas-pam`) |
| "atualiza meu painel" | Alunos por prioridade: tarefa por gerar, pacote vencendo, pagamento, sem aula há dias; números do negócio |
| "faz o informe da Ana", "plano de estudos", "certificado", "folha de exercícios em PDF" | PDF com a tua marca |
| "cria meu design system" | Cores, fontes e logo usados em tudo |
| "o que ficou sem resposta no WhatsApp?" | Pontas soltas nas conversas e grupos de alunos |
| "faz um carrossel sobre falsos cognatos", "transforma esse Reel em carrossel" | Slides prontos para postar e a legenda |
| "página de vendas do meu curso" | Página em HTML, pronta para pôr no ar |
| "transforma esses slides em PowerPoint" | .pptx editável a partir de uma apresentação HTML |
| "limpa essa gravação" | Tira os erros marcados, as pausas e as repetições do vídeo |

## Como está organizado

| Pasta / arquivo | O que é | Vai pro GitHub? |
|---|---|---|
| `AGENTS.md` | As regras do workspace (o Claude lê em toda conversa) | Sim |
| `_contexto/` | Quem você é, preferências e foco atual | Só num repositório privado teu |
| `alunos/<aluno>/` | Contexto, aulas, tarefas e documentos de cada aluno | **Não**, fica só no teu computador |
| `cursos/<curso>/` | Cada produto que você vende: promessa, preço, módulos, depoimentos | Só num repositório privado teu |
| `conteudo/`, `paginas/`, `materiais/` | Carrosséis, páginas de vendas e material de aula | Só num repositório privado teu |
| `marca/` | Design system, logos e ícones | Só num repositório privado teu |
| `local/` | WhatsApp, painel, valores | **Não**, fica só no teu computador |
| `.claude/skills/` | As skills | Sim (é o kit) |

## Teus dados

Este repositório é **público**: é só o kit. Teus dados e os dos teus alunos ficam no teu computador e nunca vão para
cá (o `/setup` desliga o envio). Se quiser backup no GitHub, o `/setup` te ajuda a criar um repositório **privado** teu.

Para pegar skills novas ou melhoradas depois: `git pull kit main` (ou peça ao Claude "atualiza o kit").

## Créditos

- Framework base: [ClaudePRO](https://github.com/cassiorox/ClaudePRO), de Cássio Prado
- Método das tarefas: professora Pam
- Skill `editar-video`: adaptada da "Editar Video Ratos", da [Ratos de IA](https://ratosdeia.com.br) (licença CC BY 4.0, detalhes em `.claude/skills/editar-video/README.md`)
- Ícones: [Lucide](https://lucide.dev) (licença ISC)
