# m2t: testes de integração Magento 2 isolados por worktree

Para novos usuários, o caminho principal é a
[instalação global](https://github.com/rocker-code/m2t/wiki/Instalacao#instalação-global)
com OpenCode, Codex ou pelo terminal. O canal público está pendente de validação.
Skill e clone permanecem alternativas documentadas.

O `m2t` roda a suíte de testes de integração de um projeto Magento 2
(`dev/tests/integration` na raiz Magento configurada) dentro do Docker. Cada git worktree ganha **sua própria
instância**: um runner com PHP 8.4, MariaDB 11.4, OpenSearch 3 e RabbitMQ, numa rede privada.
Assim, vários agentes (ou pessoas) trabalhando em worktrees diferentes podem rodar testes de
integração **ao mesmo tempo**, sem disputar banco de dados, sandbox ou código gerado.

Garantias:

- **A worktree nunca é alterada.** O m2t não cria `vendor/`, `generated/` nem
  `install-config-mysql.php`, e não muda dono nem permissões de arquivos. A worktree é montada
  como somente leitura, e cada execução testa uma cópia atualizada dela.
- **PHP, Composer e ferramentas Magento são dispensáveis no host.** O bootstrap
  requer Git, curl, Python 3 e utilitários Linux, sem login GitHub ou GHCR; operações
  com vendor exigem também `$HOME/.composer/auth.json` legível.
- **Nenhuma porta é publicada no host.** As instâncias não colidem entre si nem com a stack de
  desenvolvimento do projeto.
- **O `vendor/` é construído uma vez por `composer.lock`** e compartilhado, somente leitura,
  entre todas as worktrees com as mesmas dependências.

O m2t espera que a raiz do Magento esteja em `src/`.
Funciona com qualquer projeto Magento 2.4.8+ com esse layout.

## Sumário

- [Testes em CI com GitHub Actions](https://github.com/rocker-code/m2t/blob/main/docs/wiki/CI.md): o exemplo fixa a pré-release experimental `0.3.0-rc.4` para ambientes descartáveis. A validação em runner hospedado pelo GitHub está pendente.
- [Requisitos](https://github.com/rocker-code/m2t/wiki/Requisitos#requisitos)
- [Instalação](https://github.com/rocker-code/m2t/wiki/Instalacao#instalação)
  - [Opção A: pela skill (skills.sh)](https://github.com/rocker-code/m2t/wiki/Instalacao#opção-a-pela-skill-skillssh)
  - [Opção B: clonando o repositório](https://github.com/rocker-code/m2t/wiki/Instalacao#opção-b-clonando-o-repositório)
  - [Credenciais do Magento](https://github.com/rocker-code/m2t/wiki/Instalacao#credenciais-do-magento)
  - [Verificar a instalação](https://github.com/rocker-code/m2t/wiki/Instalacao#verificar-a-instalação)
  - [Atualizar e desinstalar](https://github.com/rocker-code/m2t/wiki/Instalacao#atualizar-e-desinstalar)
- [Primeiro uso, passo a passo](https://github.com/rocker-code/m2t/wiki/Primeiro-uso#primeiro-uso-passo-a-passo)
- [Uso no dia a dia](https://github.com/rocker-code/m2t/wiki/Uso-diario#uso-no-dia-a-dia)
- [Histórico de execuções](https://github.com/rocker-code/m2t/wiki/Historico-de-execucoes#histórico-de-execuções)
- [Uso com agentes](https://github.com/rocker-code/m2t/wiki/Agentes#uso-com-agentes)
- [Fluxos comuns](https://github.com/rocker-code/m2t/wiki/Fluxos-comuns#fluxos-comuns)
- [Referência de comandos](https://github.com/rocker-code/m2t/wiki/Comandos#referência-de-comandos)
- [Códigos de saída](https://github.com/rocker-code/m2t/wiki/Codigos-de-saida#códigos-de-saída)
- [Configuração](https://github.com/rocker-code/m2t/wiki/Configuracao#configuração)
- [Imagem do runner e pipeline](https://github.com/rocker-code/m2t/wiki/Imagem-do-runner#imagem-do-runner-e-pipeline)
- [Recursos e medições](https://github.com/rocker-code/m2t/wiki/Recursos-e-medicoes#recursos-e-medições)
- [Solução de problemas](https://github.com/rocker-code/m2t/wiki/Solucao-de-problemas#solução-de-problemas)
- [Como funciona](https://github.com/rocker-code/m2t/wiki/Arquitetura#como-funciona)
- [Desenvolvimento](https://github.com/rocker-code/m2t/wiki/Desenvolvimento#desenvolvimento)
- [Estado do projeto](https://github.com/rocker-code/m2t/wiki/Estado-do-projeto#estado-do-projeto)


## Páginas adicionais

- [Ferramentas PHP e hooks](https://github.com/rocker-code/m2t/wiki/Ferramentas-PHP-e-hooks)
- [SQL no sandbox existente](https://github.com/rocker-code/m2t/wiki/SQL-no-sandbox)
- [Benchmark](https://github.com/rocker-code/m2t/wiki/Benchmark)
- [GraphQL](https://github.com/rocker-code/m2t/wiki/GraphQL)
- [API Magento E2E para agentes](https://github.com/rocker-code/m2t/wiki/E2E)
- [Ambientes persistentes: contrato v2 em desenvolvimento](https://github.com/rocker-code/m2t/wiki/Ambientes-persistentes)
