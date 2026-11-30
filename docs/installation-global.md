# Instalação global do m2t

A distribuição é por usuário Linux. Instala CLI, scripts, Compose e a skill própria
uma vez para todos os projetos; cada worktree mantém o isolamento já existente.
Os comandos de bootstrap estão disponíveis na `main`. Instalação e atualização
sempre baixam `ghcr.io/rocker-code/m2t-runner:latest` e usam a revisão completa
declarada na imagem para baixar o pacote correspondente, não o pacote da `main`.
A imagem é publicada somente em pushes de tags `v*`; commits ainda não lançados
na `main` não alteram a versão instalada. Se `latest` faltar ou seus metadados
forem inválidos, a operação falha sem trocar a versão ativa.

## Pré-requisitos e acesso privado

Tenha Python 3, GitHub CLI (`gh`), curl, Bash, utilitários Linux/coreutils
(`readlink`, `flock`, `sha256sum`, `realpath`, `timeout`) e Docker com daemon e
plugin Compose funcionando. O instalador não instala esses programas ou agentes.

O repositório e a imagem são privados. Use seu acesso existente com
`gh auth login` e confira `gh auth status`. Para GHCR, configure suas credenciais
existentes com `docker login ghcr.io` e uma identidade autorizada a ler o pacote.
Não cole tokens em documentação, issues ou comandos compartilhados.
A autorização do conector GitHub no ChatGPT não autentica seu terminal.

## Instalar

```sh
curl -fsSL \
  -H "Authorization: Bearer $(gh auth token)" \
  -H 'Accept: application/vnd.github.raw+json' \
  'https://api.github.com/repos/rocker-code/m2t/contents/scripts/install.sh?ref=main' | sh
```

## Atualizar explicitamente

```sh
curl -fsSL \
  -H "Authorization: Bearer $(gh auth token)" \
  -H 'Accept: application/vnd.github.raw+json' \
  'https://api.github.com/repos/rocker-code/m2t/contents/scripts/update.sh?ref=main' | sh
```

Cada execução resolve `main` uma vez para obter o instalador verificado, baixa
novamente `latest` mesmo se ela já existir e valida a label
`org.opencontainers.image.revision` como commit completo. Os recursos da skill
são obtidos dessa revisão, com verificação de todos os blobs Git. A imagem
efetiva é fixada por digest GHCR imutável; ela não muda durante uma execução
por causa de uma nova publicação de `latest`. Não há fallback para `main`
nem para uma imagem antiga se o pull falhar. O hash do
blob comprova consistência com a API HTTPS do GitHub, não uma assinatura externa.

A função shell completa evita executar uma definição truncada. Entretanto, sem
`pipefail` no shell chamador, uma falha do `curl` que entregue entrada vazia pode
retornar o status bem-sucedido do `sh`. Para conferir também o transporte no Bash,
execute `set -o pipefail` antes do comando. `curl -f` informa erros HTTP; recursos
negados, incompletos ou inválidos dentro do instalador fazem a instalação falhar.

## Arquivos e descoberta

| Destino | Conteúdo |
| --- | --- |
| `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/versions/` | Pacotes por commit e digest; versões antigas preservadas |
| `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active` | Ponteiro atômico para a versão ativa |
| `$HOME/.local/bin/m2t` | Link estável para o CLI ativo |
| `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/m2t-integration-tests` | Skill global do OpenCode |
| `$HOME/.codex/skills/m2t-integration-tests` | Skill global do Codex |

Os diretórios XDG, quando definidos, devem ser absolutos. Se necessário, adicione
`export PATH="$HOME/.local/bin:$PATH"` ao ambiente do seu shell. O instalador
mostra o caminho absoluto utilizável e não altera arquivos de inicialização.
Abra uma sessão nova do OpenCode/Codex para descoberta da skill.

O instalador valida `m2t --help` antes da ativação, serializa instalações e só
troca `active` quando o pacote está completo. Uma execução já iniciada resolve
seus próprios recursos e continua usando a versão anterior. Projetos, hooks,
caches, registros de execução e skills de terceiros não são modificados.

`M2T_RUNNER_IMAGE` continua tendo prioridade em cada execução do CLI. Instalar
ou atualizar sempre valida a imagem padrão correspondente, sem salvar ou alterar
a variável do usuário. Um checkout de desenvolvimento continua construindo o
runner local a partir das fontes; o pacote instalado não contém `runner/`.

## Receita da imagem OpenSearch Minimum

