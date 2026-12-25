# Spec Delta

## ADDED Requirements

### Requirement: Stop only the current idle integration search
`gc selected --stop-search <run-id>` SHALL allow a graceful stop only of the exact dedicated Minimum service used by the most recently admitted successful standalone integration test, with intact terminal evidence and proven idleness. A later integration admission SHALL revoke the earlier selection before reuse. No other service SHALL be stopped, removed or recreated.

#### Scenario: Idle selection and repeat
- **WHEN** the matching service is healthy, exclusive and idle and confirmation revalidates the run, environment, runner, daemon, image, container, private network and data backing under lock
- **THEN** only that service stops, releasing its process memory while retaining the container, volumes, database, caches and prior evidence
- **AND** repeating the request for the same stopped selection reports `already_stopped` without starting it

#### Scenario: Queue advances between preview and execution
- **WHEN** another integration test or batch is admitted after preview, including one that fails during preparation or finishes before confirmation
- **THEN** the old request is preserved with a busy or superseded reason even if the same container ID is still running

#### Scenario: Unsafe service
- **WHEN** a run is ineligible, an operation remains unresolved, another consumer or process may be active, or identity, network isolation or exclusive backing cannot be established
- **THEN** cleanup preserves the selection with a reason; shared services, GraphQL and E2E never qualify

### Requirement: Demand-driven restart with original backing
The next compatible `m2t test` SHALL resume the stopped integration search through normal service preparation and verify readiness before use. It SHALL retain independent proof of the original service, network and storage across run-history expiry. Restart alone SHALL NOT invalidate Magento installation, generated state or dependencies.

#### Scenario: Reuse after release of memory
- **WHEN** the same Magento test runs again with unchanged inputs and reusable state after a selective stop
- **THEN** it passes using the same healthy search container, network and data, installed database and valid cache, without a manual start, reinstall or loss of retained evidence

#### Scenario: Stopped endpoint and replacement
- **WHEN** Docker omits a stopped endpoint identifier
- **THEN** restart requires equivalent independent proof of the original network, exact service and backing and full live endpoint validation after startup
- **AND** a replacement network, container, incompatible image or unproven volume blocks reuse without implicit recreation or repair
