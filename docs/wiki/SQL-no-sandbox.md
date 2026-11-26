## SQL no sandbox existente

```sh
m2t db:sql 'SELECT COUNT(*) FROM catalog_product_entity'
m2t --worktree /caminho/do/worktree db:sql -- 'SELECT 1'
m2t db:sql < consulta.sql
m2t --worktree /caminho/do/worktree db:sql --scope graphql --sandbox-id job-1 'SELECT 1'
```

No contrato v2, `db:sql` seleciona o banco lógico de **integração** da worktree
por padrão; `--scope graphql` seleciona o banco funcional separado, com
`--sandbox-id` opcional (ausente = ambiente funcional padrão). Os nomes e contas
são derivados da identidade completa de projeto/worktree/escopo/job, no servidor
MariaDB compartilhado. Não escolhe o último ambiente usado. Exige banco
já existente e saudável, sua conta própria restrita ao banco escolhido e, no
caso funcional, instalação READY com baseline válido. Não inicia serviços,
prepara vendor, restaura nem cria banco. Mantém admission da worktree e o lock
exclusivo do escopo continuamente durante verificação, execução e accounting;
`--no-wait` retorna 73 quando ocupado. Um argumento SQL literal ou stdin
não interativo, nunca ambos; use stdin para evitar SQL sensível no histórico
do shell ou nos argumentos do processo.

A admissão verifica ownership completo, catálogo privado, autenticação, grants
exatos e ausência de atividade ambígua. Somente consultas fixas de metadados
usam o helper administrativo isolado e temporário; **nenhum SQL do usuário**
entra nele. O cliente SQL separado recebe apenas a conta do banco selecionado,
sem configuração/credenciais administrativas ou catálogo privado. Não há
fallback root, grants adicionais, reparo ou reconciliação. Evidência ausente,
operação/remoção pendente, privilégios extras ou runtime/HTTP ativo impedem
execução; corrigir isso não é uma ação implícita de `db:sql`. Diagnósticos
`status`/`doctor` continuam observações read-only, não essa admissão SQL.
Cada cliente mantém atribuição privada de invocação, ambiente e ID imutável
do contêiner, sem registrar o SQL. Perder o processo host (inclusive SIGKILL)
não prova que o cliente/sessão no Docker terminou: preparação e remoção
recusam atividade sobrevivente, inclusive sessões sem rótulos de invocação.
Ausência comprovada permite verificar ociosidade, não declarar sucesso de
SQL interrompido nem repeti-lo. Lançamento sem conclusão verificável permanece
bloqueado; preserve recibos para diagnóstico, sem remover contêineres por prefixo.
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
