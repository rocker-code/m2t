# API Magento E2E para agentes

Um agente prepara a API com `m2t e2e` e entrega o endpoint ao executor do
projeto. A CLI não executa a suíte. Use o mesmo host, usuário, diretório de
estado, daemon e worktree Git em todas as sessões. A identidade inclui o
diretório Git comum, o caminho canônico, o escopo e o ID explícito
(`[A-Za-z0-9][A-Za-z0-9_.-]{0,127}`). Não há ID nem adaptador padrão.

**Limite de confiança.** Use Linux amd64, Docker Engine local 28+ com socket
Unix, Compose v2 com `start --wait`, Python 3, Git, tar e uma versão correspondente
da CLI e do runner. Configure previamente o acesso do executor ao Composer
no caminho fixo `$HOME/.composer/auth.json`, inclusive para `up` quente.
Somente o construtor efêmero recebe esse acesso. Use código revisado e dados
sintéticos em host confiável: qualquer usuário local pode acessar loopback.
Não há túnel, suporte a dispositivos remotos nem isolamento de código hostil.
O relay publica apenas `127.0.0.1` numa porta TCP dinâmica e encaminha para
o PHP da rede interna. O Magento não escuta na rede compartilhada do banco.
Minimum, Valkey e RabbitMQ são exclusivos e privados.

## Escolha da aplicação

Use a raiz Git em `--worktree` nos três casos. Mesmo dentro de um módulo,
o E2E lê apenas `.m2t/config.json` da raiz Git. O `magento_root` explícito
tem precedência sobre `src/`. Não precisa de `init`, PHPUnit ou arquivos
de GraphQL funcional. Configuração inválida ou instalação ausente resulta
em `invalid_config` (78), sem procurar outra aplicação.

| Configuração do worktree | Aplicação Magento |
|---|---|
| Arquivo ausente ou `{"version":1}` | `src/` |
| `{"version":1,"magento_root":"."}` | Raiz Git |
| `{"version":1,"magento_root":"shop/web"}` | `shop/web/` |

## Adaptador v1

Versione `.m2t/e2e/NAME/adapter.json`:

```json
{
  "version": 1,
  "install": {"mode": "fresh"},
  "config": {"locale": "en_US", "currency": "USD", "timezone": "UTC"},
  "scenarios": {"catalog": "scenarios/catalog.php"}
}
```

Os quatro campos são obrigatórios. Não repita chaves nem acrescente comandos,
serviços ou credenciais. Nome do adaptador, cenário e nome-base do script:
`[a-z][a-z0-9_-]{0,63}`. Declare pelo menos um cenário; cada arquivo PHP fica
diretamente em `scenarios/` do adaptador. A CLI executa o script selecionado
uma vez, como usuário sem privilégios, a partir de `/app/src`, com bootstrap
Magento normal (`require 'app/bootstrap.php'`). Retorne zero após gravar os
dados; o agente aguarda também os índices e a prova HTTP. Cenários podem ser
destrutivos dentro do sandbox. Prefira reset antes de reaplicar.

`fresh` usa `setup:install`. Para restaurar um dump de teste e aplicar
configuração e upgrade, substitua `install` por:

```json
{"mode":"dump","dump":"docker/db/dump.sql","template":"src/app/etc/env.php.template"}
```

Os caminhos são relativos à raiz Git, em subdiretórios de letras ASCII,
dígitos, `_` ou `-`; os nomes terminam em `.sql` e `env.php.template`.
No exemplo de importação, mantenha `docker/db/dump.sql` na raiz Git. Para um
template dentro do Magento, use `src/app/etc/env.php.template` no layout
convencional, `app/etc/env.php.template` em `.` e
`shop/web/app/etc/env.php.template` em `shop/web`. Já o `catalog` do `demo`
fica em `.m2t/e2e/demo/scenarios/catalog.php` nos três layouts.
Somente o adaptador `dump` recebe os dois arquivos declarados. A cópia
privada exclui outras instalações, checkouts aninhados e demais adaptadores.

