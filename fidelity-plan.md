# Fidelity integration — 27 November 2026
Target RX 9060 XT 16 GB, i7-7700 or Ryzen 7 5700X, 24 GB RAM. Native console profile S or X; no forced internal resolution, no deliberate shader or RT omission, no synthetic lighting or FG. Keep texture levels on demand: only materialize levels owned/mapped by the title, not an artificial LOD cap. No guarantee of full correctness. The new test log recorded up to 1854 pending draws and 1849.3 BVH drops per frame, texture reuploads and memory pressure. Existing Scarlett engine is retained because audio, menus and some geometry work on this user's hardware, and it is the only whole source archive previously inspected; no evidence proves any renderer universally best at equivalent quality.

## Subsystems and implementation
- Graphics / D3D12: retain inspected engine; enable its BVH safety gate and request real RT, ray activation/resolve. No replacement by a simulated ambient light. Known dynamic BVH correctness gaps remain; do not bypass builder guard. Series S default preserves previous console profile, X is explicit and needs more memory. Do not force scale or output.
- Shader translation: backport VIctorious 1a7d783a / VIctory #2493 half-precision inline constants to this older simulator. The wider VIctorious RDNA4 shader implementation is NOT ported; this is one compatible correctness fix. Translator source hash changes; separate caches prevent cross-profile reuse.
- Pipeline cache: record every encountered pipeline, wait up to 500 ms/frame for pending ordinary pipelines; cannot guarantee zero dropped draws. Backport VIctorious ec441ab / VIctory #1324 concurrent publication, require identical output bytes. New shader translation requires reprepare. Do not skip shaders or disable watchdog protections to raise FPS.
- CPU/GPU transfer: backport VIctory-RDNA a5886a0 single hash lookup for coalesced buffer refreshes; preserves range order. Bound workers to 4/8 at 8/16 logical CPUs. Existing parallel path retained. No performance measurement.
- Memory: use actual title texture levels and existing residency logic; avoid earlier hard 85%/1536 MiB limits; 90%/3072 MiB upstream defaults. Disable unsafe speculative texture reads, leave memory section splitting out until RT + native memory behavior tested; previous RDNA4 build remains separate.
- Audio, input, saves: unchanged because observed working.
- Safety: exact source manifest, disabled updater, pinned dependencies, signed SDK. No game content distributed. No malware certification.

## Ten-source acceptance comparison
1. VIctorious 6f90c09f7ba2cce04c9b29b7a5663a68a5e8ae9f: RDNA4 strongest published shader-coverage claim of reviewed set; port specific wave and cache fixes only; full translator not merged.
2. VIctory-RDNA c0d38c34edcdecb7e1f11a3a83ab2856fa4d8a55: ordered upload and memory optimization candidate; exact hash lookup port; broader prelude/in-place work not merged, default RT-off not adopted.
3. klbf-lab e3fd2e25ec4b0c4edf4269beec7f71f018f2dab1: RDNA4 beta benchmark on RX 9070 XT (not this hardware); no framegen, no third-party DLL or updater imported.
4. Vice-Tay fe7c6e52198f2070805ffafc4e55a7163291bad0: pipeline warm and worker concepts, no NVIDIA-specific presets or generated FPS.
5. VI-BR-PORT 2954325320735fa8b56a15e7f3e9654965e3462e: DXIL optimization candidates require equivalence tests; RT_MISS approach rejected.
6. vilocity 774d1f08098434aa5ed67fb022ba5438414036df: section-lock improvement not carried into this new baseline pending validation with RT; correctness of texture aliases desirable, no unreviewed large patch.
7. CBL VIctory 4bb264b5961bc13dea5984d71890ecef14f0ed56: endurance methodology and order-preserving buffer planning; no NVIDIA-only wave allowlist.
8. Kelvaroq 92606ea7f5da5bab74e4eee7f3045b060c7020a8: native memory/DXR claims, full implementation not public; not ported.
9. AnyXboxX 4bfb5bd85fc091a41412684f45ef4c3e2b275c88: worker pool concept; audio/input retained from Scarlett; no forced FHD, no RT-off.
10. Victory-United 006bb6d6b999245f6dc6e24d8fe69e622d288d4c: provenance and bounded profile concept; do not force 0.5 scale or cap textures aggressively.

Review after implementation: six source files altered plus disabled updater. Three narrow code backports and fidelity profile changes only. No claim that every aspect is integrated or this build outruns any of ten. Validate with same native profile, recorded FPS, pending drops, BVH drops, texture waiting, VRAM/RAM, visual comparison. CI compiles and tests logic; physical GPU/game not available. If BVH guard refuses stages, report that rather than disabling protections or pretending RT works.
