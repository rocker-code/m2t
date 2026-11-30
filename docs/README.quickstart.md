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

Em Linux amd64, uma seleção nova usa OpenSearch Minimum 3.10.0 com heap de
128 MiB e dois CPUs. O modo padrão preserva o OpenSearch v2 legado se a
propriedade, a imagem e os recursos forem compatíveis. Para optar pelo
Minimum numa seleção v2 já instalada, use `M2T_SEARCH_PROFILE=auto`.

- `M2T_SEARCH_PROFILE=full` seleciona o Full compatível (256 MiB e dois CPUs
  em Linux amd64). Fora dessa plataforma, mantém o Full anterior.
- `M2T_SEARCH_IMAGE` tem prioridade sobre o perfil e usa a inicialização
  original da imagem customizada, com heap de 512 MiB por padrão.
- `M2T_SEARCH_HEAP` substitui o heap inicial e máximo em qualquer perfil.

O Minimum não inclui o plugin Security nem os plugins distribuídos com o
Full; cada seleção tem um nó privado. Se a imagem não puder ser preparada ou
não ficar pronta, use o Full ou uma imagem compatível no comando original.
Veja [rollback de perfil](installation-global.md#rollback-de-perfil-de-busca).

## Primeiro teste

Configure `$HOME/.composer/auth.json` como JSON legível e Python 3 no host antes
de operações dependentes de vendor, mesmo com cache pronto. Não adicione
credenciais ao projeto nem exporte overrides:

```sh
cd /caminho/da/worktree
m2t test app/code/Vendor/Module/Test/Integration --filter NomeDoTeste
```

Os caminhos de teste são relativos a `src/`. A primeira execução prepara a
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

Para GraphQL, o adaptador disponível é específico do Rancho; outros projetos
precisam de um adaptador revisado. Exemplo ilustrativo de seleção:

```sh
m2t graphql --adapter rancho app/code/Rancho/Club/Test/ApiFunctional/GraphQl/PointsExclusiveAddToCartTest.php
m2t down --scope graphql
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
