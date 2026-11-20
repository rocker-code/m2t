# Publicação da documentação na Wiki

## Estado desta entrega

Fontes revisáveis em `docs/wiki/`, inventário em
[documentation-inventory.md](documentation-inventory.md) e substituição exata
em [README.quickstart.md](README.quickstart.md), agora ativada em `README.md`
na branch da #32. A Wiki foi publicada inicialmente no commit `adc4eab04b5ba000de38e87cf9f1b6cd4da750c6`
e clonada novamente com autenticação: 20 páginas idênticas por hash. Em
20/11/2026, o navegador autenticado abriu
[Home](https://github.com/rocker-code/m2t/wiki/Home) e renderizou as 20 páginas
em HTTP 200; verificou 30 links internos e suas âncoras sem falhas. O HEAD remoto
continuou `adc4eab` na reconciliação. Os scripts de #31 estão na `main`:
instalação e atualização autenticadas passaram em HOME isolado para
`24fccf0be06716e34f8a07d4c022f6381f3f9c87`, com imagem GHCR
`sha256:83c79940cad8f18e1e645bae5b75a1a9908aa5d2ad4984d46270e2a1e56fa55e`.
O CLI instalado respondeu a `--help` e `m2t exec -- php -v` sem a Wiki.
As atualizações de #39, #46 e #47 foram publicadas em `f0bc9c4` (push sem
force, fetch de volta e leitura autenticada de 21/21 páginas e 32 links internos,
incluindo âncoras; [SQL no sandbox](https://github.com/rocker-code/m2t/wiki/SQL-no-sandbox)).
A skill instalada foi carregada nativamente em sessão nova do OpenCode com
`HOME`/`XDG_CONFIG_HOME` isolados; o base directory anunciado
`/tmp/opencode/m2t-issue32-smoke-home/.config/opencode/skills/m2t-integration-tests`
aponta para `.../.local/share/m2t/active/skills/m2t-integration-tests` da
revisão `24fccf0`. Não foi o preview da instalação pessoal.
Por [decisão na #32](https://github.com/rocker-code/m2t/issues/32#issuecomment-7031619959),
nenhum teste ou alegação de descoberta no Codex é requisito desta entrega;
isso não altera o instalador já entregue em #31.

A Wiki é um repositório Git separado: o baseline `f3a2e27` e o push sem force
para `adc4eab` foram confirmados nesta execução. Futuras publicações exigem
checkout autenticado separado de `m2t.wiki.git`; não torne o repositório público e
não coloque tokens em arquivos, URLs, logs ou conversas.

## Evidências da ativação da #32 (20/11/2026)

| Critério/cenário | Resultado e artefato |
| --- | --- |
| A1 / T1 | `README.md` é idêntico a `docs/README.quickstart.md`; instalação autenticada em HOME isolado, `m2t --help` e primeiro comando seguro `m2t exec -- php -v` passaram. O exemplo de suíte Magento é ilustrativo, não foi executado contra um checkout de consumidor. Requisitos de Docker, GHCR e Composer constam no README. |
| A2 | Um caminho principal de instalação/atualização via API autenticada da `main` no README e em [Instalação](https://github.com/rocker-code/m2t/wiki/Instalacao); `skills.sh` e clone permanecem alternativas somente na Wiki. Scripts entregues: `scripts/install.sh` e `scripts/update.sh` na `main` `24fccf0be06716e34f8a07d4c022f6381f3f9c87`. |
| A3 / T3 | Wiki privada `f0bc9c4a82e462038439ea4545303c80b96785d5`, verificada após push sem force e fetch; [Home](https://github.com/rocker-code/m2t/wiki/Home) e [SQL no sandbox](https://github.com/rocker-code/m2t/wiki/SQL-no-sandbox) entre as 21/21 páginas renderizadas com HTTP 200 no navegador autenticado. Fontes `docs/wiki/*.md` idênticas por bytes ao clone publicado. |
| A4 / T3 | 32 links internos da Wiki e âncoras sem falhas em leitura autenticada; links de README e skill para [Wiki](https://github.com/rocker-code/m2t/wiki/Home), [skill](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/SKILL.md) e [batches](https://github.com/rocker-code/m2t/blob/main/skills/m2t-integration-tests/batches.md) responderam HTTP 200. Checagem local adicional: 45 links para páginas da Wiki, três links ao repositório, nenhum alvo Wiki ausente. As novas referências da skill na branch precisam de nova leitura após a PR ser publicada. |
| A5 / T5 | HOME isolado `/tmp/opencode/m2t-issue32-smoke-home`: `active/manifest.json` tem 28 arquivos e declara a revisão `24fccf0`; skill, `batches.md` e scripts instalados existem. `m2t --help` e `m2t exec -- php -v` funcionaram sem consultar a Wiki. Sessão nova do OpenCode carregou a skill pelo link do pacote instalado (não pelo preview pessoal). Não houve execução de Codex, conforme [decisão](https://github.com/rocker-code/m2t/issues/32#issuecomment-7031619959). |
| A6 / T2 | Pipelines autenticados de instalação **e atualização** passaram no HOME isolado, com pull real do GHCR e imagem fixada em `ghcr.io/rocker-code/m2t-runner@sha256:83c79940cad8f18e1e645bae5b75a1a9908aa5d2ad4984d46270e2a1e56fa55e`; CLI e descoberta da skill no OpenCode confirmados. Nenhuma instalação pessoal foi modificada. |
| A7 / T4 | Inventário de 21 blocos originais em [documentation-inventory.md](documentation-inventory.md), mais a página SQL da `main`; conteúdo, limitações de GraphQL/exec/credenciais e benchmarks estão na Wiki. Diff da branch contra `origin/main` limitado a README, fontes `docs/wiki`, documentação, skill e OpenSpec; nenhum teste, fixture ou script de execução foi removido. |
| T6 | Caminho de falha revisado em `tasks.md` e neste procedimento: sem autorização de escrita/readback da Wiki, manter o README longo; após push sem readback, inspecionar tip, reconciliar intervenções, reparar/reverter somente alterações próprias em commit sem force e repetir a leitura. Esse caminho não foi provocado contra o repositório remoto; a publicação real passou. |

## Preparar checkout e conciliar páginas

No computador autenticado, fora da pasta do repositório principal:

```sh
gh auth status
gh auth setup-git
git clone https://github.com/rocker-code/m2t.wiki.git m2t-wiki
git -C m2t-wiki log -1 --format='%H %s'
git -C m2t-wiki status --short
```

Se já houver clone, confirme o remote e atualize sem descartar mudanças locais
(`git pull --ff-only` apenas com checkout limpo). Se a Wiki nunca foi inicializada
e o clone falhar mesmo autenticado, crie sua primeira página pela interface Wiki
e tente novamente. Falha de autenticação mantém a publicação bloqueada.

1. Leia as páginas atuais, incluindo `Home.md`, `_Sidebar.md`, `_Footer.md` e
   links existentes. Registre o SHA de origem da Wiki e o SHA do repositório que
   forneceu estas fontes. Faça backup/versionamento de mudanças locais existentes.
2. Compare cada página do inventário com sua homônima remota. Concilie conteúdo
   útil e links de entrada antes de copiar; não substitua arquivos existentes às
   cegas, não apague páginas alheias e não use sincronização com `--delete`.
3. Confira o contrato efetivo de #31 em `Instalacao.md` a partir de
   [installation-global.md](installation-global.md): instalação global como caminho
   principal, update, PATH, rollback, autenticação e skills. Preserve as alternativas
   compatíveis por skill/clone e as instruções de credenciais Magento. Confira o
   candidato README contra a versão efetivamente publicada dos scripts.
4. Copie somente as páginas conciliadas para o checkout Wiki. Remova o aviso
    “Fontes preparadas…” da cópia que será publicada; ele descreve o estado das
    fontes em preparação. Atualize os avisos condicionais em `Home` e `Instalacao`
    para refletir a entrega de #31, sem alterar garantias técnicas.
    Adapte `Home`/sidebar ao conteúdo pré-existente e mantenha
   todas as páginas inventariadas alcançáveis por navegação. Registre diferenças
   materiais de conteúdo no inventário antes da publicação.
5. Execute o check local de links, compare `git diff --check`, `git diff --stat` e
   `git diff` no checkout Wiki. Confirme que nenhum script, fixture, dado de teste
   ou especificação foi movido para a Wiki.

## Publicar e comprovar

No checkout Wiki conciliado e revisado:

```sh
git add -- Home.md Requisitos.md Instalacao.md Primeiro-uso.md \
  Ferramentas-PHP-e-hooks.md Uso-diario.md Historico-de-execucoes.md Agentes.md \
  Fluxos-comuns.md Comandos.md Codigos-de-saida.md Configuracao.md \
  Imagem-do-runner.md Benchmark.md Recursos-e-medicoes.md Solucao-de-problemas.md \
  Arquitetura.md Desenvolvimento.md Estado-do-projeto.md GraphQL.md
git diff --cached --check
git diff --cached
git commit -m 'docs: organiza documentação m2t na Wiki'
git push origin HEAD
git fetch origin
git rev-parse HEAD
git rev-parse '@{upstream}'
```

Ajuste a lista se a conciliação exigir sidebar/footer ou outros arquivos; revise
cada alteração. Não use force-push. Verifique que o SHA publicado corresponde ao
SHA remoto; em checkout novo, confirme que todas as páginas previstas existem.
Abra autenticado `https://github.com/rocker-code/m2t/wiki/Home` e cada página do
inventário. Percorra os links entre páginas, suas âncoras e as referências ao
repositório (inclusive batches e skill). Consulte as páginas em uma nova sessão
ou atualização completa para comprovar leitura remota, não apenas conteúdo local.
Registre SHA da Wiki, URLs verificadas, data UTC e resultado na issue/PR #32.
Publicação com falha ou página inacessível impede a ativação.

## Ativar o README curto

Somente após #31 entregue, scripts acessíveis na `main`, imagem correspondente
publicada e Wiki verificada:

1. Verifique instalação/atualização conforme o roteiro de #31 em ambiente adequado;
   confirme `m2t --help` e a descoberta da skill instalada em OpenCode. Não execute
   instalação pessoal automaticamente no ambiente deste agente.
2. Reconcile qualquer mudança no README original posterior à base do inventário.
   Confirme preservação de cada seção, limitação e exemplo em destino acessível.
3. Copie `docs/README.quickstart.md` para `README.md`, atualizando o candidato
   primeiro se o contrato efetivo mudou. Agora os links Wiki devem estar
   comprovadamente disponíveis. Revise referências da skill; mantenha instruções
   essenciais offline e seu nome/frontmatter, sem substituí-las por links remotos.
4. Atualize o inventário e remova avisos de preparação das fontes somente com as
   evidências reais. Marque tarefas 2.1/2.2 quando comprovadas. Faça validação
   OpenSpec e revisão do diff final antes de arquivar o change/encerrar a issue.

Se qualquer prova faltar em uma publicação futura, preserve o README completo
até o readback e o smoke. PR #34 já foi incorporada; a ativação da #32
pertence a uma PR separada.
