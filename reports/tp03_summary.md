# TP03 — MLflow tracking evidence

Experiment: `telco-churn-tp03`. Tracking server: `http://127.0.0.1:5000`. MLflow 3.18.1. The training code was committed as `3045bdb` before these runs. `git_dirty` is `true` because `reports/data_overview.json` still had an uncommitted inspection timestamp. That file is not part of the training logic. The original CSV SHA-256 is `16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91`.

## 1. Comparison

![Three candidate runs](tp03/comparison.png)

The same customer allocation, six features, threshold 0.5, and validation average precision were used for every candidate. The baseline is a fourth run on that same protocol.

| Run ID | Candidate / changed setting | Validation AP | Validation recall | Validation F1 | Decision |
|---|---|---:|---:|---:|---|
| `4b4a2fd43557491cb80e476bb3818b2a` | `baseline-most-frequent` | 0.265436 | 0.000000 | 0.000000 | Reference only |
| `a927ff5e5ef5472b956202ee72de5041` | `logistic-default` | 0.647466 | 0.529412 | 0.589286 | Not selected |
| `f9ad9eb34195440e8407ae1344f2676c` | `tree-depth4`, max depth 4 | 0.610394 | 0.451872 | 0.529781 | Not selected |
| `c885795e958248c9acee167d1f087bbf` | `forest-depth6`, 100 trees, depth 6 | 0.665241 | 0.483957 | 0.562986 | Selected |

The selection rule was fixed in `configs/train.json` before the scores were read: highest validation average precision, and the simpler model only if it is within 0.005. The forest is ahead of logistic regression by about 0.018, so the tie band does not apply. Logistic regression has a higher recall at 0.5, but recall was not the primary metric. This is one classroom split, not a claim of a statistically significant improvement. The test set was not used.

## 2. Selected run

![Validation metrics](tp03/selected-metrics.png)

![Parameters](tp03/selected-parameters.png)

![Datasets, tags, and registry link](tp03/selected-datasets.png)

`forest-depth6` records `model_type=random_forest`, `random_state=42`, `split_seed=42`, `threshold=0.5`, `n_estimators=100`, and `max_depth=6`. The validation metrics are the four `val_*` values in the table above. The run has dataset inputs `telco_train` (digest `e72ccc25`, context training) and `telco_validation` (digest `38e1406d`, context validation). Those digests are not the original CSV SHA-256. The confusion-matrix artifact uses labels `[0, 1]`: rows are the true class, columns are the predicted class, and `1` means `Churn=Yes`.

## 3. Registry

![Registered model version](tp03/registry-version.png)

`telco-churn` version 1 is the logged `churn_pipeline` from `forest-depth6`. The alias `candidate` points at version 1.

## 4. Identifiers

| Identifier | Value |
|---|---|
| Source run ID | `c885795e958248c9acee167d1f087bbf` |
| Logged model URI | `models:/m-09d1e1aa1bc54ea8a3314be35e565f4c` |
| Registered name and version | `telco-churn` version 1 |
| Alias | `candidate` (`models:/telco-churn@candidate`) |
| Git commit | `3045bdbb009524ef0889ee18eb39d5e34e23bbc6` |
| Original data SHA-256 | `16320c9c1ec72448db59aa0a26a0b95401046bef5d02fd3aeb906448e3055e91` |

Fresh-process inference, with the tracking server already running:

```sh
uv run python scripts/predict_registered.py --input reports/tp03_reload_batch.csv --output predictions.csv
```

That process does not call `fit`. On 25 validation rows, the class predictions matched the pipeline scored during training, and the maximum absolute score difference was 0, inside the tolerance `1e-6` (`reports/tp03_reload.json`). Loading in a new process shows that the artifact, the alias, and the environment are enough. Scoring again inside the training process only shows that the object still in memory works.

An alias is a name that can later point at another version. A Python object that has already been loaded keeps the version it loaded. Another `load_model` is required to see the new target.

## 5. Restart

The server was stopped and started again from the repository root with the same command, the same SQLite file, and the same artifact directory. After the restart, the experiment still had 4 runs, `telco-churn` version 1 still had the alias `candidate`, and that alias still resolved to run `c885795e958248c9acee167d1f087bbf`. The inference command was run again. The 25 class predictions still matched, and the maximum absolute score difference was still 0.

`mlflow.db` preserves the experiment, the runs, the parameters, the metrics, the tags, the dataset records, and the registry version and alias. `mlartifacts/` preserves the logged files, including the fitted pipeline. If the database survived but the model files were lost, the run page would still show the scores and the alias, and loading the pipeline would fail. If only the model files survived, the bytes might still be on disk, but the run history, the metrics, and the `candidate` alias would be missing. Stopping the server does not delete either store.

## 6. What a classmate still needs

A run ID or `http://127.0.0.1:5000` is local to this machine. A classmate needs the database and the artifact directory, or an export of both, plus this project and the same library versions. The CSV hash does not restore the file, so they also need the original CSV. Two different train/validation allocations of that same CSV are distinguished by the SHA-256 of each split's ordered customer IDs, stored in `provenance.json`, not by the file hash and not by MLflow's dataset digest.

Receiving only `mlflow.db` is not enough to load the pipeline: the model files in `mlartifacts/` are also required.
