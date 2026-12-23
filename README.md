# m2t — testes Magento 2 por worktree

Execute testes de integração, unitários e GraphQL em Docker, com banco e sandbox
isolados por worktree. O Magento pode estar em `src/`, na raiz ou em um subdiretório; PHP e Composer no host são
dispensáveis. Ferramentas PHP genéricas também funcionam com outros layouts.

## Instalar e atualizar

Linux com `flock`, `readlink`, `realpath`, `sha256sum`, `timeout`, Docker Engine, Compose v2 e permissão de uso do Docker, Bash, Python 3,
Git, curl e coreutils. Para este repositório privado, autentique o GitHub CLI
(`gh auth login`, `gh auth setup-git`) com leitura do repositório e do package.
Prepare o login do runner privado sem imprimir credenciais:

```sh
gh auth refresh -h github.com -s read:packages
gh auth token | docker login ghcr.io -u "$(gh api user -q .login)" --password-stdin
```

Instale a versão publicada como `latest`, com CLI global e skill para OpenCode:

```sh
curl -fsSL -H "Authorization: Bearer $(gh auth token)" \
  -H 'Accept: application/vnd.github.raw+json' \
  'https://api.github.com/repos/rocker-code/m2t/contents/scripts/install.sh?ref=main' | sh
```

Atualize pelo mesmo canal:

```sh
curl -fsSL -H "Authorization: Bearer $(gh auth token)" \
  -H 'Accept: application/vnd.github.raw+json' \
  'https://api.github.com/repos/rocker-code/m2t/contents/scripts/update.sh?ref=main' | sh
```

No Bash, use `set -o pipefail` antes do pipeline para detectar também falhas
de transporte do curl. Inclua `~/.local/bin` no `PATH` se necessário e confira
`m2t --help`.
O instalador baixa o runner correspondente à revisão instalada; a atualização
prepara a nova versão antes de ativá-la. Veja detalhes e recuperação em
[Instalação](https://github.com/rocker-code/m2t/wiki/Instalacao).

## Inicializar o projeto

Para `unit`, `test` e `graphql`, use um projeto inicializado. Se receber
`project_not_initialized` (78), só execute `m2t init --json` com autorização
para criar arquivos no checkout. O comando dispensa Docker e credenciais.
Exemplos alternativos para um projeto novo:

```sh
m2t --worktree /caminho/da/worktree init --json
m2t --worktree /caminho/da/worktree init --magento-root backend/magento --integration-config custom.xml --json
```

Em caso de `ambiguous_magento_root`, confirme a aplicação com o responsável.
Na primeira inicialização, `--unit-config`, `--integration-config` e
`--graphql-config` gravam diretamente o nome do XML revisado de cada suíte.
Por padrão, o m2t lê `phpunit.xml.dist` (unit e integração) e
`phpunit_graphql.xml.dist` (GraphQL). Consulte [Configuração](docs/wiki/Configuracao.md).

Confira `exit_code`, `result` e `capabilities` no JSON. `configured` indica
presença dos arquivos; confira `missing` antes de executar a suíte. Em caso de
falha, veja `error_code`, `guidance`, `created` e `preserved` antes de repetir.
O comando preserva edições. Restaure do Git um modelo perdido após inicialização.

Só dois arquivos são criados: `.m2t/config.json` e `.m2t/templates/env.php.template`.
Revise ambos e versione com autorização para outras worktrees e CI. O modelo contém
uma chave pública de teste fixa. Use apenas dados sintéticos compatíveis; o
comando nunca cria `db/dump.sql`. Nunca importe credenciais de desenvolvimento.
As próximas execuções leem as fontes de `dev/tests` da worktree, sem criar cópias ali.
Sem o dump, ainda é possível rodar unit e integração. O `init` não executa testes.

## Primeiro teste

Configure `$HOME/.composer/auth.json` como JSON legível e Python 3 no host antes
de operações dependentes de vendor, mesmo com cache pronto. Não adicione
credenciais ao projeto nem exporte overrides:

```sh
cd /caminho/da/worktree
m2t test app/code/Vendor/Module/Test/Integration --filter NomeDoTeste
```

Os caminhos de teste são relativos a `magento_root`. A primeira execução prepara a
imagem, vendor e serviços; aguarde a preparação. A limpeza/reinstalação segue a
configuração da suíte do projeto, preservando o resultado nativo do PHPUnit.
O terminal retorna um resumo; estágios, progresso e diagnósticos ficam no log
privado da execução. Consulte o ID com `m2t runs show <id> --json`.

```sh
m2t unit app/code/Vendor/Module/Test/Unit
m2t exec -- php -v
m2t --worktree /caminho/da/worktree reset --scope vendor
m2t runs --limit 5
m2t status
m2t down
```

Para GraphQL, remova `--adapter` e a variável `M2T_GRAPHQL_ADAPTER`. Versione a
configuração, o XML e a instalação selecionados, o dump sintético e o template com a chave de teste
compatível. `capabilities.graphql.configured` indica presença dos arquivos.
Confirme o resultado da execução e a contagem de testes. O adaptador de E2E continua independente.

```sh
m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php
m2t down --scope graphql --dry-run
```

`down` remove a instância de integração da worktree atual e conserva o cache compartilhado de
vendor. `exec --write` e `--git` concedem acessos explícitos: leia os limites
antes de executar ferramentas que alteram arquivos ou Git.

Dependências v2 têm semântica de **ambiente instalado**, não de clean install
equivalente a cada comando. Exec/unit/test/GraphQL reutilizam a mesma revisão
compatível, inclusive com plugins Magento. Inputs reconhecidos e pacotes `path`
invalidam a revisão; mudanças customizadas opacas exigem o reset explícito de
vendor. Ele não remove bancos nem executa upgrade só para uma ferramenta.

## Documentação

- [Wiki e requisitos](https://github.com/rocker-code/m2t/wiki/Home)
- [Uso diário e lotes](https://github.com/rocker-code/m2t/wiki/Uso-diario)
- [Ferramentas PHP e hooks](https://github.com/rocker-code/m2t/wiki/Ferramentas-PHP-e-hooks)
- [SQL no sandbox existente](https://github.com/rocker-code/m2t/wiki/SQL-no-sandbox)
- [GraphQL e suas limitações](https://github.com/rocker-code/m2t/wiki/GraphQL)
- [E2E: API Magento em loopback para um cliente independente](https://github.com/rocker-code/m2t/wiki/E2E) — o agente escolhe adaptador, cenário e ID com `m2t e2e`, sem PHPUnit.
- [Comandos](https://github.com/rocker-code/m2t/wiki/Comandos), [configuração](https://github.com/rocker-code/m2t/wiki/Configuracao) e [diagnóstico](https://github.com/rocker-code/m2t/wiki/Solucao-de-problemas)
- [Skill para agentes](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/SKILL.md) · [Desenvolvimento](https://github.com/rocker-code/m2t/wiki/Desenvolvimento)
