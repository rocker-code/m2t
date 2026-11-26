# Ambientes persistentes: identidade e ciclo de vida

> **Transição em desenvolvimento (#45).** Esta página descreve o contrato v2
> aprovado e o candidato local implementa os comandos/runtimes v2; revisão final
> e entrega da imagem publicada continuam gates separados. Não suponha que uma instalação
> anterior já tenha os novos flags ou o servidor compartilhado. Consulte
> `m2t --help` e a versão instalada antes de operar.

## Seleção explícita

Selecione a worktree, não o último ambiente executado:

```sh
m2t --worktree "/caminho/worktrees/minha-feature" test \
  app/code/Vendor/Module/Test/Integration
m2t --worktree "/caminho/worktrees/minha-feature" unit \
  app/code/Vendor/Module/Test/Unit
m2t --worktree "/caminho/projeto" exec --composer-dir packages/tool -- php -v
```

O último exemplo também é válido para um projeto Composer sem Git e sem
manifest na raiz ou em `src/`. O diretório selecionado deve existir dentro do
projeto e conter `composer.json`; não se aceita escape por `..` ou symlink.
O proprietário continua sendo o projeto selecionado, não apenas o pacote.

## Identidade e ownership

A identidade v2 combina:

- projeto: Git common dir canônico, ou raiz do projeto Composer fora de Git;
- caminho canônico da worktree selecionada;
- escopo (`tool`, `unit`, `integration` ou `graphql`);
- token de job validado, quando houver `--sandbox-id` GraphQL.

Worktrees vinculadas compartilham a identidade do projeto, mas não o workspace,
configuração gerada ou banco. Mesmo basename em caminhos diferentes não é a
mesma identidade. Selecionar novamente o mesmo token reutiliza seu ambiente;
jobs GraphQL simultâneos precisam de tokens distintos. Mover o checkout cria
outra identidade: o estado antigo fica preservado para diagnóstico, não é
adotado por semelhança de nome.

Os registros ficam em
`$XDG_STATE_HOME/m2t/environments-v2/<nome>/ownership.json`
(padrão `~/.local/state/m2t/`), com diretórios 0700 e arquivos 0600.
Nomes visíveis são limitados, mas a comparação usa o digest e identidade
completos. Registro ausente, contraditório ou symlink não autoriza adoção,
reparo ou remoção automática. Os registros privados não são uma interface de
edição manual para agentes.

## Recursos e duração

| Recurso | Duração/compartilhamento | Limite |
| --- | --- | --- |
| Infraestrutura MariaDB v2 | Persistente por executor/contexto compatível | Não é banco de desenvolvimento/produção; não é removida por down/GC ordinário |
| Banco e conta de teste | Persistentes por worktree/escopo/job | Integração e GraphQL não usam o mesmo banco nem credenciais administrativas |
| Revisão vendor v2 | Imutável, compartilhável somente quando compatível | Build só publica sucesso completo; referências e locks protegem uso concorrente |
| Runner PHP tool/unit | Persistente, preparação lazy | Exec/unit não sobem serviços Magento apenas para rodar ferramentas |
| Workspace de aplicação | Próprio de cada escopo/job | Atualizado sob lock; não recebe mutações de scratch de ferramentas |
| Scratch/processos da invocação | Temporários | Edições isoladas são descartadas; Ctrl-C não derruba o runner persistente |
| Helper com `--write`/`--git` | Somente a invocação autorizada | Grants de mounts/Git não ficam disponíveis na próxima chamada |
| Configuração gerada | Privada por ambiente | Fora dos arquivos versionados; regenerar não significa reinstalar banco |
| Evidência de execução | Retida no histórico existente | Down/reset/GC ordinário não apagam logs/recibos históricos |

Persistência não prova que dados estejam limpos. Recibos de instalação exigem
estado real compatível; higiene/baseline GraphQL é uma condição separada.
Reiniciar um container com volume válido não exige install/upgrade só pela
mudança de ID; banco perdido/inconsistente impede reuso indevido.

Os runners de integração e GraphQL não executam sondas PHP periódicas: elas
criariam atividade concorrente com a prova de quiescência. Sob o lock selecionado,
uma sonda explícita e limitada verifica PHP/helpers antes da preparação e da
verificação estrita de processos. `running` no Compose não comprova essa prontidão.
MariaDB, busca, AMQP e HTTP mantêm seus health checks. Status/doctor continuam
somente observadores, sem executar essa sonda nem iniciar serviços.

O resultado terminal da operação de integração fica no volume próprio, em
`/m2t/state/operations-v1/terminal.json`, não apenas no tmpfs de relatórios.
O recibo privado, versionado e atômico identifica ambiente, invocação, nonce,
runtime produtor, imagem imutável e status inteiro original; o host compara a
autorização privada espelhada antes de atestar ownership. Falta, conflito,
symlink, ownership inválido ou escrita incompleta não significam sucesso.
O mesmo container pode parar/iniciar preservando esse resultado; um runtime
substituto não herda autorização pendente. O recibo terminal **não é** sucesso
de fase: backing verificado → atestação administrativa → publicação continuam
obrigatórios, sem repetir PHPUnit na recuperação da publicação. Falha/interrupção
conhecida mantém seu status e não publica sucesso de aplicação. Isso não é uma
garantia criptográfica contra o código de teste confiável executado pelo mesmo UID.

### MariaDB compartilhado e recuperação

A infraestrutura v2 pertence à instalação do executor e ao daemon Docker
identificado, não à última worktree usada. O servidor tem imagem imutável,
argumentos de configuração registrados, volume nomeado durável, rede interna,
health check e política `unless-stopped`. Nenhuma porta SQL é publicada no host.
Parar/recriar o container com o mesmo volume não apaga os bancos; após parada
explícita, um comando que precise de SQL pode retomá-lo.

Uma solicitação de imagem/configuração incompatível falha preservando o serviço
e o volume existentes. Não há upgrade automático nem tentativa de iniciar outra
versão MariaDB sobre esses dados. Preserve os registros e use a configuração
original; upgrade do servidor exige um procedimento separado.

Ownership combina o registro privado do host e o catálogo administrativo no
servidor. Um intent durável registra o provisionamento antes da criação. Em
retry, a identidade completa e as provas de criação precisam corresponder;
prefixo/nome parecido, container ausente ou um marcador isolado não autorizam
adoção. Catálogo/registro perdido ou contraditório falha sem recriar a prova.
A senha administrativa perdida também não é regenerada contra um volume
existente. Não edite esses arquivos manualmente.

Cada banco de integração/GraphQL/job tem conta e senha próprias, com grants
limitados ao nome exato, sem wildcards abrangendo outros bancos. Só o helper
administrativo temporário recebe a credencial do servidor; runner e HTTP
persistentes recebem apenas sua conta restrita. A configuração temporária do
helper não integra o ambiente persistente nem os logs.

Reset de conteúdo descarta somente objetos/dados do banco selecionado,
preservando a identidade do schema. Não equivale a remover o servidor, seu
volume ou contas de outras worktrees. Higiene GraphQL continua separada:
restaurar baseline após mutação não é reinstalação por reinício. Confira a versão
instalada antes de usar os comandos públicos v2; não improvise remoções Docker
ou SQL para contornar falhas de ownership.

## Preparação por fases

### Entradas e invalidação

O contrato de preparação v2 separa os custos abaixo. Os recibos privados em
`/m2t/state/phases-v2` ficam no volume do ambiente; não dependem do ID transitório
do container. Cada recibo registra entradas, revisão de dependências, identidade
do banco e prova do estado preparado. Falha/interrupção não publica sucesso.

| Entrada/estado alterado | Resposta da fase |
| --- | --- |
| Manifest/lock, imagem, pacote `path`, input reconhecido ou reset vendor | Nova revisão instalada; aplicação verifica compatibilidade no próximo uso |
| Dump/template de baseline ou instalação ausente | Baseline somente do banco selecionado |
| Módulos/configuração, schema/whitelist, scripts/patches de setup | Config import/upgrade do GraphQL selecionado; integração sem upgrade seguro pede reset do próprio escopo |
| DI XML, assinatura de classe/método/construtor ou arquivo gerado necessário ausente | Invalidar/regenerar DI; GraphQL compila quando necessário, integração regenera pelo bootstrap |
| Configuração de indexer/mview ou índice realmente inválido | Recuperar os índices afetados, não executar reindex completo por toda chamada |
| Corpo de método PHP/teste fora das outras entradas | Copiar código atual; não reinstalar, importar dump, fazer upgrade, compilar DI ou reindexar só por essa edição |
| Estado HTTP/fixture DIRTY ou baseline divergente | Higiene/restauração do baseline instalado, independente dos recibos de instalação |
| Reinício/recriação com volumes e provas válidos | Reusar fases; regenerar somente configuração transitória |

Um patch novo participa do upgrade do GraphQL escolhido. Alterar/remover um patch
já registrado em `patch_list` não garante sua reaplicação: a preparação recusa
reuso e pede `reset --scope graphql` (ou integração, conforme seleção). Uma
tentativa de upgrade interrompida também exige recuperação explícita; não há
loop cego de retries. Falha de DI preserva o upgrade verificado e pode refazer
somente o estado gerado. Use reset público da versão v2; não substitua isso
por SQL/Docker manual.

Por exemplo, depois de editar somente o corpo de uma regra de negócio:

```sh
m2t --worktree "/caminho/worktrees/minha-feature" graphql --adapter rancho \
  app/code/Vendor/Module/Test/Api
```

O log privado deve explicar `baseline reused`, `setup reused`, `DI reused` e
`indexes reused`. Se a edição foi em `module.xml`, schema ou um patch novo,
o mesmo comando explica `setup invalidated`, executa somente o upgrade aplicável
e preserva outros bancos. Rodar PHPCS antes disso continua permitido sem
executar upgrade automaticamente.

### Configuração efetiva privada

XML/templates selecionados continuam autoritativos para bootstrap, suites,
filtros e opções suportadas. Arquivos efetivos são gerados em `/m2t/etc` privado,
fora do source versionado; caminhos relativos de PHPUnit são resolvidos a partir
do diretório original. O resolver de caminhos próprio do framework Magento é
preservado para a configuração de instalação.

Integração/GraphQL recebem somente o banco/conta e endpoint do próprio ambiente.
O `env.php` de aplicação existe apenas no snapshot, nunca no checkout consumidor.
Unit continua sem serviços SQL/HTTP. Perder configuração transitória exige
regenerá-la, não repetir import/upgrade. Recibos de instalação não substituem
verificação do schema, arquivos gerados, índices ou higiene do baseline.

### Diagnóstico sem preparação implícita

`status`/`doctor` distinguem serviço compartilhado parado/indisponível, ownership
privado do host, ambiente legado, remoção/operação pendente, fases incompletas
ou inválidas e higiene DIRTY. O uso de disco do volume compartilhado aparece uma
vez. Integração observa recibos `integration`/`di`; GraphQL observa
`setup`/`di`/`index`/`application`, sem tratar JSON arbitrário como sucesso.

Essas observações não iniciam containers/processos, executam SQL administrativo,
provisionam ou limpam recursos. `server_catalog=not-queried` e recibos
`recorded-unverified` são deliberados: readiness/upgrade atuais só são confirmados
pela validação de entradas e backing do comando normal. READY em arquivo não é
prova de banco/índices válidos. O diagnóstico fornece o impedimento conhecido ou
a necessidade explícita de validação, nunca um certificado de reuso.

### Reinício do host: verificação controlada pelo operador

Os testes automatizados exercitam stop/start e recriação de containers contra
volumes possuídos; não reiniciam o host. Para um ensaio de reboot, o operador
deve selecionar uma fixture descartável, registrar imagem imutável, identidade,
recibos e resultados positivos, confirmar ausência de trabalho ativo e decidir
se/quando reiniciar a máquina. Depois, repita a mesma seleção e confira código
atual, ownership, banco persistido e logs de reuso, sem novo import/install/upgrade
apenas pelo reboot. Falha de prova exige preservar estado e diagnosticar, não
reparar registros manualmente. Este roteiro não autoriza um agente a reiniciar
o host nem substitui evidência real de reboot quando ela for exigida.

## Ordem de locks

A coordenação v2 adquire admission da worktree antes dos locks ordenados de
escopo/workspace, depois dependências e, por último, infraestrutura/catálogo
de curta duração. Workspaces independentes podem executar em paralelo;
source/dependências não são substituídos durante uso ativo.

Teardown worktree-wide exige admission exclusiva e todos os locks selecionados
sem espera: um conflito libera os locks já adquiridos e não permite começar
remoção parcial. Liveness de processo ambígua também bloqueia reuso/deleção;
um lock livre ou container parado, sozinho, não comprova autorização.

## Limpeza e atualização — interface-alvo v2

Quando a versão v2 completa estiver disponível:

```sh
# Diagnostique e preserve evidência antes de considerar descarte.
m2t --worktree "/caminho/worktrees/minha-feature" doctor
m2t --worktree "/caminho/worktrees/minha-feature" status
# Preview sem iniciar serviços, provisionar banco ou apagar recursos:
m2t --worktree "/caminho/worktrees/minha-feature" down --dry-run
# Só com descarte explicitamente autorizado:
m2t --worktree "/caminho/worktrees/minha-feature" down --yes
```

Down sem escopo seleciona os ambientes M2T daquela worktree, não o checkout Git.
Escopo/job explícitos limitam a seleção. Consentimento não ignora ownership,
atividade ou identidade; falha de remoção de banco mantém intent pendente
para retry, sem esquecer o recurso. Infraestrutura compartilhada, outras
worktrees/jobs, vendor referenciado e evidência permanecem.

Sem TTY, a ausência de `--yes` retorna erro antes da descoberta destrutiva.
Com TTY, revise a seleção impressa e confirme; cancelar não remove recursos.
Para remover apenas um escopo/job:

```sh
m2t --worktree "/caminho/worktrees/minha-feature" down --scope integration --dry-run
m2t --worktree "/caminho/worktrees/minha-feature" down --scope integration --yes
m2t --worktree "/caminho/worktrees/minha-feature" down \
  --scope graphql --sandbox-id agente-1 --yes
```

Se MariaDB estiver parado/inacessível, down não o inicia. Mantém os intents
privados e retorna falha: corrija a disponibilidade da infraestrutura possuída
e repita **a mesma seleção**, sem apagar os registros manualmente. Enquanto
uma remoção estiver pendente, comandos de preparação recusam reuso daquele
ambiente. Recursos substituídos, ownership conflitante ou processo de qualquer
UID não classificado são preservados, mesmo com `--yes`.

### Migração de ambientes legados e rollback

Não adote bancos tmpfs ou caches legados como estado v2. Guarde os logs e
diagnósticos, confira o preview do escopo/job legado e autorize seu descarte
apenas quando estiver ocioso. Depois da remoção confirmada, o próximo comando
prepara seu ambiente v2 sob demanda. O procedimento não importa dados de
desenvolvimento/produção nem remove arquivos, branch, índice ou registro Git.

Para rollback, pare novas invocações e preserve os recursos compartilhados v2
e seu catálogo. Não inicie uma versão antiga do MariaDB sobre o volume v2 nem
trate seus bancos como instâncias legadas descartáveis. Use somente recursos
legados selecionados explicitamente e compatíveis com o runner anterior;
recriar estado de teste exige novo descarte escopado autorizado.

Diretórios novos de locks são privados, mesmo com umask permissivo. Um
diretório legado não privado não é corrigido por `chmod` automático nem
adotado silenciosamente pelo GC: a seleção permanece preservada e é reportada
como conflito. Revise a propriedade/permissões com o operador antes de qualquer
remediação escopada; não apague locks ou ownership para forçar a limpeza.

`reset --scope vendor` força nova preparação para o ambiente selecionado,
inclusive após mudança de input customizado opaco. Não é reset de banco nem
autorização para `setup:upgrade` só para PHPCS. Reuso instalado não é nova
auditoria remota; execute auditoria separadamente quando necessária.

## Diagnóstico sem preparação

Status/doctor v2 mostram a identidade privada do ambiente e banco lógico,
binding à infraestrutura, operação mais recente, remoção pendente e fases
registradas. A saúde e o tamanho do volume MariaDB compartilhado aparecem uma
vez, não multiplicados por worktree. Entradas antigas continuam identificadas
como legadas; ausência de containers não oculta um banco ainda possuído.

`database_host_state=ready` significa ownership/preparação de credenciais,
não instalação Magento validada. `recorded-unverified`, `server_catalog=not-queried`
e `upgrade_readiness=validate-current-source-and-database-on-next-command`
distinguem observação de backing state de fato validado. Um arquivo READY
sozinho nunca certifica schema, upgrade ou ausência de dados de fixture.
O próximo comando normal executa as validações apropriadas sob lock.

O diagnóstico só inspeciona metadados e lê caminhos fixos do volume de estado;
não inicia containers/serviços, não provisiona, não usa administração SQL e não
limpa recursos. Serviço parado é mostrado como parado, não como corrupção
automática. Conflito/inventário indisponível permanece inconclusivo: não use o
relatório como autorização para apagar ou substituir estado.