O template segue o contrato de placeholders do validador `render_env` de
`runner/bin/m2t-graphql`, com chave exclusivamente de teste compatível com
o dump. O runner controla conexão e conta restrita, URLs, armazenamento,
prefixo de busca, cache, filas e sessões. Não inclua dados reais, integrações
externas, segredos nem overrides de lojas conflitantes. Valores aceitos:
`en_US` ou `pt_BR`, `USD` ou `BRL`, `UTC`, `America/Sao_Paulo` ou
`America/New_York`. Exemplos completos: [instalação limpa e importação de dump](https://github.com/rocker-code/m2t/tree/main/tests/fixtures/e2e).

A aplicação selecionada contém `composer.json`, `composer.lock`, `app/bootstrap.php`,
`bin/magento` e `pub/index.php`, todos versionados e não vazios. A cópia inclui
entradas versionadas da aplicação, adaptador e scripts declarados; exclui vendor, runtime, `.git`,
`env.php`, `.env`, `auth.json`, `generated/`, `var/`, mídia e conteúdo estático
gerado. Não use links, caminhos absolutos, alterações não commitadas em entradas
selecionadas ou dependências externas à cópia. O checkout permanece intacto.
Use revisão imutável durante o ciclo. Não precisa de XML funcional nem PHPUnit.

## Ciclo local

Com a CLI no PATH, `jq`, `curl` e o adaptador demo já incorporado ao projeto:

```sh
set -eu
project=/copia/git/demo
id=suite-a
api() { m2t --worktree "$project" e2e "$@" --sandbox-id "$id" --json; }
ready() {
  jq -er --arg id "$id" 'select(.version==1 and .sandbox_id==$id and .adapter=="demo"
    and .result=="ok" and .exit_code==0 and .state=="ready"
    and .base_url!=null and .graphql_url!=null) | .graphql_url'
}
reply=$(api up --adapter demo --timeout 900)
url=$(echo "$reply" | ready)
reply=$(api seed --scenario catalog)
test "$url" = "$(echo "$reply" | ready)"
data=$(curl --noproxy '*' -fsS --max-time 30 -H 'Content-Type: application/json' \
  --data '{"query":"{products(filter:{sku:{eq:\"demo-70\"}}){items{sku}}}"}' "$url")
echo "$data" | jq -e 'has("errors") == false and .data.products.items[0].sku=="demo-70"'
reply=$(api status)
test "$url" = "$(echo "$reply" | ready)"
api reset
api down --dry-run
api down --yes
```

`up` aguarda o POST de `storeConfig { store_code }` pela URL publicada.
O limite total é 900 s por padrão (`--timeout` de 1 a 3600 s). `up`
compatível preserva URL, sessão e dados, sem reinstalar. Ao retomar,
use `status` uma vez: `stopped` indica ausência, `preparing` uma operação
ativa, `failed` exige diagnóstico e `ready` confirma o endpoint. Não faça
polling. `reset` descarta mutações, restaura SQL e arquivos instalados,
limpa estado transitório e refaz índices. Apenas `down --yes` da seleção
aposenta uma API ativa. `down --dry-run` apenas mostra o alvo.

`--json` retorna um objeto v1 com `action`, `sandbox_id`, `adapter`, `state`,
`result`, `base_url`, `graphql_url`, `exit_code`, `error_code` e `guidance`.
Sem verificação, URLs são nulas. Nunca inicie o cliente em erro. Verifique
a saída do processo e o resultado do cliente separadamente. Diagnósticos
limitados ficam em stderr; preserve o log privado indicado em falhas.

| Saída | Motivo e ação |
|---|---|
| 64, 65 | `usage`, `worktree`: corrija seleção, argumentos ou diretório. |
| 69 | `timeout`, `readiness`, `seed_failed`: retenha o ID, consulte estado; após mutação parcial só reset autorizado ou retirada. |
| 70, 76 | `vendor`, `platform`: corrija pré-requisitos do executor. |
| 73 | `busy`: preserve a operação do proprietário. |
| 78 | `invalid_config`: peça ao responsável para verificar a configuração e a instalação selecionada. `unexpected`: preserve os dados e encaminhe ao operador. |
| 78 | `adapter`, `unknown_scenario`, `incompatible`: confira entradas e use outro ID se necessário. `recovery_required`: reset autorizado com baseline íntegro; caso contrário, retirada confirmada e recriação. `ownership`: preserve e escale. |
| 128 + sinal | `interrupted`: não presuma sucesso; consulte o ID original. |

## Recuperação após mudar `magento_root`

Em qualquer falha, retenha as duas URLs e informe o código de saída,
`error_code` e a orientação em inglês de `guidance`. A mudança de raiz
preserva o ID e os dados originais. Se receber `incompatible` (78), o
responsável pode restaurar a seleção original e conferir `status` para
retomar a mesma porta. Para a nova seleção, escolha um ID novo:

```sh
m2t --worktree "$project" e2e up --adapter demo --sandbox-id suite-b --json
```

Nunca use `reset` para mudar de aplicação. Ele descarta alterações da mesma
instalação e requer autorização. Para retirar o ambiente anterior, confira
primeiro o worktree e o ID originais:

```sh
m2t --worktree "$project" e2e down --sandbox-id suite-a --dry-run --json
```

O campo `preview` pode acompanhar um erro de entrada (`incompatible` ou
`invalid_config`). Confira os contêineres e o banco. Preserve alvos ocupados
ou de propriedade incerta e consulte o operador. Só com autorização explícita
para o alvo verificado, execute
`m2t --worktree "$project" e2e down --sandbox-id suite-a --yes --json`
e confirme `stopped`. A retirada continua disponível com a configuração inválida.

## CI

O [exemplo opt-in](https://github.com/rocker-code/m2t/blob/main/.github/workflows/e2e-consumer-example.yml)
usa o código revisado em `main`, uma revisão fixa da aplicação de teste, dados sintéticos
e ID por run/job/tentativa. Configure `M2T_BENCHMARK_TOKEN` somente leitura e
`COMPOSER_AUTH` em executor privado descartável. O cliente independente pode
falhar; o finalizador sempre tenta a retirada daquele ID e relata sua própria
falha. Não publique logs, estado ou credenciais. Se o executor desaparecer,
preserve o ambiente persistente até confirmar propriedade e ausência de
operações; retome com a mesma seleção, `status`, prévia e `down --yes` autorizado.
Nunca retire recursos ambíguos nem substitua a retirada por limpeza global.
