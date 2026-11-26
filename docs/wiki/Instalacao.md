## Instalação

### Caminho padrão: instalação global via curl

Os scripts de instalação e atualização global estão disponíveis na `main`.
Este é o caminho principal para novos usuários. A skill continua sendo
`m2t-integration-tests`.

Linux com Docker Engine, Compose v2 e permissão de uso do Docker, Bash, Python 3,
Git, curl e coreutils. Para este repositório privado, autentique o GitHub CLI
(`gh auth login`, `gh auth setup-git`) com leitura do repositório e do package.
Prepare o login do runner privado sem imprimir credenciais:

```sh
gh auth refresh -h github.com -s read:packages
gh auth token | docker login ghcr.io -u "$(gh api user -q .login)" --password-stdin
```

Instale a versão publicada como `latest`, com CLI global e skill para Codex e OpenCode:

```sh
curl -fsSL -H "Authorization: Bearer $(gh auth token)" \
  -H 'Accept: application/vnd.github.raw+json' \
  'https://api.github.com/repos/rocker-code/m2t/contents/scripts/install.sh?ref=main' | sh
```

Atualize pelo mesmo canal:

```sh
curl -fsSL -H "Authorization: Bearer $(gh auth token)" \
  -H 'Accept: application/vnd.github.raw+json' \
  'https://api.github.com/repos/rocker-code/m2t/contents/scripts/update.sh?ref=main' | sh
```

No Bash, use `set -o pipefail` antes do pipeline para detectar também falhas
de transporte do curl. Inclua `~/.local/bin` no `PATH` se necessário e confira
`m2t --help`.
O instalador baixa `latest`, obtém o pacote na revisão declarada pela imagem e
fixa o runner por digest; a atualização prepara a nova versão antes de ativá-la.
Commits não lançados da `main` não são instalados. Veja detalhes e recuperação em
[guia operacional da instalação global](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md).

A instalação global usa `${XDG_DATA_HOME:-$HOME/.local/share}/m2t`, com versões
imutáveis e symlink de versão ativa, e o comando `~/.local/bin/m2t`. As skills
ficam em `${XDG_CONFIG_HOME:-$HOME/.config}/opencode/skills/m2t-integration-tests`
e `~/.codex/skills/m2t-integration-tests`. A atualização troca a versão ativa
somente depois de preparar e verificar o pacote e o runner correspondente;
consulte o guia operacional para recuperação e rollback. `M2T_RUNNER_IMAGE`
pode substituir a imagem em runtime e não é persistido pelo instalador.

### Alternativas anteriores e checkout de desenvolvimento

O material a seguir preserva as opções da documentação anterior. A instalação
por skill permanece uma alternativa para ambientes que já a usam; o clone é
voltado ao desenvolvimento do m2t. A tabela “Atualizar e desinstalar” e a limpeza
Docker abaixo pertencem a essas opções anteriores; não são o desinstalador da
instalação global. Antes de qualquer limpeza destrutiva, confira recursos e
execuções em andamento, preserve histórico que deseja manter e siga o guia global
para arquivos/versionamentos instalados pelo novo método.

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

**5. Configure as credenciais do Magento:** veja [Credenciais](https://github.com/rocker-code/m2t/wiki/Instalacao#credenciais-do-magento).

### Opção B: clonando o repositório

```sh
git clone https://github.com/rocker-code/m2t.git ~/tools/m2t
echo 'export PATH="$HOME/tools/m2t/bin:$PATH"' >> ~/.bashrc
source ~/.bashrc
```

Nesse modo, `bin/m2t` aponta para o mesmo script da skill, e a **imagem do runner é construída
localmente** a partir de `runner/` na primeira execução. Ela é reconstruída automaticamente
quando os fontes do runner mudam. Para usar a imagem publicada mesmo assim, defina
`M2T_RUNNER_IMAGE` (veja [Imagem do runner](https://github.com/rocker-code/m2t/wiki/Imagem-do-runner#imagem-do-runner-e-pipeline)).

### Credenciais do Magento

O `vendor/` é instalado com `composer install` a partir do `repo.magento.com`, que exige
credenciais. Configure o arquivo JSON legível em `$HOME/.composer/auth.json`
do usuário executor; o M2T verifica o arquivo também com cache pronto e só
entrega seu conteúdo ao builder efêmero quando necessário. Não copie a chave
para o projeto nem use overrides de ambiente. Operações dependentes de vendor
exigem Python 3 no host, inclusive em clones de desenvolvimento, mas não PHP/Composer.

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

O preflight também vale no reuso instalado v2. Um hit não executa Composer nem
repete auditorias remotas de plugins. Mudanças de inputs locais reconhecidos
selecionam outra revisão; para inputs customizados opacos, use
`m2t --worktree <projeto> reset --scope vendor`. Isso não troca a fonte de
credenciais nem concede autenticação ao processo final da ferramenta.

### Verificar a instalação

```sh
m2t --help        # lista comandos e códigos de saída
m2t status        # mostra as instâncias acessíveis pelo Docker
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
