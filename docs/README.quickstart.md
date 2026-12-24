# m2t — testes Magento 2 por worktree

Execute testes de integração, unitários e GraphQL em Docker, com banco e sandbox
isolados por worktree. O Magento usa o layout `src/`; PHP e Composer no host são
dispensáveis. Ferramentas PHP genéricas também funcionam com outros layouts.

## Instalar e atualizar

**Canal público pendente de validação.** Os comandos abaixo descrevem o canal
planejado. A prova anônima real de instalação e atualização ainda está pendente.

Use Linux com Docker Engine Linux amd64, permissão para o daemon, plugin
Compose v2, Bash, Python 3, Git, curl, `flock` e coreutils (`mktemp`, `tail`,
`readlink`, `realpath`, `sha256sum`, `timeout`). A distribuição dispensa
GitHub CLI, tokens, login no registro e credenciais Composer.

Instalar a CLI e a skill para OpenCode e Codex:

```sh
(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/install.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 1 "$d/script")" = '# m2t-install-complete' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)
```

Atualizar explicitamente pelo script externo:

```sh
(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/update.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 1 "$d/script")" = '# m2t-update-complete' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)
```

Por padrão, os dois comandos selecionam a release estável aprovada mais recente
no GitHub. Para fixar uma versão, troque a última linha `sh "$d/script"` por
`sh "$d/script" --version 1.2.0` ou `sh "$d/script" --version 1.3.0-rc.1`.
Pré-releases exigem versão explícita. Releases antigas sem pacote são incompatíveis.

O instalador verifica o pacote, o runner e o OpenSearch por digest antes de
ativar a versão. Se falhar, confira rede e disponibilidade da release e repita
o comando. Se necessário, use `export PATH="$HOME/.local/bin:$PATH"`, execute
`m2t --help` e abra uma nova sessão do agente. Não há atualização automática.

[Guia de instalação e recuperação](installation-global.md).

## OpenSearch no sandbox

Os comandos habituais `m2t test` e `m2t graphql` iniciam o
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
