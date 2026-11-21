# `m2t doctor`: correlação de recursos

**Somente para operadores humanos.** Os comandos abaixo são para diagnóstico
local somente leitura. Agentes devem apenas encaminhar o diagnóstico sem
identificadores do `m2t doctor` ao operador; não devem executar o procedimento
nem inspecionar os dados internos do Docker.

Para correlacionar uma referência como `instance-volume #2`, use o **mesmo
contexto Docker** do relatório. Em Bash, ative `pipefail`, execute apenas a
listagem da fonte indicada e use o ordinal somente se todo o pipeline passar.

```bash
set -o pipefail

# instance-container
docker ps -a --no-trunc --filter label=m2t.instance --format '{{.ID}}' | LC_ALL=C sort | nl -ba

# instance-volume: não exclua volumes que também tenham label de cache
docker volume ls --filter label=m2t.instance --format '{{.Name}}' | LC_ALL=C sort | nl -ba

# instance-network
docker network ls --no-trunc --filter label=m2t.instance --format '{{.ID}}' | LC_ALL=C sort | nl -ba

# unit ou vendor-build: defina kind conforme a fonte indicada
kind=unit
docker ps -a --no-trunc --filter "label=m2t.kind=$kind" --format '{{.ID}}' | LC_ALL=C sort | nl -ba

# exec, vendor, exec-vendor ou composer-cache: defina kind conforme a fonte indicada
kind=exec
docker volume ls --filter "label=m2t.kind=$kind" --format '{{.Name}}' | LC_ALL=C sort | nl -ba
```

Todas as linhas contam, não só as que geraram avisos. Um achado do grupo de
instância usa o menor ordinal confiável na primeira fonte disponível, nesta
ordem: `instance-container`, `instance-volume`, `instance-network`. Um achado
sem ordinal identifica uma sondagem cujas linhas não eram confiáveis.
Se o inventário mudou ou a correlação é duvidosa, repita o `m2t doctor` e a
listagem em vez de adivinhar.

Mantenha a saída da listagem privada. Um ordinal não é seletor do Docker, não
comprova ociosidade e não autoriza remover recursos.
