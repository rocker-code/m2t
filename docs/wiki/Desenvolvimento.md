> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Desenvolvimento

```text
bin/m2t                                 link para a skill (o CLI de verdade)
skills/m2t-integration-tests/
  SKILL.md                              instruções para os agentes
  scripts/m2t, scripts/lib/             CLI do host
  scripts/compose/instance.yaml         template de uma instância
runner/                                 imagem do runner e scripts internos (/m2t/bin)
tests/                                  bats (runner e CLI), smoke test, testes ao vivo
.github/workflows/runner-image.yml      pipeline de testes e publicação
openspec/                               especificação e design
```

```sh
tests/run.sh                    # suítes bats dentro de uma imagem de testes; só precisa de Docker
tests/run.sh tests/cli/lock.bats
tests/image-smoke.sh            # smoke test da imagem do runner
tests/live/graphql-amqp.sh <imagem-candidata>         # AMQP GraphQL + integração: boot, reparo, isolamento
tests/live/graphql-adapter.sh <imagem-candidata> <Rancho-pinned>  # template seguro
tests/live/graphql-inputs.sh <imagem-candidata> <Rancho-pinned>   # classificação
tests/live/graphql-state.sh <imagem-candidata>         # marcador de baseline
tests/live/graphql-sync.sh <imagem-candidata>          # exclusões runtime, cópias antigas, entradas ilegíveis e módulos transitórios
tests/live/vendor-build.sh <worktree A> <worktree B>          # builds concorrentes e interrompidos
tests/live/no-credentials.sh ~/.composer/auth.json [log...]   # nenhuma credencial vazada
```

Mudou algo em `runner/`? No modo clone, a próxima execução constrói a imagem nova sozinha. Para
publicar, faça merge na `main` ou crie uma tag `v*`.

