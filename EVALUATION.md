# Evaluation report

Run `python3 evaluate.py` with Ollama and Qwen 2.5 3B. Two prompt variants replay the same 30 synthetic records with identical score thresholds. The classification denominator is 27. The routing denominator is 30. Three cross-channel duplicates are included.

| Prompt | Accuracy | Hot recall | Correct routing | Cross-channel matches | Mean latency |
|---|---:|---:|---:|---:|---:|
| v1 | 59.3% | 54.5% | 19/30 | 3/3 | 1.56 s |
| v2 | 85.2% | 100.0% | 26/30 | 3/3 | 1.79 s |

See `results.json` for the confusion matrices, class precision and recall, and extraction accuracy for four manually labelled fields. Local model inference incurs no API charge. The measurement excludes hardware and energy.

## Failure analysis

V1 missed explicit technology interest in several Warm cases and left five Hot rows below threshold, including duplicates. V2 expanded the instructions on authority, urgency, and noisy phrasing. This recovered the Hot cases. V2 still overqualified two incomplete Warm rows and classified the greeting and generic project enquiry as Warm. The per-case results retain these errors.

Use V2 for the pilot because Hot recall is the priority. Review false positives and test on a separately labelled dataset before using the measured recall as an operational estimate.
