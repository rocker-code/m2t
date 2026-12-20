# m2t: testes de integração Magento 2 isolados por worktree

Para novos usuários, o caminho principal é a
[instalação global via curl](https://github.com/rocker-code/m2t/wiki/Instalacao#caminho-padrão-instalação-global-via-curl).
Skill e clone permanecem alternativas documentadas. O bootstrap usa também
Git, curl, GitHub CLI autenticado e Python 3; a garantia abaixo sobre Docker se
refere à execução do PHP/Composer e dos serviços Magento em containers.

O `m2t` roda a suíte de testes de integração de um projeto Magento 2
(`src/dev/tests/integration`) dentro do Docker. Cada git worktree ganha **sua própria
instância**: um runner com PHP 8.4, MariaDB 11.4, OpenSearch 3 e RabbitMQ, numa rede privada.
Assim, vários agentes (ou pessoas) trabalhando em worktrees diferentes podem rodar testes de
integração **ao mesmo tempo**, sem disputar banco de dados, sandbox ou código gerado.

Garantias:

- **A worktree nunca é alterada.** O m2t não cria `vendor/`, `generated/` nem
  `install-config-mysql.php`, e não muda dono nem permissões de arquivos. A worktree é montada
  como somente leitura, e cada execução testa uma cópia atualizada dela.
- **PHP, Composer e ferramentas Magento são dispensáveis no host.** O bootstrap
  requer GitHub CLI autenticado, Git, curl, Python 3 e utilitários Linux; operações
  com vendor exigem também `$HOME/.composer/auth.json` legível.
- **Nenhuma porta é publicada no host.** As instâncias não colidem entre si nem com a stack de
  desenvolvimento do projeto.
- **O `vendor/` é construído uma vez por `composer.lock`** e compartilhado, somente leitura,
  entre todas as worktrees com as mesmas dependências.

Foi criado para o repositório Magento 2 do Rancho das Figueiras, em que a raiz Magento é `src/`.
Funciona com qualquer projeto Magento 2.4.8+ com esse layout.

## Sumário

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
