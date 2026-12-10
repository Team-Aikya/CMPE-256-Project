# Submission guide: where every requirement lives

Start with the [README](../README.md). This page maps each item of the assignment to the file that satisfies it, and says plainly
what is still open.

## Deliverables

| Requirement | Where | Status |
|---|---|---|
| README with details | [`README.md`](../README.md) | done |
| Project paper (abstract, introduction, related work, data, methods, experiments, conclusion) | [`docs/paper/AquaWatch_Paper.pdf`](paper/AquaWatch_Paper.pdf), source [`.md`](paper/AquaWatch_Paper.md), references [`references.md`](paper/references.md) | done; author names to fill in |
| Presentation deck (PowerPoint) | [`docs/presentation/AquaWatch_Deck.pptx`](presentation/AquaWatch_Deck.pptx) | done |
| Presentation video (5 to 15 min) | `docs/presentation/` (not made yet; script: [`presentation_script.md`](presentation_script.md)) | **open: record it and add the file or link** |
| Methodology (CRISP-DM) | [`docs/methodology/CRISP-DM.md`](methodology/CRISP-DM.md) | done |
| Runnable app with retrain and infer | `make setup`, `streamlit run p1/app.py`; retrain: [`docs/RETRAIN.md`](RETRAIN.md) | infer done; retrain needs the datasets (not in git) |
| Production demo of the website | [`docs/DEPLOY_HANDOFF.md`](DEPLOY_HANDOFF.md), `deploy/` | deployed and verified once, then taken down; redeploy before grading |
| Production pipeline (train, eval) | [`.github/workflows/`](../.github/workflows/) (`ci.yml`, `pipeline.yml`) | written and syntax-checked; **not yet run on GitHub** |
| Evaluation dashboards (TensorBoard) | `make tensorboard`; [`scripts/log_tensorboard.py`](../scripts/log_tensorboard.py) | done |
| Model evaluation and metrics, visualizations | [`docs/metrics/`](metrics/README.md) and `docs/metrics/figures/` | done; confusion matrix, ROC and PR need `make retrain` |
| Documentation of why each parameter was chosen (loss, activation, normalization, augmentation) | the app tab **Model & metrics**, [`p1/model_info.py`](../p1/model_info.py), paper section 4 | done |
| Inputs, outputs and key metrics | app tab **Model & metrics**; paper sections 3 and 4 | done |
| Ablation studies and tuning | [`scripts/run_ablations.py`](../scripts/run_ablations.py), `make autotune`; paper section 5 | done |
| Source code | whole repository | done |

## Rubric sections and the paper

| Paper section | Weight | File |
|---|---|---|
| Title, authors, abstract (at most 300 words) | | `docs/paper/AquaWatch_Paper.md` |
| 1 Introduction | 10% | same |
| 2 Related work | 10% | same, with verified references |
| 3 Data | 10% | same, plus `p4/DATASET.md`, `resources/SOURCES.md` |
| 4 Methods | 30% | same, plus `docs/architecture.md` |
| 5 Experiments and results | 30% | same, plus `docs/metrics/` |
| 6 Conclusion | 5% | same |
| Supplementary material | | code, deck, `docs/report/AquaWatch_Project_Report.pdf` (the longer earlier report) |

## Open items for the team (honest list)

1. **Record the 5 to 15 minute video** and add it to the repository (or a link). The script is ready.
2. **Fill in the author names** in the paper and the deck.
3. **Retrain on a machine that has the disease datasets** (`make retrain`), so the confusion matrix, ROC, precision-recall and
   calibration figures can be produced, and so the classifier results in the paper are recomputed in this repository instead of
   copied from the earlier report. Until then they are labeled as recorded.
4. **Redeploy the website** shortly before grading and put the URL in the README (cloud billing was closed; see the handoff doc).
5. **Run the GitHub Actions workflows once** and fix anything that differs from the local setup.
6. **Make the GitHub repository public** and open it in a private browser window to confirm it loads without login.
7. **Read the paper once** for wording the team is not comfortable defending, and check the references list. Similarity checking
   is used on this assignment: the text is written for this project, and the related-work notes are in our own words.