A receita versionada em `skills/m2t-integration-tests/search/` empacota
OpenSearch Minimum 3.10.0 Linux amd64 para a variante `3.10.0-m2t.1`.
O download vem de [artifacts.opensearch.org][opensearch-archive]. O SHA-512
esperado, comparável ao [checksum upstream][opensearch-checksum], fica em
`archive.sha512`. A base Ubuntu 24.04 é fixada pelo digest do manifesto amd64
no Dockerfile. O estágio de extração não faz parte da imagem final, que
leva apenas o runtime Minimum, o JDK incluído e os arquivos de licença e aviso.
Atualizações da receita devem ser versionadas independentemente da tag upstream.

Para desenvolver e testar a receita localmente, sem publicar:

```sh
docker build --platform linux/amd64 -t m2t-opensearch:dev skills/m2t-integration-tests/search
tests/search-image-smoke.sh m2t-opensearch:dev
tests/search-image-smoke.sh --checksum-failure
```

O smoke usa uma rede sem interfaces externas e um volume novo exclusivo. A
imagem é própria para ambientes de teste, sem o plugin Security e sem exposição
de portas no host; não é um serviço compartilhado.

[opensearch-archive]: https://artifacts.opensearch.org/releases/core/opensearch/3.10.0/opensearch-min-3.10.0-linux-x64.tar.gz
[opensearch-checksum]: https://artifacts.opensearch.org/releases/core/opensearch/3.10.0/opensearch-min-3.10.0-linux-x64.tar.gz.sha512

Uma publicação com suporte a Minimum associa a revisão do pacote aos digests do
runner e de `ghcr.io/rocker-code/m2t-opensearch`. Se faltar o digest emparelhado
ou a receita não corresponder, o instalador mantém a versão ativa. O pacote e a
imagem de busca são validados sem iniciar um nó durante a instalação.

Em uma release com esse suporte, o workflow publica primeiro as coordenadas
imutáveis. Um consumidor isolado e somente leitura instala a revisão exata
pelo instalador oficial, executa o teste de busca com o CLI instalado e
confere o digest da imagem em execução. Só então o workflow atualiza os aliases
do runner. Se o smoke falhar, os aliases anteriores permanecem disponíveis
e a mesma versão pode ser revalidada sem sobrescrever as coordenadas
imutáveis conflitantes. A imagem de busca não tem alias `latest`.

### Aposentar sandboxes Full

Depois de validar a release com Minimum, inventarie os sandboxes Full
gerenciados por contexto Docker, worktree, escopo e, no GraphQL, token.
Confirme propriedade e ausência de trabalho ativo em cada seleção.
Confira a prévia exata do sandbox descartável:

```sh
m2t --worktree "$worktree" down --scope integration --dry-run
m2t --worktree "$worktree" down --scope graphql --sandbox-id "$token" --dry-run
```

Omita `--sandbox-id` apenas para a seleção GraphQL padrão confirmada. Para
aposentar a seleção, repita o comando correspondente sem `--dry-run` e
confirme a remoção; isso descarta os dados exclusivos, inclusive o banco.
Registre cada resultado e mantenha seleções ativas ou de propriedade
incerta para verificação posterior. Os comandos de teste não removem
sandboxes automaticamente. Quando precisar novamente, execute `m2t test`
ou `m2t graphql` como de costume: o M2T prepara o Minimum com dados novos.
Também é possível começar em outra worktree ou em um novo token GraphQL.

## Falhas, migração e recuperação

Se houver arquivo, diretório ou link de outra instalação em um destino, o processo
informa o caminho e para. Inspecione-o e mova/remova manualmente apenas a entrada
antiga desejada; execute o instalador novamente. Não remova diretórios inteiros
de skills. Falhas de download, publicação ou validação preservam `active`; links
criados durante uma ativação malsucedida são revertidos.

Atualizações não podam versões anteriores. Para retornar a uma versão existente,
identifique o diretório exato em `versions/` e, sem uma atualização concorrente,
substitua `active` por um link para `versions/<nome-exato>` usando um link
temporário seguido de `mv -T` no mesmo diretório. Retenha a versão atual para
processos em execução e não edite os arquivos de uma versão instalada. Repetir
a instalação valida o manifesto e os bytes antes de reutilizar um pacote.
Arquivos regulares regeneráveis `__pycache__/*.pyc` dentro dos diretórios oficiais
da skill são preservados e não impedem reutilização. Links simbólicos, alterações
em recursos oficiais e outros arquivos extras continuam sendo rejeitados.

## Evidências e limites

Os testes locais exercitam `sh`/`dash`, API e Docker simulados, HOME/XDG isolados,
concorrência, conflitos, falhas e `--help` do CLI real instalado. Não substituem
a instalação autenticada em uma máquina com Docker, o pull da imagem publicada
nem a descoberta em sessões reais dos agentes. Esses testes reais devem ser
registrados após publicação; não se presume sucesso a partir dos stubs.
