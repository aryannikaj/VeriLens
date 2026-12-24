# Portrait pilot v1

These are educational benchmark fixtures, separate from user uploads. Do not use subject identities as features. A predicted label is a model output only. No pictured person or organization endorses VeriLens.

The four negative examples are photographs credited to NASA/Bill Ingalls. They are the April 2026 NHQ results in the retrieved [NASA portrait catalog](https://images-api.nasa.gov/search?q=portrait&media_type=image&year_start=2026&year_end=2026&page_size=100). The large JPEG renditions are used for local educational evaluation under [NASA image and media guidelines](https://www.nasa.gov/nasa-brand-center/images-and-media/). Retain the credit and check restrictions before redistribution or commercial use, particularly for identifiable people.

- [NHQ202604070001](https://images-assets.nasa.gov/image/NHQ202604070001/NHQ202604070001~large.jpg)
- [NHQ202604070020](https://images-assets.nasa.gov/image/NHQ202604070020/NHQ202604070020~large.jpg)
- [NHQ202604090001](https://images-assets.nasa.gov/image/NHQ202604090001/NHQ202604090001~large.jpg)
- [NHQ202604090002](https://images-assets.nasa.gov/image/NHQ202604090002/NHQ202604090002~large.jpg)

The positive examples are the four row-major quadrants of generated.png, an original contact sheet created with OpenAI imagegen for Phase 4. It depicts fictional adults in distinct settings. The generator version and generation seed were not supplied. The evaluation seed 42 is unrelated to generation. All eight examples were fixed before scoring. The four generated examples share a batch and cannot be assumed independent. These examples test synthesis only. Source hashes and selected boxes are in the prediction CSVs. Transforms are applied in memory without changing the originals.
