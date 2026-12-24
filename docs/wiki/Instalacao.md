## Instalação

### Caminho padrão: instalação global via curl

**Canal público pendente de validação.** Os comandos abaixo descrevem o canal
planejado. A prova anônima real de instalação e atualização ainda está pendente.

Use Linux com Docker Engine Linux amd64, permissão para o daemon, plugin
Compose v2, Bash, Python 3, Git, curl, `flock` e coreutils (`mktemp`, `tail`,
`readlink`, `realpath`, `sha256sum`, `timeout`). A distribuição dispensa
GitHub CLI, tokens, login no registro e credenciais Composer.

Instalar a CLI e a skill para OpenCode e Codex:

```sh
(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/install.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 1 "$d/script")" = '# m2t-install-complete' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)
```

Atualizar explicitamente pelo script externo:

```sh
(
  umask 077
  d=$(mktemp -d) || exit 1
  trap 'rm -rf "$d"' EXIT
  trap 'exit 1' HUP INT TERM
  code=$(curl -qfs --proto '=https' --max-time 60 --max-filesize 131072 -o "$d/script" -w '%{http_code}' https://m2t.run/update.sh) || {
    status=$?; echo 'm2t: download failed; check network and retry later' >&2; exit "$status"
  }
  [ "$code" = 200 ] && [ -s "$d/script" ] && [ "$(tail -n 1 "$d/script")" = '# m2t-update-complete' ] || {
    echo 'm2t: incomplete script; retry later' >&2; exit 1
  }
  sh "$d/script"
)
```

Por padrão, os dois comandos selecionam a release estável aprovada mais recente
no GitHub. Para fixar uma versão, troque a última linha `sh "$d/script"` por
`sh "$d/script" --version 1.2.0` ou `sh "$d/script" --version 1.3.0-rc.1`.
Pré-releases exigem versão explícita. Releases antigas sem pacote são incompatíveis.

O instalador verifica o pacote, o runner e o OpenSearch por digest antes de
ativar a versão. Se falhar, confira rede e disponibilidade da release e repita
o comando. Se necessário, use `export PATH="$HOME/.local/bin:$PATH"`, execute
`m2t --help` e abra uma nova sessão do agente. Não há atualização automática.

[Guia de instalação e recuperação](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md).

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

**1. Confira o acesso ao checkout.** Esta alternativa antiga requer leitura
do repositório via Git e usa um canal separado da instalação global.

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

**4. Confira a imagem.** Se o pull falhar (78), verifique a rede e se a
referência antiga está disponível. O canal global usa os digests da release.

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
