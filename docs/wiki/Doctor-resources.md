# Doctor and resource ownership

`m2t doctor` checks prerequisites and managed resources read-only. Use `m2t status` to inspect the selected environment. Stopped resources may be healthy; uncertain or conflicting ownership blocks removal. Neither observation authorizes cleanup. Preview approved IDs separately with [selected cleanup](https://github.com/rocker-code/m2t/wiki/Common-workflows#selected-cleanup).

## Human operators only

Agents should forward the identifier-free doctor diagnosis to an operator without inspecting Docker internals. To correlate a reference such as `instance-volume #2`, use the same Docker context, enable Bash `pipefail`, run only the indicated listing and use its ordinal only if the whole pipeline succeeds.

```bash
set -o pipefail

# instance-container
docker ps -a --no-trunc --filter label=m2t.instance --format '{{.ID}}' | LC_ALL=C sort | nl -ba

# instance-volume: include volumes also labeled as caches
docker volume ls --filter label=m2t.instance --format '{{.Name}}' | LC_ALL=C sort | nl -ba

# instance-network
docker network ls --no-trunc --filter label=m2t.instance --format '{{.ID}}' | LC_ALL=C sort | nl -ba

# unit or vendor-build: set kind to the indicated source
kind=unit
docker ps -a --no-trunc --filter "label=m2t.kind=$kind" --format '{{.ID}}' | LC_ALL=C sort | nl -ba

# exec, vendor, exec-vendor or composer-cache: set kind to the indicated source
kind=exec
docker volume ls --filter "label=m2t.kind=$kind" --format '{{.Name}}' | LC_ALL=C sort | nl -ba
```

Count every row, including those without warnings. Instance findings use the lowest reliable ordinal in the first available source: `instance-container`, `instance-volume`, `instance-network`. Missing ordinal indicates unreliable rows. If inventory changed or correlation is uncertain, repeat diagnosis and listing. Keep output private. An ordinal is neither a Docker selector nor evidence of inactivity or permission.
