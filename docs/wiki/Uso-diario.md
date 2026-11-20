## Uso no dia a dia

### Testes unitários Magento (sem serviços)

```sh
m2t unit app/code/Rancho/PagBankPayment/Test/Unit/Model/Gateway/Command/PagBankOrderCommandTest.php
m2t unit app/code/Vendor/Module/Test/Unit --filter 'testMethod'
m2t --worktree /caminho/worktree unit --config phpunit.xml.dist \
  --junit /tmp/unit.xml app/code/Vendor/Module/Test/Unit
```

Os caminhos de teste são relativos a `src/`, independentemente do diretório atual; aceitam
glob entre aspas. `--config` é relativo a `src/dev/tests/unit` (padrão
`phpunit.xml.dist`); `--filter` e as demais opções PHPUnit são repassadas como argumentos,
sem avaliação por shell. `-c`/`--configuration`, `--bootstrap` e `--log-junit` não podem
substituir a configuração/recibo privado; use `--config` e `--junit` do m2t.
Configurações/caminhos ausentes ou que escapem de `src/` falham com 64.

O comando resolve a worktree, imagem e cache de vendor existente (chave de
`composer.json` + `composer.lock` + ID da imagem). Imagem, preparação/reuso,
snapshot, PHPUnit, saída nativa e limpeza ficam no
`$XDG_STATE_HOME/m2t/executions/<id>/output.log` privado; o stderr recebe apenas
um resultado limitado com ID e duração ou erro com etapa, código e log disponível.
Falhas do PHPUnit preservam o status original; filtro vazio, somente skips ou ausência
de recibo executável não são sucesso (64). `--junit` exporta o relatório do próprio
run inclusive em falha, se produzido; sem a opção não há escrita de relatório no host.
Não se registra `unit` no histórico `m2t runs` v1 de integração/GraphQL.

Não há Compose, instalação Magento, banco, busca, broker nem cache de código mutável
compartilhado: cada invocação usa um container `m2t-unit-*` com label `m2t.kind=unit`,
`/src` vinculado à worktree somente para leitura, `/app` em volume anônimo gravável e
`/app/src/vendor` sobreposto pelo volume compatível somente para leitura. O snapshot
é atualizado a cada execução, incluindo mudanças ainda não commitadas. A worktree,
seu Git index, dono e permissões não são alterados. A preparação Composer é a única
fase que recebe `COMPOSER_AUTH`; o runner final não recebe variável/arquivo de auth
nem socket Docker. **Limite:** o código executado pode ler o bind `/src` inteiro,
inclusive arquivos locais legíveis ali: isto não é um sandbox geral de segredos.
Arquivos runtime conhecidos (`env.php`, `auth.json`, `.env` etc.) não são copiados
para `/app`, mas proteja a worktree de outros arquivos sensíveis antes de executar
testes não confiáveis. Um checkout estável durante a cópia é necessário para prova
reproduzível. Um teste unitário que requer serviços deve usar o fluxo apropriado.

Na saída normal ou Ctrl-C o container e seu volume anônimo são removidos. Se o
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

```sh
# Um módulo inteiro
m2t test app/code/Rancho/Club/Test/Integration

# Uma classe ou um método específico
m2t test app/code/Rancho/Club/Test/Integration --filter FavoriteFlowTest
m2t test app/code/Rancho/Club/Test/Integration --filter 'FavoriteFlowTest::testAddsFavorite'

# Um arquivo
m2t test app/code/Rancho/Club/Test/Integration/Model/FavoriteFlowTest.php

# Vários módulos com glob (use aspas; a expansão sai em ordem alfabética)
m2t test 'app/code/Rancho/*/Test/Integration'

# Vários caminhos de uma vez
m2t test app/code/Rancho/Club/Test/Integration app/code/Rancho/Artist/Test/Integration

# Qualquer opção do PHPUnit é repassada sem mudança
m2t test app/code/Rancho/Club/Test/Integration --stop-on-failure --group slow

# Relatório JUnit no host (o único arquivo que o m2t escreve, e só onde você pedir)
m2t test --junit /tmp/club.xml app/code/Rancho/Club/Test/Integration

# Outra configuração do PHPUnit (relativa a src/dev/tests/integration)
m2t test --config phpunit.xml.dist app/code/Rancho/Club/Test/Integration

# Rodar numa worktree sem entrar nela
m2t --worktree ~/worktrees/outra-feature test app/code/Rancho/Club/Test/Integration

# Falhar na hora, em vez de esperar, se já houver uma execução nesta worktree
m2t test --no-wait app/code/Rancho/Club/Test/Integration

# Suíte inteira num só processo: o PHP pode precisar de mais memória que os 4G padrão
M2T_PHP_MEMORY_LIMIT=6G m2t test 'app/code/Rancho/*/Test/Integration'
```

Dicas:

- **Prefira execuções focadas.** Toda execução reinstala o sandbox (`TESTS_CLEANUP=enabled` na
  configuração do Rancho), o que custa 1 a 2 minutos antes do primeiro teste.
- **Edite e rode de novo.** Cada execução testa uma cópia nova da worktree, então arquivos
  editados, criados e apagados sempre entram.
- **Ctrl-C** interrompe também a execução dentro do container. A próxima começa limpa.
- **O código de saída** é o do PHPUnit (0, 1 ou 2), ou um dos códigos próprios do m2t (64 a 78)
  quando os testes nem chegaram a rodar.

Consulte o estágio e o log antes de concluir se o PHPUnit chegou a executar; um
erro de preparação não prova sucesso nem falha dos testes.

### Lotes de integração / integration batches

`m2t test --manifest <json> [--resume <batch-id>]` executa uma seleção explícita
do projeto em grupos ordenados, com partição exata e evidência privada durável.
Consulte [manifesto, resultados, retomada e retenção](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/batches.md).
Um subconjunto verde não comprova a suíte completa. / Runs a project-owned explicit
selection in ordered groups with an exact partition and durable private evidence;
see the bilingual contract above. A green subset does not prove the full suite.
