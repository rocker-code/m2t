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
