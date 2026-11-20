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
