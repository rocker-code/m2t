> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Configuração

Tudo é configurado por variáveis de ambiente, todas opcionais. A exceção são as credenciais,
necessárias quando um build de vendor precisa acontecer.

Na instalação global de #31, o runner padrão é o digest GHCR imutável da
revisão instalada, validado durante a instalação/atualização. Na instalação
anterior por skills.sh, o padrão continua sendo a tag `:main`; no clone de
desenvolvimento, é o build local. Uma variável `M2T_RUNNER_IMAGE` explicitamente
definida tem prioridade em todos esses modos. A tabela preservada abaixo usa
“skill” para a instalação anterior por skills.sh, não para o pacote global.

| Variável | Padrão | Para quê |
| --- | --- | --- |
| `M2T_COMPOSER_AUTH_FILE` | nenhum | Caminho de um `auth.json`, lido no host. |
| `COMPOSER_AUTH` | nenhum | Credenciais do Composer em JSON; tem prioridade sobre o arquivo. |
| `M2T_RUNNER_IMAGE` | skill: `ghcr.io/rocker-code/m2t-runner:main`; clone: build local | Imagem do runner a usar. |
| `M2T_OPCACHE_CLI` | `1` | OPcache CLI ativo por padrão; `0` desabilita para diagnóstico ou comparação. |
| `M2T_PHP_MEMORY_LIMIT` | `4G` | `memory_limit` do PHPUnit na execução (`-1` = ilimitado, como no CI). |
| `M2T_STARTUP_TIMEOUT` | `180` | Segundos de espera até os serviços ficarem saudáveis. |
| `M2T_DB_IMAGE` | `mariadb:11.4` | Imagem do banco. |
| `M2T_SEARCH_IMAGE` | `opensearchproject/opensearch:3` | Imagem do motor de busca. |
| `M2T_AMQP_IMAGE` | `rabbitmq:3.13-alpine` | Imagem do broker de mensagens. |
| `M2T_DB_TMPFS_SIZE` | `2g` | Tamanho do tmpfs com os dados do MariaDB. |
| `M2T_SEARCH_HEAP` | `512m` | Heap da JVM do OpenSearch. |
| `XDG_STATE_HOME` | `~/.local/state` | O estado do m2t (locks, horários) fica em `$XDG_STATE_HOME/m2t`. |

Mudanças de imagem e de tamanho dos serviços valem quando a instância é recriada (depois de
`m2t down`).

