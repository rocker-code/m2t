## Ferramentas PHP genéricas (`m2t exec`)

Sem PHP/Composer no host ou serviços Magento, execute um argv literal no diretório Composer:

```sh
m2t exec -- php -v
m2t exec -- composer validate
m2t --worktree /caminho/projeto exec --composer-dir packages/tool -- php -v
m2t exec --git -- vendor/bin/grumphp run
```

O projeto pode ter `composer.json` na raiz, em `src/` ou num subdiretório escolhido
com `--composer-dir`. Para projetos sem Git com Composer apenas em um subdiretório,
informe também `--worktree` apontando à raiz. Opções de `exec` vêm **antes** de `--`;
o programa e argumentos posteriores são passados literalmente, sem shell implícito
(`m2t exec -- sh -c '...'` solicita shell explicitamente). `--worktree` é opção global.

Por padrão, o código executa sobre cópia renovada e limpa por invocação, sem `.git`, vendor do host nem
arquivos de runtime conhecidos (`auth.json`, `.env`, `app/etc/env.php` relativos ao
diretório Composer e os dois arquivos da raiz). `--write` monta a raiz real com
permissão de escrita do UID/GID do usuário; **o comando pode editar arquivos e ler
segredos presentes no projeto**. `--git` dá acesso de leitura ao gitdir/common-dir,
inclusive linked worktrees; somente `--write --git` concede escrita no índice/refs.
Sem `--git`, a entrada `.git` da raiz é mascarada. Evite executar código não confiável
com acessos concedidos: `exec` não é um sandbox de segurança contra o código do projeto.
HOME, credenciais do host e socket Docker não são montados. Credenciais Composer
do arquivo fixo `$HOME/.composer/auth.json` chegam apenas ao builder,
nunca ao processo da ferramenta. O comando roda em container sem serviços Magento;
o vendor compartilhado fica somente-leitura, e um vendor ausente do checkout não
é instalado no host. Com lock, `exec`, unit, integração e GraphQL selecionam a
mesma API de revisão instalada v2. Manifest/lock, diretório Composer, imagem
imutável, opções do preparador, entradas reconhecidas e conteúdo de pacotes
`path` determinam a compatibilidade. Plugins Magento não forçam uma instalação
nova em cada ferramenta. Sem lock, não há instalação e o
vendor do host é mascarado quando presente. Preparação com falha interrompe antes
da ferramenta. Argumentos literais, stdin, código de saída e interrupção são preservados;
saída nativa e etapas de projeto/imagem/cópia/vendor/acesso/Git/processo/limpeza ficam
no log privado persistente; o retorno em pipe/CI é limitado ao resultado, sem imprimir
argv ou auth. O processo não registra
histórico `m2t runs` v1. Verifique UID/userns e permissões do volume em Docker rootless.

O container PHP e o volume de workspace permanecem disponíveis após exec/unit;
os arquivos de execução são descartados e recopiados do host, inclusive alterações
não commitadas. Ferramentas e unit têm workspaces distintos dos ambientes de
integração/GraphQL. Apenas o helper de cópia lê o source do host: o runtime comum
não monta o checkout, Git, HOME, socket Docker ou credenciais. Não inicia
MariaDB/search/queue/HTTP apenas para uma ferramenta ou unit.

