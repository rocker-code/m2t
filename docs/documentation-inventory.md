# Inventário da migração de documentação

Base inspecionada: `41f4fee` (README original, snapshot preservado no commit
local de planejamento `d24a666`). Preparação: issue #32,
OpenSpec `m2t-documentation-navigation`, proposta aprovada `d24a666`.

O README completo permaneceu até o readback da Wiki e o smoke de instalação;
na branch da #32 foi substituído pelo candidato curto. As páginas publicadas
cobrem os blocos
originais abaixo; os destinos Markdown foram adaptados para a Wiki e o
repositório, com orientação adicional sobre o novo caminho global em Home e
Instalacao, além do esclarecimento do runner global em Configuracao. O cabeçalho de preparação e a navegação adicional não pertencem à base.
Hashes SHA-256 permitem comparar cada bloco original, incluindo exemplos e
limitações, antes da transformação dos links. Subtítulos, blocos de código,
resultados e tabelas permanecem dentro do bloco correspondente.

| Seção original | Linhas na base | Fonte preparada | SHA-256 do bloco original |
| --- | --- | --- | --- |
| m2t: testes de integração Magento 2 isolados por worktree | 1–22 | [Home](wiki/Home.md) | `87fa65fefd972a98d9edf6073ffd96fa8fbe5937d4befdb13534d6877bd9922f` |
| Sumário | 23–46 | [Home](wiki/Home.md) | `4215c160340652112ee360c8dc4023bc5c9b867ee4815c278e12a1fb605a9e03` |
| Requisitos | 47–69 | [Requisitos](wiki/Requisitos.md) | `d18d9e19abc97cf1049c1c3987af170f5a628817060847b87575582a94b33e6c` |
| Instalação | 70–197 | [Instalacao](wiki/Instalacao.md) | `c588c14ed53c20fcee4a74d5e53fd92b15c7713acf9ef02a3dc4ea66d8eb6528` |
| Primeiro uso, passo a passo | 198–244 | [Primeiro-uso](wiki/Primeiro-uso.md) | `2f29e2a16f75bb0e92f7b92d6e182bb768f9669cd2f7039b608f290c4a07c443` |
| Ferramentas PHP genéricas (`m2t exec`) | 245–333 | [Ferramentas-PHP-e-hooks](wiki/Ferramentas-PHP-e-hooks.md) | `c5f5d4e9e8a5375438746ddfc338be24a4ea1ec40fef8fdeed1ddc798087c303` |
| Uso no dia a dia | 334–443 | [Uso-diario](wiki/Uso-diario.md) | `ea80cd76acba5b6f94bd8aeeef7ac244f81a5adea4ad668987a7ea26cc297212` |
| Histórico de execuções | 444–503 | [Historico-de-execucoes](wiki/Historico-de-execucoes.md) | `b4e211ec3644c5694f06b8604ffe34842ed2b6841ec4e731cea4d0b5273cf883` |
| Uso com agentes | 504–518 | [Agentes](wiki/Agentes.md) | `6b789068ec979b0741ed2c00de1c183aefc8dd508ed10e2e61c05a3ce13b7e1a` |
| Fluxos comuns | 519–553 | [Fluxos-comuns](wiki/Fluxos-comuns.md) | `dedd4b6bd0a86fd031cccb160f4e7d92e4d5b727362a388b0b30506d40a48979` |
| Referência de comandos | 554–578 | [Comandos](wiki/Comandos.md) | `5e9d1d8d978808c2f6fbf404c90c53259a1b3a7c1904a3580262bb9bf552c0fe` |
| Códigos de saída | 579–594 | [Codigos-de-saida](wiki/Codigos-de-saida.md) | `fe59a0a8f76cd3eaad1f03e839c65cff907bede87bea82d36c993aab48c3fcc8` |
| Configuração | 595–617 | [Configuracao](wiki/Configuracao.md) | `0388e4d547ea8aa248480a1e47355fbd39c4bc57f702d0cefb28a2407a9a5ebf` |
| Imagem do runner e pipeline | 618–649 | [Imagem-do-runner](wiki/Imagem-do-runner.md) | `6c35ec9355e873e77e1091b9aebc60fb3cc781fd654c7cb6e45045d00ed0f699` |
| Benchmark na pipeline | 650–744 | [Benchmark](wiki/Benchmark.md) | `9e15a6fd6946ab015db1a972a6b03346f3ed6d5e7ab7ad0e2c5650a63176ed16` |
| Recursos e medições | 745–764 | [Recursos-e-medicoes](wiki/Recursos-e-medicoes.md) | `d381def9033f405fbded4739f4a4d914bdc8bda1605e451ee33cf173bdb3fcd6` |
| Solução de problemas | 765–782 | [Solucao-de-problemas](wiki/Solucao-de-problemas.md) | `cc335464aa73b30a056cc3c994e6c0a9a895f8d86baafb978f9da3c65e8f4015` |
| Como funciona | 783–817 | [Arquitetura](wiki/Arquitetura.md) | `a19f126cbd2e44809f63915d82bc697ab146f7093481e91bb3b74e160241f9ad` |
| Desenvolvimento | 818–847 | [Desenvolvimento](wiki/Desenvolvimento.md) | `07af5be9fcf4861435560a53dc0aecab5217cc9ac6a02f0eea6872a93c01a234` |
| Estado do projeto | 848–857 | [Estado-do-projeto](wiki/Estado-do-projeto.md) | `cf8a39a06b5b7dd9d94c93c7a230520a50f93f4eb25569d7b65c1dc3ba2aa179` |
| GraphQL functional sandbox (experimental, issue #9) | 858–975 | [GraphQL](wiki/GraphQL.md) | `ba2a3e773070d8181a1074c9b16d59624373f82c57c4839ec2b7a6ce398d059c` |

Desde essa base, a `main` ganhou a seção [SQL no sandbox existente](wiki/SQL-no-sandbox.md)
(#47) e alterou a saída operacional (#46) e as instruções para agentes (#39).
Essas adições foram publicadas em `f0bc9c4` na 21ª página e nas páginas
afetadas; os hashes acima documentam apenas a base
histórica, não afirmam equivalência com a `main` atual.

## Conteúdo preservado e pendências

- `Home`: descrição, garantias, layout suportado e Sumário original; navegação
  adicional cobre ferramentas PHP, benchmark e GraphQL, ausentes no sumário antigo.
- `Instalacao`: acrescenta curl como caminho principal, entregue em #31;
  mantém instalação por skill, clone, credenciais, login GHCR,
  verificação, atualização e desinstalação existentes. O contrato efetivo foi
  conferido em [installation-global.md](installation-global.md), conservando
  as alternativas compatíveis e revisar a limpeza destrutiva antes de executá-la.
- `Ferramentas-PHP-e-hooks`, `Uso-diario`, `Historico-de-execucoes` e `GraphQL`:
  preservam todos os limites de acesso, credenciais, isolamento, cobertura,
  equivalência, zero testes, relógio, retenção, diagnóstico e entrega pendente.
- `Estado-do-projeto`: números e verificações pendentes são o registro histórico
  da base; não constituem nova execução de testes nem prova do estado atual.
- `Benchmark`: mantém referências e medições históricas com suas limitações.
- `skills/m2t-integration-tests/SKILL.md` e `batches.md`: ficam acessíveis offline
  com scripts, instruções essenciais, frontmatter e nome da skill preservados.
  A explicação do runner padrão foi conciliada em #31: digest fixado no pacote
  global e `:main` na instalação anterior por skill; `batches.md` não mudou.
  Nenhuma dependência de
  Wiki não publicada foi introduzida.
- `tests/`, `openspec/`, fixtures e dados executáveis permanecem em seus locais;
  exemplos de caminhos em código são referências ao checkout, não links Wiki.
- Documentação em `docs/benchmark/` permanece no repositório; nenhuma fonte foi
  removida nem teve referência trocada por destino não publicado.

A Wiki inicial continha apenas o placeholder de Home. Foi reconciliada e
publicada em `adc4eab04b5ba000de38e87cf9f1b6cd4da750c6`: o clone remoto
autenticado confirmou 20 páginas. Em 20/11/2026, o navegador autenticado
renderizou as 20 páginas e verificou os 30 links internos e âncoras sem falhas.
As atualizações de #39, #46 e #47 foram publicadas em `f0bc9c4` e a
renderização autenticada confirmou 21/21 páginas e 32 links internos. O
[candidato ao README](README.quickstart.md) e o
  [procedimento de publicação](wiki-publication.md) continuam disponíveis.

## Verificação local da preparação

- README comparado ao snapshot `d24a666:README.md`: conteúdo original idêntico
  depois de retirar somente o aviso de preparação adicionado.
- Todos os 21 blocos originais comparados, linha a linha e na ordem, com as 20
  páginas de destino; apenas os destinos de links Markdown foram normalizados
  para a comparação. Nenhum exemplo, resultado ou limitação foi retirado.
- 99 referências locais, de repositório e destinos Wiki planejados verificadas
  em 25 arquivos; páginas Wiki foram resolvidas contra `docs/wiki/` e âncoras
  contra seus títulos. Isso não comprova acesso remoto ou publicação.
- Nome/frontmatter da skill e instruções essenciais offline preservados; apenas
  a explicação do runner padrão foi conciliada em #31. Arquivo de batches
  inalterado e script empacotado presentes. `git diff --check` passou.
- Validação oficial `openspec validate m2t-documentation-navigation --strict
  --json`: passou com `skip_specs: true` (nenhuma mudança de comportamento).
- O inventário acima é da preparação original; publicação, smoke de
  instalação/atualização e descoberta da skill instalada em sessão nova
  do OpenCode foram verificados depois, conforme o
  [procedimento](wiki-publication.md). Codex não é gate desta issue por
  [decisão](https://github.com/rocker-code/m2t/issues/32#issuecomment-7031619959).
