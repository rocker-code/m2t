# Tasks

## 1. Configuração e Git local

- [x] 1.1 Reconhecer e validar a seção opcional `git` no `.m2t/config.json` v1, aplicando os padrões e as regras de caminho da mudança. Cobrir config antiga, caminhos alternativos, entradas inválidas e preservação por `init`, sem acesso aos mounts pelos comandos de teste.
- [x] 1.2 Adicionar o comando `m2t git` ao CLI e reutilizar a seleção de checkout, a tradução de metadados e o ciclo de vida do helper. Verificar saída e status nativos, argumentos literais, status sem Composer, staging na worktree vinculada e ausência de rede e mounts SSH.
- [x] 1.3 Montar o Composer home completo em leitura no fluxo de Git, com cache gravável gerenciado pelo m2t. Verificar leitura da configuração, rejeição de escrita e diagnóstico de caminho ausente, sem modificar a política de credenciais de `exec` e das suítes.
- [x] 1.4 Criar `docs/git/README.md` com a sintaxe, a seleção de worktree, os campos de configuração local e exemplos verificados de status, diff e add. Referenciar o guia na documentação de comandos.

## 2. Hooks e dependências PHP

- [x] 2.1 Reusar a preparação de `vendor` para operações com hooks no fluxo Git, usando a pasta Composer selecionada somente em leitura. Verificar build frio, reuso compatível e separação da autenticação entre esse fluxo e o executor existente.
- [x] 2.2 Resolver os hooks existentes e executar commit com o ambiente PHP e o índice corretos. Cobrir GrumPHP aprovado e reprovado sem PHP no host, worktree vinculada, hook customizado acessível e caminho inacessível que bloqueia o commit. Incluir no guia exemplos de commit e os limites para hooks dependentes do host.

## 3. Push SSH e distribuição

- [x] 3.1 Adicionar suporte SSH no runner e habilitar rede e mounts de chave e `known_hosts` apenas para o subcomando direto `push`. Testar com remoto SSH de fixture: push aceito, `pre-push` PHP reprovado sem atualizar refs, chave alternativa, entradas inválidas e ausência de mounts SSH na chamada seguinte. Documentar configuração completa, diagnóstico e comportamento em somente leitura.
- [x] 3.2 Distribuir os módulos e requisitos do runner pelo fluxo de empacotamento e atualizar `skills/m2t-integration-tests/SKILL.md` com o comando público, a autorização de escrita/publicação e o link para o guia. Verificar que o pacote contém o comando e que a skill aponta para documentação acessível.

## 4. Integração

- [x] 4.1 Rodar o fluxo completo `status` → `add` → `commit` → `push` em projeto de fixture sem PHP no host, com hooks PHP e remoto SSH controlado. Verificar os refs esperados e que as pastas e os arquivos montados do dev, bem como os hooks e a configuração Git existentes, permanecem intactos; rodar também as regressões dos fluxos atuais de `exec`, hooks e configuração.
