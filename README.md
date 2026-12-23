<div align="center">

# thales-plugins

**Plugins do Thales Laray para o Claude Code: skills e MCPs que você instala um a um.**

[![versão 1.0.0](https://img.shields.io/badge/vers%C3%A3o-1.0.0-blue)](CHANGELOG.md)
[![Claude Code plugins](https://img.shields.io/badge/Claude%20Code-plugins-d97757)](#instalar-com-um-prompt)
[![licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

<img src="docs/fluxo.svg" alt="Você adiciona o marketplace no Claude Code, instala o plugin que quiser e usa o que ele traz" width="760">

</div>

<details>
<summary>Sumário</summary>

- [Por que usar](#por-que-usar)
- [Aviso de risco](#aviso-de-risco)
- [Instalar com um prompt](#instalar-com-um-prompt)
- [Instalação manual](#instalação-manual)
- [Uso](#uso)
- [Os plugins](#os-plugins)
- [Atualizar](#atualizar)
- [Como é testado](#como-é-testado)
- [Estrutura do repositório](#estrutura-do-repositório)
- [Limites conhecidos](#limites-conhecidos)
- [Contribuindo](#contribuindo)
- [Licença](#licença)

</details>

## Por que usar

Com um endereço só você tem pesquisa com fontes, contratação de agentes e os conectores da Clint e da Hotmart, instalando apenas o que for usar.

- **Um marketplace, vários plugins:** cada um se instala e se remove sozinho.
- **MCPs com versão fixa:** o `.mcp.json` aponta para uma marca do repositório do servidor, não para a `main`.
- **Contratação com conferência:** o `rh` tem um hook que barra a criação do agente enquanto as etapas obrigatórias não passaram.

## Aviso de risco

> [!WARNING]
> Plugin roda no seu computador com o Claude. O `rh` faz pesquisa na web em um Claude separado, que gasta a sua cota (ou a sua chave de API, se `ANTHROPIC_API_KEY` estiver definida). Esse Claude recebe busca e leitura de páginas, sem comandos e sem arquivos; regras que você mesmo liberou nas suas configurações continuam valendo para outros conectores.

## Instalar com um prompt

```text
Instale o plugin que eu escolher do marketplace thaleslaray/plugins seguindo o guia
https://raw.githubusercontent.com/thaleslaray/plugins/main/INSTALL.md
Leia o guia inteiro antes de rodar qualquer comando e me diga o que vai fazer.
```

> [!NOTE]
> Precisa do Claude Code. Os MCPs (`clint`, `hotmart`) precisam do [`uv`](https://docs.astral.sh/uv/) e das suas credenciais de cada serviço.

## Instalação manual

1. `/plugin marketplace add thaleslaray/plugins`
2. `/plugin install <nome-do-plugin>@thales-plugins`
3. Para um MCP, rode `/<nome>:configure` e depois reinicie o Claude Code.

O `rh` usa a skill `pesquisa`: instale a `pesquisa` primeiro.

## Uso

```text
/pesquisa comparar Cloudflare D1 e Postgres para um projeto pequeno
```

```text
/rh:contratar copywriter-de-lancamento
```

```text
/clint:configure
```

## Os plugins

<!-- PLUGINS_TABLE_START -->

| Plugin | Tipo | Categoria | Versão | Descrição |
|---|---|---|---|---|
| [`clint`](./plugins/clint) | MCP | sales | 0.4.0 | MCP server for the Clint CRM API (Brazilian) — 46 endpoints, FastMCP + Code Mode Source: [`clint-mcp`](https://github.com/thaleslaray/clint-mcp). |
| [`hotmart`](./plugins/hotmart) | MCP | ecommerce | 0.4.1 | Hotmart API MCP server — sales, subscriptions, club, products, coupons, tickets, and negotiation, auto-generated from the official OpenAPI spec Source: [`hotmart-mcp`](https://github.com/thaleslaray/hotmart-mcp). |
| [`pesquisa`](./plugins/pesquisa) | Skill | produtividade | 0.1.0 | Pesquisa profunda em funil multi-nível com fontes verificadas |
| [`rh`](./plugins/rh) | Skill | produtividade | 0.4.2 | RH automatizado scorecard-first. `/rh:contratar` infere scorecard cruzando cargo + agentes existentes + inventário local + prompt, descobre candidatos em paralelo (GitHub + skills.sh com install counts + MCPs), pre-curação via rubrica de scoring + recomendação única ao fundador, pesquisa externa só nos gaps via Agent(Explore) + verifier independente, cria agente + slash-command alias. 7 HITLs invioláveis + hook PreToolUse. |

<!-- PLUGINS_TABLE_END -->

| Plugin | Precisa de |
|---|---|
| `pesquisa` | Os MCPs do Perplexity e, para ler páginas, do Firecrawl, que você instala à parte |
| `rh` | O plugin `pesquisa`, `python3` e `claude` no terminal |
| `clint` | `uv` e credenciais da Clint |
| `hotmart` | `uv`, credenciais da Hotmart e acesso ao repositório `hotmart-mcp` (veja [Limites conhecidos](#limites-conhecidos)) |

## Atualizar

No terminal, fora do Claude Code:

```bash
claude plugin marketplace update thales-plugins
claude plugin install <nome>@thales-plugins
```

Depois reinicie o Claude Code. Para atualizar sozinho: `/plugin`, aba **Marketplaces**, `thales-plugins`, **Enable auto-update**.

## Como é testado

| Teste | O que prova |
|---|---|
| [`tests/test_run_pesquisa.py`](tests/test_run_pesquisa.py), com um `claude` falso | A pesquisa do `rh` roda sem comandos nem acesso a arquivos, o wrapper é quem grava o JSON e o nome do arquivo não vira código |

Os demais scripts e as skills não têm teste automático neste repositório.

## Estrutura do repositório

```text
.claude-plugin/      a lista de plugins do marketplace
plugins/pesquisa/    skill de pesquisa com fontes
plugins/rh/          skill de contratação, hook e scripts
plugins/clint/       atalho para o MCP da Clint
plugins/hotmart/     atalho para o MCP da Hotmart
tests/               teste do wrapper de pesquisa
INSTALL.md           guia que o agente segue no "Instalar com um prompt"
```

## Limites conhecidos

- O repositório `hotmart-mcp` é privado: sem acesso a ele, o plugin `hotmart` instala mas o servidor não sobe.
- A pesquisa do `rh` só usa o Perplexity e o Firecrawl se os servidores se chamarem `perplexity` e `firecrawl`; com outros nomes, usa a busca do próprio Claude.
- O teste usa um `claude` falso: não há prova automática de uma pesquisa completa de ponta a ponta.
- Os testes não rodam no Windows (o wrapper é `bash`).

## Contribuindo

Veja [CONTRIBUTING.md](CONTRIBUTING.md). Mudanças estão em [CHANGELOG.md](CHANGELOG.md). Para avisar de uma falha de segurança, veja [SECURITY.md](SECURITY.md).

## Licença

[MIT](LICENSE), Thales Laray.
