> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Fluxos comuns

**Várias worktrees em paralelo.** Cada worktree tem sua instância, então basta rodar. Duas
execuções na **mesma** worktree são serializadas: a segunda mostra
`waiting for instance ...` e espera a primeira terminar.

**Depois de uma execução interrompida ou de erros estranhos de sandbox:**

```sh
m2t reset      # descarta banco, sandbox, código gerado e módulos de teste desta instância
m2t test ...   # a próxima execução reinstala tudo do zero
```

**Ao apagar uma worktree:** rode `m2t down` antes. Se esquecer, o `m2t gc` remove depois as
instâncias cujas worktrees não existem mais.

**Limpeza periódica** (cada instância ociosa ocupa cerca de 1,5 GB de RAM):

```sh
m2t status             # o que existe: running, stopped, busy, orphaned
m2t gc --idle 12h      # remove órfãs e instâncias sem execução há 12 horas,
                       # e caches de vendor que nenhuma instância usa
```

O `gc` nunca remove uma instância ou um cache em uso (`busy`).

**Ver o que está acontecendo dentro de uma instância:**

```sh
m2t status                                                 # nome da instância
docker compose -p <instância> ps
docker compose -p <instância> logs db                      # ou search, amqp, runner
docker exec -it <instância>-runner-1 bash                  # cópia da worktree em /app
```

