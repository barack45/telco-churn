# TP07 — Kubernetes deployment

The cluster is `telco-lab`. The node `telco-lab-control-plane` is `Ready` on Kubernetes `v1.37.0`. kind `v0.33.0` created it. The lab namespace is `telco-tp07`.

Ubuntu is not installed on this Windows machine, and the account is not an administrator, so the lab ran from PowerShell rather than WSL. Host `kubectl` cannot talk to `https://127.0.0.1:49283`: Norton Web/Mail Shield replaces the API certificate with `CN=Norton Web/Mail Shield Untrusted Root`. The same commands succeed with `docker exec telco-lab-control-plane kubectl`, which does not pass through that interceptor. Certificate verification was left enabled.

## Images

Both releases use the same serving bundle and model version `1`. They differ by the application marker returned by `/health`.

| Tag | Image ID | Architecture | `/health` |
|---|---|---|---|
| `telco-churn-api:v1` | `sha256:99933a8488db776fa4ddb03608af4319025cb2c0ca36cc2baea78a8cdbb6b976` | amd64 | `app_version=v1`, `model_version=1` |
| `telco-churn-api:v2` | `sha256:cd779185cf9f829165bf435e44b7c8cfbafa2e6202e5d7ad255628b3e2b7ae8c` | amd64 | `app_version=v2`, `model_version=1` |

Local checks before loading the images into kind returned the same class-1 probability as TP06: `0.5628028290651239`.

The two builds keep the same model version because the image tag names the application release. The numbered MLflow version names the fitted pipeline copied into both images.

## Deployment and Service

Manifests: `deploy/deployment.yaml` and `deploy/service.yaml`. The namespace is passed at apply time.

- Deployment selector, Pod label, and Service selector all use `app: telco-churn`.
- The container listens on port `8000`, named `http`.
- The Service is ClusterIP, port `80`, `targetPort: http`.
- The readiness probe calls `GET /health` on port `http`.
- `imagePullPolicy` is `IfNotPresent`.
- `deploy/deployment.yaml` stays on `telco-churn-api:v1` for TP08.

After apply, the Service endpoint was ready at Pod IP `10.244.0.5`, matching Pod `telco-churn-5d955c68bf-hwkxq`.

The ReplicaSet replaces a deleted Pod. The Service gives clients a stable ClusterIP and port while Pod IPs change.

## Prediction

The same synthetic customer as TP06 was sent to the ClusterIP Service `10.96.101.85`. Host port-forward was not used, because host `kubectl` cannot complete TLS with the intercepted API certificate. The in-cluster Service call is the client path that does not depend on a single Pod IP.

| Check | Result |
|---|---|
| Reference probability | `0.5628028290651239` |
| Cluster probability | `0.5628028290651239` |
| Absolute difference | `0` |
| Tolerance | `1e-6` |
| Model version | `1` |
| Missing `Contract` | HTTP 422, `Field required` |

## Pod replacement

| Moment | Pod | Restarts | IP |
|---|---|---|---|
| Before deletion | `telco-churn-5d955c68bf-hwkxq` | 0 | `10.244.0.5` |
| After deletion | `telco-churn-5d955c68bf-jg56c` | 0 | `10.244.0.6` |

The new name shows replacement by the ReplicaSet. The restart count stayed 0, so this was not a container restart inside the same Pod. After replacement, `/health` still returned version `1` and the prediction stayed `0.5628028290651239`.

## Release and rollback

`kubectl set image` moved the live Deployment from v1 to v2. The running Pod became `telco-churn-68fd7b8996-hgjsk` with image `telco-churn-api:v2`. `/health` returned `app_version=v2` and `model_version=1`. The probability stayed `0.5628028290651239`.

Rollout history listed revision `1` for v1. `rollout undo --to-revision=1` restored image `telco-churn-api:v1`. The replacement Pod was `telco-churn-5d955c68bf-577cw`. `/health` returned `app_version=v1`, and the prediction was unchanged. The YAML file and Git commit were not edited by the rollback.

## Three identifiers

Pod readiness means the kubelet probe received a successful `/health` from that Pod. The running application release is the image tag currently used by the Pod, here `v1` or `v2`. The model version is the numbered fitted pipeline inside that image, here `1`, and it stayed the same across both releases.

## Solo work

I completed this exercise alone. The handover is my own verification, not a classmate's review. The cluster is left running for TP08.
