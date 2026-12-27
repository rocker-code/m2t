# Testes Magento no GitHub Actions

**Validação hospedada pendente.** O [workflow para copiar](https://github.com/rocker-code/m2t/blob/main/examples/github-actions/m2t.yml)
é um exemplo para o repositório Magento. A instalação pública de `0.2.2`
falhou na verificação da release (saída 1, HOME vazio, sem assets publicados).
Por isso `M2T_VERSION` vem vazio: a etapa de instalação para antes do download.
Aguarde uma release aprovada com pacote e registro de aprovação. Ainda faltam
a instalação anônima, os dois pulls por digest e as execuções reais no Actions.

## Prepare o projeto uma vez

1. Na raiz do checkout, com M2T instalado, rode `m2t init --json`. Confira
   `magento_root` (padrão `src`), as capacidades e as entradas ausentes.
   Revise e versione `.m2t/config.json` e `.m2t/templates/env.php.template`
   com valores de teste. Nunca inclua `env.php` de desenvolvimento ou chaves reais.
2. Sob `magento_root`, versione `composer.json`, `composer.lock`, os fontes,
   `dev/tests/unit/phpunit.xml.dist`, o bootstrap e os testes selecionados.
   Mantenha as entradas legíveis pelo usuário do contêiner. A suíte unitária
   independe do dump GraphQL.
3. Proteja a branch de destino e exija revisão do workflow, código, dependências,
   plugins e scripts do Composer. Use um runner descartável exclusivo por job.
   Quem executa código com acesso ao Docker pode ler as credenciais. Nunca
   entregue o secret a forks, PRs ou commits sem revisão.
4. Em **Settings → Secrets and variables → Actions**, crie `COMPOSER_AUTH_JSON`
   com o objeto JSON completo do Composer, incluindo o acesso de leitura a
   `repo.magento.com` e aos repositórios privados necessários. Use uma credencial
   dedicada de privilégio mínimo, inclusive em execuções com cache.

## Copie e ajuste

Salve o YAML em `.github/workflows/m2t.yml`. Substitua `main` pela branch
protegida, `M2T_VERSION` pela versão exata aprovada entre aspas (sem `v`) e
`app/code/Vendor/Module/Test/Unit` por uma seleção existente **relativa a
`magento_root`**. Para `src/app/code/...`, omita `src/`:

```sh
m2t unit app/code/Vendor/Module/Test/Unit
```

Use Linux amd64 (`ubuntu-24.04` no exemplo), Docker Engine acessível sem sudo,
Compose v2, Git, Bash, Python 3, curl, jq, flock e GNU coreutils. O host dispensa
PHP, Composer, agente de IA e terminal interativo. Libere HTTPS para m2t.run,
GitHub, GHCR e as fontes do Composer. Confirme `docker version`, `docker compose version`,
`df -h` e `free -h`. Reserve disco para as imagens, cópia do Magento, vendor e
caches; dimensione CPU e RAM pelo pico do Composer e do PHPUnit. Para suítes
com serviços, considere também cerca de 1,5 GB por instância ociosa e espaço
para o banco. Meça no projeto antes de paralelizar.

## Leia o resultado por etapa

- **Install verified M2T release**: confira rede, assets e acesso anônimo às
  imagens do runner e do OpenSearch. O [instalador oficial](https://github.com/rocker-code/m2t/blob/main/docs/installation-global.md)
  verifica o pacote e faz os pulls. O job exige a confirmação desta execução,
  versão e revisão do manifesto ativo, caminho da CLI e `m2t --help`.
- **Prepare Composer credentials**: secret ausente ou JSON inválido interrompe
  antes do PHPUnit. Confira o nome e o formato sem imprimir valores. Só esta
  etapa recebe o secret no ambiente. Ela grava `$HOME/.composer/auth.json`
  (0600, diretório 0700) no HOME temporário.
- **Run existing unit tests**: o job aguarda o resumo e conserva a saída da CLI.
  Exemplo ilustrativo: **3 testes aprovados, saída 0**. Confira contagem positiva.
  Uma asserção que falha reprova o job. Para caminho inválido, revise a raiz e
  a seleção; para falha de vendor, verifique acesso e compatibilidade do lock.
  Consulte os [códigos da CLI](https://github.com/rocker-code/m2t/wiki/Codigos-de-saida).
- **Remove private home**: roda mesmo após falha. A etapa anterior mantém seu
  resultado; erro de limpeza também reprova o job. A CLI limpa a cópia unitária
  temporária. O descarte da VM remove estado Docker residual, inclusive em caso
  de interrupção abrupta. Não execute limpeza global nem publique HOME, logs
  privados ou credenciais em artefatos, caches ou saída de depuração.

**Verificação local:** `python3 tests/ci/consumer_test.py` (PyYAML, Bash e jq)
executa os scripts com instalador e CLI simulados. Observamos saída 0 no cenário
verde, 9 injetado na asserção e 1 no preparo sem secret ou com JSON inválido.
Esses valores medem a propagação entre etapas. Para validar a cópia no Actions,
registre runner, recursos, versão, revisão, digests, suíte, contagem, etapa,
saída e link sanitizado de cada execução: sucesso sem dump, asserção falha e
preparo sem secret em máquina limpa. Confirme a limpeza nas três.

## Outras suítes (sem validação hospedada)

Mantenha uma suíte por job. Substitua o comando e acrescente uma etapa com
`if: always()` após a tentativa da suíte e antes da remoção do HOME. Faça o
teardown apenas da seleção criada pelo job, preservando a falha original.

- **Integração:** `m2t test app/code/Vendor/Module/Test/Integration`. Versione
  `phpunit.xml.dist` e `etc/install-config-mysql.php.dist` sob `dev/tests/integration`
  e os fixtures. Limpe com `m2t down --scope integration --yes`.
- **GraphQL:** `m2t graphql <caminho>`. Versione `phpunit_graphql.xml.dist` e
  `config/install-config-mysql.php.dist` sob `dev/tests/api-functional`, além de
  SQL sintético em `db/dump.sql` na raiz do projeto e chave de teste compatível
  no template. Nunca use dados de clientes. Defina `M2T_SANDBOX_ID` no job com
  um valor único por execução, job e tentativa. Passe `--sandbox-id "$M2T_SANDBOX_ID"`
  ao comando e use `m2t down --scope graphql --sandbox-id "$M2T_SANDBOX_ID" --yes`.
  Veja o [guia GraphQL](https://github.com/rocker-code/m2t/blob/main/docs/wiki/GraphQL.md).
