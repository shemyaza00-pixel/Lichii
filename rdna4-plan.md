# RDNA4 integration: reviewed plan and post-patch acceptance matrix
Target RX 9060 XT 16 GB; 5700X (16 logical CPUs) / i7-7700 (8); 24 GB RAM target. Series S, 1080p output, 0.67 render scale. No performance result asserted. No frame generation. Preserve existing renderer and updater disabled. All source is pinned and verified against user's reviewed source. Stable remains an A/B fallback. No game files included.

Compared pinned upstreams (2026-11-27):
- Vice-Tay fe7c6e52198f2070805ffafc4e55a7163291bad0: pipeline worker and cache concept, adaptive profile, present in patch; not their pipeline implementation.
- VIctory-RDNA c0d38c34edcdecb7e1f11a3a83ab2856fa4d8a55: render scale and native submission; profile and existing engine only; no unverified barrier port.
- VI-BR-PORT 2954325320735fa8b56a15e7f3e9654965e3462e: pipeline book enabled; DXIL transforms NOT merged (requires correctness tests).
- vilocity 774d1f08098434aa5ed67fb022ba5438414036df: native Windows section-lock mitigation adapted in xmem.rs, 2 MiB segments, opt-in, unsplit fallback, cross-boundary test. Original findings credited to RyanCase94, CuteBooty and KainanP. See fxceless/victory-fork #1089, #1274 and Marvisak/VIctory #3177.
- CBL VIctory 4bb264b5961bc13dea5984d71890ecef14f0ed56: Series S/1080p and warmed pipeline cache; not their full copy path.
- klbf-lab e3fd2e25ec4b0c4edf4269beec7f71f018f2dab1: residency tuning; no AMD shader or framegen code imported.
- Kelvaroq 92606ea7f5da5bab74e4eee7f3045b060c7020a8: separate memory architecture not merged; preserve residency pressure control and avoid experimental in-place memory.
- AnyXboxX 4bfb5bd85fc091a41412684f45ef4c3e2b275c88: adaptive worker counts (3/6), not full worker implementation.
- Victory-United 006bb6d6b999245f6dc6e24d8fe69e622d288d4c: bounded VRAM profile (85%, 1536 MiB buffer budget), no blind stacking of patches.
- VIctorious 6f90c09f7ba2cce04c9b29b7a5663a68a5e8ae9f: Series S, 0.67 scale, memory budget; retain 3072 MiB render-target room for this base, not all descriptor/shader changes.

Post-patch review: only 4 new source changes plus disabled updater. All named runtime settings checked in source; not a guarantee of performance. Unit tests verify thread selection, cache separation, segmented physical allocation and cross-boundary writes; no game, GPU, malware sandbox or independent runtime test on target hardware. Keep Defender enabled. If old launcher config is retained, select RDNA 4 explicitly. Stable fallback for regressions. Compare same route, resolution, warm caches and frametime/VRAM/RAM/1% lows on both presets. Avoid frame generation while measuring. Full integration of incompatible or unpublished features remains out of scope.
