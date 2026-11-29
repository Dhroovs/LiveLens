#!/usr/bin/env bash
set -euo pipefail
runtime="$PWD/data/phase4-runtime"
export GF_SECURITY_ADMIN_PASSWORD=${GF_SECURITY_ADMIN_PASSWORD:-$(cat /proc/sys/kernel/random/uuid)}
export GF_PATHS_DATA=$(mktemp -d "${TMPDIR:-/tmp}/livelens-graf-demo.XXXXXX")
mkdir -p "$runtime" reports/phase4
test -d "$runtime/grafana-12.3.1"
export PYTHONPATH="$PWD/src"
LIVELENS_PHASE4_DENSE=0 "${LIVELENS_JOB_PYTHON:-$PWD/.venv/bin/python}" -m livelens.cli intelligence --root "$runtime/evidence" serve > "$runtime/api.log" 2>&1 &
api_pid=$!
bash scripts/phase4_observability.sh prometheus > "$runtime/prometheus.log" 2>&1 &
prometheus_pid=$!
bash scripts/phase4_observability.sh grafana > "$runtime/grafana.log" 2>&1 &
grafana_pid=$!
cleanup() { kill "$api_pid" "$prometheus_pid" "$grafana_pid" 2>/dev/null || true; }
trap cleanup EXIT
ready() {
  for (( attempt=0; attempt<120; attempt++ )); do
    if curl -fsS --max-time 2 "$1" >/dev/null 2>&1; then return 0; fi
    sleep 1
  done
  echo "Service unavailable at $1" >&2
  return 1
}
ready http://127.0.0.1:8094/api/v1/system/health
ready http://127.0.0.1:9090/-/ready
ready http://127.0.0.1:3000/api/health
for (( attempt=0; attempt<16; attempt++ )); do
  curl -fsS http://127.0.0.1:8094/api/v1/quality/overview >/dev/null
  sleep 1
done
sleep 5
query='sum(livelens_phase4_requests_total)'
curl -fsSG http://127.0.0.1:9090/api/v1/query --data-urlencode "query=$query" > "$runtime/prom-sample.json"
curl -fsS -u "admin:$GF_SECURITY_ADMIN_PASSWORD" http://127.0.0.1:3000/api/dashboards/uid/livelens-phase4 > "$runtime/graf-dashboard.json"
curl -fsSG -u "admin:$GF_SECURITY_ADMIN_PASSWORD" http://127.0.0.1:3000/api/datasources/proxy/uid/livelens-prom/api/v1/query --data-urlencode "query=$query" > "$runtime/graf-sample.json"
kill "$api_pid"
wait "$api_pid" || true
for (( attempt=0; attempt<25; attempt++ )); do
  curl -fsS http://127.0.0.1:9090/api/v1/alerts > "$runtime/prom-alerts.json"
  if grep -q '"state":"firing"' "$runtime/prom-alerts.json"; then break; fi
  sleep 2
done
python3 - "$runtime" <<'PY'
import json
import sys
from pathlib import Path
root = Path(sys.argv[1])
def read(name):
    return json.loads((root / name).read_bytes())
direct = read("prom-sample.json")["data"]["result"][0]["value"][1]
proxy = read("graf-sample.json")["data"]["result"][0]["value"][1]
dashboard = read("graf-dashboard.json")["dashboard"]
alerts = read("prom-alerts.json")["data"]["alerts"]
assert float(direct) >= 16 and float(proxy) >= 16
assert len(dashboard["panels"]) == 3
assert any(a["labels"]["alertname"] == "LiveLensUnavailable" and a["state"] == "firing" for a in alerts)
data = {"prometheus_request_count": int(float(direct)), "grafana_request_count": int(float(proxy)),
        "dashboard_uid": dashboard["uid"], "dashboard_panels": len(dashboard["panels"]),
        "alerts": [{"name": a["labels"]["alertname"], "state": a["state"]} for a in alerts]}
Path("reports/phase4/observability.json").write_text(json.dumps(data, indent=2) + "\n")
print(data)
PY
