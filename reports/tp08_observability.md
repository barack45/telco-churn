# TP08 — Observe and troubleshoot the Telco churn API

The official `TP08_Observability_Starter.zip` was not on this machine and was not on Moodle. The files in `tp08-observability-starter/` reconstruct the lab contract from the TP08 brief: an observer in front of the TP07 API, a traffic driver, Prometheus, and Grafana.

The cluster is `telco-lab`. The lab namespace is `telco-tp08-obs`. The API Deployment still uses `telco-churn-api:v1` and model version `1`. Traffic went through the observer at `http://127.0.0.1:8004/predict` with `examples/customer.json`. Observer logs keep the request ID, route, status, elapsed time, and delay. They do not store the payload.

Host `kubectl port-forward` cannot complete TLS on this machine because Norton replaces the cluster certificate. `kind-config.yaml` maps NodePort `30080` to host `8004` and NodePort `30030` to host `3000`. Cluster commands used `docker exec telco-lab-control-plane kubectl`. Certificate verification stayed enabled.

The Grafana dashboard is `TP08 Telco observer` at `http://127.0.0.1:3000/d/tp08-telco-observer`. Both panels use a 30-second rate window and a 5-second refresh. Error rates are `422` and `5xx` as percentages of all `/predict` requests. Latency is p50 and p95 of status `200` only, converted from seconds to milliseconds.

## Baseline

A 75-second baseline sent 141 requests, all status `200`. A later 90-second baseline sent 151 requests, all status `200`. One of those requests is:

```text
2026-12-31T11:38:20.852443622Z {"request_id": "46f780b2-0295-4903-9ce7-2f439f711566", "route": "/predict", "status": 200, "elapsed_ms": 14.171, "delay_ms": 0}
```

The error panel stayed at 0% for both `422` and `5xx`. Successful latency sat near p50 17–18 ms and p95 24 ms, with one p95 spike near 43 ms.

![Baseline error rates](tp08/baseline-errors.png)

![Baseline successful latency](tp08/baseline-latency.png)

## Rejected requests

The mixed phase lasted 75 seconds and sent 143 requests: 107 status `200` and 36 status `422`. The driver omitted `Contract` on every fourth request. The error chart rose around 12:40 local time. The `422` series reached about 25%. The `5xx` series stayed at 0%.

![Mixed-phase error rates](tp08/mixed-errors.png)

One rejected request is:

```text
2026-12-31T11:39:55.291804965Z {"request_id": "fbdef597-5a58-4acc-b3e9-6517f60f009e", "route": "/predict", "status": 422, "elapsed_ms": 3.649, "delay_ms": 0}
```

The observer forwarded the request and recorded the API status. A `422` is a rejected customer payload. It is not a server failure, which is why `5xx` stayed at 0%. The other three requests in each group of four still contained the six required fields, so they still received `200`. The `422` responses are left out of the latency panel.

After the mixed phase, a 90-second baseline sent 170 requests, all status `200`. The `422` percentage returned to 0% while that valid traffic continued.

![Error rates after mixed-phase recovery](tp08/recovery-errors.png)

## Slow successful requests

Before the slow phase, the expected change was a rise of about 400 ms in both p50 and p95, with the error percentage remaining near 0%. The payload stayed valid. The lab header `X-TP08-Delay-Ms: 400` adds the delay inside the observer. The model did not change.

The slow phase lasted 75 seconds and sent 81 requests, all status `200`. The latency panel jumped from the baseline tens of milliseconds to about p50 450 ms and p95 490 ms. The error panel stayed at 0% for `422` and `5xx`. The two charts tell different stories: every slow request still succeeded, so the error rate did not move, while the successful-latency panel recorded the extra time.

![Error rates during the slow phase](tp08/slow-errors.png)

![Successful latency during the slow phase](tp08/slow-latency.png)

One successful slow request is:

```text
2026-12-31T11:42:48.656408171Z {"request_id": "38d1c42b-4f80-4f42-9f5d-f22252879187", "route": "/predict", "status": 200, "elapsed_ms": 416.758, "delay_ms": 400}
```

The elapsed time is near 400 ms plus the usual API time. The p50 and p95 values are histogram estimates, so they are not required to equal exactly `+400 ms`.

## Recovery after the slow phase

A final 90-second baseline sent 170 requests, all status `200`. After the 30-second query window, successful latency returned toward the baseline tens of milliseconds while traffic continued. Error rates stayed at 0%. One recovery request is:

```text
2026-12-31T11:44:50.581565912Z {"request_id": "e7043bb7-31a8-4b9b-8b27-5a569618a0a6", "route": "/predict", "status": 200, "elapsed_ms": 16.664, "delay_ms": 0}
```

![Latency returning toward baseline](tp08/recovery-latency.png)

![Error rates after the slow phase](tp08/recovery-after-slow-errors.png)

## What these measurements cannot answer

These charts and logs can show that `/predict` accepted a payload and how long the observer waited. They cannot show whether a `200` prediction was correct, or whether customers scored as high risk later churned. That question needs later outcome labels for the same customers.

## Solo work

I completed this exercise alone. The partner challenge was not run. The namespace and dashboard are left in place for review. The traffic driver was stopped after the last baseline.
