## Referência de comandos

```text
m2t [--worktree <caminho>] <comando> [opções]
```

| Comando | O que faz |
| --- | --- |
| `init --json` | Cria arquivos de teste com autorização explícita. Revise os arquivos antes de versioná-los. |
| `test [--no-wait] [--config <arquivo>] [--junit <caminho>] [--timings <caminho>] <caminho>... [opções do phpunit]` | Roda integração com `integration.phpunit` (padrão `phpunit.xml.dist`) e `integration.install_config` (padrão `etc/install-config-mysql.php.dist`). Os caminhos partem de `magento_root` e aceitam glob. |
| `test --manifest manifest.json [--resume <id>]` | Executa grupos com a mesma configuração de integração ou o `config` do manifesto. |
| `unit [--config <arquivo>] <caminho>... [opções do phpunit]` | Roda testes unitários sem serviços Magento com `unit.phpunit` (padrão `phpunit.xml.dist`), resultado resumido e log privado. |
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
| `--config <arquivo>` | `test`, `unit` | XML relativo a `dev/tests/integration` ou `dev/tests/unit` na aplicação. |
| `--junit <caminho>` | `test` | Grava um relatório JUnit XML nesse caminho do host (pode ser dentro ou fora da worktree). |

O m2t usa o `.m2t/config.json` mais próximo dentro da worktree Git.
