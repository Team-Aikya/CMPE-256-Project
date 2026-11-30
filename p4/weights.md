# P4 Model Weights (`p4/weights/`)

Trained weights are gitignored (`p4/weights/` stays out of git per `COMMON.md` section 9.10).

## Fallback Guarantee (No Weights Required)
`DiseaseClassifier` loads weights **lazily**. If no weights file is present under `p4/weights/`, it catches `FileNotFoundError` and automatically falls back to `p4/baseline.py:BaselineClassifier` (`evidence["backend"] = "baseline"`). Teammates and CI do **not** need the weights file to pass `STRICT=1 make test-p4`, `make test-integration MEMBER=p4`, or `make test-all`.

## Where to Get the Trained Weights
- **Model file:** `p4/weights/model.joblib` (~2.51 MB, `HistGradientBoostingClassifier` multi-label bundle trained on `data/p4`, test 4-class macro-F1 = `0.794`, 3-visual macro-F1 = `0.757`).
- **Shared team drive link:** [CMPE-256 Shared Drive (`model.joblib`)](https://drive.google.com/drive/folders/0AJCk1IlRQgjxUk9PVA)

## How to Place Them
1. Download `model.joblib` from the shared team drive link above.
2. Place it at:
   ```
   p4/weights/model.joblib
   ```
3. Verify it loads by running:
   ```bash
   REAL=disease python scripts/eval.py
   ```
   and checking that `evidence["backend"]` reports `"model"` on real clips.

## Reproducing Locally
If you have the raw datasets under `resources/disease_images/`:
```bash
python -m p4.data_prep
python -m p4.train
python -m p4.eval_classifier
```

