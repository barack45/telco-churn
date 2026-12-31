# TP08 observability starter

The official `TP08_Observability_Starter.zip` was not available on this machine or on Moodle. These files reconstruct the lab contract from the TP08 brief:

- `observer.py` forwards `POST /predict` to `http://telco-churn:80`, writes a JSON access log with a request ID, and exposes Prometheus metrics.
- `traffic.py` runs the `baseline`, `mixed`, and `slow` phases.
- `monitoring.yaml` deploys the observer, Prometheus, and Grafana.
- `dashboard.json` is the two-panel dashboard used for the screenshots.
- `kind-config.yaml` maps NodePort `30080` to host `8004` and NodePort `30030` to host `3000`, both on loopback.

The slow phase adds 400 ms inside the observer when the driver sends `X-TP08-Delay-Ms: 400`. Metrics cover `POST /predict` only. Access logs keep the request ID, route, status, elapsed time, and delay. They do not store the payload.

Host `kubectl port-forward` cannot complete TLS on this machine because Norton replaces the cluster certificate. Recreate `telco-lab` with `kind-config.yaml` before applying the lab. On this machine, `kind load` failed with a content-digest error, so the images were saved with `docker save`, copied into the node, and imported with `ctr --namespace=k8s.io images import`. Cluster commands used `docker exec telco-lab-control-plane kubectl`.

Create the namespace, apply the TP07 manifests, load the observer ConfigMap, then apply `monitoring.yaml`. Also create ConfigMap `tp8-grafana-dashboard` from `dashboard.json` as key `tp08.json`. The recorded run is in `reports/tp08_observability.md`.
