# Ryan · CAPS-09B15

Independent integration on the Cinematic Runtime at `ba9ab28d0b1d094bc95b01d39850d47b93ab277e`. The supplied Ryan scene, atlas and room are kept here for provenance and reproducibility. The standalone page uses the real shared Cinematic Runtime Lab host.

## Reproduce

From the repository root, use Node.js 22 or newer and install esbuild with `npm install --no-save --no-package-lock esbuild@0.25.12`. Run `node examples/ryan-integration/build.mjs` and open `dist/qarton-ryan-caps09b15.html`. From an exported source archive, set `QARTON_PREVIEW_COMMIT` to the archive's commit when building.

To regenerate the calibrated atlas and scene, install Pillow and NumPy and run `python examples/ryan-integration/calibrate.py`. The source scene has eleven tiles. The calibrated front view has thirteen tiles, including neutral brow patches from the original head. The neutral eyes and closed mouth preserve the original head pixels. Other shapes reuse the supplied ink over the locally filled skin.

Install Playwright and Chromium, then run `python examples/ryan-integration/audit.py` with Pillow installed. It opens the standalone file offline, seeks through the Tunisian line and its pauses, captures real Canvas frames and runs a five-minute playback loop. Set `CHROMIUM_PATH` to use an existing Chromium binary. `npm test` covers the base engine.
