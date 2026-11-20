# m2t: testes de integração Magento 2 isolados por worktree

O `m2t` roda a suíte de testes de integração de um projeto Magento 2
(`src/dev/tests/integration`) dentro do Docker. Cada git worktree ganha **sua própria
instância**: um runner com PHP 8.4, MariaDB 11.4, OpenSearch 3 e RabbitMQ, numa rede privada.
Assim, vários agentes (ou pessoas) trabalhando em worktrees diferentes podem rodar testes de
integração **ao mesmo tempo**, sem disputar banco de dados, sandbox ou código gerado.

Garantias:

- **A worktree nunca é alterada.** O m2t não cria `vendor/`, `generated/` nem
  `install-config-mysql.php`, e não muda dono nem permissões de arquivos. A worktree é montada
  como somente leitura, e cada execução testa uma cópia atualizada dela.
- **No host só é preciso Docker.** PHP, Composer e ferramentas Magento são dispensáveis.
- **Nenhuma porta é publicada no host.** As instâncias não colidem entre si nem com a stack de
  desenvolvimento do projeto.
- **O `vendor/` é construído uma vez por `composer.lock`** e compartilhado, somente leitura,
  entre todas as worktrees com as mesmas dependências.

Foi criado para o repositório Magento 2 do Rancho das Figueiras, em que a raiz Magento é `src/`.
Funciona com qualquer projeto Magento 2.4.8+ com esse layout.

> A reorganização da documentação está em preparação: consulte o
> [candidato ao README curto](docs/README.quickstart.md) e o
> [inventário das páginas Wiki](docs/documentation-inventory.md). A publicação
> ainda precisa ser verificada; esta referência completa permanece disponível.

## Sumário

