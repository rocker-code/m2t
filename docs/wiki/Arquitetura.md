## Como funciona

```text
/src                                 worktree, bind somente leitura (só é lida)
/app                                 <instância>_app: cópia de /src, atualizada a cada execução
/app/src/vendor                      revisão m2t-vendor-v2-<digest>-<geração>, somente leitura
/app/src/generated                   <instância>_generated
/app/src/app/code/Magento            <instância>_testmodules
/app/src/dev/tests/integration/tmp   <instância>_sandbox
/app/src/var                         <instância>_var
/m2t/etc, /m2t/out                   tmpfs: configuração de instalação, relatório JUnit
```

- **Instância v2:** projeto Compose `m2t-v2-<digest24>`, identificado pelo projeto,
  worktree, escopo e job completos no registro privado. Recursos de aplicação
  carregam `m2t.instance`, `m2t.worktree` e `m2t.environment`; o runner também
  `m2t.vendor-key`. O template está em
  `skills/m2t-integration-tests/scripts/compose/instance.yaml`.
- **Runner:** `runner/Dockerfile` (PHP 8.4 CLI com as extensões usadas na integração contínua, Composer 2,
  cliente MariaDB e rsync), rodando como o usuário `m2t` (UID 10001).
- **Cópia da worktree:** antes de cada execução, `rsync -a --delete` de `/src` para `/app`,
  excluindo os caminhos que são volumes e os arquivos runtime listados em Requisitos; cópias
  antigas desses arquivos no volume da instância são removidas nos dois escopos.
- **Vendor v2:** digest completo de manifest/lock, diretório Composer, runner imutável,
  preparador/opções, autoload/inputs reconhecidos e conteúdo de pacotes locais.
  Scripts/plugins opacos vinculam a revisão à worktree; um reset explícito incrementa
  sua geração. O build usa uma cópia sanitizada privada, sem host vendor, e materializa
  links seguros. Só publica após instalação e rechecagem das entradas; recibo privado
  e `.m2t-complete-v2.json` precisam concordar. Builder/use locks protegem publicação
  e consumo. Formatos/volumes legados são preservados, nunca adotados como v2.
  Downloads existentes podem alimentar um cache privado do executor sem escrever
  no cache legado; downloads não são prova de compatibilidade.
- **MariaDB:** uma infraestrutura separadamente possuída por instalação/daemon, com
  volume durável e rede interna sem porta do host. Cada escopo/job usa banco/conta
  restritos. Apenas helpers efêmeros recebem administração. Recursos compartilhados
  não carregam `m2t.instance`, para não serem selecionados como recursos descartáveis.
- **Configuração de instalação:** gerada em `/m2t/etc` a partir do
  `install-config-mysql.php.dist` da worktree, trocando só as conexões de banco, busca e AMQP. O
  PHPUnit roda com `-d auto_prepend_file=/m2t/etc/prepend.php`, que define
  `TESTS_INSTALL_CONFIG_FILE` antes de o XML ser lido.
- **Locks:** admission da worktree, escopos/workspaces ordenados, dependências e,
  por último, infraestrutura/catálogo de curta duração. Os `flock` ficam no estado
  externo privado; um processo morto libera descritores, mas isso sozinho não
  comprova que um processo de container destacado terminou.

As decisões de projeto e os experimentos que as embasaram estão em
`openspec/changes/integration-test-runner-per-worktree/design.md`.
