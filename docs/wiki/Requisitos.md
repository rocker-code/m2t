## Requisitos

| Requisito | Como verificar |
| --- | --- |
| Linux amd64 com Docker Engine | `docker version` (precisa mostrar as seções Client e Server) |
| Docker Compose v2 | `docker compose version` |
| Seu usuário pode usar o Docker sem `sudo` | `docker ps` funciona sem `sudo` |
| `bash`, `flock`, `realpath`, `sha256sum`, GNU coreutils | já vêm em qualquer distribuição Linux comum |
| Credenciais do `repo.magento.com` para operações com vendor | `$HOME/.composer/auth.json` (veja [Credenciais](https://github.com/rocker-code/m2t/wiki/Instalacao#credenciais-do-magento)) |
| Git, curl e Python 3 | A [instalação global](https://github.com/rocker-code/m2t/wiki/Instalacao#instalação-global) dispensa login GitHub e GHCR. Canal público pendente de validação. |
| Memória: cerca de 1,5 GB por instância ociosa, mais o PHP durante a execução | `free -h` |

As entradas necessárias da worktree precisam ser legíveis por outros usuários, porque o build do
vendor usa um usuário fixo sem privilégios. As permissões padrão do git (0644/0755) já atendem.
O m2t **não lê nem copia** os arquivos runtime do host `src/app/etc/env.php`, `src/auth.json`,
`src/.env`, `src/nginx.conf`, `src/dev/tests/integration/etc/install-config-mysql.php`,
`src/dev/tests/api-functional/config/install-config-mysql.php` e o `.env` da raiz: podem ser
protegidos (0600). Os templates versionados (`*.dist`, `*.sample`, `*.template`) continuam sendo
copiados; a configuração dos testes é gerada no sandbox isolado.

O projeto inicializado precisa de `composer.json` e `composer.lock` na raiz
Magento configurada, além dos arquivos da suíte solicitada. Consulte [Configuração](Configuracao.md).
