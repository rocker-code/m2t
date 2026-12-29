# Instalação global do m2t

A distribuição é por usuário Linux. Instala CLI, scripts, Compose e a skill própria
uma vez para todos os projetos; cada worktree mantém o isolamento já existente.

**Canal público pendente de validação.** Ainda falta verificar a instalação e
a atualização anônimas pelo canal estável padrão.

Use Linux com Docker Engine Linux amd64, permissão para o daemon, plugin
Compose v2, Bash, Python 3, Git, curl, `flock` e coreutils (`mktemp`, `tail`,
`readlink`, `realpath`, `sha256sum`, `timeout`). A distribuição dispensa
GitHub CLI, tokens, login no registro e credenciais Composer.

No OpenCode ou Codex, use os [prompts de instalação e atualização](https://github.com/rocker-code/m2t/blob/main/README.md#getting-started).
Confira `command -v m2t` e `$HOME/.local/bin/m2t` antes de agir. Se já estiver
instalado, informe a versão sem atualizar. Peça autorização para instalar se
estiver ausente. Atualize apenas a pedido e informe as versões anterior e final.

Instalar pelo terminal:

```sh
curl -fsSL https://m2t.run/install.sh | sh
```

Atualizar pelo terminal:

```sh
curl -fsSL https://m2t.run/update.sh | sh
```

Sem `pipefail`, um download vazio pode retornar zero. Exija saída com sucesso,
`m2t: install complete` ou `m2t: update complete` desta execução e `m2t --help`
funcional. Confira se os dois caminhos resolvem para `skills/m2t-integration-tests/scripts/m2t`
sob `${XDG_DATA_HOME:-$HOME/.local/share}/m2t/active`. Compare versão e revisão
do `manifest.json` ativo com a mensagem e a release esperada. Em caso de conflito,
link quebrado ou versão desconhecida, pare e consulte a recuperação. Se faltar
confirmação, confira a disponibilidade e use o download verificado antes de executar.
Abra uma nova sessão do agente. Configurar o Magento e executar um teste unitário
existente são opcionais; peça autorização antes de criar arquivos no projeto.

## Download verificado antes da execução

Instalar a CLI e a skill para OpenCode e Codex:

```sh
(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/install.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 2 "$d/script")" = '# m2t-install-complete
}' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)
```

Atualizar explicitamente pelo script externo:

```sh
(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/update.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 2 "$d/script")" = '# m2t-update-complete
}' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)
```

Por padrão, os dois comandos selecionam a release estável aprovada mais recente
no GitHub. Pré-releases exigem versão explícita. Releases antigas sem pacote
são incompatíveis.

Para instalar a [pré-release experimental 0.3.0-rc.4](https://github.com/rocker-code/m2t/releases/tag/v0.3.0-rc.4),
troque `sh "$d/script"` no bloco de instalação por
`sh "$d/script" --version 0.3.0-rc.4`. Use apenas ambientes descartáveis de
desenvolvimento e teste, com projetos revisados e dependências confiáveis.
No [exemplo de CI](wiki/CI.md), o instalador obteve essa versão e as duas
imagens sem autenticação em um runner limpo do GitHub. A verificação do
canal estável é independente.

O instalador verifica o pacote, o runner e o OpenSearch por digest antes de
ativar a versão. Se falhar, confira rede e disponibilidade da release e repita
o comando. Se necessário, use `export PATH="$HOME/.local/bin:$PATH"`, execute
`m2t --help` e abra uma nova sessão do agente. Não há atualização automática.


Nesta alternativa o download usa HTTPS e um diretório privado. A marca final e
a chave de fechamento detectam truncamento, sem autenticar o autor. Nos pipes
curtos, o shell só pode chamar o instalador ao receber essa última chave.
Em ambos os casos é preciso confiar no domínio e em quem publica o script.
Após a transferência o script consulta uma única release de `rocker-code/m2t`,
resolve a tag até o commit e confere a aprovação e o pacote pelos IDs dos
assets. Só segue redirecionamentos HTTPS para os servidores de assets do GitHub.
Os dois pulls ocorrem também com cache quente, sem iniciar serviços.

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

## Formato da release (v1)

Os dois assets de `v<versão>` são:

* `m2t-<versão>.tar.gz`: arquivos regulares `install.py`, `LICENSE`, `NOTICE`,
  `docs/git/README.md`, `skills/m2t-integration-tests/` e `distribution.json`. O JSON contém
  `schema: 1`, `version` sem `v`, `revision` (commit completo), `runner` e
  `search` (referências GHCR por digest), `recipe` e `files`. Cada chave de
  `files` é o caminho de outro arquivo com `size` em bytes, `mode` inteiro
  (420 ou 493, respectivamente 0644 ou 0755) e `sha256` hexadecimal.
* `m2t-release.json`: aprovação com `schema: 1`, `tag` com `v`, `revision`,
  `runner`, `search` e `package` (`name`, `size` em bytes e `sha256` dos
  bytes comprimidos). Use o manifesto Linux amd64 de busca em `search`;
  guarde o índice de proveniência separadamente. Exclua dados do CI e da fixture.

Os SHA-256 dos dois assets na API são obrigatórios. A confiança no editor
depende de HTTPS e do controle da conta de publicação; não há assinatura independente.

## Inventário e direitos de redistribuição

A [MIT](../LICENSE) cobre o código próprio. A atribuição coletiva segue
`author: rocker-code` e `license: MIT` na skill e o histórico dos colaboradores
desde `a149d8b` (2026). A decisão consta na [issue 77](https://github.com/rocker-code/m2t/issues/77).
Preserve `LICENSE` e `NOTICE` no pacote e em `/m2t/` no runner.

Revisão dos arquivos de origem e dos dois Dockerfiles:

| Artefato | Conteúdo e verificações para cada release |
| --- | --- |
| Pacote do host | Instalador Python, CLI, skill, bibliotecas próprias, YAML Compose, template com dados de teste e receita de busca. Usa ferramentas do host. Nenhum binário de terceiros identificado no pacote. Verifique o inventário positivo e exclua caches, credenciais, dumps, fixtures, fontes do runner e outras skills. |
| Runner | Debian Bookworm slim, PHP 8.4 CLI com OPcache, extensões Magento e PhpRedis 6.4.0, Composer 2, certificados, cliente MariaDB, procps, rsync, Git, OpenSSH, tar, unzip, tini, curl, file, patch, xz, bzip2 e dependências. Confira `/usr/local/share/doc/php/` (inclusive `Zend/`, `redis/` e `redis/liblzf/`), `LICENSE` dentro do PHAR do Composer e as atribuições das bibliotecas incorporadas. |
| Busca | Ubuntu 24.04, certificados e curl, OpenSearch Minimum 3.10.0 (Apache-2.0), bibliotecas e JDK incluído. Preserve `LICENSE.txt`, `NOTICE.txt` e `jdk/legal/`. Registre alterações de `jvm.options` e `opensearch.yml`. Confira a distribuição exata do JDK, inclusive GPL, exceções Classpath aplicáveis e componentes de terceiros. |

Antes de criar a tag, o mantenedor identifica os termos aplicáveis aos
binários, dependências e alterações efetivamente redistribuídos. Confira os
avisos das bases em `/usr/share/doc/*/copyright`, mantenha licenças e atribuições
e confirme os direitos das contribuições. Quando exigido, entregue o código-fonte
correspondente às versões distribuídas, patches e instruções de compilação ou
uma oferta válida se a licença permitir. Defina responsável, canal acessível e
prazo de retenção, teste a obtenção como destinatário e mantenha o acesso pelo
prazo exigido. Em caso de dúvida ou pendência, suspenda a publicação e consulte
o responsável pelos direitos. Não inclua dados privados nas camadas ou no pacote.

As análises de vulnerabilidades e licenças da release ficam adiadas. O fluxo
verifica integridade, inclusive a ligação dos sujeitos SPDX e SLSA ao manifesto
Linux amd64; isso não comprova a identidade do construtor, a segurança dos
componentes ou autorização para redistribuir. As verificações de PR e `main`
continuam independentes.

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

Para versões estáveis e pré-releases, após os testes e a verificação do pacote e dos índices OCI,
o workflow publica as tags imutáveis do runner (`:<versão>` e `:sha-<sha curto>`)
e da receita de busca. Um consumidor isolado e somente leitura instala a revisão
exata pelo instalador oficial, executa o teste de busca com o CLI instalado e
confere o digest do OpenSearch Minimum em execução. Uma falha bloqueia a promoção.
É possível revalidar a mesma versão sem sobrescrever tags conflitantes.

Só uma versão estável verificada pode avançar os aliases `:<maior>.<menor>` e
`:latest` do runner. A promoção de uma pré-release não consulta nem altera
esses aliases. A imagem de busca não tem alias `latest`.

### Entrega ao operador de release

A criação da tag protegida por um administrador é a autorização de publicação.
A aprovação indicada pelo instalador significa que a versão autorizada tem o
registro `m2t-release.json` verificado. Só marque revisões confiáveis e revisadas,
inclusive o workflow e seus scripts: eles executam com os privilégios da release.

#### Configuração única e migração

1. Em **Settings → Rules → Rulesets**, confirme a aplicação efetiva, inclusive
   regras herdadas, exclusões e todos os atores com bypass:
   * [30749646](https://github.com/rocker-code/m2t/settings/rules/30749646): criação de **todas** as branches;
   * [30649001](https://github.com/rocker-code/m2t/settings/rules/30649001): criação de **todas** as tags;
   * [30648951](https://github.com/rocker-code/m2t/settings/rules/30648951): atualização e exclusão de `refs/tags/v*` proibidas, sem bypass.

   As duas regras de criação devem estar ativas, sem exclusões e com bypass
   exclusivo de administradores do repositório. Contribuições externas exigem
   branches no próprio fork e PR para `rocker-code/m2t`. Mantenha `test`
   obrigatório e tokens de forks somente leitura, sem envio de segredos.
   Tags no fork, PRs, merge em `main` e execução manual só validam.
2. Audite permissões diretas, equipes, apps, tokens, ambientes, outros workflows,
   acesso aos dois pacotes e quem pode repetir jobs. Restrinja as retomadas aos
   administradores. Se alguém puder publicar independentemente, inclusive em tag
   existente, ou se a revisão estiver incompleta, documente a exposição em privado,
   bloqueie a ativação e resolva com o proprietário antes de afirmar exclusividade.
   Repita a revisão após mudanças. O workflow verifica a proteção e o destino da
   tag; não consulta as permissões do autor nem as listas de bypass.
3. Permita ao `GITHUB_TOKEN` deste repositório publicar em GHCR e criar Releases.
   Confirme visibilidade pública e acesso anônimo aos dois pacotes, inclusive
   `ghcr.io/rocker-code/m2t-opensearch`, e aos assets do repositório público.
   Configure os ambientes abaixo somente para **tags** `v*`, sem espera ou
   aprovação manual. Use executores Linux amd64 descartáveis. Não exponha os
   segredos de release em variáveis, forks ou jobs de validação.

   | Ambiente | Segredos específicos e função |
   | --- | --- |
   | `release-build` | Nenhum. Produz os dois artefatos cifrados. |
   | `release-images` | `M2T_PACKAGE_KEY` e `M2T_IMAGES_KEY`; escreve imagens. |
   | `release-consumer` | `M2T_PACKAGE_KEY`, `M2T_FIXTURE_REVISION` (SHA completo inicializado), `M2T_BENCHMARK_TOKEN` (leitura apenas de `rocker-code/m2t-magento-fixture`) e `COMPOSER_AUTH` somente leitura. |
   | `release-complete` | `M2T_PACKAGE_KEY`; escreve a Release. |
   | `release-aliases` | Nenhum. Escreve aliases elegíveis. |

4. Configure as variáveis de repositório `M2T_PACKAGE_PUBLIC` e `M2T_IMAGES_PUBLIC`
   com chaves públicas OpenPGP ASCII distintas. Guarde as privadas correspondentes
   em formato ASCII nos segredos acima, próprias para uso automático. Defina
   `M2T_RELEASE_TOOLS` como JSON com `buildx` e `skopeo` (SHA-256 hexadecimal
   dos executáveis revisados em Ubuntu 24.04) e `buildkit` (referência revisada
   `moby/buildkit@sha256:<digest>`). Defina `M2T_FIXTURE_DIGEST` como o SHA-256
   hexadecimal do JSON UTF-8 compacto `["rocker-code/m2t-magento-fixture","<sha>"]`
   sem quebra de linha. Confira os pins após atualizações do executor e preserve
   os artefatos e as chaves durante a janela de recuperação.
5. Mantenha intactas as proteções do ambiente antigo `release`. O workflow anterior
   exige `combined-v1` e a aprovação válida; remover o revisor não o torna automático.
   Ensaie com **Simulate release delivery** ou `python3 -B -m unittest discover -s tests/installer -p '*_test.py'`:
   GitHub, GHCR e as escritas são simulados. Após revisar o código, concluir a
   configuração e reconciliar execuções antigas, ative deliberadamente a variável
   de repositório `M2T_RELEASE_MODE=tag-v1` para tags futuras. Modo ausente ou
   legado desabilita o novo caminho. Para pausar, desative o modo **e cancele**
   as execuções pendentes e em andamento; elas podem conservar variáveis antigas.

#### Publicação e recuperação

Após a configuração, a única ação normal é enviar uma nova tag protegida
`v<versão>` SemVer compatível com tags OCI, sem metadados `+`. `v0.3.0` continua
excluída. O fluxo serializa entregas, valida evento, revisão e tag, verifica os
artefatos e reaproveita imagens idênticas. Minimum exige árvore da receita,
checksum upstream, rótulos e digests compatíveis. A prova GraphQL instalada
precede a conclusão da Release e a promoção. Notas do rascunho são preservadas.
Pré-releases só ficam disponíveis por versão explícita. Se qualquer canal for
mais novo, ambos os aliases e GitHub Latest ficam intactos.

As entregas ocorrem uma por vez até a verificação anônima. A
[fila do GitHub Actions](https://docs.github.com/en/actions/how-tos/write-workflows/choose-when-workflows-run/control-workflow-concurrency)
comporta até 100 execuções pendentes e cancela novas entradas quando cheia.
Confira a fila antes de enviar tags em sequência. A ordem de execução pode
diferir da ordem de envio.

* Antes de um build bem-sucedido, corrija a causa e repita o job com falha na
  execução original. Após o build, **não repita todos os jobs**. A retomada usa
  as saídas e os IDs originais, nunca um novo build bem-sucedido.
* Se faltou publicar imagens, repita `publish`. Se a prova ou uma etapa posterior
  falhou, repita `prove-consumer` nessa mesma execução para gerar nova prova e
  executar os dependentes. Uma prova anterior não autoriza novas escritas.
  A retomada compara tags, digests, rascunho e bytes dos assets, completa apenas
  o que falta e não reverte canais. Em caso de conflito, mudança de tag ou pin,
  artefato ausente ou expirado, pare e encaminhe ao proprietário. Não mova tags,
  substitua versões ou apague material publicado para recuperar.
* O último job instala a versão exata em ambiente limpo e anônimo, baixa os dois
  assets e faz os dois pulls por digest. Falha significa entrega incompleta mesmo
  que já existam escritas. Confira acesso público e siga a retomada acima. Mantenha
  segredos, detalhes da fixture e logs brutos privados. Essa verificação por versão
  não substitui a prova independente dos dois scripts e duas versões abaixo.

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
`manifest.sha256` detecta alterações acidentais do inventário local. Para migrar
uma instalação anterior, o instalador valida os arquivos pelos hashes de blobs
Git do manifesto antigo. Se o manifesto ou `runner-image` estiver danificado,
restaure uma versão íntegra antes de tentar de novo. A CLI global não escolhe
uma tag móvel como substituta.

## Evidências e limites

### Verificação local de 24/12/2026

| Cenário | Resultado com transferências e Docker simulados |
| --- | --- |
| D1 | Passou. Instalação sem credenciais, dois pulls por digest, `--help` real e as duas skills. |
| D2 | Passou. Segunda versão, repetição e concorrência com dois worktrees e recursos anteriores acessíveis. |
| D3 | Passou. Transferência incompleta, limite da API, pacote inválido, falha na segunda imagem, interrupção e conflito preservaram a instalação. Recuperação e rollback verificados. |
| D4 | Passou. Projeto inicializado sem o arquivo Composer retornou 70. O diagnóstico específico ficou no log privado. A falha de pull teve orientação própria. |

Passaram 88 testes em `tests/installer`, 18 testes de benchmark e 485 testes
Bats do runner e da CLI. A simulação rejeitou uma atualização que permaneceu
na versão fixada. Os testes de release bloquearam escritas no registro sem
aprovação e confirmaram a recuperação do pacote e dos layouts OCI a partir
dos artefatos cifrados. As duas entradas passaram em `sh -n`,
`dash -n` e ShellCheck. O `actionlint` validou o workflow com o rótulo do
runner Blacksmith configurado. Os testes locais das imagens e das definições
Compose também passaram. Nenhum job de tag, scan das imagens de release,
prova autenticada do candidato ou publicação foi executado nesta verificação.

### Conferência do Pages (pendente)

Após a implantação, confirme o SHA do job Pages e use uma cópia limpa dessa
revisão. Registre o SHA, o status de saída e o JSON de
`python3 -IB scripts/smoke-public.py --scripts-only`. Sem Docker ou releases,
esse modo compara os bytes de cada GET HTTPS anônimo com a geração local.
Exija as duas URLs diretas, HTTP 200, `matched: true` e os dois SHA-256.
Em caso de divergência, confira o pacote publicado antes de prosseguir.
Essa comparação não autentica outra resposta recebida depois pelo pipe.

### Prova anônima (pendente)

Após autorização e disponibilização, use uma VM Linux amd64 descartável com
daemon Docker local novo, Compose instalado no sistema e as ferramentas
listadas acima. Não monte checkouts de consumidores, fixtures, credenciais,
configurações do usuário ou helpers. Sem tokens ou login GitHub/GHCR, confira
independentemente a release **Latest**, a aprovação, a tag e a revisão esperada.
Escolha outra versão aprovada com os dois assets e ambas as imagens disponíveis
para a seleção explícita. Na revisão implantada, substitua os dois exemplos:

```sh
python3 -IB scripts/smoke-public.py --expect-stable 1.2.1 --version 1.2.0 > prova-anonima.json
```

O procedimento exige `docker image ls -a -q` vazio, sem limpar o daemon.
Cria HOME, XDG e configuração Docker temporários e restringe PATH às ferramentas
necessárias. Confere os dois scripts publicados. Fora do checkout, executa o
pipe de instalação, o download verificado com `--version`, o pipe de atualização
e o mesmo pipe novamente. As duas atualizações devem retornar à identidade
estável inicial, incluindo o pacote, as imagens e o diretório ativo. Se a
release estável mudar durante a prova, repita-a em uma VM nova.
Exija status final zero, as duas comparações e quatro ações com `stage: verified`.
Registre o SHA implantado, comandos, URLs diretas e URLs canônicas da API por
ID, status, confirmação nova de cada ação, versões esperada e obtida, revisão,
SHA-256, destino ativo, digests e resultados das inspeções, `m2t --help` e
links das duas skills. Compare com os metadados revisados. Se falhar, registre
ação, etapa, status disponível e próxima ação, sem respostas brutas, URLs
assinadas, credenciais ou logs privados. Confira rede, publicação e daemon
antes de repetir em VM nova. O smoke remove o HOME temporário ao sair.

### Descoberta em sessões novas (pendente)

Em outra VM descartável nas mesmas condições, faça a sequência manualmente com
um usuário novo, HOME, XDG e configuração Docker limpos. Mantenha os mesmos
diretórios, PATH e usuário até terminar todas as sessões. Trabalhe fora de
checkouts e sem skills locais. Após o pipe de instalação, abra separadamente
uma sessão nova do OpenCode e outra do Codex. Confira o caminho global da
skill descoberta em cada uma, peça ao agente para usar o comando público
`m2t --help` e registre o resultado. Experimente em sessões novas os prompts
de instalação em inglês, português e espanhol: devem informar a versão atual,
sem executar instalação ou atualização nem criar arquivos de projeto.

Selecione a outra versão pelo download verificado, execute o pipe de atualização
e repita a descoberta e o uso em novas sessões dos dois agentes. Repita a
atualização, confirme novamente a identidade e só então descarte a VM.
Registre por etapa e por agente a versão do agente, versão e revisão ativas,
caminho descoberto, comando, status, idioma e resultado do prompt ou impedimento.

As simulações locais usam `sh`/`dash`, API e Docker simulados e HOME/XDG
isolados. Registre separadamente a prova autenticada do candidato, a prova
anônima do canal público e a descoberta em sessões novas do OpenCode e do Codex.
As provas reais continuam pendentes.

| Agente | Após instalação | Após atualização |
| --- | --- | --- |
| OpenCode | Pendente | Pendente |
| Codex | Pendente | Pendente |

O teste dos links e do texto instalado cobre apenas a entrega dos arquivos.
Mantenha o aviso público até comprovar instalação e atualização anônimas reais.
