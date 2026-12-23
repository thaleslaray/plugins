# Segurança

## Como avisar de uma falha

**Não abra issue pública.** Use o botão **Report a vulnerability**, na aba [Security](https://github.com/thaleslaray/plugins/security) deste repositório. A mensagem chega só para o mantenedor.

Diga o que acontece, como reproduzir e qual plugin e qual versão você usa. **Nunca mande senha, chave ou dado de outra pessoa.**

## O que conta como falha

- A pesquisa do plugin `rh` conseguir rodar comando ou ler e gravar arquivo a mando de uma página da web.
- Um hook, script ou comando de um plugin mandar dado ou credencial para fora sem você pedir.

## O que não conta

- Falha dentro de um servidor MCP: ele tem repositório próprio (`clint-mcp`, `hotmart-mcp`).

## Versões cobertas

Só a versão mais recente de cada plugin, a que está na `main`.
