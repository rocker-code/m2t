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

**Bloqueios de publicação:** falta conferir, para os digests candidatos, as
camadas, SBOM, proveniência, relatórios de licença e vulnerabilidade e os avisos
dos binários e das bases (`/usr/share/doc/*/copyright`). Verifique a entrega
do código-fonte correspondente e das alterações, ou oferta válida quando
permitida, para cada obrigação GPL/LGPL; registre o meio de acesso e os prazos.
Confirme também os direitos sobre contribuições e a ausência de dados privados
nas camadas e nos arquivos. Qualquer pendência impede a aprovação. Registre a
revisão por revisão Git, SHA-256 do pacote e digests das duas imagens.

### Roteiro privado de revisão

Use os arquivos decifrados da [entrega ao operador](#entrega-ao-operador-de-release).
Mantenha os registros e achados em ambiente privado conforme a
[política de segurança](../SECURITY.md). Para cada tentativa:

1. Registre run, tentativa, IDs e SHA-256 dos artefatos conferidos com a API,
   tag, commit completo e `pair.json`. Confira o hash do pacote **comprimido**
   original e compare arquivos, modos e conteúdo com a árvore Git e o
   inventário v1. Não substitua o pacote por uma nova compactação.
2. Em cada `index.json`, siga o descritor do índice em `blobs/sha256/`.
   Recalcule tamanhos e digests do grafo, inclusive camadas, configurações e
   atestados. Registre os dois índices e seus manifestos Linux amd64. Confira
   os rótulos, a árvore da receita e o vínculo do runner com o manifesto de
   busca. Compare o digest de configuração de cada manifesto com
   `Metadata.ImageID` do respectivo scan.
3. Para cada manifesto de atestados confira `vnd.docker.reference.type`
   (`attestation-manifest`) e `vnd.docker.reference.digest` (manifesto amd64).
   Abra as declarações originais nas camadas: tanto SPDX quanto SLSA precisam
   de `subject` não vazio, com nome em cada entrada e `digest.sha256` igual
   ao hash desse manifesto, sem `sha256:`. Uma divergência invalida a imagem
   mesmo se outra declaração conferir. Os predicados extraídos perdem esse
   vínculo. Um `builder.id` vazio limita a atribuição; o digest não autentica
   o construtor. Confira a origem e os insumos do build separadamente.
4. Inspecione **todas** as camadas, inclusive arquivos removidos depois.
   Concilie SPDX, SLSA e scans com os pacotes instalados (binário e fonte,
   versões exatas), arquivos copiados e respectivas licenças e alterações.
   `php:8.4-cli-bookworm` e o instalador de mlocati servem à compilação.
   Verifique a ausência do instalador, compiladores e cabeçalhos no runner;
   registre a exclusão dos cabeçalhos Perl e confira as bibliotecas ligadas.
   Investigue lacunas para PHP, extensões, dependências do PHAR, JARs e JDK
   exato. Confira avisos e trate licenças `restricted` e `unknown` uma a uma.
5. Para cada achado ou grupo justificado, registre componente, severidade,
   aplicabilidade segundo o fornecedor, versão corrigida, ação ou risco
   residual, evidência e revisor responsável. Compare inventários e scans
   com versões e bases de dados comparáveis. Diferencie cabeçalhos do kernel
   do host e confirme a compatibilidade de qualquer correção sugerida.
   Sucesso do scanner não encerra a análise.
6. Para cada obrigação de fornecer fontes, identifique fontes correspondentes,
   patches, instruções e materiais de compilação com checksums. Registre canal,
   instruções ao destinatário, teste de obtenção e conferência do conteúdo,
   prazos, retenção e responsável. Uma oferta escrita requer permissão da
   licença e capacidade comprovada de cumpri-la. Links genéricos e artefatos
   privados do CI não demonstram acesso do destinatário.

Exemplo **fictício** de registro, vinculado ao manifesto e à tentativa acima:

| Binário e aviso | Fonte e alterações | Entrega e decisão |
| --- | --- | --- |
| `libexemplo1` 1.2-3 amd64, LGPL, `/usr/share/doc/libexemplo1/copyright` | `exemplo` 1.2-3: tar 1.2, revisão Debian 3, patch `01-fix` e receita; conferir SHA-256 de cada arquivo | Responsável: mantenedor da distribuição. Faltam checksums, canal, teste como destinatário e prazo de retenção. **Bloqueado** mesmo com scan concluído. |

Enquanto houver pendências, inclusive de privacidade ou autoria, mantenha a
qualificação bloqueada. Qualquer mudança nos bytes exige nova aprovação.
Os registros privados não integram os dois assets públicos.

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

Para versões estáveis e pré-releases, após os scans e a revisão de composição,
o workflow publica as tags imutáveis do runner (`:<versão>` e `:sha-<sha curto>`)
e da receita de busca. Um consumidor isolado e somente leitura instala a revisão
exata pelo instalador oficial, executa o teste de busca com o CLI instalado e
confere o digest do OpenSearch Minimum em execução. Uma falha bloqueia a promoção.
É possível revalidar a mesma versão sem sobrescrever tags conflitantes.

Só uma versão estável verificada pode avançar os aliases `:<maior>.<menor>` e
`:latest` do runner. A promoção de uma pré-release não consulta nem altera
esses aliases. A imagem de busca não tem alias `latest`.

### Entrega ao operador de release

**Ativação bloqueada** até concluir a revisão privada de acessos, validar
as proteções e demonstrar o fluxo hospedado. Uma aplicação com
`Contents: write` pode criar uma Release em uma tag existente mesmo com
proteção de tags. Só declare exclusividade administrativa após resolver
com o proprietário todas as formas de publicação independente.

#### Antes da ativação

1. Com o proprietário, inventarie colaboradores diretos, equipes, aplicativos,
   chaves e workflows com `Contents: write`, tokens delegados, acesso a GHCR
   e publicadores antigos. Registre principal, alcance efetivo, evidência,
   decisão, responsável e validade em registro privado. Resolva com o dono
   qualquer acesso de escrita independente, inclusive em tags
   existentes. Restrinja a escrita automatizada ao workflow revisado e
   desabilite retries antigos. O registro de acesso é uma declaração do
   proprietário; a API de colaboradores sozinha não enumera esses poderes.
2. Preserve `main` como padrão protegido (28426808), tags `v*` imutáveis
   (30648951), ambos sem bypass. Para criar branches e tags upstream sob
   **qualquer nome**, as regras 30749646 e 30649001 exigem `creation` ativa,
   `~ALL`, nenhuma exclusão e só `RepositoryRole` 5 em `always`. Contribua
   por fork e PR: validação somente leitura, sem persistência de credenciais.
   Um admin cria a tag apenas sobre código e workflow revisados. A exceção
   para criação não permite contornar a aprovação do ambiente.
3. Provisione `release` com um único usuário admin obrigatório, autoaprovação
   permitida e bypass desativado. Crie também `release-policy`, `release-build`,
   `release-qualify`, `release-source`, `release-images`, `release-consumer`, `release-complete`
   e `release-aliases`, sem prompts. Em **todos**, desative bypass e selecione
   exclusivamente a regra do tipo tag `v*`. Cadastre os IDs reais. Forneça
   `M2T_POLICY_READER` somente nesses ambientes: leitura de administração
   (regras/permissões), metadados, ambientes, Actions, conteúdo e variáveis.
   Sem acesso de escrita. **Antes do opt-in**, com a credencial exata de
   produção injetada como `POLICY_TOKEN` em sessão privada, execute
   `python3 -B scripts/release_gate.py ID_DA_REGRA_DE_FONTES`. O GitHub
   pode ocultar `bypass_actors` de leitores sem autoridade sobre a regra.
   Experimente uma credencial restrita a leitura de um usuário admin.
   A prova exige `/user` e as cinco listas completas, inclusive as vazias.
   Valide os escopos com o proprietário e registre ID, contexto, validade e
   referência da evidência, sem token. Repita para cada rotação. Ausência
   do campo ou falha de leitura **mantém a automação inoperante**; nunca
   conceda escrita nem substitua pelo token publicador. Essa prova ainda
   está pendente. Identidades e permissões são reconsultadas no run,
   na tentativa, na aprovação e antes das escritas; iniciador, solicitante
   de retry e revisor precisam continuar admins. A mesma pessoa pode acumular
   as três funções. API indisponível, regra divergente ou dúvida interrompe.
4. Provisione previamente `release-sources` pública, sem exclusão nem
   force-push, com escrita exclusiva controlada pelo proprietário. Reserve
   capacidade e retenção. A automação monta a árvore em um repositório
   bare descartável, sem checkout, e autoriza um único push fast-forward
   com pai esperado. Uma corrida interrompe a operação. Cada `v<versão>.json`
   fixa versão e revisão e aponta pelo campo `sources`
   para `<hash>/index.json`. Fixe o commit da branch; obtenha os arquivos
   anonimamente em `https://raw.githubusercontent.com/rocker-code/m2t/<commit>/`.
   Valide o SHA-256 do índice, baixe `<hash>/<chunk>` na ordem de `chunks`
   para cada arquivo, confira o hash de cada bloco, concatene os bytes e
   compare `size` e `sha256`. Consulte as instruções de compilação do conjunto.
   O workflow repete a leitura anônima integral antes de distribuir binários.
   O ponteiro não reserva um digest ainda inédito no GHCR. Após expiração,
   outra qualificação da mesma versão, revisão e fontes pode reaproveitá-lo;
   os binários continuam vinculados ao manifesto e aos imutáveis já publicados.
5. Use chaves OpenPGP dedicadas e distintas para `PACKAGE`, `IMAGES`,
   `SOURCES` e `DIAGNOSTICS`. Cadastre apenas as públicas ASCII em
   `M2T_<TIPO>_PUBLIC`. Guarde as privadas ASCII de automação sem senha em
   segredos dos respectivos ambientes: `M2T_SOURCES_KEY` em source,
   `M2T_IMAGES_KEY` em qualify e images, `M2T_PACKAGE_KEY` em qualify,
   images, consumer e complete. Build recebe só chaves públicas.
   A chave privada de diagnósticos fica offline com os revisores.
   Confira fingerprints por canal independente. Planeje a rotação após
   esgotar tentativas antigas; em comprometimento suspenda e requalifique.
   Só consumer recebe `M2T_BENCHMARK_TOKEN` de leitura e `COMPOSER_AUTH`.
   Guarde o SHA completo da `rocker-code/m2t-magento-fixture` limpa,
   inicializada e autorizada no segredo `M2T_FIXTURE_REVISION` de consumer.
   O checkout mascara essa revisão; `fixture` na política contém somente
   o SHA-256 do JSON canônico `["rocker-code/m2t-magento-fixture","<sha>"]`.

#### Evidência independente e configuração

No ambiente `release-qualify`, forneça `M2T_BASELINE_URL` como segredo HTTPS de leitura
do JSON privado, `M2T_BASELINE_KEY` como PEM público e `M2T_BASELINE_SIGNATURE`
como assinatura em base64 sem quebras. Assine **fora** do workflow com chave
separada (`openssl dgst -sha256 -sign ...` sobre os bytes exatos). O dono
fixa separadamente os hashes do PEM e JSON. Faça bootstrap privado pelo
roteiro anterior. Nunca aceite automaticamente o relatório recém-gerado.

Contrato em `scripts/release_qualification.py` (datas em segundos Unix,
hashes SHA-256 hexadecimais; JSON canônico UTF-8 com chaves ordenadas,
separadores compactos e escape ASCII):

- `schema: 1`, `expires`, `package_inventory` (hash canônico de `files`
  de distribution.json), `runner` e `search`. Cada imagem contém
  `database_schema`, `components` e `decisions`. Registre componentes
  inclusive de arquivos copiados, PHAR, extensões, JAR e JDK: `binary`,
  `version`, `source`, `source_version`, `license`, `notice` (caminho
  relativo na imagem), `notice_sha256`, `modifications` (`none` se ausentes),
  `privacy` e `redistribution` verdadeiros após análise. `materials` agrupa
  listas de nomes por `source`, `notice`, `build`, `instructions` e `patch`
  quando alterado. `files` mapeia exatamente esses nomes para `url`, `size`,
  `sha256` e `public: true`. Só inclua material publicável e completo.
- `retention`: `owner`, `until` (mínimo de três anos de 366 dias após
  expiração; estenda conforme a obrigação) e `repository_limit` em bytes.
  Limite do conjunto: 1 GiB incluindo o índice, até 500 blocos de 8 MiB,
  índice até 8 MiB. Antes da aprovação e de novo no envio, confira o acesso
  anônimo às fontes já entregues. Reserve espaço para os blocos e o índice
  de uma árvore nova e para o ponteiro ausente. Se a árvore já existe,
  só o novo ponteiro ocupa espaço adicional. Um ponteiro idêntico com
  fontes íntegras permite requalificação sem outra cópia. Mantenha margem para
  atualização das métricas, histórico Git e limites do host.
- `decisions` associa o hash canônico de `risk_record` a `decision: allow`,
  `owner`, `rationale`, `evidence`, `expires`. Confira cobertura e
  atribuição antes de assinar. Se `builder.id` estiver vazio, investigue
  a origem independentemente e inclua na imagem `builder_evidence` e
  `toolchain` igual a `tools` da política. O hash nesse caso incorpora
  a atribuição e as ferramentas, conforme `reconcile`. Sem atribuição
  comprovada, interrompa. Inclua por imagem `previous` com `components`
  e `decisions` do último conjunto aprovado (lista e mapa vazios somente no
  bootstrap). O resumo conta inclusões, alterações e remoções de grupos
  por nome de binário e de decisões por identificador de risco, sem exibir
  nomes ou justificativas. A comparação ignora identificadores de
  geração e tempos de compressão, preservando inventário de cada camada,
  versões, correções, achados, licenças e insumos. Só os campos de relógio
  reconhecidos em logs apt, dpkg e alternatives e o dia de criação das
  contas bloqueadas das imagens são normalizados; linhas novas, alterações
  de conteúdo e binários continuam entrando na análise. O manifesto da aprovação
  mantém os digests exatos. Scan válido por até 6 horas, banco por 24 horas.
  O menor prazo entre decisões, baseline, scans e artefatos prevalece.

Defina a variável de repositório protegida `M2T_RELEASE_POLICY` como JSON:
`schema: 1`, `expires`, `reviewer: {id, login}`, `environments` (nome → ID),
`source_rule` (ID), `reader: {id, evidence, expires, read_only: true}` da
pré-prova, `baseline`, `anchor` (hash do PEM), `fixture`,
`tools: {buildx, skopeo, buildkit}` (SHA-256 dos dois executáveis e
`moby/buildkit@sha256:...` revisado) e `access`. Em `access`, registre
`owner`, `evidence`, `expires`, `rehearsal` (referência ao ensaio aprovado),
`reviewed` com `direct`, `teams`, `apps`, `workflows` verdadeiros,
`independent` como lista dos poderes pendentes (tem de estar vazia) e
`combined: true` somente após a autorização expressa abaixo. Proteja a
edição dessas variáveis e dos segredos; não registre detalhes privados
nas variáveis. O opt-in é separado e fica ausente até a decisão do dono.

#### Ensaio, aprovação e retomada

1. Com autorização própria, provisione `rehearsal-reader` e `release-rehearsal`
   só para a branch `main` protegida. No segundo, replique a regra de um
   revisor, sem bypass, autoaprovação permitida. Use apenas `REHEARSAL_READER`
   de leitura nesses ambientes, variáveis `REHEARSAL_ENVIRONMENT_ID`,
   `REHEARSAL_REVIEWER_ID` e `REHEARSAL_REVIEWER_LOGIN`. Execute **Rehearse
   release approval** no SHA aprovado em main. Não há token de escrita,
   segredo de produção, fixture, tag ou transporte de publicação nesse fluxo.
   Como iniciador admin, confira um único prompt e cole o código exato.
   Registre URL, SHA, run, tentativas, mesmo hash e sequência simulada.
   `stage` transfere um artefato sintético por ID, com hashes do ZIP e
   dos bytes. Repita rejeitando; tente repetir só approve (deve ficar
   bloqueado). Em outro run, selecione `interrupt`: após a aprovação,
   confira a interrupção simulada e o checkpoint. Repita desde `summary`
   e comprove que só o código novo funciona, o checkpoint é conferido
   e a prova retoma os bytes originais sem repetir os imutáveis.
2. O proprietário deve substituir explicitamente as permissões separadas
   de composição, fontes, GHCR e GitHub Release por uma aprovação combinada
   para o candidato e a tentativa, incluindo os canais condicionais. Só após
   resolver todos os bloqueios, habilite `M2T_RELEASE_MODE=combined-v1`.
   `M2T_COMPOSITION_REVIEW` não autoriza nada. A pendência `v0.3.0`, DNS,
   visibilidade e implantação ficam fora do escopo.
3. Na nova tag protegida confira em `summary` a revisão, o manifesto,
   pacote, imagens, fontes, mudanças, prazo e escritas. Cole **exatamente**
   `approve-…` do resumo no comentário de aprovação de `release`. A única
   espera ocorre aqui. Aprovação anterior, duplicada, sem comentário correto,
   por outro usuário ou com bypass não serve. `source` verifica as fontes,
   `publish` os imutáveis, `prove-consumer` o GraphQL instalado, JUnit e
   Minimum saudável. `complete` preserva notas e confere os dois assets
   baixados; `promote` só avança aliases elegíveis. Pré-release não toca
   canais. Qualquer canal mais novo congela ambos os aliases e Latest.
4. `build` cifra e envia pacote e layouts antes de `prepare`. Em falha,
   abra `diagnostics`, `build-failure` ou `failure` apenas em
   armazenamento privado descartável (`gpg --decrypt diagnostics.gpg` para
   um arquivo tar privado). Confira `failure.txt`, scans, avisos e camadas;
   investigue e corrija ou obtenha nova decisão assinada. Não publique
   achados, fixture, tokens ou artefatos privados. Falha na cifragem não
   permite upload de texto aberto. Depois de corrigir e assinar a baseline
   e atualizar seu hash, repita **desde `prepare`**, preservando `build`.
   O job recupera pelos IDs e confere os arquivos antes dos novos scans.
   A aprovação antiga nunca vale para o novo manifesto. Artefatos de build
   expirados ou troca de âncora, ferramentas ou fixture exigem novo build.
5. Em interrupção, confira a última etapa confirmada e o estado remoto.
   Reexecute **desde summary** com os artefatos originais válidos, aprovação
   nova e nova prova. A fila serial pode substituir uma execução pendente.
   Revalide fontes anônimas e imutáveis; falha do consumidor deixa a versão
   incompleta. No draft, acrescente apenas assets ausentes. Após publicação,
   retome apenas os canais pendentes. Conflito na mesma versão exige
   investigação; não apague, mova ou reverta efeitos públicos. Expiração
   exige nova qualificação e aprovação, preservando coordenadas existentes.
   Para suspender, retire o opt-in, interrompa execuções em andamento,
   preserve fontes e versões publicadas e reconcilie antes de reativar.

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