- [Requisitos](#requisitos)
- [Instalação](#instalação)
  - [Opção A: pela skill (skills.sh)](#opção-a-pela-skill-skillssh)
  - [Opção B: clonando o repositório](#opção-b-clonando-o-repositório)
  - [Credenciais do Magento](#credenciais-do-magento)
  - [Verificar a instalação](#verificar-a-instalação)
  - [Atualizar e desinstalar](#atualizar-e-desinstalar)
- [Primeiro uso, passo a passo](#primeiro-uso-passo-a-passo)
- [Uso no dia a dia](#uso-no-dia-a-dia)
- [Histórico de execuções](#histórico-de-execuções)
- [Uso com agentes](#uso-com-agentes)
- [Fluxos comuns](#fluxos-comuns)
- [Referência de comandos](#referência-de-comandos)
- [Códigos de saída](#códigos-de-saída)
- [Configuração](#configuração)
- [Imagem do runner e pipeline](#imagem-do-runner-e-pipeline)
- [Recursos e medições](#recursos-e-medições)
- [Solução de problemas](#solução-de-problemas)
- [Como funciona](#como-funciona)
- [Desenvolvimento](#desenvolvimento)
- [Estado do projeto](#estado-do-projeto)

## Requisitos

### Diagnóstico sem alterações

`m2t doctor` funciona também fora de um checkout Magento e verifica CLI, Docker,
Compose, daemon e disponibilidade local da imagem. Dentro de uma worktree Magento,
ou com `m2t --worktree /caminho/para/worktree doctor`, acrescenta contexto e
**presença** de credenciais Composer (ambiente antes do arquivo), sem ler seu
conteúdo ou verificar sua validade. A saída usa `[OK]`, `[WARN]`, `[FAIL]`,
`[UNKNOWN]`, `[N/A]` e um resumo; 0 significa checks essenciais saudáveis,
64 argumentos inválidos, 65 seleção explícita inválida e 78 falha ou evidência
inconclusiva em check essencial. Uma imagem não armazenada localmente é aviso:
use o caminho normal de configuração, não presuma falha de autenticação.

O comando não cria estado, executa testes, instala dependências, faz pull/build
ou limpa recursos. Recursos marcados pelo m2t são apenas observações agregadas:
instâncias ativas/ocupadas, caches reutilizáveis e possíveis sobras de volumes
descartáveis. Uma ausência de container **não prova** volume órfão; labels/locks
ambíguos e falhas de consulta pedem verificação manual antes de qualquer ação.
A recuperação de exec interrompido pertence à issue #36; não use uma observação
do doctor como autorização para apagar recursos. Não há contrato `--json`.

| Requisito | Como verificar |
| --- | --- |
| Linux com Docker Engine | `docker version` (precisa mostrar as seções Client e Server) |
| Docker Compose v2 | `docker compose version` |
| Seu usuário pode usar o Docker sem `sudo` | `docker ps` funciona sem `sudo` |
| `bash`, `flock`, `realpath`, `sha256sum`, GNU coreutils | já vêm em qualquer distribuição Linux comum |
| Python 3 no host para operações com vendor (inclusive uso direto do clone) | `python3 --version`; comandos independentes não precisam dele |
| Credenciais do `repo.magento.com` | um `auth.json` (veja [Credenciais](#credenciais-do-magento)) |
| Acesso ao repositório e ao package `rocker-code/m2t` (privados) | `gh repo view rocker-code/m2t` |
| Memória: cerca de 1,5 GB por instância ociosa, mais o PHP durante a execução | `free -h` |

As entradas necessárias da worktree precisam ser legíveis por outros usuários, porque o build do
vendor usa um usuário fixo sem privilégios. As permissões padrão do git (0644/0755) já atendem.
O m2t **não lê nem copia** os arquivos runtime do host `src/app/etc/env.php`, `src/auth.json`,
`src/.env`, `src/nginx.conf`, `src/dev/tests/integration/etc/install-config-mysql.php`,
`src/dev/tests/api-functional/config/install-config-mysql.php` e o `.env` da raiz: podem ser
protegidos (0600). Os templates versionados (`*.dist`, `*.sample`, `*.template`) continuam sendo
copiados; a configuração dos testes é gerada no sandbox isolado.

O projeto testado precisa ter o layout com `src/composer.json`, `src/composer.lock` e
`src/dev/tests/integration`.

## Instalação

Há duas formas de instalar:

| | Opção A: skill | Opção B: clone |
| --- | --- | --- |
| Para quem | quem só vai **usar** o m2t, inclusive agentes | quem vai **desenvolver** o m2t |
| Instala | o CLI e a skill dos agentes | o repositório inteiro |
| Imagem do runner | baixada do GitHub Packages | construída localmente a partir de `runner/` |

### Opção A: pela skill (skills.sh)

A skill `m2t-integration-tests` traz o CLI completo (`scripts/m2t`, `scripts/lib/`,
`scripts/compose/`) e as instruções que ensinam os agentes a usá-lo.

**1. Garanta acesso ao repositório privado.** O CLI do skills.sh clona via git, então seu git
precisa conseguir ler `rocker-code/m2t`:

```sh
gh auth login             # se ainda não estiver autenticado
gh auth setup-git         # faz o git usar as credenciais do gh
```

**2. Instale a skill.** Rode no projeto onde os agentes trabalham (instalação por projeto), ou
use `-g` para instalar para o seu usuário em todos os projetos:

```sh
npx skills add rocker-code/m2t --skill m2t-integration-tests          # por projeto
npx skills add rocker-code/m2t --skill m2t-integration-tests -g       # global
```

O comando pergunta para quais agentes instalar (Claude Code, Codex, OpenCode e outros). Use
`--agent claude-code` para escolher direto, e `-y` para não perguntar. O `--skill` é necessário
porque o repositório também contém skills internas de desenvolvimento.

**3. Coloque o `m2t` no PATH** (opcional, mas recomendado). Os agentes conseguem chamar o script
pelo caminho da skill, mas para você usar `m2t` no terminal crie um link:

```sh
# Encontre onde a skill foi instalada:
find . ~/.claude ~/.agents ~/.config -path '*m2t-integration-tests/scripts/m2t' 2>/dev/null
# Exemplo para instalação por projeto no Claude Code:
mkdir -p ~/.local/bin
ln -sf "$PWD/.claude/skills/m2t-integration-tests/scripts/m2t" ~/.local/bin/m2t
```

Confira se `~/.local/bin` está no seu `PATH` (`echo $PATH`).

**4. Faça login no GitHub Packages.** A imagem do runner
(`ghcr.io/rocker-code/m2t-runner`) é um package privado. O token precisa do escopo
`read:packages`:

```sh
gh auth refresh -h github.com -s read:packages
gh auth token | docker login ghcr.io -u "$(gh api user -q .login)" --password-stdin
```

O `m2t` baixa a imagem sozinho na primeira execução. Se o login estiver faltando, ele sai com o
código 78 e avisa.

**5. Configure as credenciais do Magento:** veja [Credenciais](#credenciais-do-magento).

### Opção B: clonando o repositório

```sh
git clone https://github.com/rocker-code/m2t.git ~/tools/m2t
echo 'export PATH="$HOME/tools/m2t/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

Nesse modo, `bin/m2t` aponta para o mesmo script da skill, e a **imagem do runner é construída
localmente** a partir de `runner/` na primeira execução. Ela é reconstruída automaticamente
quando os fontes do runner mudam. Para usar a imagem publicada mesmo assim, defina
`M2T_RUNNER_IMAGE` (veja [Imagem do runner](#imagem-do-runner-e-pipeline)).

### Credenciais do Magento

O `vendor/` é instalado com `composer install` a partir do `repo.magento.com`, que exige
credenciais. Configure um arquivo JSON legível exclusivamente em
`$HOME/.composer/auth.json` do usuário que executa o M2T. O pré-requisito é
validado também quando o cache de vendor já existe; o conteúdo só chega ao
builder efêmero quando há build. Não coloque credenciais na worktree nem use
variáveis de override. Operações dependentes de vendor também precisam de
Python 3 no host (inclusive no clone de desenvolvimento); PHP/Composer no host
não são necessários. `--help`, `status`, `doctor`, `exec` sem lock e o `exec -- php -v`
estritamente sem seletores/autoridades não exigem credencial ou Python 3.

Se você ainda não tem um `auth.json`, ele tem este formato, com as chaves de
[commercemarketplace.adobe.com](https://commercemarketplace.adobe.com/customer/accessKeys/):

```json
{
  "http-basic": {
    "repo.magento.com": { "username": "<public key>", "password": "<private key>" }
  }
}
```

O m2t entrega as credenciais **somente** ao container temporário que faz o build do vendor, por
variável de ambiente passada pelo nome (nunca na linha de comando). Elas não ficam em nenhuma
imagem, cache, instância ou log, e as execuções de teste nunca as veem.

### Verificar a instalação

```sh
m2t --help        # lista comandos e códigos de saída
m2t status        # "m2t: no instances" numa máquina nova
```

### Atualizar e desinstalar

| | Opção A (skill) | Opção B (clone) |
| --- | --- | --- |
| Atualizar o CLI | `npx skills update` | `git -C ~/tools/m2t pull` |
| Atualizar a imagem | `docker pull ghcr.io/rocker-code/m2t-runner:main` | automático (build local) |
| Desinstalar o CLI | `npx skills remove m2t-integration-tests` e apague o link do PATH | apague o clone e a linha do PATH |

Antes de desinstalar, remova o que o m2t criou no Docker:

```sh
m2t gc --idle 0s                                                      # instâncias e caches de vendor
docker volume rm $(docker volume ls -q --filter label=m2t.kind) m2t-composer-cache
docker image rm $(docker image ls -q --filter label=m2t.kind=runner)
rm -rf "${XDG_STATE_HOME:-$HOME/.local/state}/m2t"                     # locks e horários de execução
```

## Primeiro uso, passo a passo

Entre em qualquer pasta dentro da worktree e rode um teste focado. Os caminhos são **relativos ao
`src/` da worktree**, não à pasta atual:

```sh
cd ~/worktrees/minha-feature/src/app/code/Rancho/Club
m2t test app/code/Rancho/MenuSampleData/Test/Integration
```

Na primeira execução, o terminal retorna somente o resultado resumido (exemplo ilustrativo):

```text
m2t: run run-20261116T120000Z-1234abcd
M2T: passed | run run-20261116T120000Z-1234abcd | duration 120000ms | tests 2
```

O Composer, os estágios, o progresso por teste e o resumo nativo do PHPUnit ficam no
`output.log` privado da execução, não no retorno. Em falha, o resumo informa etapa,
código de saída e caminho absoluto do log para investigação sob demanda. Consulte
`m2t runs show <id>` e `m2t runs verify <id>` antes de exportar evidências; a exportação
de logs continua opt-in (`m2t runs export <id> <destino> --include-logs`).

O que aconteceu, e quanto custa:

1. **Imagem do runner:** baixada ou construída uma única vez.
2. **Cache de vendor:** `composer install` num container temporário, cerca de 3 minutos. Só
   acontece uma vez por `composer.lock`. Outras worktrees com o mesmo lock reaproveitam o cache.
3. **Instância:** os quatro containers sobem e ficam saudáveis em menos de 1 minuto. Eles
   continuam rodando para as próximas execuções.
4. **Sandbox:** o Magento instala o sandbox de testes, em 1 a 2 minutos.
5. **Testes.**

**A segunda execução** na mesma worktree pula os passos 1 a 3: reaproveita os containers,
atualiza a cópia da worktree (menos de 1 segundo) e vai direto para o sandbox e os testes. No
teste acima, ela levou cerca de 1 min 45 s.

Quando terminar de trabalhar nessa worktree:

```sh
m2t down
```

## Ferramentas PHP genéricas (`m2t exec`)

Cada `exec` registra um recibo local no diretório de estado (`XDG_STATE_HOME/m2t`)
e rótulos Docker para seus volumes **descartáveis**. Em INT/TERM/HUP, tenta
limpar apenas recursos cuja identidade ainda confere; SIGKILL não executa
finalizadores. A próxima execução no mesmo diretório de estado e daemon tenta
recuperar volumes comprovadamente seus, com mais de 30 segundos, sem containers
associados (inclusive parados) nem lock ativo. A varredura é limitada e falhas
ou dúvidas são informadas, sem impedir o início de uma nova execução segura.
Caches compartilhados não participam dessa recuperação. Volumes legados sem
recibo verificado e recursos com identidade divergente são preservados: para
diagnosticá-los, confira os rótulos com `docker volume inspect`, as referências
com `docker ps -a --filter volume=<nome>` e o estado em
`XDG_STATE_HOME/m2t/exec-receipts/` antes de qualquer decisão manual. Nunca
execute `docker volume prune` como parte deste procedimento.

Sem PHP/Composer no host ou serviços Magento, execute um argv literal:

```sh
m2t exec -- php -v
m2t exec -- composer validate
m2t --worktree /caminho/projeto exec --composer-dir packages/tool -- php -v
m2t exec --git -- vendor/bin/grumphp run
```

Somente `m2t exec -- php -v` **sem** `--worktree`, `--composer-dir`,
`--write`, `--git` ou `--require-coverage-driver` usa o preflight independente
de projeto (inclusive fora de uma árvore Composer). Ele usa apenas a imagem
runner, sem cópia de fontes, vendor, mounts de projeto/Git/HOME/socket ou leitura
de credenciais; ainda verifica Docker, cria recibo/lock de invocação e realiza
recuperação limitada de órfãos comprovados. Os logs indicam etapas puladas e
tempo das etapas aplicáveis (imagem, ferramenta e limpeza). Mesmo seletores
explicitamente vazios não autorizam o preflight: `--composer-dir=` dá erro de
uso e `--composer-dir ''`/`--worktree=` seguem a validação normal. Com qualquer
flag acima ou argv diferente (inclusive `php --version`), prevalece o caminho
completo e seus requisitos de Composer, autorização e cobertura. A imagem ainda
pode precisar ser construída no primeiro uso; não há promessa de duração fixa.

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
do arquivo fixo `$HOME/.composer/auth.json` chegam apenas ao builder,
nunca ao processo da ferramenta. O comando roda em container sem serviços Magento;
o vendor compartilhado fica somente-leitura, e um vendor ausente do checkout não
é instalado no host. Repositórios `path` e scripts/plugins com entradas locais
mutáveis constroem vendor descartável em **cada** invocação; somente entradas
locked comprovadamente compatíveis usam cache. Sem lock, não há instalação e o
vendor do host é mascarado quando presente. Preparação com falha interrompe antes
da ferramenta. Argumentos literais, stdin, código de saída e interrupção são preservados;
saída nativa e etapas de projeto/imagem/cópia/vendor/acesso/Git/processo/limpeza ficam
no log privado persistente; o retorno em pipe/CI é limitado ao resultado, sem imprimir
argv ou auth. O processo não registra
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

## Uso no dia a dia

### Testes unitários Magento (sem serviços)

```sh
m2t unit app/code/Rancho/PagBankPayment/Test/Unit/Model/Gateway/Command/PagBankOrderCommandTest.php
m2t unit app/code/Vendor/Module/Test/Unit --filter 'testMethod'
m2t --worktree /caminho/worktree unit --config phpunit.xml.dist \
  --junit /tmp/unit.xml app/code/Vendor/Module/Test/Unit
```

Os caminhos de teste são relativos a `src/`, independentemente do diretório atual; aceitam
glob entre aspas. `--config` é relativo a `src/dev/tests/unit` (padrão
`phpunit.xml.dist`); `--filter` e as demais opções PHPUnit são repassadas como argumentos,
sem avaliação por shell. `-c`/`--configuration`, `--bootstrap` e `--log-junit` não podem
substituir a configuração/recibo privado; use `--config` e `--junit` do m2t.
Configurações/caminhos ausentes ou que escapem de `src/` falham com 64.

O comando resolve a worktree, imagem e cache de vendor existente (chave de
`composer.json` + `composer.lock` + ID da imagem). Imagem, preparação/reuso,
snapshot, PHPUnit, saída nativa e limpeza ficam no
`$XDG_STATE_HOME/m2t/executions/<id>/output.log` privado; o stderr recebe apenas
um resultado limitado com ID e duração ou erro com etapa, código e log disponível.
Falhas do PHPUnit preservam o status original; filtro vazio, somente skips ou ausência
de recibo executável não são sucesso (64). `--junit` exporta o relatório do próprio
run inclusive em falha, se produzido; sem a opção não há escrita de relatório no host.
Não se registra `unit` no histórico `m2t runs` v1 de integração/GraphQL.

Não há Compose, instalação Magento, banco, busca, broker nem cache de código mutável
compartilhado: cada invocação usa um container `m2t-unit-*` com label `m2t.kind=unit`,
`/src` vinculado à worktree somente para leitura, `/app` em volume anônimo gravável e
`/app/src/vendor` sobreposto pelo volume compatível somente para leitura. O snapshot
é atualizado a cada execução, incluindo mudanças ainda não commitadas. A worktree,
seu Git index, dono e permissões não são alterados. A preparação Composer é a única
fase que recebe `COMPOSER_AUTH`; o runner final não recebe variável/arquivo de auth
nem socket Docker. **Limite:** o código executado pode ler o bind `/src` inteiro,
inclusive arquivos locais legíveis ali: isto não é um sandbox geral de segredos.
Arquivos runtime conhecidos (`env.php`, `auth.json`, `.env` etc.) não são copiados
para `/app`, mas proteja a worktree de outros arquivos sensíveis antes de executar
testes não confiáveis. Um checkout estável durante a cópia é necessário para prova
reproduzível. Um teste unitário que requer serviços deve usar o fluxo apropriado.

Na saída normal ou Ctrl-C o container e seu volume anônimo são removidos. Se o
processo host for morto com SIGKILL, use `m2t doctor` somente como diagnóstico:
uma observação de possível container unit órfão não comprova propriedade nem
autoriza remoção. Não há comando público de limpeza verificada para órfãos unit.
Preserve o recurso e escale intervenção excepcional a um operador humano; agentes
não devem inspecionar internals do Docker ou remover manualmente containers,
volumes, recursos ativos ou caches compartilhados.

Cache compartilhado de vendor não é removido pela limpeza unitária. Seu build no
primeiro uso requer as credenciais Composer existentes; falta/falha de build retorna
70, plataforma incompatível 76 e configuração/Docker inválido 78. O comando não
exige PHP ou Composer instalados no host.

```sh
# Um módulo inteiro
m2t test app/code/Rancho/Club/Test/Integration

# Uma classe ou um método específico
m2t test app/code/Rancho/Club/Test/Integration --filter FavoriteFlowTest
m2t test app/code/Rancho/Club/Test/Integration --filter 'FavoriteFlowTest::testAddsFavorite'

# Um arquivo
m2t test app/code/Rancho/Club/Test/Integration/Model/FavoriteFlowTest.php

# Vários módulos com glob (use aspas; a expansão sai em ordem alfabética)
m2t test 'app/code/Rancho/*/Test/Integration'

# Vários caminhos de uma vez
m2t test app/code/Rancho/Club/Test/Integration app/code/Rancho/Artist/Test/Integration

# Qualquer opção do PHPUnit é repassada sem mudança
m2t test app/code/Rancho/Club/Test/Integration --stop-on-failure --group slow

# Relatório JUnit no host (o único arquivo que o m2t escreve, e só onde você pedir)
m2t test --junit /tmp/club.xml app/code/Rancho/Club/Test/Integration

# Outra configuração do PHPUnit (relativa a src/dev/tests/integration)
m2t test --config phpunit.xml.dist app/code/Rancho/Club/Test/Integration

# Rodar numa worktree sem entrar nela
m2t --worktree ~/worktrees/outra-feature test app/code/Rancho/Club/Test/Integration

# Falhar na hora, em vez de esperar, se já houver uma execução nesta worktree
m2t test --no-wait app/code/Rancho/Club/Test/Integration

# Suíte inteira num só processo: o PHP pode precisar de mais memória que os 4G padrão
M2T_PHP_MEMORY_LIMIT=6G m2t test 'app/code/Rancho/*/Test/Integration'
```

Dicas:

- **Prefira execuções focadas.** Toda execução reinstala o sandbox (`TESTS_CLEANUP=enabled` na
  configuração do Rancho), o que custa 1 a 2 minutos antes do primeiro teste.
- **Edite e rode de novo.** Cada execução testa uma cópia nova da worktree, então arquivos
  editados, criados e apagados sempre entram.
- **Ctrl-C** interrompe também a execução dentro do container. A próxima começa limpa.
- **O código de saída** é o do PHPUnit (0, 1 ou 2), ou um dos códigos próprios do m2t (64 a 78)
  quando os testes nem chegaram a rodar.

### Lotes de integração / integration batches

`m2t test --manifest <json> [--resume <batch-id>]` executa uma seleção explícita
do projeto em grupos ordenados, com partição exata e evidência privada durável.
Consulte [manifesto, resultados, retomada e retenção](skills/m2t-integration-tests/batches.md).
Um subconjunto verde não comprova a suíte completa. / Runs a project-owned explicit
selection in ordered groups with an exact partition and durable private evidence;
see the bilingual contract above. A green subset does not prove the full suite.

## SQL no sandbox existente

```sh
m2t db:sql 'SELECT COUNT(*) FROM catalog_product_entity'
m2t --worktree /caminho/do/worktree db:sql -- 'SELECT 1'
m2t db:sql < consulta.sql
m2t --worktree /caminho/do/worktree db:sql --scope graphql --sandbox-id job-1 'SELECT 1'
```

`db:sql` seleciona a instância de **integração** do worktree por padrão
(`magento_integration_tests`); `--scope graphql` seleciona a instância funcional
separada (`magento_functional_tests`), com `--sandbox-id` opcional (ausente =
instância funcional padrão). Não escolhe a última instância usada. Exige banco
já existente e saudável, conta `magento` restrita ao banco escolhido e, no
caso funcional, instalação READY com baseline válido. Não inicia serviços,
prepara vendor, restaura nem cria banco. Obtém o lock exclusivo usual;
`--no-wait` retorna 73 quando ocupado. Um argumento SQL literal ou stdin
não interativo, nunca ambos; use stdin para evitar SQL sensível no histórico
do shell ou nos argumentos do processo.
O XML do cliente inclui o SQL na propriedade `statement` do result set:
stdin evita histórico/argv, **não** impede que um SELECT sensível apareça
no stdout solicitado. Proteja/redirecione também a saída nesses casos.

Os result sets são emitidos em **stdout** como XML do cliente MariaDB (`<resultset>`,
`<row>`, `<field name="...">`), em ordem: `xsi:nil="true"` distingue SQL NULL
do texto `NULL`; XML escapa caracteres especiais e preserva UTF-8. Stderr
contém somente resumo operacional gerado pelo M2T, sem SQL/credenciais nem
log de SQL persistente. Erro no cliente devolve seu status real, mas suprime
o diagnóstico bruto porque ele pode ecoar o SQL. Um script com DML/DDL que
falha depois de alterar dados **pode deixar efeitos parciais**; não há rollback
global. Integração segue o ciclo normal de testes/reset (que pode descartar
alterações manuais); no funcional, qualquer tentativa marca DIRTY antes do
envio, inclusive SELECT, e o próximo fluxo `m2t graphql` verifica/recupera
o baseline instalado. Não execute consultas em sandboxes valiosos como
alternativa a uma fixture descartável.

## Histórico de execuções

`test` e `graphql` anunciam `m2t: run <id>` no stderr antes da preparação.
O retorno operacional é limitado: detalhes de preparação, PHPUnit e progresso
por teste ficam somente no log privado. Em falha, o resumo informa fase,
código e caminho absoluto do log quando disponível. Não existe modo verboso.
`unit` e `exec` mantêm logs e recibos privados separados em
`$XDG_STATE_HOME/m2t/executions/<id>/`, fora de `m2t runs`; não são registros
`m2t.run` e não aparecem em `runs show`/`runs export`. Consulte esses logs
sob demanda em caso de erro, não automaticamente após cada sucesso.
**Contrato para consumidores (#39 e repositórios dependentes):** não analise
stdout/stderr operacional como progresso ou resultado de testes. Use o resumo
`M2T:`, `m2t runs show <id> --json` para dados estruturados, `runs verify` para
integridade e exporte logs somente com `--include-logs` quando necessário.
Resultados explicitamente solicitados como dados (`db:sql`) não são logs
operacionais e mantêm seu contrato próprio.
O registro sempre ativo fica em `$XDG_STATE_HOME/m2t/runs/<id>` (padrão:
`~/.local/state/m2t/runs`), fora dos volumes e da worktree. Inclui saída combinada
(`output.log`), timings e o JUnit que puder ser atribuído àquela execução, mesmo
sem `--junit`/`--timings`. Essas opções continuam exportando para seus destinos.
Diretórios são privados (`0700`), arquivos de evidência `0600`. Falhas de gravação
ou finalização não transformam um comando com falha em sucesso nem permitem
declarar uma execução sem log completo como validada.

```sh
m2t test --tag issue=12 --tag workflow_run=wf-example app/code/Vendor/Module/Test/Integration
m2t runs --json --tag issue=12
m2t runs show run-20261107T040000Z-1234abcd --json
m2t runs fingerprint --json
m2t runs fingerprint --run run-20261107T040000Z-1234abcd
m2t runs export run-20261107T040000Z-1234abcd /caminho/novo-bundle
m2t runs verify /caminho/novo-bundle
m2t gc --runs-older-than 30d
```

Tags repetíveis aceitam somente `workflow_run`, `issue`, `stage`, sem duplicatas,
com identificadores de até 256 caracteres seguros; nunca passe segredos nas tags.
O JSON `m2t.run` versão inteira `1` distingue `preparing`, `running`, `detached`,
`passed`, `failed`, `interrupted`, `incomplete`. Campos novos podem ser acrescentados;
consumidores devem ignorá-los. Mudança de estado/tipo/significado exige nova versão.
A consulta informa origem e horário UTC da verificação. `running`/`detached` indicam
uma invocação runner verificada, não necessariamente um PHPUnit ainda em execução.
Lock com PID/start identity confirma o CLI; após sua perda, só uma sessão runner
com run ID/SID/start ticks correspondentes confirma `detached`. Lock órfão ou Docker
indisponível deixam `incomplete`, não terminal, com resultado desconhecido e nova
verificação possível. Só saída observada pelo CLI finaliza: 0 passa, 130 interrompe,
demais códigos falham. JUnit passando não transforma falha posterior de restore em
sucesso; quarentena DIRTY e precedência do erro anterior continuam válidas.

A identidade usa Git sem atualizar o index, inclui alterações staged/unstaged,
remoções, symlinks e untracked não ignorados, e compara antes/depois do snapshot
e depois da execução. Usa o catálogo runtime de `m2t-snapshot-lib.sh`: não lê os
arquivos runtime excluídos, mas templates, `.dist`, `config.php` e dump continuam
inputs. Arquivo ignorado que seria copiado torna a identidade `unavailable`, sem
registrar seu nome/conteúdo. Mudança concorrente observada torna-a `ambiguous`.
Não há promessa de detectar alteração A→B→A entre capturas: prova definitiva exige
checkout estável. Só um destino de relatório novo e exato é excluído das capturas;
destinos preexistentes continuam inputs. `fingerprint --run` reproduz esse escopo
e o tipo registrado (integração/GraphQL); sem `--run`, usa o escopo de integração.

Metadados não copiam credenciais Composer, caminhos de auth, valores arbitrários de
ambiente ou argumentos PHPUnit sensíveis; seletores não seguros são `[redacted]`.
**Logs e JUnit não são redigidos** e podem conter segredos/dados pessoais. O export
padrão omite ambos, remove caminhos absolutos locais dos metadados e usa nomes de
artefatos relativos. `--include-logs` e `--include-reports` são opt-ins com aviso;
revise todo bundle antes de compartilhar, inclusive metadados. Destino deve ser
novo/vazio e sem symlinks. `SHA256SUMS` cobre o JSON exportado e cada artefato incluso;
`verify` retorna 1 para alteração/ausência, e não certifica execução ainda ativa.
Checksums provam consistência dos bytes, **não autenticidade nem suficiência** de testes.

`down`, `reset` e `gc` normal preservam o histórico. Não há retenção automática.
`gc --runs-older-than` é a limpeza explícita: só registros terminais antigos e
desbloqueados, nunca `detached`/`incomplete` ou um CLI ativo; não remove instâncias.

## Uso com agentes

Com a skill instalada (opção A), o agente sabe:

- quando usar o m2t em vez de `bin/test/integration` ou de uma stack compartilhada;
- como rodar testes focados e interpretar cada código de saída. Em especial, os códigos 64 a 78
  significam que os testes **não rodaram**, e nunca devem ser reportados como sucesso ou falha;
- quando usar `m2t reset` (depois de interrupções ou de um sandbox quebrado);
- as regras: não criar `install-config-mysql.php` nem `vendor/` na worktree, não alterar o lock
  ou os testes para contornar o ambiente, e nunca manipular credenciais ou tokens.

Basta pedir naturalmente, por exemplo: *"rode os testes de integração do módulo Club"* ou
*"rode o FavoriteFlowTest"*. Vários agentes, cada um na sua worktree, podem fazer isso ao mesmo
tempo.

## Fluxos comuns

**Várias worktrees em paralelo.** Cada worktree tem sua instância, então basta rodar. Duas
execuções na **mesma** worktree são serializadas: a segunda mostra
`waiting for instance ...` e espera a primeira terminar.

**Depois de uma execução interrompida ou de erros estranhos de sandbox:**

```sh
m2t reset      # descarta banco, sandbox, código gerado e módulos de teste desta instância
m2t test ...   # a próxima execução reinstala tudo do zero
```

**Ao apagar uma worktree:** rode `m2t down` antes. Se esquecer, o `m2t gc` remove depois as
instâncias cujas worktrees não existem mais.

**Limpeza periódica** (cada instância ociosa ocupa cerca de 1,5 GB de RAM):

```sh
m2t status             # o que existe: running, stopped, busy, orphaned
m2t gc --idle 12h      # remove órfãs e instâncias sem execução há 12 horas,
                       # e caches de vendor que nenhuma instância usa
```

O `gc` nunca remove uma instância ou um cache em uso (`busy`).

**Ver o que está acontecendo dentro de uma instância:**

```sh
m2t status                                                 # nome da instância
docker compose -p <instância> ps
docker compose -p <instância> logs db                      # ou search, amqp, runner
docker exec -it <instância>-runner-1 bash                  # cópia da worktree em /app
```

## Referência de comandos

```text
m2t [--worktree <caminho>] <comando> [opções]
```

| Comando | O que faz |
| --- | --- |
| `test [--no-wait] [--config <arquivo>] [--junit <caminho>] [--timings <caminho>] <caminho>... [opções do phpunit]` | Roda o PHPUnit em `src/dev/tests/integration`. Os caminhos são relativos a `src/` e aceitam glob. Argumentos que começam com `-` (e os valores de opções como `--filter`) vão para o PHPUnit sem mudança. Usa `--config`; senão `phpunit-rancho.xml.dist`; senão `phpunit.xml.dist`. Retorna resumo limitado; detalhes ficam no log privado. |
| `down [--no-wait]` | Remove a instância desta worktree: containers, rede e volumes. O cache de vendor compartilhado fica. |
| `reset [--no-wait]` | Descarta o banco de integração, o sandbox, o código gerado e os módulos de teste. A próxima execução instala do zero. |
| `status` | Lista todas as instâncias: estado (`running`, `stopped`, `busy`), última execução, chave do vendor, worktree e `orphaned` quando a worktree sumiu. |
| `gc [--idle <duração>]` | Remove instâncias órfãs; com `--idle` (`30m`, `12h`, `2d`), também as sem execução no período. Depois remove caches de vendor sem uso e informa o espaço liberado. |
| `help`, `--help` | Ajuda, com a tabela de códigos de saída. |

| Opção | Comandos | Efeito |
| --- | --- | --- |
| `--worktree <caminho>` | todos (opção global, antes do comando) | Usa a worktree que contém `<caminho>` em vez da pasta atual. |
| `--no-wait` | `test`, `down`, `reset` | Sai com 73 se a instância estiver ocupada, em vez de esperar. |
| `--config <arquivo>` | `test` | Configuração do PHPUnit, relativa a `src/dev/tests/integration`. |
| `--junit <caminho>` | `test` | Grava um relatório JUnit XML nesse caminho do host (pode ser dentro ou fora da worktree). |

A worktree é a pasta ancestral mais próxima que contém `src/composer.json` e
`src/dev/tests/integration`.

## Códigos de saída

| Código | Significado | O que fazer |
| --- | --- | --- |
| 0 | testes passaram (PHPUnit) | nada |
| 1 | testes falharam (PHPUnit) | ler a falha e corrigir |
| 2 | erro ou exceção do PHPUnit | ler a saída; geralmente é erro no teste ou no bootstrap |
| 64 | argumentos inválidos (inclusive caminho que não existe) | conferir se os caminhos são relativos a `src/` |
| 65 | não é uma worktree Magento | entrar na worktree ou usar `--worktree` |
| 69 | serviço não ficou saudável (ou Docker caiu durante readiness) | ler estado, healthcheck, logs redigidos, causa e ações tentadas; a recuperação conhecida do cookie AMQP já foi tentada uma vez |
| 70 | falha no build do vendor (inclusive falta de credenciais) | configurar credenciais ou inspecionar o log privado indicado, se disponível |
| 73 | instância ocupada (`--no-wait`) | esperar ou rodar sem `--no-wait` |
| 76 | o lock exige PHP ou extensão que o runner não tem | atualizar `runner/Dockerfile` |
| 78 | erro de configuração: Docker ou Compose ausente, daemon inacessível, imagem não baixa, variável inválida | ver a mensagem |
| 130 | interrompido (Ctrl-C) | nada; a próxima execução começa limpa |

## Configuração

As variáveis de ambiente abaixo são opcionais. Credenciais são lidas somente de
`$HOME/.composer/auth.json` antes de toda operação dependente de vendor, mesmo com cache.

| Variável | Padrão | Para quê |
| --- | --- | --- |
| `M2T_RUNNER_IMAGE` | skill: `ghcr.io/rocker-code/m2t-runner:main`; clone: build local | Imagem do runner a usar. |
| `M2T_OPCACHE_CLI` | `1` | OPcache CLI ativo por padrão; `0` desabilita para diagnóstico ou comparação. |
| `M2T_PHP_MEMORY_LIMIT` | `4G` | `memory_limit` do PHPUnit na execução (`-1` = ilimitado, como no CI). |
| `M2T_STARTUP_TIMEOUT` | `180` | Segundos de espera até os serviços ficarem saudáveis. |
| `M2T_DB_IMAGE` | `mariadb:11.4` | Imagem do banco. |
| `M2T_SEARCH_IMAGE` | `opensearchproject/opensearch:3` | Imagem do motor de busca. |
| `M2T_AMQP_IMAGE` | `rabbitmq:3.13-alpine` | Imagem do broker de mensagens. |
| `M2T_DB_TMPFS_SIZE` | `2g` | Tamanho do tmpfs com os dados do MariaDB. |
| `M2T_SEARCH_HEAP` | `512m` | Heap da JVM do OpenSearch. |
| `XDG_STATE_HOME` | `~/.local/state` | O estado do m2t (locks, horários) fica em `$XDG_STATE_HOME/m2t`. |

Mudanças de imagem e de tamanho dos serviços valem quando a instância é recriada (depois de
`m2t down`).

## Imagem do runner e pipeline

O workflow `runner-image` do GitHub Actions roda em todo push e pull request:

1. ShellCheck em todos os scripts;
2. suítes bats do runner e do CLI;
3. smoke test da imagem: PHP 8.4, extensões, ferramentas, usuário sem privilégios, limite de
   memória;
4. confere que o template das instâncias não publica portas.

Em pushes na `main` e em tags `v*`, ele também **publica a imagem no GitHub Packages** do
repositório:

| Tag | Origem |
| --- | --- |
| `ghcr.io/rocker-code/m2t-runner:main` | último commit da `main` |
| `ghcr.io/rocker-code/m2t-runner:<versão>` e `:<maior>.<menor>` | tag `v<versão>` (ex.: `v1.2.0` gera `1.2.0` e `1.2`) |
| `ghcr.io/rocker-code/m2t-runner:sha-<sha curto>` | cada commit publicado |

Para fixar uma versão (recomendado em equipe, para todos compartilharem o mesmo cache de
vendor):

```sh
export M2T_RUNNER_IMAGE=ghcr.io/rocker-code/m2t-runner:1.0
```

A chave do cache de vendor inclui o ID da imagem, então **cada imagem nova significa um novo
build de vendor** (uma vez por lock). Tags móveis como `:main` não são atualizadas sozinhas:
rode `docker pull` quando quiser a versão nova.

Para publicar uma versão: `git tag v1.0.0 && git push origin v1.0.0`.

## Benchmark na pipeline

O workflow **M2T benchmark** (`.github/workflows/benchmark.yml`) roda manualmente em
**Actions → M2T benchmark → Run workflow**. Nesta etapa ele registra tempos; não reprova por
lentidão. O orçamento de desempenho será tratado na [issue #1](https://github.com/rocker-code/m2t/issues/1).

Configure no repositório M2T os secrets:

- `M2T_BENCHMARK_TOKEN`: token com leitura de conteúdo no repositório privado do Rancho,
  usado somente no checkout da aplicação de teste, sem persistir credenciais.
- `COMPOSER_AUTH` (secret do GitHub): o workflow escreve um arquivo privado em `$HOME/.composer/auth.json` antes dos testes e o remove no final; o CLI não lê a variável.

O Rancho é usado apenas como aplicação de teste. Sua pipeline não é alterada. Escolha a ref
em `fixture_ref`; os SHAs do M2T e da aplicação são registrados para reproduzir a medição.
Para comparar mudanças, use o mesmo SHA da aplicação e considere a variação do runner hospedado.

### OPcache no CLI

O workflow oferece a opção `opcache_cli`: **`0`** para referência e **`1`** para o experimento
(padrão). A imagem e o uso local também têm OPcache ativo por padrão. Para desligar:

```sh
M2T_OPCACHE_CLI=0 m2t test app/code/Rancho/Club/Test/Integration
```

O OPcache usa 256 MB, preserva comentários e mantém a validação de timestamps com
`revalidate_freq=0`. Arquivos recém-modificados recebem a proteção padrão de 2 segundos.
Os arquivos mutáveis `/**/etc/env.php` e `/**/etc/config.php`, inclusive no sandbox, são excluídos
do OPcache: o instalador os regrava durante a instalação e precisa ler a configuração atual.
JIT permanece desligado. Nenhum cache de bytecode em arquivo é compartilhado entre processos:
não se presume que o OPcache de um comando CLI sobreviva até o próximo. Alterar o modo pode
recriar somente o container runner via Compose; não muda a política de cleanup do Magento.

O benchmark verifica o modo **no próprio processo do PHPUnit**, após o bootstrap, e falha se
o modo real não corresponder ao solicitado. Isso valida o experimento, sem impor tempo máximo.
O resumo mostra o modo usado e os metadados registram os parâmetros efetivos do PHP.

Para comparar com a [referência inicial](https://github.com/rocker-code/m2t/actions/runs/40447989793),
use `fixture_ref = dd557d509e3059b342bc74ec3ef4d8c69f638d5d` e `opcache_cli = 1`.
A referência sem OPcache teve bootstrap de 29,912 s / 31,728 s e PHPUnit de 32,486 s / 34,061 s
(primeira / repetição). O custo total inicial inclui build/vendor e não isola o efeito do OPcache.
Para uma comparação controlada, rode também `opcache_cli = 0` na mesma versão nova do M2T e
mesmo SHA da aplicação; compare principalmente bootstrap e PHPUnit, com mais amostras se necessário.
Esses números vêm do cenário fixo de dois testes, não da suíte de negócio completa.

O cenário versionado em `tests/benchmark/EnvironmentTest.php` contém **dois testes de leitura**:
consulta aos módulos instalados no banco e resolução da configuração da aplicação. É uma
baseline de inicialização e infraestrutura, não um benchmark da suíte completa de negócio.

São feitas duas execuções na mesma instância:

1. **Primeira:** build da imagem, cache de vendor, serviços, snapshot e PHPUnit.
2. **Repetição:** mesmos containers e vendor, com novo snapshot. O `TESTS_CLEANUP` da aplicação
   é preservado: no Rancho, `enabled` ainda implica reinstalação do sandbox.

O resumo do GitHub compara o tempo total do comando e cada fase. Um wrapper usado apenas
no benchmark mede o bootstrap original do PHPUnit, incluindo limpeza, instalação quando
necessária e inicialização. Não é uma medição isolada da instalação. A soma dos tempos dos
casos vem do JUnit. Bootstrap e casos são partes do PHPUnit total e não devem ser somados a ele.

Os artefatos (30 dias) incluem TSV por fase, JUnit, logs, JSON das execuções, metadados e o resumo.
Metadados incluem imagem do runner, PHP/OPcache, configuração tmpfs do banco, CPU, RAM e
fotografias de consumo dos containers após cada execução; estas **não representam pico de memória**.
O job falha se a execução falhar, houver testes pulados/faltantes ou relatórios obrigatórios
estiverem ausentes. O timeout operacional do job não é um orçamento de desempenho do cenário.

Também é possível registrar fases localmente, sem Python no host:

```sh
m2t test --timings /tmp/m2t-phases.tsv --junit /tmp/m2t-tests.xml app/code/Rancho/Club/Test/Integration
```

O relógio shell é **civil, não monotônico**. Host e runner leem nanossegundos
completos (`date %N`) e truncam explicitamente para milissegundos, preservando
zeros fracionários (inclusive com uutils 0.12). Uma mudança real para trás mantém
o sinal negativo no TSV; leitura indisponível/malformada gera `invalid` e warning
genérico, sem expor a saída bruta. Ambos são rejeitados pelo benchmark, nunca
corrigidos para zero. O progresso mostra `duration unavailable` sem mudar o
resultado funcional. Saltos positivos de relógio continuam possíveis; a correção
não certifica medições antigas nem cria uma baseline ou limite de desempenho.

UTC mantém `.mmmZ` e os schemas run/batch v1. Falha de relógio na telemetria de
um run apenas avisa e não publica valores fabricados; o status do comando segue
autoritativo. Queries falham com 1 quando não podem obter a observação exigida.
Um batch exige evidência: falha inicial não inicia filhos; falha de finalização
não publica nova conclusão passada e retorna 69 se não houver erro anterior,
preservando erro de filho e interrupção aplicável. Evidência anterior permanece
retida, não é promovida a uma conclusão nova verificada.

`--timings` grava TSV (`phase`, `seconds`, `exit_code`) com as fases concluídas. Em falhas de
preparação, o arquivo pode ser parcial. `runner_wall` engloba as fases internas do runner;
estas linhas se sobrepõem e não devem ser somadas. A opção não altera cleanup, isolamento,
argumentos de testes ou código de saída do PHPUnit. Fora do cenário de benchmark não há wrapper
de bootstrap: o TSV local mostra o tempo total do PHPUnit, sem separar sua inicialização.

## Recursos e medições

Valores observados no repositório do Rancho (Magento 2.4.8-p4), numa máquina Linux com 4 núcleos
e 16 GB:

| Item | Observado |
| --- | --- |
| Instância ociosa | cerca de 1,4 a 1,6 GB (OpenSearch 1,0 GB, MariaDB 0,3 a 0,4 GB, RabbitMQ 0,12 a 0,14 GB, runner 10 a 30 MB) |
| PHP numa execução focada | 0,2 a 0,5 GB |
| PHP na suíte inteira num só processo | cerca de 2,1 GB (por isso o limite padrão é 4G) |
| Subida da instância (imagens já baixadas) | cerca de 55 s |
| Build do vendor (com cache de download) | cerca de 3 min; 655 MB em disco |
| Primeira execução numa worktree nova | 5 a 7 min (imagem, vendor, instância, sandbox, testes) |
| Segunda execução focada (2 testes) | cerca de 1 min 45 s (mesmos containers, sem build nem subida) |
| Atualização da cópia da worktree | cerca de 2 s na primeira vez, menos de 1 s depois |

Duas suítes inteiras **simultâneas** numa máquina de 16 GB chegam perto do limite de memória.
Para economizar: `M2T_SEARCH_HEAP=384m`, menos instâncias ociosas (`m2t gc --idle`), ou rodar a
suíte por partes.

## Solução de problemas

| Sintoma | Causa e solução |
| --- | --- |
| `not inside a Magento worktree` (65) | Rode dentro da worktree ou use `--worktree`. Ela precisa ter `src/composer.json` e `src/dev/tests/integration`. |
| `Composer credentials` (70) | Configure `$HOME/.composer/auth.json` como arquivo JSON legível e instale Python 3 no host. Não há fallback de ambiente/projeto. |
| `vendor cache build failed` (70) | Consulte o log privado indicado (preflight ou Composer), corrija a causa e rode de novo. Builds falhos ou interrompidos nunca são usados. |
| `cannot pull runner image ... docker login ghcr.io` (78) | Faça o login do passo 4 da [opção A](#opção-a-pela-skill-skillssh), ou confira se a tag existe. |
| `services phase failed` (69) | A saída indica estado/healthcheck, últimos logs (redigidos), causa, recuperação tentada e duração. Se só o AMQP falhar com `Error when reading /var/lib/rabbitmq/.erlang.cookie: eacces`, o m2t reinicia **somente** o AMQP da instância, uma única vez, e prova readiness novamente. Falha persistente, DB/OpenSearch ou perda do Docker não recebem retry. Consulte `docker compose -p <instância> -f skills/m2t-integration-tests/scripts/compose/instance.yaml logs <serviço>` (para GraphQL, use `graphql.yaml`); verifique memória do host e `M2T_STARTUP_TIMEOUT`. Não repita cegamente. Se a instalação/sandbox estiver inválida depois de corrigir a causa, use `m2t reset` (GraphQL: `m2t reset --scope graphql --sandbox-id <id>`); `m2t down` (GraphQL: `m2t down --scope graphql --sandbox-id <id>`) descarta a instância inteira somente quando necessário. |
| `snapshot/preparation/phpunit/runner phase failed (status N)` | O teste conserva o código N original: snapshot não exporta relatórios antigos; preparation precede o PHPUnit; runner significa que a imagem não forneceu marcador da fase. |
| `Allowed memory size of ... exhausted` | Aumente `M2T_PHP_MEMORY_LIMIT` (`6G` ou `-1`) ou rode menos módulos por vez. |
| `platform mismatch` (76) | O lock exige um PHP ou extensão que o runner não tem. Atualize `runner/Dockerfile`. |
| `waiting for instance ...` | Outra execução na mesma worktree está em andamento. Espere, ou use `--no-wait`; `m2t status` mostra o que está ocupado. |
| Sandbox quebrado ou meio instalado | `m2t reset` e rode de novo. Se o container do banco reiniciou (perdendo o tmpfs), o m2t percebe sozinho e limpa o sandbox antigo. |
| `cannot read the worktree` | Os arquivos da worktree precisam ser legíveis por outros usuários. |
| `cannot read required input src/<caminho>` (70 no vendor, 78 no snapshot) | A fase indicada não pode ler uma entrada necessária. Torne esse arquivo ou diretório legível para o runner, sem alterar os arquivos runtime protegidos listados em [Requisitos](#requisitos). O build falho não grava marker de cache. |
| `docker: permission denied` | Seu usuário precisa estar no grupo `docker` (`sudo usermod -aG docker $USER` e um novo login). |

## Como funciona

```text
/src                                 worktree, bind somente leitura (só é lida)
/app                                 <instância>_app: cópia de /src, atualizada a cada execução
/app/src/vendor                      m2t-vendor-<chave>, somente leitura, compartilhado
/app/src/generated                   <instância>_generated
/app/src/app/code/Magento            <instância>_testmodules
/app/src/dev/tests/integration/tmp   <instância>_sandbox
/app/src/var                         <instância>_var
/m2t/etc, /m2t/out                   tmpfs: configuração de instalação, relatório JUnit
```

- **Instância:** projeto Compose `m2t-<slug>-<hash8>`, em que o slug vem do nome da pasta da
  worktree e o hash do caminho canônico. Todos os recursos carregam os labels `m2t.instance` e
  `m2t.worktree`, e o runner também `m2t.vendor-key`. O template está em
  `skills/m2t-integration-tests/scripts/compose/instance.yaml`.
- **Runner:** `runner/Dockerfile` (PHP 8.4 CLI com as extensões do CI do Rancho, Composer 2,
  cliente MariaDB e rsync), rodando como o usuário `m2t` (UID 10001).
- **Cópia da worktree:** antes de cada execução, `rsync -a --delete` de `/src` para `/app`,
  excluindo os caminhos que são volumes e os arquivos runtime listados em Requisitos; cópias
  antigas desses arquivos no volume da instância são removidas nos dois escopos.
- **Vendor:** a chave são os 16 primeiros dígitos hex de
  `sha256(sha256(composer.json) + sha256(composer.lock) + ID da imagem)`. O build copia `src/`
  para uma pasta descartável, roda `composer install` lá e guarda só o `vendor/` no volume. O
  marcador `.m2t-complete` é escrito por último, e um lock por chave garante um build por vez.
- **Configuração de instalação:** gerada em `/m2t/etc` a partir do
  `install-config-mysql.php.dist` da worktree, trocando só as conexões de banco, busca e AMQP. O
  PHPUnit roda com `-d auto_prepend_file=/m2t/etc/prepend.php`, que define
  `TESTS_INSTALL_CONFIG_FILE` antes de o XML ser lido.
- **Locks:** `flock` em `$XDG_STATE_HOME/m2t/locks`, liberados pelo kernel se o processo morrer.

As decisões de projeto e os experimentos que as embasaram estão em
`openspec/changes/integration-test-runner-per-worktree/design.md`.

## Desenvolvimento

```text
bin/m2t                                 link para a skill (o CLI de verdade)
skills/m2t-integration-tests/
  SKILL.md                              instruções para os agentes
  scripts/m2t, scripts/lib/             CLI do host
  scripts/compose/instance.yaml         template de uma instância
runner/                                 imagem do runner e scripts internos (/m2t/bin)
tests/                                  bats (runner e CLI), smoke test, testes ao vivo
.github/workflows/runner-image.yml      pipeline de testes e publicação
openspec/                               especificação e design
```

```sh
tests/run.sh                    # suítes bats dentro de uma imagem de testes; só precisa de Docker
tests/run.sh tests/cli/lock.bats
tests/image-smoke.sh            # smoke test da imagem do runner
tests/live/graphql-amqp.sh <imagem-candidata>         # AMQP GraphQL + integração: boot, reparo, isolamento
tests/live/graphql-adapter.sh <imagem-candidata> <Rancho-pinned>  # template seguro
tests/live/graphql-inputs.sh <imagem-candidata> <Rancho-pinned>   # classificação
tests/live/graphql-state.sh <imagem-candidata>         # marcador de baseline
tests/live/graphql-sync.sh <imagem-candidata>          # exclusões runtime, cópias antigas, entradas ilegíveis e módulos transitórios
tests/live/vendor-build.sh <worktree A> <worktree B>          # builds concorrentes e interrompidos
tests/live/no-credentials.sh ~/.composer/auth.json [log...]   # nenhuma credencial vazada
```

Mudou algo em `runner/`? No modo clone, a próxima execução constrói a imagem nova sozinha. Para
publicar, faça merge na `main` ou crie uma tag `v*`.

## Estado do projeto

As funcionalidades estão implementadas e testadas: 63 testes bats, mais verificações ao vivo de
isolamento, cache de vendor, credenciais, reset, gc, JUnit, interrupção e configuração.

Ainda está pendente a verificação ponta a ponta formal (tarefas 9.1 a 9.3 do OpenSpec): duas
suítes inteiras simultâneas até o fim, comparação da worktree antes e depois, e medições
sistemáticas. Numa tentativa, as duas suítes simultâneas chegaram a 85% sem interferência entre
si, mas foram interrompidas por falta de memória na máquina de desenvolvimento.

# GraphQL functional sandbox (experimental, issue #9)

`m2t graphql` is separate from `m2t test`: it has a separate Compose project,
tmpfs database, Valkey, search, HTTP process and mutable snapshot. The source
checkout is bind-mounted read-only; PHP and Composer run in the image. The
first supported adapter is explicit (`--adapter rancho`); other projects must
provide a reviewed adapter rather than reuse Rancho's database or credentials.

```bash
docker build -f /path/to/m2t/runner/Dockerfile -t m2t-runner:issue9 /path/to/m2t
export M2T_RUNNER_IMAGE=m2t-runner:issue9 # before publication, build from this checkout's runner/Dockerfile
export M2T_SANDBOX_ID="${GITHUB_RUN_ID:-local}-${GITHUB_JOB:-graphql}-${GITHUB_RUN_ATTEMPT:-1}"
bin/m2t --worktree /path/to/pinned-rancho graphql --adapter rancho \
  --sandbox-id "$M2T_SANDBOX_ID" \
  --junit /tmp/graphql.xml --timings /tmp/graphql.tsv \
  app/code/Rancho/Club/Test/ApiFunctional/GraphQl/PointsExclusiveAddToCartTest.php
bin/m2t --worktree /path/to/pinned-rancho reset --scope graphql --sandbox-id "$M2T_SANDBOX_ID"
bin/m2t --worktree /path/to/pinned-rancho down --scope graphql --sandbox-id "$M2T_SANDBOX_ID"
```

Use the **same** token for the command and its cleanup; use distinct run/job/attempt
tokens on persistent runners even when the checkout path is identical. Omit
`--sandbox-id` for one local sandbox per worktree. `reset` without `--scope`
still resets integration only. `status` includes labeled functional resources;
`gc` skips locked instances. The functional HTTP server has an internal
`magento.test:8080` DNS alias on an internal-only Docker network and publishes
no host port or outbound route to external services. No `/etc/hosts`
edit, host PHP or Composer is required. Docker Engine and Compose v2 are required.

The Rancho adapter accepts only the committed test dump, env template,
API-functional install-config `.dist` and `phpunit-rancho-graphql.xml.dist`.
It renders a fixed test-only crypt key and service addresses inside the
snapshot, never copying the checkout's `env.php` or generated install config.
Its key matches Rancho's CI test dump; never use it for real credentials. A
versioned installation fingerprint includes image, vendor, dump, template,
module registration, DI, schema, patches and config; source-only edits resync
and restart HTTP without reinstalling. A lost DB or partial marker triggers
rebuild; an interrupted or dirty test restores the installed baseline. HTTP
mutations are not necessarily undone by PHPUnit fixture transactions or
`TESTS_CLEANUP=enabled`. The baseline check covers the full database and a
bounded digest of the functional search indexes (documents, mappings and
settings); cache and sessions are flushed. On mismatch restoration and
reindexing are measured costs, not free reuse. Oversized indexes fail closed
rather than silently claiming hygiene. If recovery fails, reset the selected
functional sandbox.

Start with a focused test, then broaden. Separate vendor/service, snapshot,
Magento preparation, readiness and PHPUnit failures; a failing test preserves
PHPUnit's status, while zero tests fail explicitly. `--junit` and `--timings`
export reports to existing host directories even on failure where produced.
Both commands retain selection and stage start/result lines with elapsed seconds
in the private host log, including in non-TTY CI runs. For PHPUnit 10+, available
per-test start/outcome lines (without assertion values) also remain in that log.
For example, these log lines were captured from a cold, non-TTY Rancho GraphQL run
(elapsed times vary by machine):

```text
m2t: GraphQL tests (adapter rancho, config phpunit-rancho-graphql.xml.dist) | selection: app/code/Rancho/Club/Test/ApiFunctional/GraphQl/PointsExclusiveAddToCartTest.php
m2t: services: started
m2t: services: done in 107.6s
m2t: preparation: started
m2t: source dump import: started
m2t: source dump import: done in 1.4s
m2t: preparation: done in 254.1s
m2t: PHPUnit: started
Test Started (Rancho\Club\Test\ApiFunctional\GraphQl\PointsExclusiveAddToCartTest::testAddProductsToCartRejectsPointsExclusiveProduct)
Test Passed (Rancho\Club\Test\ApiFunctional\GraphQl\PointsExclusiveAddToCartTest::testAddProductsToCartRejectsPointsExclusiveProduct)
m2t: PHPUnit: done in 17.4s
m2t: data hygiene: started
m2t: data hygiene: done in 23.9s
```

These sample lines are retained in the private host `output.log`, not streamed
to the caller. Native PHPUnit output in that log includes totals, failure
messages, diffs and locations; `--junit`, `--timings` and exit codes remain
unchanged. If the per-test tracer cannot activate (including PHPUnit older
than 10), its warning remains in the log and tests still run. Upgrading the
runner image changes its ID, so the
first run rebuilds the vendor cache and GraphQL installation once.
Inspect `m2t status`, `docker compose -p <instance> -f
skills/m2t-integration-tests/scripts/compose/graphql.yaml logs http db search`
for readiness errors; use `reset --scope graphql` for an invalid installation
and `down --scope graphql` for a full teardown. Neither removes vendor caches.
Both functional and integration AMQP initialize a private test-only Erlang cookie
before dropping privileges (GraphQL on tmpfs, integration on its existing data
volume). Both commands recover **only** an identified cookie `eacces` failure
when AMQP is the sole failed service, with one scoped restart under the job lock
and a second full readiness proof. Persistent or unrelated service/Magento failures
are not retried. A failed readiness reports redacted per-service diagnostics;
`m2t test` also identifies services, snapshot, preparation or PHPUnit failure
without changing the original exit status.
Before synchronizing, the runner must stop any interrupted preparation or
PHPUnit session. Functional synchronization removes stale Magento test modules
left by interrupted fixture deployment; integration keeps its existing test
module exclusion. If stopping the old session fails, synchronization refuses
to proceed instead of replacing files still in use.
For abrupt CI runner loss, `m2t status` identifies labeled instances and
`m2t gc --idle 0s` removes idle instances after checking locks (and prunes
unused vendor entries, by its existing policy). Prefer job-scoped `down` when
retaining compatible shared vendor caches is important.

Pre-merge proof must use a candidate image built from the exact Dockerfile;
the published-image consumer gate remains pending until the merged SHA is
published and retested by immutable digest. Do not claim delivery based on a
mutable `:main` tag or only a local candidate image. See the opt-in CI example
under `.github/workflows/`: its first run is cold for a disposable identity,
and its second run repeats the identical selection with the validated warm
installation. Both JUnits, phase TSVs and logs are uploaded before scoped
cleanup. A persistent runner may reuse the image/vendor cache across jobs, but
different job identities never share the installed database or HTTP state.
For secret safety, the example only runs from reviewed `main`, checks out a
fixed Rancho commit and accepts published image digests exclusively from
`ghcr.io/rocker-code/m2t-runner`. Update the pinned Rancho commit through a
reviewed change, not a dispatch input. Pre-merge candidate testing is local;
dispatch the hosted consumer from `main` after merge and publication.
An existing shared Composer download volume can speed up a new vendor build:
a fresh sandbox and vendor volume are not proof of an uncached network run.
Report that cache separately. Hosted cancellation finalizers are best effort;
an abruptly lost persistent runner needs the documented status/gc recovery.
