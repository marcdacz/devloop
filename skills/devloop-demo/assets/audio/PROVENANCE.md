# DevLoop jazz piano loop provenance

`jazz-piano-loop.ogg` is an original procedural composition created for DevLoop
by the deterministic generator in `skills/devloop-demo/scripts/generate_jazz_loop.py`
(fixed seed `20261220`; no samples, recordings, loops or third-party audio were
used).

- Composition: 4 bars at 90 BPM, 16 beats = 10.6667 s, Dm9 | G13 | Cmaj9 | Am9
- AIFF/WAV synthesis: Python standard library; encoding: FFmpeg `libvorbis` `-q:a 5`
- Format: Ogg Vorbis, 44.1 kHz stereo, 151,472 bytes
- SHA-256 (bundled file identity): `a0063a67c3206d58d3009679549b7ccf86c98508596a449b66af932c1028bcb5`
- Copyright / licence: dedicated to the public domain under CC0 1.0 Universal
  (see `LICENSE-CC0.txt`); attribution is not required.
- Redistribution: proven redistributable under CC0; no attribution or royalties
  are required. The file is short and loops seamlessly at its exact sample length.

Determinism is limited to synthesis: with the fixed seed, re-running the
generator reproduces the same composition, format and length, but the Ogg Vorbis
container bytes/serial can vary between encodes, so a re-generated file's
SHA-256 may differ. The SHA-256 recorded above identifies the bundled asset, not
a reproducible hash of any future regeneration.

The demo render CLI copies nothing automatically: copy this file into the demo
artifact directory (for example `.devloop/<task>/demo/audio/jazz-piano-loop.ogg`)
and set the confined config path, for example:

```toml
[demo.music]
enabled = true
path = "audio/jazz-piano-loop.ogg"
license = "CC0-1.0"
```

Music is disabled by default. When narration is enabled, music ducks during
actual narration intervals and returns to its base level afterwards; without
narration it stays at a constant background level.
