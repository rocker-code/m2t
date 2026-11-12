> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Uso com agentes

Com a skill instalada (opção A), o agente sabe:

- quando usar o m2t em vez de `bin/test/integration` ou de uma stack compartilhada;
- como rodar testes focados e interpretar cada código de saída. Em especial, os códigos 64 a 78
  significam que os testes **não rodaram**, e nunca devem ser reportados como sucesso ou falha;
- quando usar `m2t reset` (depois de interrupções ou de um sandbox quebrado);
- as regras: não criar `install-config-mysql.php` nem `vendor/` na worktree, não alterar o lock
  ou os testes para contornar o ambiente, e nunca manipular credenciais ou tokens.

Basta pedir naturalmente, por exemplo: *"rode os testes de integração do módulo Club"* ou
*"rode o FavoriteFlowTest"*. Vários agentes, cada um na sua worktree, podem fazer isso ao mesmo
tempo.

