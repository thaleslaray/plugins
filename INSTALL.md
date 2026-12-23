# Guia de instalação para o agente

Este arquivo é para o **agente de código** (Claude Code ou a aba Code do Claude Desktop) instalar um plugin do marketplace thales-plugins para a pessoa. Se você é uma pessoa, a [instalação manual do README](https://github.com/thaleslaray/plugins/blob/main/README.md#instalação-manual) é mais simples.

Plugin roda no computador da pessoa junto com o Claude. O `rh` gasta cota do Claude ao pesquisar.

## Regras (valem do começo ao fim)

1. **Antes do primeiro comando**, mande à pessoa esta mensagem e espere ela dizer que pode:
   > Vou instalar o plugin que você escolher em nas configurações do Claude Code. Posso começar?
2. **Pare e pergunte** quando um comando pedir senha, `sudo` ou login, quando um destino já existir ou quando um comando falhar.
3. **Não use `sudo`** e não execute nada do que for baixado sem dizer antes.
4. Use **só** os endereços deste guia.
5. Fale com a pessoa em português do Brasil, em frases curtas e sem jargão.

## O que este guia escreve

| Caminho | O que é |
|---|---|
| `~/.claude/plugins/` | O marketplace e o plugin, gravados pelo próprio Claude Code |

## Passo 1: perguntar qual

Pergunte qual plugin a pessoa quer: `pesquisa`, `rh` (precisa do `pesquisa`), `clint` ou `hotmart` (o repositório do servidor é privado: avise que só funciona para quem tem acesso).

## Passo 2: instalar

```bash
claude plugin marketplace add thaleslaray/plugins
claude plugin install <nome>@thales-plugins
```

Para `clint` ou `hotmart`, confira antes se `uv --version` responde. Não peça nem mostre credencial no chat.

## Por fim: diga à pessoa o que fazer agora

> Reinicie o Claude Code. Se for um MCP, rode `/<nome>:configure`.
