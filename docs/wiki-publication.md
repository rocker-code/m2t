# Publicação da documentação na Wiki

## Estado desta entrega

Fontes revisáveis em `docs/wiki/`, inventário em
[documentation-inventory.md](documentation-inventory.md) e substituição exata
proposta em [README.quickstart.md](README.quickstart.md). O README atual continua
completo. As URLs Wiki nos candidatos são destinos planejados, não evidência de
publicação. As URLs `scripts/install.sh` e `scripts/update.sh` em `main` só podem
ser anunciadas como operacionais depois da entrega verificada de #31.

A Wiki está habilitada, mas esta preparação não tem credenciais de Git para ela.
A integração de arquivos do repositório não publica páginas Wiki. Publicar exige
checkout autenticado separado de `m2t.wiki.git`; não torne o repositório público e
não coloque tokens em arquivos, URLs, logs ou conversas.

## Preparar checkout e conciliar páginas

No computador autenticado, fora da pasta do repositório principal:

```sh
gh auth status
gh auth setup-git
git clone https://github.com/rocker-code/m2t.wiki.git m2t-wiki
git -C m2t-wiki log -1 --format='%H %s'
git -C m2t-wiki status --short
```

Se já houver clone, confirme o remote e atualize sem descartar mudanças locais
(`git pull --ff-only` apenas com checkout limpo). Se a Wiki nunca foi inicializada
e o clone falhar mesmo autenticado, crie sua primeira página pela interface Wiki
e tente novamente. Falha de autenticação mantém a publicação bloqueada.

1. Leia as páginas atuais, incluindo `Home.md`, `_Sidebar.md`, `_Footer.md` e
   links existentes. Registre o SHA de origem da Wiki e o SHA do repositório que
   forneceu estas fontes. Faça backup/versionamento de mudanças locais existentes.
2. Compare cada página do inventário com sua homônima remota. Concilie conteúdo
   útil e links de entrada antes de copiar; não substitua arquivos existentes às
   cegas, não apague páginas alheias e não use sincronização com `--delete`.
3. Incorpore o contrato efetivo de #31 em `Instalacao.md` a partir de
   [installation-global.md](installation-global.md): instalação global como caminho
   principal, update, PATH, rollback, autenticação e skills. Preserve as alternativas
   compatíveis por skill/clone e as instruções de credenciais Magento. Confira o
   candidato README contra a versão efetivamente publicada dos scripts.
4. Copie somente as páginas conciliadas para o checkout Wiki. Remova o aviso
   “Fontes preparadas…” da cópia que será publicada; ele descreve o estado das
   fontes em preparação. Com a entrega de #31 comprovada, atualize também os
   avisos condicionais em `Home` e `Instalacao` para refletir essa evidência, sem
   alterar garantias técnicas. Adapte `Home`/sidebar ao conteúdo pré-existente e mantenha
   todas as páginas inventariadas alcançáveis por navegação. Registre diferenças
   materiais de conteúdo no inventário antes da publicação.
5. Execute o check local de links, compare `git diff --check`, `git diff --stat` e
   `git diff` no checkout Wiki. Confirme que nenhum script, fixture, dado de teste
   ou especificação foi movido para a Wiki.

## Publicar e comprovar

No checkout Wiki conciliado e revisado:

```sh
git add -- Home.md Requisitos.md Instalacao.md Primeiro-uso.md \
  Ferramentas-PHP-e-hooks.md Uso-diario.md Historico-de-execucoes.md Agentes.md \
  Fluxos-comuns.md Comandos.md Codigos-de-saida.md Configuracao.md \
  Imagem-do-runner.md Benchmark.md Recursos-e-medicoes.md Solucao-de-problemas.md \
  Arquitetura.md Desenvolvimento.md Estado-do-projeto.md GraphQL.md
git diff --cached --check
git diff --cached
git commit -m 'docs: organiza documentação m2t na Wiki'
git push origin HEAD
git fetch origin
git rev-parse HEAD
git rev-parse '@{upstream}'
```

Ajuste a lista se a conciliação exigir sidebar/footer ou outros arquivos; revise
cada alteração. Não use force-push. Verifique que o SHA publicado corresponde ao
SHA remoto; em checkout novo, confirme que todas as páginas previstas existem.
Abra autenticado `https://github.com/rocker-code/m2t/wiki/Home` e cada página do
inventário. Percorra os links entre páginas, suas âncoras e as referências ao
repositório (inclusive batches e skill). Consulte as páginas em uma nova sessão
ou atualização completa para comprovar leitura remota, não apenas conteúdo local.
Registre SHA da Wiki, URLs verificadas, data UTC e resultado na issue/PR #32.
Publicação com falha ou página inacessível impede a ativação.

## Ativar o README curto

Somente após #31 entregue, scripts acessíveis na `main`, imagem correspondente
publicada e Wiki verificada:

1. Verifique instalação/atualização conforme o roteiro de #31 em ambiente adequado;
   confirme `m2t --help` e a descoberta da skill em Codex e OpenCode. Não execute
   instalação pessoal automaticamente no ambiente deste agente.
2. Reconcile qualquer mudança no README original posterior à base do inventário.
   Confirme preservação de cada seção, limitação e exemplo em destino acessível.
3. Copie `docs/README.quickstart.md` para `README.md`, atualizando o candidato
   primeiro se o contrato efetivo mudou. Agora os links Wiki devem estar
   comprovadamente disponíveis. Revise referências da skill; mantenha instruções
   essenciais offline e seu nome/frontmatter, sem substituí-las por links remotos.
4. Atualize o inventário e remova avisos de preparação das fontes somente com as
   evidências reais. Marque tarefas 2.1/2.2 quando comprovadas. Faça validação
   OpenSpec e revisão do diff final antes de arquivar o change/encerrar a issue.

Enquanto essas condições não forem atendidas, preserve o README completo,
mantenha 2.1/2.2 pendentes e a PR como draft. Preparação e links locais válidos
não significam Wiki publicada ou issue concluída.
