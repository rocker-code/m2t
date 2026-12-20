# Lotes de integração / integration batches

## Português

O projeto escolhe os arquivos; o m2t verifica a partição, não decide risco nem
declara que uma seleção parcial é a suíte completa. Somente integração:

```sh
m2t test --manifest /caminho/manifest.json --tag issue=15
m2t batches show batch-20261107T000000Z-1234abcd --json
m2t test --manifest /caminho/manifest.json --resume batch-20261107T000000Z-1234abcd
```

Exemplo de manifesto (troque os arquivos pelos do seu projeto):

```json
{
  "schema": "m2t.test-manifest",
  "schema_version": 1,
  "selection": ["tests/*.php"],
  "phpunit": {"filter": "testA|testB", "group": [], "exclude_group": []},
  "groups": [
    {"id": "first", "files": ["tests/A Test.php"]},
    {"id": "second", "files": ["tests/BTest.php"]}
  ]
}
```

`schema`, `schema_version`, `selection` e `groups` são obrigatórios. `config`
opcional é relativo a `dev/tests/integration/`; sem ele, vale `integration.phpunit`
do projeto (padrão `phpunit-m2t.xml.dist`). `phpunit` opcional aceita
somente `filter` (string não vazia), `group` e `exclude_group` (arrays de strings
não vazias, ordem preservada). Ausência significa sem esses filtros. IDs únicos
seguem `[a-z][a-z0-9-]{0,63}`. Não há overrides por grupo.

Seleções e grupos são arrays não vazios de arquivos/globs relativos a `magento_root`.
Somente arquivos regulares `.php`, ordenados byte a byte; espaços são literais.
Sem diretórios, symlinks, caminhos absolutos, componentes `.`/`..`, caracteres de
controle ou arquivos runtime excluídos do snapshot. Cada padrão deve encontrar
arquivos. Duplicidade (inclusive sobreposição de padrões), omissão e arquivo extra
falham antes de iniciar grupos. JSON tem limite de 8 MiB/profundidade 32; chaves
duplicadas/desconhecidas, tipos errados e campos nulos não são aceitos. O m2t nunca
avalia texto do manifesto como shell. Com manifesto só são permitidos
`--resume`, `--no-wait` e os `--tag` já existentes; não misture argumentos
posicionais, `--config`, `--junit`, `--timings` ou opções PHPUnit adicionais.

Grupos rodam em ordem, sob o lock exclusivo da instância inclusive nos intervalos.
Cada filho mantém preparação, snapshot, readiness, isolamento e cleanup normais;
nenhum `down`/reset é executado entre grupos. Para no primeiro filho com falha ou
evidência incompleta. Stdout PHPUnit e stderr ao vivo continuam disponíveis.

### Evidência e resultados

O diretório privado anunciado fica em
`${XDG_STATE_HOME:-$HOME/.local/state}/m2t/batches/<id>` (diretórios 0700,
arquivos 0600). `batch.json`, `selection.json`, `identity.json`, manifesto privado,
`SHA256SUMS` e `attempts/<n>/groups/<id>/` são independentes dos volumes e dos
registros originais dos filhos. `m2t.run` v1 continua com três artefatos e os
estados existentes; um batch não redefine esse contrato.

O ledger usa `schema: m2t.batch`, `schema_version: 1`, `kind: integration`,
`batch_id`, `state`, boolean `terminal`, `exit_code` inteiro ou null e timestamps
UTC com milissegundos em `times`. Estados: `preparing`, `running`, `passed`,
`failed`, `interrupted`, `incomplete`. `verification` informa horário, fonte e
motivo da observação. `selection` guarda digests e arquivos; `identity` guarda
disponibilidade/motivo e identidades de código/configuração/ambiente. `groups`
lista ID, arquivos, estado, ID/estado/exit do filho (null antes do início),
tentativa, reutilização, motivo, counts e referência relativa da evidência.

`coverage` separa `selected`, `submitted`, `reported`, `not_started`,
`not_observed`, `unexpected` e boolean `complete`. Receipt do runner comprova
submissão, não execução. `reported` exige pelo menos um testcase atribuído ao
arquivo pelo JUnit, inclusive skips; não prova execução de todos os métodos.
Arquivos sem metadados de atribuição não são adivinhados pela classe. Um filtro
pode deixar arquivo selecionado/submetido sem caso reportado: isso é incompleto.
Skip-only pode completar a contabilidade de arquivos, mas não prova assertions
executáveis nem mínimos exigidos pelo consumidor.

`counts` por grupo é null quando desconhecido. `totals` soma somente leaf suites
conhecidas uma vez (`tests`, `assertions`, `failures`, `errors`, `skipped`) e tem
`partial`. `missing_reports` explica grupos sem relatório; `attempts` identifica
tentativas imutáveis. `aggregate.xml` de cada tentativa preserva suites/casos/
diagnósticos originais, sem casos fictícios para trabalho pendente. XML ausente,
malformado, com DTD, counters inválidos ou caminhos inseguros não comprova sucesso.

