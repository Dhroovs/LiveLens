#!/usr/bin/env bash
set -euo pipefail
runtime="$PWD/data/phase4-runtime"
mkdir -p "$runtime"
case "${1:?select install, prometheus or grafana}" in
  install)
    prom=prometheus-3.8.1.linux-amd64
    graf=grafana-12.3.1.linux-amd64
    curl -fLSs --retry 2 --max-time 240 "https://github.com/prometheus/prometheus/releases/download/v3.8.1/$prom.tar.gz" -o "$runtime/$prom.tar.gz"
    curl -fLSs --retry 2 --max-time 240 "https://dl.grafana.com/oss/release/$graf.tar.gz" -o "$runtime/$graf.tar.gz"
    tar -xf "$runtime/$prom.tar.gz" -C "$runtime"
    tar -xf "$runtime/$graf.tar.gz" -C "$runtime"
    ;;
  prometheus)
    exec "$runtime/prometheus-3.8.1.linux-amd64/prometheus" \
      --config.file="$PWD/observability/prometheus.yml" --storage.tsdb.path="$runtime/prom-data" \
      --web.listen-address=127.0.0.1:9090
    ;;
  grafana)
    export LIVELENS_PROMETHEUS_URL=http://127.0.0.1:9090
    export LIVELENS_DASHBOARDS="$PWD/observability/dashboards"
    export GF_PATHS_PROVISIONING="$PWD/observability/grafana"
    export GF_PATHS_DATA=${GF_PATHS_DATA:-"$runtime/graf-data"}
    export GF_PATHS_LOGS="$runtime/graf-logs"
    export GF_PLUGINS_PREINSTALL_DISABLED=true
    export GF_PATHS_PLUGINS="$GF_PATHS_DATA/plugins"
    mkdir -p "$GF_PATHS_PLUGINS"
    export GF_SERVER_HTTP_ADDR=127.0.0.1 GF_ANALYTICS_REPORTING_ENABLED=false
    export GF_ANALYTICS_CHECK_FOR_UPDATES=false GF_ANALYTICS_CHECK_FOR_PLUGIN_UPDATES=false
    : "${GF_SECURITY_ADMIN_PASSWORD:?set a local Grafana password}"
    exec "$runtime/grafana-12.3.1/bin/grafana" server --homepath "$runtime/grafana-12.3.1"
    ;;
esac
