## Uso no dia a dia

Edite o código na própria worktree e repita o comando de teste. O m2t inclui
as alterações locais na próxima execução, sem exigir commit ou novo `init`.
Use o mesmo caminho, como `m2t unit app/code/Vendor/Module/Test/Unit`, se o
Magento estiver na raiz, em `src/` ou em outro diretório configurado. O runner
trabalha em uma cópia isolada para que as escritas do Magento fiquem fora da worktree.

### Testes unitários Magento (sem serviços)

```sh
m2t unit app/code/Vendor/Module/Test/Unit/Model/Gateway/Command/OrderCommandTest.php
m2t unit app/code/Vendor/Module/Test/Unit --filter 'testMethod'
m2t --worktree /caminho/worktree unit --config custom.xml \
  --junit /tmp/unit.xml app/code/Vendor/Module/Test/Unit
```

Use um projeto inicializado com `.m2t/config.json`. Os caminhos de teste são
relativos a `magento_root` e aceitam glob entre aspas. `--config` é relativo a
`dev/tests/unit` (padrão `phpunit.xml.dist`); `--filter` e as demais opções PHPUnit são repassadas como argumentos,
sem avaliação por shell. `-c`/`--configuration`, `--bootstrap` e `--log-junit` não podem
substituir a configuração/recibo privado; use `--config` e `--junit` do m2t.
Seleção inválida retorna 64. XML ausente ou inseguro retorna 78.

O comando resolve a worktree, imagem e cache de vendor existente (chave de
`composer.json` + `composer.lock` + ID da imagem). Imagem, preparação/reuso,
snapshot, PHPUnit, saída nativa e limpeza ficam no
`$XDG_STATE_HOME/m2t/executions/<id>/output.log` privado; o stderr recebe apenas
um resultado limitado com ID e duração ou erro com etapa, código e log disponível.
Falhas do PHPUnit preservam o status original; filtro vazio, somente skips ou ausência
de recibo executável não são sucesso (64). `--junit` exporta o relatório do próprio
run inclusive em falha, se produzido; sem a opção não há escrita de relatório no host.
Não se registra `unit` no histórico `m2t runs` v1 de integração/GraphQL.

O ambiente PHP persistente de unitários dispensa banco, busca e broker. Somente
o auxiliar de cópia monta a worktree em `/src` para leitura. O runner recebe
uma cópia em `/app/src` com `vendor` montado somente para leitura. O snapshot
é atualizado a cada execução, incluindo mudanças ainda não commitadas. A worktree,
seu Git index, dono e permissões não são alterados. A preparação Composer é a única
fase que recebe `COMPOSER_AUTH`; o runner final não recebe variável/arquivo de auth
nem socket Docker. Execute apenas código de confiança.
Arquivos runtime conhecidos (`env.php`, `auth.json`, `.env` etc.) não são copiados
para `/app`, mas proteja a worktree de outros arquivos sensíveis antes de executar
testes não confiáveis. Um checkout estável durante a cópia é necessário para prova
reproduzível. Um teste unitário que requer serviços deve usar o fluxo apropriado.

Na saída normal ou Ctrl-C o m2t limpa a cópia da execução e preserva o ambiente PHP. Se o
processo host for morto com SIGKILL, use `m2t doctor` somente como diagnóstico:
uma observação de possível container unit órfão não comprova propriedade nem
autoriza remoção. Não há comando público de limpeza verificada para órfãos unit.
Preserve o recurso e escale intervenção excepcional a um operador humano; agentes
não devem inspecionar internals do Docker ou remover manualmente containers,
volumes, recursos ativos ou caches compartilhados.

Cache compartilhado de vendor não é removido pela limpeza unitária. Seu build no
primeiro uso requer as credenciais Composer existentes; falta/falha de build retorna
70, plataforma incompatível 76 e configuração/Docker inválido 78. O comando não
exige PHP ou Composer instalados no host.

### Integração

O m2t usa `integration.phpunit` e `integration.install_config` em
`dev/tests/integration/`. Os padrões são `phpunit.xml.dist` e
`etc/install-config-mysql.php.dist`. A configuração efetiva fica no ambiente privado.
Use `--config custom.xml` ou `config` no manifesto para trocar só o XML nessa execução.
O log privado identifica a fonte selecionada. Se alterar o XML, a instalação ou
o JSON do projeto, inicie um novo lote em vez de retomar o anterior.

