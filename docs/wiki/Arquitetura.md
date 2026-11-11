> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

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

