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
| `logs [<id>] [--tail N] [-f ou --follow]` | Consulta o `output.log` privado de uma execução. Por padrão, retorna as últimas 100 linhas e encerra. |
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

### Logs de uma execução

**Agentes: usem primeiro o resumo.** Só um pedido explícito do usuário para
o agente acompanhar a execução autoriza `-f` ou `--follow`. Implementar o
recurso ou rodar testes não dá essa autorização. Nunca preencha a espera com
`tail -f`, leituras repetidas, polling ou subprocessos de streaming. Não abra
logs completos após sucesso. Os bytes originais podem conter segredos e
caracteres de controle; proteja o conteúdo antes de compartilhá-lo.

**Diagnóstico pelo agente após falha:** `m2t logs <id> --tail 30`. Substitua
`<id>` pelo ID anunciado. Amplie o trecho só por necessidade concreta de diagnóstico.

**Operador em outro terminal:**

```sh
m2t logs -f
m2t --worktree /caminho/do/projeto logs --tail 0 --follow
```

Sem ID, o leitor escolhe uma vez a execução de início mais recente entre
`test`, `graphql`, `unit` e `exec` na raiz atual ou selecionada. Em empate
de milissegundos prevalece o maior ID em ordem lexical. Históricos sem raiz
ou início confiável exigem um ID. Com ID, pode consultar fora do projeto;
uma `--worktree` explícita conflitante com a raiz registrada é recusada.
O leitor usa Python 3 localmente, sem Docker, Composer ou autenticação.

`--tail N` aceita um inteiro decimal não negativo. Zero omite o conteúdo
anterior. O conteúdo vai para stdout; ID, tipo e caminho absoluto vão para
stderr, junto com a worktree na seleção automática. O acompanhamento continua
no mesmo arquivo mesmo depois que o produtor termina. Ctrl+C encerra só o
leitor (130). Perda de acesso, substituição ou truncamento detectado encerram
a leitura com erro. Essa é a única exceção à restrição de streaming da #46:
os comandos de execução continuam retornando resumos ou erros.

O código do leitor indica apenas leitura concluída (0), indisponibilidade ou
erro de leitura (1), uso ou ID inválido/desconhecido (64) ou worktree inválida
(65). Um log vazio ou parcial é válido e não comprova o resultado do teste.
