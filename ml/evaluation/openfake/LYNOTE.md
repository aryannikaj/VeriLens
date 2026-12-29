# Lynote whole-image comparison

[Lynote 0.3.0](https://github.com/lynote-ai/ai-image-detector/tree/d3f4976d36c59974a25f55a0a7850b9866d3223b) ran locally on CPU. The [pilot](README.md) supplied 64 OpenFakeTiny confirmation originals (32 generated, 32 real) and 15 additional real phone photos from Commons. These are reused samples, with unknown pretrained overlap. No fitting or cutoff tuning took place. [Scores](lynote.csv) exclude personal examples.

| Score at 0.50 | Correct / 64 | Real flagged / 32 | Generated missed / 32 | Phone photos flagged / 15 |
|---|---:|---:|---:|---:|
| VeriLens SDXL | 37 | 15 | 12 | — |
| VeriLens experimental ensemble | 51 | 1 | 12 | — |
| Nonescape Mini | 48 | 9 | 7 | 3 |
| Capcheck ViT | 42 | 19 | 3 | 14 |
| Sentry ConvNeXt | 32 | 0 | 32 | 0 |
| UnivFD | 32 | 0 | 32 | 0 |
| Ultra | 32 | 0 | 32 | 0 |

The first two rows reuse original scores from confirmation.csv. Dashes indicate missing phone comparisons in that file. This forced binary comparison differs from website decisions, which can be inconclusive. Ultra puts 80% of its weight on Sentry. Its outputs matched the weighted components within 0.00001. Keep it out of the default workflow given the missed generated images. Results apply only to these samples and input encodings.

## Rerun on this machine

The separate .local/lyn-env environment reads the existing Python 3.11 backend packages via a .pth file. Additional packages include torchvision 0.23.0, timm 1.0.22, open-clip-torch 3.2.0 and the cloned Lynote package. The script uses local files and restricted PyTorch loading. It removes MMEngine training metadata from a temporary copy of the pinned Sentry archive before loading. No API service is required.

```powershell
$py = ".local/lyn-env/Scripts/python.exe"
& $py -m pip check
& $py -m pytest -q .local/lynote/tests
foreach ($model in "mini","hf","sentry","univfd","ultra","summary") {
    & $py ml/evaluation/lynote_eval.py $model
    if ($LASTEXITCODE) { throw "Failed $model" }
}
```

For additional local examples append image paths after the detector name. Scores print to the terminal. The script also runs the benchmark. Weights and the environment are ignored by Git. The following sources were cached under .local/lyn-weights with file hashes pinned in the script.

- timm/vit_large_patch14_clip_224.openai at 18d0535469bb561bf468d76c1d73aa35156c922b, open_clip_model.safetensors
- siddharthksah/deepsafe-weights at 71706520a9e12494b3ebc24e6091f5b22b9efcaf, universalfakedetect/fc_weights.pth
- capcheck/ai-image-detection redirected to aaronkantrowitz/ai-image-detection at a6661e07d38f1a097bba07ca9415538819278f09, model.safetensors and both JSON configs
- InfImagine/Sentry_image_models at 6410dbb09d42187e25af1cca371fac25b1ea8263, epoch_15.pth and adjacent configuration from convnext_small_4xb256_fake5m-lr4e-4
- Nonescape Mini v0 from Lynote's configured CDN, saved as mini.safetensors with locally recorded digest