`--write`, `--git` e TTY usam helpers por invocação com os mounts necessários,
reutilizando a preparação. Nenhuma dessas permissões fica no runtime comum.
Interrupções param somente processos atribuídos ao token da invocação; o
container persistente não é removido. Se um processo destacado ou referência de
helper não puder ser atribuído/verificado, o workspace fica bloqueado (73) sem
limpeza destrutiva. Preserve o diagnóstico e peça reconciliação ao operador;
não remova containers/volumes por prefixo. A próxima execução pode reconciliar
um órfão com atribuição comprovada, não um processo desconhecido.
O vendor publicado é imutável: falha/interrupção não publica sucesso nem
sobrescreve uma revisão anterior. Locks e referências protegem revisões em uso;
não remova volumes manualmente. O ciclo de limpeza v2 está descrito em
[Ambientes persistentes](https://github.com/rocker-code/m2t/wiki/Ambientes-persistentes).
Lotes preparam e fixam a revisão concreta antes de registrar equivalência.
Essa preparação tem recibo privado `dependency-preparation`; sucesso ali não é
resultado de PHPUnit nem substitui os resultados dos grupos.

### Reuso instalado, entradas locais e atualização explícita

Uma repetição com entradas reconhecidas iguais reutiliza o vendor sem executar
Composer, inclusive quando um plugin de auditoria Magento foi instalado. Isso
**não promete equivalência a um novo clean install**, nem uma auditoria remota
atualizada. Auditoria independente é uma operação separada em ambiente autorizado
com rede; o processo padrão de ferramentas continua sem rede.

Alterações em arquivos/inventário ou destinos de symlinks seguros de pacotes
`path` invalidam a revisão mesmo sem alterar o lock. Links escapando do projeto,
pendentes ou cíclicos falham em vez de importar arquivos externos.
Classes/inventário de autoload são reconhecidos sem tratar mudanças em corpos
de métodos como uma nova instalação. PHP de negócio fora das entradas
relevantes atualiza somente a cópia de execução.

Efeitos opacos de scripts/plugins ficam vinculados à worktree. Se um script
customizado passa a consumir outro arquivo local, ou esse input não reconhecido
muda, solicite explicitamente:

```sh
m2t --worktree /caminho/projeto reset --scope vendor
m2t --worktree /caminho/projeto exec --composer-dir src -- vendor/bin/phpcs
```

O reset incrementa a geração da worktree; o próximo uso de dependências prepara
uma revisão nova mesmo com o mesmo lock. Revisões antigas de outras worktrees
permanecem intactas. Não descarta bancos nem executa `setup:upgrade` apenas para
PHPCS. A compatibilidade de fases de aplicação será reavaliada quando um comando
que realmente precise delas for executado.

O preflight do arquivo fixo de credenciais continua obrigatório em repetições
locked, mas somente o builder efêmero recebe os valores. Nem essa validação nem
o cache de downloads certificam uma nova auditoria.

### GrumPHP durante `git commit`

No projeto consumidor com GrumPHP em `vendor/bin` e configuração própria, use
`m2t exec --git -- vendor/bin/grumphp run` para execução manual (adicione
`--composer-dir src` quando necessário). `--git` é indispensável para consultar
os arquivos staged; o índice alternativo fornecido por Git é transportado
somente se pertencer aos metadados do checkout selecionado. Um índice externo,
relativo ou symlink falha antes da ferramenta. O estado do índice pode mudar
durante a preparação; não há promessa de snapshot atômico do commit.
Na cópia descartável, `.git` é uma referência para os metadados montados; o
checkout original não é alterado. O GrumPHP escolhe nomes staged, mas cada
tarefa pode ler o conteúdo do working tree (por exemplo, `jsonlint`); a
política de staged/unstaged pertence ao consumidor.

Para habilitar o hook **voluntariamente** num checkout comum:

```sh
m2t hooks install                    # ou: m2t hooks install --composer-dir src
git commit -m 'minha alteração'      # executa o gate do projeto uma vez
m2t hooks uninstall                  # somente se o hook gerado não foi editado
```

Quando há linked worktrees, os hooks padrão são compartilhados **inclusive ao
instalar a partir do checkout principal**: `m2t hooks install --shared`
reconhece expressamente o efeito em todos os checkouts irmãos; o
hook resolve o checkout que invocou o commit, e um checkout sem Composer/config
adequados falha em vez de executar noutro projeto. `m2t hooks uninstall
--shared` remove somente a versão gerenciada inalterada. `core.hooksPath`
configurado (inclusive relativo) e `pre-commit` já existente nunca são
sobrescritos nem alterados. Nesses casos, componha **manualmente** no hook
existente, após a lógica que você já usa:

```sh
m2t --worktree "$(git rev-parse --show-toplevel)" exec --git -- vendor/bin/grumphp run
```

Se regras do consumidor precisam escrever relatório/corrigir arquivos, escolha
explicitamente `m2t hooks install --write` (ou `m2t exec --write --git -- ...`):
o código do projeto ganha acesso de escrita ao checkout e Git sob o UID/GID
local, mas vendor permanece protegido. O m2t não habilita corretor, não corrige,
não faz `git add`, chmod/chown ou commit; respeita a política do GrumPHP.
Quando a regra exige cobertura, opte por `m2t hooks install
--require-coverage-driver`: a imagem final precisa ter Xdebug com modo coverage
ativado ou PCOV habilitado. A imagem padrão **não** traz esses drivers. Configure
`M2T_RUNNER_IMAGE` com uma imagem compatível (PHP, Composer, Git, dependências e
driver habilitado), sem remover tarefas/limiares de cobertura. O preflight falha
antes do gate se não houver driver; passar no preflight não prova que todas as
regras de um projeto específico rodarão nesta imagem.

### Imagem personalizada com PCOV

O runner não inclui compilador, cabeçalhos do PHP nem `install-php-extensions`.
Se o seu Dockerfile compilava extensões no runner, mova a compilação para um
estágio com a mesma arquitetura, distribuição e ABI do PHP (8.4 CLI, NTS,
Bookworm). Exemplo para um runner local em `$runner`:

```dockerfile
ARG RUNNER_IMAGE
FROM php:8.4-cli-bookworm AS coverage
COPY --from=mlocati/php-extension-installer:2 /usr/bin/install-php-extensions /usr/local/bin/
RUN install-php-extensions pcov \
    && cp "$(php-config --extension-dir)/pcov.so" /pcov.so \
    && printf 'extension=/usr/local/lib/php/pcov.so\npcov.enabled=1\n' > /pcov.ini
FROM ${RUNNER_IMAGE}
COPY --from=coverage /pcov.so /usr/local/lib/php/pcov.so
COPY --from=coverage /pcov.ini /usr/local/etc/php/conf.d/zz-pcov.ini
```

Salve como `Dockerfile.pcov`. Compile sem enviar o projeto ao builder, valide
o módulo e exporte a referência também no ambiente em que o Git chama o hook:

```sh
docker build --build-arg RUNNER_IMAGE="$runner" -t meu-runner:pcov - < Dockerfile.pcov
export M2T_RUNNER_IMAGE=meu-runner:pcov
docker run --rm "$M2T_RUNNER_IMAGE" php --ri pcov
m2t exec --require-coverage-driver -- php -v
```

Recompile ao trocar de runner. Confira as dependências, licenças e avisos do
driver antes de redistribuir a imagem personalizada.
