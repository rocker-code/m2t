> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Solução de problemas

| Sintoma | Causa e solução |
| --- | --- |
| `not inside a Magento worktree` (65) | Rode dentro da worktree ou use `--worktree`. Ela precisa ter `src/composer.json` e `src/dev/tests/integration`. |
| `Composer credentials` (70) | Configure `$HOME/.composer/auth.json` como JSON legível e instale Python 3 no host; overrides não são aceitos. |
| `vendor cache build failed` (70) | Consulte a saída acima (preflight ou Composer), corrija a causa e rode de novo. Builds falhos ou interrompidos nunca são usados. |
| `cannot pull runner image ... docker login ghcr.io` (78) | Faça o login do passo 4 da [opção A](https://github.com/rocker-code/m2t/wiki/Instalacao#opção-a-pela-skill-skillssh), ou confira se a tag existe. |
| `services phase failed` (69) | A saída indica estado/healthcheck, últimos logs (redigidos), causa, recuperação tentada e duração. Se só o AMQP falhar com `Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces`, o m2t reinicia **somente** o AMQP da instância, uma única vez, e prova readiness novamente. Falha persistente, DB/OpenSearch ou perda do Docker não recebem retry. Consulte `docker compose -p <instância> -f skills/m2t-integration-tests/scripts/compose/instance.yaml logs <serviço>` (para GraphQL, use `graphql.yaml`); verifique memória do host e `M2T_STARTUP_TIMEOUT`. Não repita cegamente. Se a instalação/sandbox estiver inválida depois de corrigir a causa, use `m2t reset` (GraphQL: `m2t reset --scope graphql --sandbox-id <id>`); `m2t down` (GraphQL: `m2t down --scope graphql --sandbox-id <id>`) descarta a instância inteira somente quando necessário. |
| `snapshot/preparation/phpunit/runner phase failed (status N)` | O teste conserva o código N original: snapshot não exporta relatórios antigos; preparation precede o PHPUnit; runner significa que a imagem não forneceu marcador da fase. |
| `Allowed memory size of ... exhausted` | Aumente `M2T_PHP_MEMORY_LIMIT` (`6G` ou `-1`) ou rode menos módulos por vez. |
| `platform mismatch` (76) | O lock exige um PHP ou extensão que o runner não tem. Atualize `runner/Dockerfile`. |
| `waiting for instance ...` | Outra execução na mesma worktree está em andamento. Espere, ou use `--no-wait`; `m2t status` mostra o que está ocupado. |
| Sandbox quebrado ou meio instalado | `m2t reset` e rode de novo. Se o container do banco reiniciou (perdendo o tmpfs), o m2t percebe sozinho e limpa o sandbox antigo. |
| `cannot read the worktree` | Os arquivos da worktree precisam ser legíveis por outros usuários. |
| `cannot read required input src/<caminho>` (70 no vendor, 78 no snapshot) | A fase indicada não pode ler uma entrada necessária. Torne esse arquivo ou diretório legível para o runner, sem alterar os arquivos runtime protegidos listados em [Requisitos](https://github.com/rocker-code/m2t/wiki/Requisitos#requisitos). O build falho não grava marker de cache. |
| `docker: permission denied` | Seu usuário precisa estar no grupo `docker` (`sudo usermod -aG docker $USER` e um novo login). |
