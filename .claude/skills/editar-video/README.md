# editar-video

Skill do Claude Code que limpa a gravação bruta de um vídeo (aula, aula do curso, Reel) e devolve um corte pronto
para publicar: erros marcados falando fora, pausas aparadas, troca de câmera montada. O passo a passo está no
`SKILL.md`.

## Créditos e licença

Esta skill é uma adaptação de **Editar Video Ratos**, feita pela [Ratos de IA](https://ratosdeia.com.br), parte do
curso Claude Code OS. A obra original é licenciada em
[Creative Commons Atribuição 4.0 Internacional (CC BY 4.0)](https://creativecommons.org/licenses/by/4.0/legalcode.pt),
e esta adaptação segue a mesma licença. O texto da licença está em `LICENSE`, sem alteração. A Ratos de IA não
endossa esta adaptação.

Atribuição: "Baseado em 'Editar Video Ratos', da Ratos de IA (ratosdeia.com.br), licenciado em CC BY 4.0. Adaptado."

O editor sem tela usa a skill [video-use](https://github.com/browser-use/video-use), da
[Browser Use](https://browser-use.com), licença MIT. Ela não vem junto: é instalada à parte.

## O que mudou em relação ao original

- Nome da skill (`editar-video`) e texto do `SKILL.md`, do `config.example.json` e do `.env.example` reescritos
  para uma professora de espanhol que grava aulas e Reels (aula ao vivo com aluno, pausa de propósito para o aluno
  repetir, repetição como método).
- Marcador padrão trocado de "pato amarelo" para "abacaxi azul" (volta curta) e "girafa azul" (volta longa), que
  não aparecem numa aula de espanhol. Novo campo `idioma` no `config.json`.
- Passo de teste do marcador antes da primeira gravação longa.
- Instruções para Windows (`python`, `winget install ffmpeg`) além do Mac.
- `transcribe.py` usa o `faster-whisper` quando ele está instalado (cai para o `openai-whisper` se não estiver).
- Os helpers leem e gravam arquivos em UTF-8 (acentos, ñ, ¿ e ¡ no Windows).
- Nota sobre privacidade: aula com aluno é transcrita só no computador, salvo autorização.
- Correção: a tabela de referência citava merge-gap 0.7 s; o padrão real do helper é 0.15 s.

## Instalação rápida

1. `ffmpeg` no PATH: `winget install ffmpeg` (Windows) ou `brew install ffmpeg` (Mac).
2. Transcrição sem chave: `pip install faster-whisper` (ou `pip install openai-whisper`).
3. Um editor: a skill [video-use](https://github.com/browser-use/video-use) (qualquer sistema) ou o Palmier Pro (Mac).
4. No Claude Code: "edita esse vídeo aqui". Na primeira vez a skill pergunta o marcador e grava o `config.json`.
