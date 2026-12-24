# Phase 6 · Synthetic speech detection

## Run locally

Keep the [existing PostgreSQL setup](PHASE3.md) and [FFmpeg and ffprobe configuration](PHASE5.md). No additional Python packages or database migrations are required. From the project root, run these commands in PowerShell.

```powershell
cd backend
venv/Scripts/python.exe scripts/download_audio_model.py
venv/Scripts/python.exe -m uvicorn app.main:app --reload --reload-dir app --port 8000
```

In a second terminal from the root run the following.

```powershell
cd frontend
npm.cmd run dev -- --host 127.0.0.1 --port 5180
```

Open [Audio Detection](http://127.0.0.1:5180/detect/audio) and sign in. POST /api/v1/detect/audio accepts a bearer token and one multipart field called file. GET /api/v1/detect/modules reports separate speech, ffmpeg and ffprobe states. The not_loaded state means the files are present but the first inference still needs to load and verify them. A missing dependency returns 503 with setup guidance. The public /validate/audio endpoint remains a preliminary signature check.

## Model and input

[Gary Stafford’s Apache-2.0 model card](https://huggingface.co/garystafford/wav2vec2-deepfake-voice-detector/tree/c66306024a7ede0be291e9c4558b37634782dc4e) documents the English speech training data and 2.5–13 second training range. The pinned revision is c66306024a7ede0be291e9c4558b37634782dc4e. The download script fetches only the card, configuration, feature extractor configuration and 1,262,859,296-byte safetensors weights. See the [hash manifest](backend/app/detectors/audio/manifest.json). Only initial setup needs network access. The API uses standard Transformers classes with local files only. It verifies hashes, evaluates on CPU with gradients off and caches one model per process under a lock.

The authenticated service accepts PCM WAV, MP3 and FLAC up to 10 × 1024² bytes. FFprobe checks the track, container, codec and duration. FFmpeg uses a fixed demuxer, local files, limited threads and allocation size, and mono 16 kHz float32 output. Probing and decoding time out after 8 and 15 seconds. The decoder stops at 31 seconds. MP3 header estimates have 150 ms allowance for encoder delay, but decoded recordings exceeding 480,000 samples are always rejected. A 30-second source can exceed this limit after encoding. The API rejects clips shorter than 2.5 seconds and inputs without a usable section. It does not verify speech presence.

The feature extractor supplies the sample rate, waveform normalization and attention mask. Variable-length inputs need no fixed padding. Longer recordings are divided into the minimum number of nearly equal non-overlapping sections of at most 13 seconds. Sections with waveform standard deviation below 0.0001 are skipped before normalization. The model configuration maps class 0 to real and class 1 to fake. The report gives the arithmetic mean of softmax scores for the configured fake class across usable sections.

The result is always inconclusive. Scores are uncalibrated and cannot establish authenticity, identity or cloning. Music and effects are outside the intended use. Noise, compression, accents, language and unfamiliar generators can affect the score. No audio-specific decision thresholds have been evaluated.

The shared inference slot limits concurrency with image and video work. Temporary uploads are deleted on success and failure. Decoded samples stay in memory. History retains the filename, file metadata, status and report including model revision, elapsed time and section counts. Pre-inference validation rejections create no report. Inference failures after processing starts are marked failed.

## Verification commands

Use the isolated test database. Supply an authorized speech file via AUDIO_SMOKE for the optional real-model tests. The local fixture used here is [LibriSpeech](https://openslr.org/12) utterance 5703-47212-0000 by Panayotov, Chen, Povey and Khudanpur, [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), downloaded from [librosa](https://librosa.org/data/audio/5703-47212-0000.ogg), checksum verified and transcoded to FLAC. The local fixture stays separate from temporary uploads.

```powershell
# From the project root
$env:AUDIO_SMOKE=(Resolve-Path .local/speech-smoke.flac).Path
$env:VIDEO_SMOKE=(Resolve-Path .local/video-smoke.mp4).Path
cd backend
venv/Scripts/python.exe -m pytest -q
cd ../frontend
npm.cmd run build
npm.cmd run smoke
```

## Observed results

All 113 backend tests passed with both smoke inputs enabled and one existing Starlette TestClient deprecation warning. The production build and Chrome integration tests passed. Chrome verified the speech upload, dashboard count, and matching historical report without audio, plus existing image and video flows.

The 14.84-second human reading produced a mean synthetic speech score of 0.6315925 over two sections with zero skipped. Cold CPU processing including model load took 20.32 seconds. The classification was inconclusive. This one recording verifies the pipeline only. Its score also illustrates the risk of treating a score above 0.5 as proof of synthetic speech.
