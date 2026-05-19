# thales-plugins

Skills e MCPs do [Thales Laray](https://instagram.com/thaleslaray) pra Claude Code.

## Instalar

```
/plugin marketplace add thaleslaray/plugins
/plugin install <nome-do-plugin>@thales-plugins
```

Pra MCPs, depois do install rode `/<nome>:configure` pra entrar com as credenciais.

**Dependências entre plugins:**

- `rh` requer `pesquisa` instalado (Stage 6 do `/rh:contratar` chama). Instale `pesquisa` primeiro.

## Plugins disponíveis

<!-- PLUGINS_TABLE_START -->

| Plugin | Tipo | Categoria | Versão | Descrição |
|---|---|---|---|---|
| [`clint`](./plugins/clint) | MCP | sales | 0.4.0 | MCP server for the Clint CRM API (Brazilian) — 46 endpoints, FastMCP + Code Mode Source: [`clint-mcp`](https://github.com/thaleslaray/clint-mcp). |
| [`hotmart`](./plugins/hotmart) | MCP | ecommerce | 0.4.1 | Hotmart API MCP server — sales, subscriptions, club, products, coupons, tickets, and negotiation, auto-generated from the official OpenAPI spec Source: [`hotmart-mcp`](https://github.com/thaleslaray/hotmart-mcp). |
| [`pesquisa`](./plugins/pesquisa) | Skill | produtividade | 0.1.0 | Pesquisa profunda em funil multi-nível com fontes verificadas |
| [`rh`](./plugins/rh) | Skill | produtividade | 0.4.0 | RH automatizado scorecard-first. `/rh:contratar` infere scorecard cruzando cargo + agentes existentes + inventário local + prompt, descobre candidatos em paralelo (GitHub + skills.sh com install counts + MCPs), pre-curação via rubrica de scoring + recomendação única ao fundador, pesquisa externa só nos gaps via Agent(Explore) + verifier independente, cria agente + slash-command alias. 7 HITLs invioláveis + hook PreToolUse. |

<!-- PLUGINS_TABLE_END -->

### Instalar um plugin específico

```
/plugin install hotmart@thales-plugins       # MCP da Hotmart
/plugin install pesquisa@thales-plugins      # Skill /pesquisa
/plugin install rh@thales-plugins            # Skill /rh:contratar (requer pesquisa)
```

### Fluxo completo do zero pra usar /rh:contratar

```
/plugin marketplace add thaleslaray/plugins
/plugin install pesquisa@thales-plugins
/plugin install rh@thales-plugins

# usar
/rh:contratar copywriter-de-lancamento
```

### Atualizar

No **terminal externo** (não dentro do Claude Code):

```bash
claude plugin marketplace update thales-plugins
claude plugin install <nome>@thales-plugins
```

Depois reinicia o Claude Code.

> ⚠️ Use `install` (não `update`) — `claude plugin update` tem [bug conhecido](https://github.com/anthropics/claude-code/issues/46594) e reporta "already at latest" falsamente sem fazer `git fetch`. `install` em cima de instalação existente reinstala preservando config (validado em [issue #54678](https://github.com/anthropics/claude-code/issues/54678)).

> 💡 **Opcional — auto-update:** dentro do Claude Code, `/plugin` → **Marketplaces** → `thales-plugins` → **Enable auto-update**. Configura 1×, esquece.

Os MCPs vêm com versão pinada no `.mcp.json` (ex: `@v0.2.3`), então o uvx invalida cache sozinho — sem precisar `rm -rf` manual.

## Padrão técnico

- **Skills puras** ficam direto neste repo em `plugins/<nome>/skills/<nome>/`.
- **MCPs** moram em repos próprios (ex: [`hotmart-mcp`](https://github.com/thaleslaray/hotmart-mcp)) e são referenciados via `.mcp.json` com `uvx --from git+...`. Cada MCP tem seu próprio ciclo de release e gera `.mcpb` instalável no Claude Desktop.
- Mesmo padrão de [`anthropics/claude-plugins-official`](https://github.com/anthropics/claude-plugins-official) (marketplace agregador) + [`anthropics/mcp-server-*`](https://github.com/anthropics) (1 repo por MCP server).
- A tabela acima é regenerada automaticamente pela skill `/publicar` a partir do `marketplace.json` + `plugin.json` de cada plugin.

## Licença

MIT
