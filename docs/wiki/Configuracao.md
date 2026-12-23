## Configuração

### Projeto e caminhos

Ao receber `project_not_initialized` (78), peça autorização para criar arquivos.
Com permissão, execute `m2t init --json` no projeto. Revise os dois únicos arquivos
gerados antes de versionar: `.m2t/templates/env.php.template` e `.m2t/config.json`.
O segundo registra todos os campos, inclusive para suítes ausentes:

```json
{
  "version": 1,
  "magento_root": "src",
  "unit": { "phpunit": "phpunit.xml.dist" },
  "integration": {
    "phpunit": "phpunit.xml.dist",
    "install_config": "etc/install-config-mysql.php.dist"
  },
  "graphql": {
    "phpunit": "phpunit_graphql.xml.dist",
    "install_config": "config/install-config-mysql.php.dist",
    "dump": "db/dump.sql",
    "env_template": ".m2t/templates/env.php.template"
  }
}
```

Só `version` é obrigatório. Campos omitidos usam os padrões acima. Use JSON
UTF-8 de até 64 KiB, sem duplicatas nem campos extras.

Na primeira execução, `--unit-config`, `--integration-config` e `--graphql-config`
gravam nomes de XML revisados na respectiva suíte. Por exemplo, `m2t init
--integration-config custom.xml --json` usa `custom.xml` diretamente. Repetir
`init` preserva a seleção. Para trocar caminhos com autorização, edite o JSON
da worktree. Para uma execução de `unit` ou `test`, use `--config`; em `graphql`
ele deve coincidir com `graphql.phpunit`.

No resultado v1, `created` lista as novas publicações e `preserved` os arquivos
selecionados já presentes. Confira `capabilities.<suíte>.missing`: `configured`
indica apenas presença. Mesmo com saída 0, ainda é preciso executar os testes.
O consumidor fornece o dump sintético compatível com a chave fixa. Sua ausência
afeta apenas GraphQL. Se perder o modelo, restaure a versão revisada sem exibir a chave.

- **Projeto**: a busca parte de `--worktree` ou do diretório atual e sobe até a raiz
  do checkout Git. Vale o primeiro `.m2t/config.json` encontrado, inclusive se inválido.
  Fora do Git, a busca fica no diretório inicial. A partir do projeto, resolva
  `magento_root` (`src`, `.` ou, por exemplo, `backend/magento`), `dump` e `env_template`.
- **Magento**: informe testes como `app/code/Vendor/Module/Test/Unit`, mesmo ao
  chamar o comando dentro do módulo. Essa base também contém `dev/tests/`.
- **Suíte**: `phpunit` e `install_config` partem de `dev/tests/unit`,
  `dev/tests/integration` ou `dev/tests/api-functional` (GraphQL). Assim, no exemplo,
  o arquivo de instalação de integração é `src/dev/tests/integration/etc/install-config-mysql.php.dist`.

Use caminhos relativos, sem `..`, links simbólicos, outros checkouts ou arquivos
de execução. Selecione XML `.xml` ou `.xml.dist`, instalações `.php.dist`, dump
de teste `.sql` e modelo `.php.template`. Nunca use credenciais de desenvolvimento.

### Recuperação por projeto

Mesmo sem XML ou dump, use a mesma raiz do projeto, escopo e identificador.
Por exemplo, para a instalação `site/backend/magento` configurada em `site/.m2t`:

```sh
m2t --worktree site down --scope graphql --sandbox-id review --dry-run
m2t --worktree site db:sql --scope graphql --sandbox-id review 'SELECT 1'
m2t --worktree site reset --scope graphql --sandbox-id review
```

Confira o caminho absoluto em `worktree` e `scope=graphql job=review` na prévia.
SQL exige um banco existente. Só execute `reset` com autorização para descartar
esse ambiente. Para integração, use `--scope integration` sem `--sandbox-id`.
Se receber 73, aguarde a liberação do ambiente e repita a mesma seleção.

### Ambiente

Na instalação global de #31, o runner padrão é o digest GHCR imutável da
revisão instalada, validado durante a instalação/atualização. Na instalação
anterior por skills.sh, o padrão continua sendo a tag `:main`; no clone de
desenvolvimento, é o build local. Uma variável `M2T_RUNNER_IMAGE` explicitamente
definida tem prioridade em todos esses modos. A tabela preservada abaixo usa
“skill” para a instalação anterior por skills.sh, não para o pacote global.

| Variável | Padrão | Para quê |
| --- | --- | --- |
| `M2T_RUNNER_IMAGE` | skill: `ghcr.io/rocker-code/m2t-runner:main`; clone: build local | Imagem do runner a usar. |
| `M2T_OPCACHE_CLI` | `1` | OPcache CLI ativo por padrão; `0` desabilita para diagnóstico ou comparação. |
| `M2T_PHP_MEMORY_LIMIT` | `4G` | `memory_limit` do PHPUnit na execução (`-1` = ilimitado, como no CI). |
| `M2T_STARTUP_TIMEOUT` | `180` | Segundos de espera até os serviços ficarem saudáveis. |
| `M2T_DB_IMAGE` | `mariadb:11.4` | Imagem do banco. |
| `M2T_AMQP_IMAGE` | `rabbitmq:3.13-alpine` | Imagem do broker de mensagens. |
| `M2T_DB_TMPFS_SIZE` | `2g` | Tamanho do tmpfs com os dados do MariaDB. |
| `M2T_SEARCH_HEAP` | `128m` | Heap inicial e máximo do OpenSearch Minimum em uma seleção nova. |
| `XDG_STATE_HOME` | `~/.local/state` | O estado do m2t (locks, horários) fica em `$XDG_STATE_HOME/m2t`. |

Mudanças de imagem e de tamanho dos serviços valem quando a instância é recriada (depois de
`m2t down`).
