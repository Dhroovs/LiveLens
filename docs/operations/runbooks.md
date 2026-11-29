# Phase 4 runbook

| Symptom | Check | Recovery |
| --- | --- | --- |
| Snapshot unavailable | Verify `current.json` and the addressed snapshot exist | Rebuild from the intended Bronze partition. Check quality before promotion |
| Local model unavailable | Check artifact directory and revision, or probe Ollama loopback | Restore the pinned files or restart the local server. Use extractive mode for diagnosis |
| Empty search results | Inspect metadata filters and check MiniLM settings | Widen the bounded date range or inspect lexical hits |
| Gold build fails | Check both migrations and PostgreSQL credentials | Repair the missing upstream stage and rerun dbt build |
| Warehouse read rejected | Verify grants for the configured reader | Run the reader grants as the warehouse owner, then retry the typed query |
| Quality check fails | Compare the summary count and inspect source clocks | Correct the input or isolate the affected external partition before retrying |
| Prometheus target drops | Check API health and scrape configuration | Restart the API after correcting the issue and wait for a successful scrape |
| Grafana shows no data | Check Prometheus query and provisioned datasource | Generate API traffic across at least two scrape intervals |

Check the current snapshot before an evidence backfill. Verify the interval boundaries and compare the report's snapshot ID on both runs. Stop local services with Ctrl+C in their own shells. Named or on-disk service data can be reused at next startup.
