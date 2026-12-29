# Changelog

## Não lançado

## 0.4.1 — 2026-12-29

Esta seção reúne as mudanças desde a versão `0.2.2`. A publicação da `0.4.0` parou antes da verificação no Magento instalado.

### Adicionado

- [`m2t git`](docs/git/README.md) executa o Git e os hooks PHP no contêiner, sem exigir PHP no host. O comando usa o índice real da worktree selecionada e prepara as dependências do Composer para os hooks de commit ([#87](https://github.com/rocker-code/m2t/pull/87)).
- O [guia de CI](docs/wiki/CI.md) traz um [workflow de GitHub Actions](examples/github-actions/m2t.yml) para executar testes unitários do Magento a cada push em uma branch protegida. O exemplo informa quantos testes rodaram e falha se nenhum for executado. Use a pré-release experimental `0.3.0-rc.4` apenas em ambientes descartáveis com código e dependências confiáveis ([#94](https://github.com/rocker-code/m2t/issues/94)).
- O [site do M2T](https://m2t.run/) mostra ao lado do logotipo a versão estável aprovada, com um link para as notas da versão. O site consulta o GitHub a cada hora e omite o número quando não consegue confirmar a versão ([#96](https://github.com/rocker-code/m2t/issues/96)).
- O [site do M2T](https://m2t.run/) agora oferece 16 idiomas, com leitura da direita para a esquerda em árabe e hebraico. O globo ao lado do GitHub permite trocar de idioma mesmo com o menu de navegação fechado no celular ([#111](https://github.com/rocker-code/m2t/issues/111)).
- O [site do M2T](https://m2t.run/) ganhou versões em português do Brasil e espanhol, incluindo os prompts para agentes. O seletor de idioma mantém a seção aberta e lembra a escolha quando o navegador permite ([#91](https://github.com/rocker-code/m2t/issues/91)).
- A página do M2T em inglês mostra como testar mudanças em uma worktree isolada, traz um exemplo de `.m2t/config.json` e oferece prompts copiáveis para configurar o projeto, executar testes e revisar mudanças no Git ([#88](https://github.com/rocker-code/m2t/issues/88)).
- `m2t test --test-memory` mede a variação de alocação PHP por teste, inclusive em processos isolados do PHPUnit 10.5. O log privado guarda as amostras e lista os cinco maiores aumentos disponíveis, indicando quando a medição é parcial ou indisponível ([#69](https://github.com/rocker-code/m2t/issues/69)).
- O resultado de uma execução individual de `m2t test` informa o limite efetivo de memória e o pico de alocação do PHP quando disponíveis. O resumo identifica o esgotamento do limite quando confirmado no processo principal do PHPUnit; o erro nativo permanece no log privado ([#68](https://github.com/rocker-code/m2t/issues/68)).
- `m2t init --json` detecta o Magento em `src/`, na raiz ou em um subdiretório, cria a configuração de teste sem sobrescrever arquivos e informa quais suítes têm os arquivos necessários. Se houver várias instalações, selecione uma com `--magento-root`.
- `m2t e2e` prepara uma API Magento em `127.0.0.1` para clientes externos, sem exigir PHPUnit. Com um adaptador versionado e `--sandbox-id`, agentes podem retomar a API, aplicar cenários, restaurar os dados iniciais e encerrar apenas o ambiente selecionado. As cinco ações aceitam `--json` ([#70](https://github.com/rocker-code/m2t/issues/70)).
- `m2t logs` mostra as últimas 100 linhas do log privado da execução mais recente da worktree. Use `m2t logs <id> --tail 30` para consultar um trecho específico ou `m2t logs -f` em outro terminal para acompanhar novas linhas. Agentes só podem acompanhar o log a pedido explícito do usuário ([#55](https://github.com/rocker-code/m2t/issues/55)).
- `m2t gc selected` usa os IDs dos resumos para remover contêineres descartáveis inativos de `exec` ou parar o OpenSearch ocioso do último teste de integração individual. Use `--dry-run` para conferir cada alvo e `--yes` para confirmar. O próximo `m2t test` compatível retoma a busca com os mesmos dados ([#57](https://github.com/rocker-code/m2t/issues/57)).

### Alterado

- **Migração para operadores:** após a [configuração única](docs/installation-global.md#entrega-ao-operador-de-release) de `tag-v1`, o envio de uma nova tag de versão protegida por um administrador autoriza a publicação automática. O fluxo testa a busca no Magento instalado antes de concluir a Release e verifica downloads e pulls anônimos. Retomadas usam os artefatos originais. Preserve as proteções de aprovação antigas até migrar. As análises de vulnerabilidades e licenças da release foram adiadas; o mantenedor deve cumprir as obrigações de redistribuição antes de enviar a tag ([#132](https://github.com/rocker-code/m2t/issues/132)).
- O [runner padrão](docs/wiki/Imagem-do-runner.md) separa a compilação das extensões PHP da imagem usada nos testes. Quem compila extensões como PCOV precisa preparar uma [imagem personalizada](docs/wiki/Ferramentas-PHP-e-hooks.md). O OpenSearch Minimum permanece em `3.10.0-m2t.1`.
- A preparação da release confere se o inventário de componentes e a proveniência identificam o manifesto de execução de cada imagem. Só versões estáveis verificadas podem atualizar as tags `latest` e `<maior>.<menor>` do runner.
- O README e o site separam os prompts de instalação e atualização para OpenCode e Codex e oferecem um comando de terminal por ação. Downloads truncados dos scripts não iniciam o instalador. Quem usa os comandos antigos de verificação deve copiar os novos exemplos do [guia de instalação](docs/installation-global.md). A instalação e a atualização anônimas pelo canal estável ainda aguardam validação pública ([#93](https://github.com/rocker-code/m2t/issues/93)).
- A skill e a documentação orientam agentes a aguardar execuções longas do M2T sem consultas repetidas de progresso, a manter o mesmo ID ao retomar e a verificar o resultado final antes de declarar sucesso ([#67](https://github.com/rocker-code/m2t/issues/67)).
- **Mudança incompatível:** os scripts de instalação e atualização passam a exigir uma release aprovada com o novo pacote da CLI e da skill. A seleção padrão usa a versão estável; `--version` fixa uma versão exata. Os scripts verificam o runner e o OpenSearch por digest antes da ativação. A instalação da `0.3.0-rc.4` com versão explícita foi validada [sem login no GitHub ou GHCR](docs/wiki/CI.md). As credenciais Composer do Magento continuam obrigatórias para operações que usam dependências privadas ([#77](https://github.com/rocker-code/m2t/issues/77)).
- A seleção do projeto faz menos consultas ao sistema de arquivos ao preparar os testes. `m2t db:sql` e `m2t reset` deixam de percorrer a árvore da aplicação para calcular exclusões do snapshot.
- **Mudança incompatível:** `unit`, `test` e `graphql` exigem um projeto inicializado. Execute `m2t init --json`, revise e versione os [arquivos gerados](docs/wiki/Configuracao.md). Os caminhos de teste passam a ser relativos à raiz configurada do Magento. Para GraphQL, remova `--adapter` e `M2T_GRAPHQL_ADAPTER` e forneça um dump sintético compatível com a chave de teste do projeto. O E2E mantém seu próprio adaptador.
- As integrações locais de agentes em `.agents/`, `.claude/` e `.opencode/` deixam de ser distribuídas pelo repositório; em novos clones, instale as skills e os comandos OpenSpec separadamente. Arquivos locais existentes são preservados.

### Corrigido

- O fluxo de publicação usa o cabeçalho `Accept` adequado ao baixar o pacote e as imagens originais do GitHub Actions. Isso evita o erro HTTP 415 e preserva a comparação byte a byte dos arquivos já anexados à Release ([#134](https://github.com/rocker-code/m2t/issues/134)).
- Interromper `m2t logs -f` com Ctrl+C logo após uma nova linha encerra o leitor com código 130, sem interromper o teste nem informar uma falha de acesso.
- O runner GraphQL reconhece instalações declarativas do Magento 2.4.9 com a tabela `setup_module` vazia e patches aplicados ([#97](https://github.com/rocker-code/m2t/pull/97)).

## 0.2.2 — 2026-11-30

Inclui as alterações das versões v0.2.0 e v0.2.1 para a distribuição do OpenSearch Minimum pelo instalador oficial.

### Corrigido

- O CLI instalado usa o digest de runtime do OpenSearch Minimum gravado no manifesto, em vez de resolver a tag da receita. A prova de release cruza o JUnit nativo e o registro GraphQL com o contêiner saudável e o ID da imagem publicada; cada falha indica qual condição impediu a promoção ([#61](https://github.com/rocker-code/m2t/issues/61)).

## 0.2.1 — 2026-11-30

As imagens foram publicadas por versão, mas a validação do instalador não foi concluída e o `latest` permaneceu na v0.1.0. Inclui as alterações da v0.2.0 abaixo.

### Corrigido

- A publicação do OpenSearch Minimum reconhece SBOM e proveniência retornados pelo Buildx tanto no formato de plataforma única quanto no formato por plataforma, preservando a validação do manifesto Linux amd64 ([#61](https://github.com/rocker-code/m2t/issues/61)).

## 0.2.0 — 2026-11-30

A tag foi criada, mas a publicação das imagens não foi concluída. A v0.2.1 inclui essas alterações.

### Alterado

- Os sandboxes de integração e GraphQL usam OpenSearch Minimum 3.10.0 no Docker Linux amd64, com heap de 128 MiB ajustável por `M2T_SEARCH_HEAP`. Para sandboxes legados, use uma seleção nova ou recrie explicitamente a seleção descartável; o M2T preserva o ambiente existente no startup ([#61](https://github.com/rocker-code/m2t/issues/61)).

### Corrigido

- O sandbox GraphQL prepara os indexadores de catálogo, estoque e busca em tempo real para que a busca encontre os produtos das fixtures nativas. Baselines antigos ou transições de modo interrompidas exigem reset do sandbox GraphQL selecionado ([#60](https://github.com/rocker-code/m2t/issues/60)).

## 0.1.0 — 2026-11-26

Primeiro release versionado do M2T.

### Adicionado

- Ambientes persistentes por worktree e job, com vendor preparado reutilizável, MariaDB compartilhado durável e bancos/contas isolados; fases de instalação, upgrade, DI e indexação são verificadas separadamente ([#45](https://github.com/rocker-code/m2t/issues/45)).
- `m2t db:sql` executa SQL literal ou via stdin no banco existente do sandbox selecionado pelo worktree, com resultados XML em stdout, lock compartilhado, conta restrita e recuperação conservadora do estado GraphQL ([#47](https://github.com/rocker-code/m2t/issues/47)).
- `m2t exec -- php -v` executa diretamente no runner, inclusive fora de projetos Composer, sem copiar código nem preparar vendor; seletores explícitos e flags de acesso mantêm o fluxo completo ([#38](https://github.com/rocker-code/m2t/issues/38)).
- `m2t doctor` apresenta diagnóstico somente de leitura de Docker, Compose, imagem, disponibilidade de credenciais Composer e recursos gerenciados, sem divulgar identificadores ou segredos e sem autorizar limpeza ([#37](https://github.com/rocker-code/m2t/issues/37)).

### Alterado

- A imagem do runner é publicada somente em pushes de tags `v*`, após os testes; cada publicação atualiza também `latest`, inclusive para pré-releases. Pushes na `main` e execuções manuais deixam de publicar imagens.
- Instalação e atualização global baixam `latest`, selecionam CLI, scripts e skill pelo commit declarado na imagem e mantêm o runner fixado por digest. Commits ainda não lançados da `main` não são instalados; falhas de pull ou metadados inválidos preservam a versão ativa.
- `exec`, `unit`, integração e GraphQL reutilizam preparação válida sem reinstalar dependências a cada comando; SQL verifica propriedade e privilégios sem reparar o ambiente. `down` exige confirmação ou `--yes`, oferece `--dry-run` e preserva dados compartilhados; `reset --scope vendor` força atualização explícita de dependências. Caches legados não são adotados silenciosamente no novo formato ([#45](https://github.com/rocker-code/m2t/issues/45)).
- O README passa a focar instalação, atualização e primeiro uso; a referência completa, inclusive SQL no sandbox e limitações operacionais, está na Wiki privada verificada ([#32](https://github.com/rocker-code/m2t/issues/32)).
- `m2t test`, `graphql`, `unit`, `exec` e execuções por manifesto retornam resumos ou erros limitados, sem transmitir saída operacional; diagnósticos completos ficam em logs privados persistentes. Falhas indicam etapa, código e disponibilidade do log, preservando os relatórios e os códigos funcionais ([#46](https://github.com/rocker-code/m2t/issues/46)).
- Operações que usam vendor agora exigem Python 3 no host e um JSON legível em `$HOME/.composer/auth.json`, mesmo com cache pronto; `COMPOSER_AUTH` e `M2T_COMPOSER_AUTH_FILE` não são mais fontes de credenciais. Configure o arquivo fixo antes de atualizar o M2T; comandos independentes de vendor continuam sem esse requisito ([#35](https://github.com/rocker-code/m2t/issues/35)).
- A skill de testes para agentes passa a orientar o uso do `m2t` global e dos diagnósticos públicos, sem fallback para script da skill nem limpeza manual de recursos Docker; instalação anterior requer atualização explícita para receber as novas instruções ([#39](https://github.com/rocker-code/m2t/issues/39)).

### Corrigido

- `m2t doctor` distingue recursos ativos, parados e possivelmente residuais, identifica a origem da incerteza com referências que não expõem dados privados e separa o diagnóstico global do worktree selecionado, sem autorizar limpeza ([#52](https://github.com/rocker-code/m2t/issues/52)).
- `m2t exec` limpa recursos temporários verificados ao interromper e tenta recuperar volumes órfãos comprovados na próxima execução, preservando caches e recursos ambíguos ou em uso ([#36](https://github.com/rocker-code/m2t/issues/36)).
