> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Estado do projeto

As funcionalidades estão implementadas e testadas: 63 testes bats, mais verificações ao vivo de
isolamento, cache de vendor, credenciais, reset, gc, JUnit, interrupção e configuração.

Ainda está pendente a verificação ponta a ponta formal (tarefas 9.1 a 9.3 do OpenSpec): duas
suítes inteiras simultâneas até o fim, comparação da worktree antes e depois, e medições
sistemáticas. Numa tentativa, as duas suítes simultâneas chegaram a 85% sem interferência entre
si, mas foram interrompidas por falta de memória na máquina de desenvolvimento.

