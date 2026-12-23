# m2t — testes Magento 2 por worktree

Execute testes de integração, unitários e GraphQL em Docker, com banco e sandbox
isolados por worktree. O Magento usa o layout `src/`; PHP e Composer no host são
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

Instale a versão da `main`, com CLI global e skill para OpenCode:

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

## OpenSearch no sandbox

Os comandos habituais `m2t test` e `m2t graphql` baixam e iniciam o
OpenSearch Minimum 3.10.0 quando necessário. Cada seleção tem seu próprio nó,
sem portas publicadas. O servidor Docker precisa ser Linux amd64. O padrão
é 128 MiB de heap e dois CPUs; use `M2T_SEARCH_HEAP` para ajustar o heap inicial
e máximo de uma seleção nova. Remova valores antigos de `M2T_SEARCH_IMAGE`
ou `M2T_SEARCH_PROFILE` do ambiente.

O Minimum não inclui o plugin Security nem outros plugins da distribuição
Full. Extensões que exigem esses plugins não são suportadas. Em caso de
falha, verifique a plataforma, a imagem fornecida pelo M2T e o log do
serviço. Um sandbox Full existente é preservado; use uma seleção nova ou
[recrie a seleção descartável](installation-global.md#aposentar-sandboxes-full)
pelo ciclo de vida existente.

## Primeiro teste

Configure `$HOME/.composer/auth.json` como JSON legível e Python 3 no host antes
de operações dependentes de vendor, mesmo com cache pronto. Não adicione
credenciais ao projeto nem exporte overrides:

```sh
cd /caminho/da/worktree
# Apenas na adoção inicial, com autorização para criar os arquivos:
m2t init --json
m2t test app/code/Vendor/Module/Test/Integration --filter NomeDoTeste
```

Os caminhos de teste são relativos a `magento_root` em `.m2t/config.json`. A primeira execução prepara a
imagem, vendor e serviços; aguarde a preparação. A limpeza/reinstalação segue a
configuração da suíte do projeto, preservando o resultado nativo do PHPUnit.
O terminal retorna um resumo; estágios, progresso e diagnósticos ficam no log
privado da execução. Consulte o ID com `m2t runs show <id> --json`.

```sh
m2t unit app/code/Vendor/Module/Test/Unit
m2t exec -- php -v
m2t runs --limit 5
m2t status
m2t down
```

O `init` cria apenas `.m2t/config.json` e `.m2t/templates/env.php.template`.
Para GraphQL, revise e versione com autorização os dois arquivos, o XML e a
instalação selecionados em `dev/tests/api-functional` e um dump sintético
compatível com a chave fixa de teste. Remova `M2T_GRAPHQL_ADAPTER`.

```sh
m2t graphql app/code/Vendor/Module/Test/ApiFunctional/GraphQl/AddToCartTest.php
m2t down --scope graphql --dry-run
```

`down` remove a instância de integração da worktree atual e conserva o cache compartilhado de
vendor. `exec --write` e `--git` concedem acessos explícitos: leia os limites
antes de executar ferramentas que alteram arquivos ou Git.

## Documentação

- [Wiki e requisitos](https://github.com/rocker-code/m2t/wiki/Home)
- [Uso diário e lotes](https://github.com/rocker-code/m2t/wiki/Uso-diario)
- [Ferramentas PHP e hooks](https://github.com/rocker-code/m2t/wiki/Ferramentas-PHP-e-hooks)
- [SQL no sandbox existente](https://github.com/rocker-code/m2t/wiki/SQL-no-sandbox)
- [GraphQL e suas limitações](https://github.com/rocker-code/m2t/wiki/GraphQL)
- [Comandos](https://github.com/rocker-code/m2t/wiki/Comandos), [configuração](https://github.com/rocker-code/m2t/wiki/Configuracao) e [diagnóstico](https://github.com/rocker-code/m2t/wiki/Solucao-de-problemas)
- [Skill para agentes](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/SKILL.md) · [Desenvolvimento](https://github.com/rocker-code/m2t/wiki/Desenvolvimento)
