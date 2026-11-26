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
2. **Vendor instalado v2:** `composer install` num builder temporário quando não
   há revisão completa compatível. A identidade inclui mais que o lock: manifest,
   imagem, preparador/opções e pacotes/inputs locais. Efeitos opacos de plugins
   ficam vinculados à worktree; mudanças customizadas podem exigir
   `m2t reset --scope vendor`.
3. **Instância:** somente serviços necessários ao escopo são preparados. O
   MariaDB durável é compartilhado, com bancos e contas isolados. Imagem/configuração
   incompatível falha sem substituir dados existentes.
4. **Sandbox:** o Magento instala o sandbox de testes, em 1 a 2 minutos.
5. **Testes.**

**Na medição histórica anterior à migração v2**, a segunda execução na mesma worktree reaproveitou os containers,
atualizou a cópia da worktree (menos de 1 segundo) e foi direto para o sandbox e os testes. No
teste acima, ela levou cerca de 1 min 45 s.

Quando terminar de trabalhar nessa worktree:

```sh
m2t down
```