Exits: validação64, worktree65, busy73, mismatch/unavailable de resume78. Primeiro
exit não zero de filho é preservado; sem falha anterior, cancelamento130;
incompletude sem outra falha69. Exit0 exige todos os grupos completos, receipts e
artefatos íntegros, inputs estáveis, todos os arquivos reportados e zero
failures/errors. Skips permanecem explícitos. Uma seleção verde não prova a suíte
completa de outro projeto.

### Retomada, recuperação e retenção

Resume é explícito, nunca retry automático. Só resultados completos e verificados
são reutilizáveis, uma vez por grupo. Compara manifesto canônico/partição/ordem,
filtros, config bytes, worktree/HEAD/fingerprint estável, CLI, runner/toolchain,
vendor, imagens imutáveis de serviços e settings efetivos (inclusive defaults).
Qualquer diferença ou identidade indisponível rejeita o reaproveitamento inteiro
com78, antes de executar; inicie um novo batch sem resume. Código estável clean ou
dirty reproduzível é obrigatório. Edições transitórias revertidas entre capturas
não são detectáveis; não altere o source nem o sandbox externamente.

Tentativas anteriores não são reescritas; trabalho incompleto recebe novos IDs de
filho. Um batch já aprovado é apenas verificado (sem nova execução). Após SIGKILL,
PID/start ticks, lifetime lock e o filho exato são reconciliados; runner vivo é
busy73, morte não comprovada bloqueia78. Use os comandos existentes scoped
`status`/stop/reset para investigar, nunca deduza término por mtime/JUnit/container.

`down`, reset, gc de instância e pruning explícito dos filhos não apagam cópias do
batch. Não existe export/pruning automático de batches. Manifestos/filtros, logs,
JUnit e aggregate são sensíveis e não redigidos: revise antes de compartilhar.
Retenção é uma ação separada, explícita, sobre o diretório exato de um batch
inativo; nunca faça cleanup abrangente do state.

## English

The project owns the intended selection; m2t validates its exact ordered file
partition, not risk or full-suite sufficiency. Use the commands and JSON above.
This opt-in interface is integration-only. Required fields: `schema`, integer
`schema_version: 1`, nonempty `selection` and `groups`. Optional `config` is
relative to `dev/tests/integration/` and overrides the initialized project's
`integration.phpunit` (`phpunit-m2t.xml.dist` by default). Optional `phpunit` supports only a nonempty `filter` string
and ordered `group`/`exclude_group` string arrays. Group IDs are unique and match
`[a-z][a-z0-9-]{0,63}`; no per-group overrides.

Paths/globs are regular PHP files relative to `magento_root`, sorted bytewise with literal
spaces. No directories, symlinks, traversal, absolute/runtime paths or control
characters. Empty matches, duplicate/overlapping patterns, omissions and extras
fail before any group. Strict JSON is bounded to 8 MiB/depth32, rejects unknown/
duplicate keys, nulls and wrong types, and is never evaluated. Only `--resume`,
`--no-wait` and existing safe `--tag` options accompany `--manifest`; no positional
selection, report/config overrides or arbitrary PHPUnit arguments.

Sequential groups hold the existing instance lock across gaps and retain normal
preparation, readiness, snapshot, isolation and cleanup. First failure or incomplete
evidence stops later work. Native stdout and live stderr remain intact.

Private host storage and `m2t.batch` v1 fields/layout are described above; child
`m2t.run` v1 is unchanged. Nullable unknowns are not zero successes. Coverage lists
distinguish selected, receipt-confirmed submitted, JUnit-attributed reported,
not-started, not-observed and unexpected files. One reported case (including a
skip) accounts for a file, not all its methods. Filtered-out files or missing file
metadata are incomplete, never guessed from classes. Skip-only accounting does
not prove executable assertions or consumer-required minimums. Leaf counts are
summed once; partial totals and missing reports remain explicit. Aggregate JUnit
preserves original cases/diagnostics and never invents pending passing cases.

Validation64, worktree65, busy73, resume mismatch/unavailable78 remain distinct.
The first nonzero child exit wins; otherwise cancellation130, then incomplete69.
Success0 requires complete verified groups, stable inputs, all files reported,
zero failures/errors, with skips explicit. A green subset is not a full-suite pass.

Explicit resume verifies all canonical inputs, stable clean/reproducibly-dirty
code, config bytes/options, immutable runner/toolchain/vendor/service identities
and effective settings/defaults. Any mismatch rejects all reuse before execution;
start a fresh non-resume batch. Successful groups contribute once; unfinished work
gets new child IDs in appended immutable attempts. Completed batches are verified
no-ops. Stable source and no unmanaged sandbox mutations are required; transient
reverted edits between captures are not detectable. Abrupt-loss recovery checks
original PID/start identity, lifetime lock and exact child reconciliation; alive
means busy73 and unverified death blocks78. Use existing scoped recovery, never
infer completion from timestamps, containers or JUnit.

Batch copies survive teardown and child pruning. There is no implicit batch
cleanup/export: retention is a separate deliberate action on an exact inactive
directory. Manifests/filters, logs and JUnit/aggregate are private, sensitive and
unredacted; inspect before sharing. Never broadly clean the state root.
