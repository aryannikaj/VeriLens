# General · portrait-pilot-v1

All four April 2026 NASA HQ portraits returned by the portrait search, plus all four panels of one new imagegen contact sheet. Fixed before scoring. No random draw or threshold fitting.

Tiny convenience set. One photographer, one generation batch, differing framing and file formats. Sources postdate both model revisions, but identity overlap with training is unknown. No face swaps or inpainting represented.

Binary metrics use scored inputs at 0.5. Zero divisions for precision, recall and F1 use zero. Coverage includes all inputs. No face means abstention. Selective accuracy excludes abstentions. Preliminary cutoffs (0.2, 0.8).

Each row below reuses the same sources. Variants are paired stress tests, never additional independent samples.

|Variant|Scored / total|Accuracy|Precision|Recall|F1|AUC|FPR|FNR|Abstain|Coverage|Selective accuracy|
|---|---|---|---|---|---|---|---|---|---|---|---|
|baseline|8 / 8|0.500|0.000|0.000|0.000|0.688|0.000|1.000|0.000|1.000|0.500|
|jpeg65|8 / 8|0.500|0.000|0.000|0.000|0.750|0.000|1.000|0.000|1.000|0.500|
|resize512|8 / 8|0.500|0.000|0.000|0.000|0.688|0.000|1.000|0.000|1.000|0.500|
|resize256|8 / 8|0.500|0.000|0.000|0.000|0.438|0.000|1.000|0.000|1.000|0.500|
|blur1|8 / 8|0.500|0.000|0.000|0.000|0.625|0.000|1.000|0.000|1.000|0.500|
|center90|8 / 8|0.500|0.000|0.000|0.000|0.750|0.000|1.000|0.000|1.000|0.500|
