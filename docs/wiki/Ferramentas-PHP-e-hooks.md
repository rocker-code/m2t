> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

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

Por padrão, o código executa sobre cópia descartável, sem `.git`, vendor do host nem
arquivos de runtime conhecidos (`auth.json`, `.env`, `app/etc/env.php` relativos ao
diretório Composer e os dois arquivos da raiz). `--write` monta a raiz real com
permissão de escrita do UID/GID do usuário; **o comando pode editar arquivos e ler
segredos presentes no projeto**. `--git` dá acesso de leitura ao gitdir/common-dir,
inclusive linked worktrees; somente `--write --git` concede escrita no índice/refs.
Sem `--git`, a entrada `.git` da raiz é mascarada. Evite executar código não confiável
com acessos concedidos: `exec` não é um sandbox de segurança contra o código do projeto.
HOME, credenciais do host e socket Docker não são montados. Credenciais Composer
configuradas (`COMPOSER_AUTH` ou `M2T_COMPOSER_AUTH_FILE`) chegam apenas ao builder,
nunca ao processo da ferramenta. O comando roda em container sem serviços Magento;
o vendor compartilhado fica somente-leitura, e um vendor ausente do checkout não
é instalado no host. Repositórios `path` e scripts/plugins com entradas locais
mutáveis constroem vendor descartável em **cada** invocação; somente entradas
locked comprovadamente compatíveis usam cache. Sem lock, não há instalação e o
vendor do host é mascarado quando presente. Preparação com falha interrompe antes
da ferramenta. Saída nativa, stdin, código de saída e interrupção são preservados;
etapas de projeto/imagem/cópia/vendor/acesso/Git/processo/limpeza aparecem ao vivo
no stderr, inclusive em pipe/CI, sem imprimir argv ou auth. O processo não registra
histórico `m2t runs` v1. Verifique UID/userns e permissões do volume em Docker rootless.
`m2t gc` remove também caches genéricos de vendor sem uso, mas preserva uma
invocação em curso por lock; volumes descartáveis saem ao terminar `exec`.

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
regras de um projeto específico, inclusive o Rancho, rodarão nesta imagem.

