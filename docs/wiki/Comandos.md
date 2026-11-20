## Referência de comandos

```text
m2t [--worktree <caminho>] <comando> [opções]
```

| Comando | O que faz |
| --- | --- |
| `test [--no-wait] [--config <arquivo>] [--junit <caminho>] [--timings <caminho>] <caminho>... [opções do phpunit]` | Roda o PHPUnit em `src/dev/tests/integration`. Os caminhos são relativos a `src/` e aceitam glob. Argumentos que começam com `-` (e os valores de opções como `--filter`) vão para o PHPUnit sem mudança. Usa `--config`; senão `phpunit-rancho.xml.dist`; senão `phpunit.xml.dist`. Retorna resumo limitado; detalhes ficam no log privado. |
| `unit <caminho>... [opções do phpunit]` | Roda testes unitários sem serviços Magento, com resultado resumido e log privado. |
| `exec [opções] -- <programa> [args...]` | Executa ferramenta PHP isolada; `--write` e `--git` concedem acessos explícitos. |
| `db:sql [--scope graphql] [--sandbox-id <id>] [--no-wait] [--] [SQL]` | Executa SQL no banco do sandbox existente e devolve o resultado solicitado em XML. Veja [SQL no sandbox existente](https://github.com/rocker-code/m2t/wiki/SQL-no-sandbox). |
| `down [--no-wait]` | Remove a instância desta worktree: containers, rede e volumes. O cache de vendor compartilhado fica. |
| `reset [--no-wait]` | Descarta o banco de integração, o sandbox, o código gerado e os módulos de teste. A próxima execução instala do zero. |
| `status` | Lista todas as instâncias: estado (`running`, `stopped`, `busy`), última execução, chave do vendor, worktree e `orphaned` quando a worktree sumiu. |
| `gc [--idle <duração>]` | Remove instâncias órfãs; com `--idle` (`30m`, `12h`, `2d`), também as sem execução no período. Depois remove caches de vendor sem uso e informa o espaço liberado. |
| `help`, `--help` | Ajuda, com a tabela de códigos de saída. |

| Opção | Comandos | Efeito |
| --- | --- | --- |
| `--worktree <caminho>` | todos (opção global, antes do comando) | Usa a worktree que contém `<caminho>` em vez da pasta atual. |
| `--no-wait` | `test`, `down`, `reset`, `db:sql` | Sai com 73 se a instância estiver ocupada, em vez de esperar. |
| `--config <arquivo>` | `test` | Configuração do PHPUnit, relativa a `src/dev/tests/integration`. |
| `--junit <caminho>` | `test` | Grava um relatório JUnit XML nesse caminho do host (pode ser dentro ou fora da worktree). |

A worktree é a pasta ancestral mais próxima que contém `src/composer.json` e
`src/dev/tests/integration`.
