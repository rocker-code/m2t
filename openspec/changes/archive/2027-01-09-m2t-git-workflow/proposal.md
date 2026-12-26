# Proposal

## Why

Um agente precisa fazer commits e pushes em projetos com hooks PHP, como GrumPHP, mesmo em máquinas sem PHP. O m2t deve fornecer esse ambiente usando o checkout e os hooks já configurados, sem exigir mudanças no fluxo Git do desenvolvedor.

## What Changes

- Adicionar `m2t [--worktree <path>] git <subcomando> [args...]` para operar no checkout real com Git e PHP em container, desde `status` e `add` até `commit` e `push`.
- Executar os hooks existentes, com as dependências do projeto. Preservar o resultado do Git e bloquear a operação se um hook reprovar ou se o caminho de hooks configurado não puder ser usado.
- Disponibilizar a pasta inteira `~/.composer` em somente leitura nas invocações de `m2t git`. Permitir sua troca exclusivamente em `.m2t/config.json`.
- Habilitar rede e autenticação SSH somente para o `push` explícito, montando em leitura a chave selecionada (`id_rsa` por padrão, ou `id_ed25519`) e `known_hosts`.
- Publicar `docs/git/README.md` com exemplos, configuração completa, requisitos e diagnóstico; ensinar o fluxo à skill distribuída.
- Manter fora do escopo novos transports autenticados, operações remotas além de `push` e alterações nos mounts de `exec`, `unit` e nas suítes de teste.

## Capabilities

### New Capabilities

- `container-git-workflow`: Git em container para a worktree real, hooks do consumidor, configuração de mounts e push SSH.

### Modified Capabilities

- `project-initialization`: reconhecer a seção opcional `git` nos arquivos de configuração v1, mantendo a validação dos caminhos de teste e preservando as opções existentes.
- `agent-test-guidance`: ensinar agentes a usar o comando Git e o guia público, preservando o resultado e as autorizações do fluxo.

## Impact

CLI, configuração do projeto, runner, integração com o executor e o preparador de dependências, distribuição de módulos, documentação e testes. A montagem de `.composer` é uma escolha do fluxo `m2t git`; a política de credenciais dos comandos existentes continua valendo.
