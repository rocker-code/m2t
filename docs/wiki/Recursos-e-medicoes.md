> Fontes preparadas para a Wiki; publicação e links remotos ainda não verificados.

## Recursos e medições

Valores observados no repositório do Rancho (Magento 2.4.8-p4), numa máquina Linux com 4 núcleos
e 16 GB:

| Item | Observado |
| --- | --- |
| Instância ociosa | cerca de 1,4 a 1,6 GB (OpenSearch 1,0 GB, MariaDB 0,3 a 0,4 GB, RabbitMQ 0,12 a 0,14 GB, runner 10 a 30 MB) |
| PHP numa execução focada | 0,2 a 0,5 GB |
| PHP na suíte inteira num só processo | cerca de 2,1 GB (por isso o limite padrão é 4G) |
| Subida da instância (imagens já baixadas) | cerca de 55 s |
| Build do vendor (com cache de download) | cerca de 3 min; 655 MB em disco |
| Primeira execução numa worktree nova | 5 a 7 min (imagem, vendor, instância, sandbox, testes) |
| Segunda execução focada (2 testes) | cerca de 1 min 45 s (mesmos containers, sem build nem subida) |
| Atualização da cópia da worktree | cerca de 2 s na primeira vez, menos de 1 s depois |

Duas suítes inteiras **simultâneas** numa máquina de 16 GB chegam perto do limite de memória.
Para economizar: `M2T_SEARCH_HEAP=384m`, menos instâncias ociosas (`m2t gc --idle`), ou rodar a
suíte por partes.