```sh
# Um módulo inteiro
m2t test app/code/Vendor/Module/Test/Integration

# Uma classe ou um método específico
m2t test app/code/Vendor/Module/Test/Integration --filter ExampleTest
m2t test app/code/Vendor/Module/Test/Integration --filter 'ExampleTest::testSavesItem'

# Um arquivo
m2t test app/code/Vendor/Module/Test/Integration/Model/ExampleTest.php

# Vários módulos com glob (use aspas; a expansão sai em ordem alfabética)
m2t test 'app/code/Vendor/*/Test/Integration'

# Vários caminhos de uma vez
m2t test app/code/Vendor/Module/Test/Integration app/code/Vendor/OtherModule/Test/Integration

# Qualquer opção do PHPUnit é repassada sem mudança
m2t test app/code/Vendor/Module/Test/Integration --stop-on-failure --group slow

# Relatório JUnit no host (o único arquivo que o m2t escreve, e só onde você pedir)
m2t test --junit /tmp/module.xml app/code/Vendor/Module/Test/Integration

# Outra configuração do PHPUnit (relativa a dev/tests/integration)
m2t test --config phpunit.xml.dist app/code/Vendor/Module/Test/Integration

# Rodar numa worktree sem entrar nela
m2t --worktree ~/worktrees/outra-feature test app/code/Vendor/Module/Test/Integration

# Falhar na hora, em vez de esperar, se já houver uma execução nesta worktree
m2t test --no-wait app/code/Vendor/Module/Test/Integration

# Suíte inteira num só processo: o PHP pode precisar de mais memória que os 4G padrão
M2T_PHP_MEMORY_LIMIT=6G m2t test 'app/code/Vendor/*/Test/Integration'

# Medir a variação de memória PHP por teste nesta execução direta
m2t test --test-memory -- app/code/Vendor/Module/Test/Integration
```

Dicas:

- **Prefira execuções focadas.** Comece pelo resumo. Se houver falha e precisar
  investigar o reuso, consulte só o trecho relevante com `m2t logs <id> --tail 30`.
  Não abra logs completos de sucesso nem acompanhe a execução para preencher a espera.
  [Regras para agentes e exemplos para o operador](https://github.com/rocker-code/m2t/wiki/Comandos).
- **Edite e rode de novo.** Cada execução testa uma cópia nova da worktree, então arquivos
  editados, criados e apagados sempre entram.
- **Ctrl-C** no terminal de `m2t logs -f` encerra só o leitor. No terminal do
  comando de teste, interrompe também a execução dentro do container.
- **O código de saída** é o do PHPUnit (0, 1 ou 2), ou um dos códigos próprios do m2t (64 a 78)
  quando os testes nem chegaram a rodar.

Em falha, consulte o estágio e, se necessário, um trecho do log para verificar
se o PHPUnit chegou a executar. Um erro de preparação não prova sucesso nem falha dos testes.

`--test-memory` fica desligado por padrão e não se aplica a `--manifest` ou
`--resume`. Use o ID retornado para ver o ranking e seu estado no log privado
com `m2t logs <run-id> --tail 30`. O ranking mostra os cinco maiores deltas
positivos disponíveis. Uma execução interrompida pode ter registros e ranking
parciais. Um processo isolado que não devolve seus eventos não tem delta. Testes
`.phpt` também ficam sem delta: os eventos do PHPUnit vêm do processo pai.

A medição usa os eventos do PHPUnit 10.5: bytes alocados pelo PHP antes da
preparação e ao finalizar o teste no mesmo processo, incluindo setup e teardown
quando o ciclo chega a essas etapas. A diferença também pode ser zero ou
negativa. A granularidade do alocador afeta esses valores; eles não medem RSS,
pico por teste ou vazamento. O diagnóstico de limite e pico da execução
continua independente.

### Lotes de integração / integration batches

`m2t test --manifest <json> [--resume <batch-id>]` executa uma seleção explícita
do projeto em grupos ordenados, com partição exata e evidência privada durável.
Exemplo: `m2t test --manifest manifest.json`. Os arquivos partem de `magento_root`;
`config` substitui o mesmo XML de integração em todos os grupos. Se a raiz ou as
configurações mudarem, inicie um novo lote sem `--resume`.
Consulte [manifesto, resultados, retomada e retenção](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/batches.md).
Um subconjunto verde não comprova a suíte completa. / Runs a project-owned explicit
selection in ordered groups with an exact partition and durable private evidence;
see the bilingual contract above. A green subset does not prove the full suite.
