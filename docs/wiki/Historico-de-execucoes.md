## Histórico de execuções

Testes de integração individuais e `graphql` anunciam `m2t: run <id>` no
stderr antes da preparação. `m2t test --manifest` usa um ID `batch-*`.
O retorno operacional é limitado: detalhes de preparação, PHPUnit e progresso
por teste ficam somente no log privado. Em falha, o resumo informa fase,
código e caminho absoluto do log quando disponível. Não existe modo verboso.
`unit` e `exec` mantêm logs e recibos privados separados em
`$XDG_STATE_HOME/m2t/executions/<id>/`, fora de `m2t runs`; não são registros
`m2t.run` e não aparecem em `runs show`/`runs export`. Antes da preparação,
o arquivo privado `selection` associa o ID à raiz física do projeto e ao
instante inicial, quando disponível. O recibo `result` continua separado.
`m2t logs` consulta `output.log` nos dois diretórios. Use o ID para históricos
sem associação ou início confiável e para `exec -- php -v` sem projeto. A
preparação de dependências de lotes não participa da seleção.
Após uma falha, consulte só o trecho necessário; não abra o log completo
automaticamente após sucesso. Veja [Comandos](https://github.com/rocker-code/m2t/wiki/Comandos) para os exemplos.

**Contrato para consumidores (#39 e repositórios dependentes):** não analise
stdout/stderr operacional como progresso ou resultado de testes. Para execuções
individuais de integração ou GraphQL, use o resumo `M2T:`, `m2t runs show <id> --json`
para dados estruturados e `runs verify` para integridade. Exporte logs somente
com `--include-logs` quando necessário.
Resultados explicitamente solicitados como dados (`db:sql`) não são logs
operacionais e mantêm seu contrato próprio.
O registro sempre ativo fica em `$XDG_STATE_HOME/m2t/runs/<id>` (padrão:
`~/.local/state/m2t/runs`), fora dos volumes e da worktree. Inclui saída combinada
(`output.log`), timings e o JUnit que puder ser atribuído àquela execução, mesmo
sem `--junit`/`--timings`. Essas opções continuam exportando para seus destinos.
Diretórios são privados (`0700`), arquivos de evidência `0600`. Falhas de gravação
ou finalização não transformam um comando com falha em sucesso nem permitem
declarar uma execução sem log completo como validada.

Para [aguardar uma execução conhecida](Agentes.md#espera-e-retomada-de-uma-execução),
preserve o ID e aguarde o próximo evento do executor. Silêncio, inclusive na
preparação inicial, não justifica consultar o histórico repetidamente.

- **Diagnóstico pontual:** use o comando correspondente ao ID anunciado
  quando houver pedido de status, resultado desconhecido numa retomada,
  falha ou indício concreto de travamento. Se ainda estiver ativa, volte a
  aguardar a mesma execução.
- **Verificação terminal:** ao receber a conclusão, confirme o estado final
  e o código de saída original pelo mesmo ID e verifique a integridade
  aplicável antes de declarar sucesso.
  Estado ativo ou incompleto, falha original ou integridade não confirmada
  não permitem declarar sucesso.

- **Integração individual ou GraphQL (`run-*`):** use `m2t runs show <id> --json`
  para consultar o estado pontualmente ou confirmar o resultado final. Use
  `m2t runs verify <id>` para verificar a integridade do registro terminal.
- **Lote de integração (`batch-*`, `m2t test --manifest`):** use
  `m2t batches show <id> --json` para consulta pontual ou verificação terminal.
  O comando verifica a integridade do registro do lote antes de retornar o JSON.
  Para declarar sucesso, confirme o `batch_id` esperado, `terminal: true`,
  `state: "passed"` e `exit_code: 0`. O código de saída de `show` é o da consulta;
  o do lote é o campo `exit_code`. Se a consulta falhar, o resultado fica sem
  verificação. Um run filho verificado não comprova o resultado do lote.
- **`unit` e `exec`:** confira o retorno limitado do executor e o recibo privado
  correspondente.

```sh
m2t test --tag issue=12 --tag workflow_run=wf-example app/code/Vendor/Module/Test/Integration
# Exemplos de consultas pontuais ao histórico, não passos de acompanhamento.
m2t runs --json --tag issue=12
m2t runs show run-20261107T040000Z-1234abcd --json
# Substitua o ID pelo anunciado. Em novos registros GraphQL, confira
# selection.config identifica o XML selecionado na suíte (phpunit_graphql.xml.dist
# por padrão ou o caminho configurado, como custom.xml); selection.adapter é null.
m2t runs fingerprint --json
m2t runs fingerprint --run run-20261107T040000Z-1234abcd
m2t runs export run-20261107T040000Z-1234abcd /caminho/novo-bundle
m2t runs verify run-20261107T040000Z-1234abcd
m2t runs verify /caminho/novo-bundle
m2t gc --runs-older-than 30d
```

Tags repetíveis aceitam somente `workflow_run`, `issue`, `stage`, sem duplicatas,
com identificadores de até 256 caracteres seguros; nunca passe segredos nas tags.
O JSON `m2t.run` versão inteira `1` distingue `preparing`, `running`, `detached`,
`passed`, `failed`, `interrupted`, `incomplete`. Campos novos podem ser acrescentados;
consumidores devem ignorá-los. Mudança de estado/tipo/significado exige nova versão.
A consulta informa origem e horário UTC da verificação. `running`/`detached` indicam
uma invocação runner verificada, não necessariamente um PHPUnit ainda em execução.
Lock com PID/start identity confirma o CLI; após sua perda, só uma sessão runner
com run ID/SID/start ticks correspondentes confirma `detached`. Lock órfão ou Docker
indisponível deixam `incomplete`, não terminal, com resultado desconhecido e nova
verificação possível. Só saída observada pelo CLI finaliza: 0 passa, 130 interrompe,
demais códigos falham. JUnit passando não transforma falha posterior de restore em
sucesso; quarentena DIRTY e precedência do erro anterior continuam válidas.

A identidade usa Git sem atualizar o index, inclui alterações staged/unstaged,
remoções, symlinks e untracked não ignorados, e compara antes/depois do snapshot
e depois da execução. Usa o catálogo runtime de `m2t-snapshot-lib.sh`: não lê os
arquivos runtime excluídos, mas templates, `.dist`, `config.php` e dump continuam
inputs. Arquivo ignorado que seria copiado torna a identidade `unavailable`, sem
registrar seu nome/conteúdo. Mudança concorrente observada torna-a `ambiguous`.
Não há promessa de detectar alteração A→B→A entre capturas: prova definitiva exige
checkout estável. Só um destino de relatório novo e exato é excluído das capturas;
destinos preexistentes continuam inputs. `fingerprint --run` reproduz esse escopo
e o tipo registrado (integração/GraphQL); sem `--run`, usa o escopo de integração.

Metadados não copiam credenciais Composer, caminhos de auth, valores arbitrários de
ambiente ou argumentos PHPUnit sensíveis; seletores não seguros são `[redacted]`.
**Logs e JUnit não são redigidos** e podem conter segredos/dados pessoais. O export
padrão omite ambos, remove caminhos absolutos locais dos metadados e usa nomes de
artefatos relativos. `--include-logs` e `--include-reports` são opt-ins com aviso;
revise todo bundle antes de compartilhar, inclusive metadados. Destino deve ser
novo/vazio e sem symlinks. `SHA256SUMS` cobre o JSON exportado e cada artefato incluso;
`verify` retorna 1 para alteração/ausência, e não certifica execução ainda ativa.
Checksums provam consistência dos bytes, **não autenticidade nem suficiência** de testes.

`down`, `reset` e `gc` normal preservam o histórico. Não há retenção automática.
`gc --runs-older-than` é a limpeza explícita: só registros terminais antigos e
desbloqueados, nunca `detached`/`incomplete` ou um CLI ativo; não remove instâncias.
