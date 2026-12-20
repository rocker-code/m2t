## Recursos e medições

Medições históricas na aplicação de teste (Magento 2.4.8-p4) com OpenSearch Full, antes
do padrão Minimum, numa máquina Linux com 4 núcleos e 16 GB:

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

No ensaio [#59](https://github.com/rocker-code/m2t/issues/59), com 10 mil
produtos e duas execuções concorrentes, o pico de memória contabilizada
pelo cgroup foi 456,7 MiB no Minimum contra 2369,3 MiB no Full.
O p95 concorrente foi 117,6 ms no Minimum e 97,1 ms no Full.
São resultados desse ensaio, medidos contra uma linha de base que crescia
durante a execução; não certificam outras cargas, suítes ou plataformas.
O padrão do Minimum é 128 MiB de heap e dois CPUs. Ajuste
`M2T_SEARCH_HEAP` somente ao preparar uma seleção nova.
