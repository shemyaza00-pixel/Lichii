# Executed only after the exact reviewed source manifest is verified.
# files maps path to original bytes; updater has already been disabled.
before = dict(files)
def edit(path, changes):
    raw = files[path]
    crlf = b'\r\n' in raw
    s = raw.decode('utf-8').replace('\r\n','\n')
    for old, new in changes:
        assert s.count(old) == 1, (path, old[:100], s.count(old))
        s = s.replace(old, new, 1)
    files[path] = (s.replace('\n','\r\n') if crlf else s).encode('utf-8')

edit('engine/crates/scarlett-hle/src/modules/xmem.rs', [
('''    if count.is_null() || pages.is_null() {
        return 0;
    }
    // SAFETY: checked non-null.
    let n = unsafe { *count };
    let Some(size) = n.checked_mul(PAGE).filter(|&s| s > 0) else {
        return 0;
    };''',
'''    // Native Windows section-lock mitigation adapted from vilocity xmem.rs,
    // commit 774d1f08098434aa5ed67fb022ba5438414036df (GPL-3.0).
    // Original findings: RyanCase94, CuteBooty and KainanP.
    // Keep old behavior unless explicitly selected; Wine stays unchanged.
    let per = if on_wine() {
        usize::MAX
    } else {
        std::env::var("SCARLETT_SECTION_MB").ok()
            .and_then(|v| v.parse::<usize>().ok())
            .filter(|&mb| mb > 0 && mb <= 1024)
            .map(|mb| mb * MIB / PAGE)
            .unwrap_or(usize::MAX)
    };
    allocate_physical_pages(flags, count, pages, per)
}

fn allocate_physical_pages(
    flags: u64, count: *mut usize, pages: *mut usize, per: usize,
) -> BOOL {
    if count.is_null() || pages.is_null() {
        return 0;
    }
    // SAFETY: checked non-null.
    let n = unsafe { *count };
    let Some(_size) = n.checked_mul(PAGE).filter(|&s| s > 0) else {
        return 0;
    };
    let per = per.max(1).min(n);
    let mut sections = Vec::with_capacity(n.div_ceil(per));
    for start in (0..n).step_by(per) {
    let n = (n - start).min(per);
    let size = n * PAGE;'''),
('''    let section = Arc::new(Section {
        handle,
        pages: n,
        window: std::sync::OnceLock::new(),
        committed: (0..n.div_ceil(64)).map(|_| std::sync::atomic::AtomicU64::new(0)).collect(),
    });
    let mut table = page_table_mut();''',
'''    sections.push(Arc::new(Section {
        handle,
        pages: n,
        window: std::sync::OnceLock::new(),
        committed: (0..n.div_ceil(64)).map(|_| std::sync::atomic::AtomicU64::new(0)).collect(),
    }));
    }
    let mut table = page_table_mut();'''),
('''            section: section.clone(),
            index,
        };
        table.pages.insert(first + index * FRAMES, slice);''',
'''            section: sections[index / per].clone(),
            index: index % per,
        };
        table.pages.insert(first + index * FRAMES, slice);'''),
('''    #[test]
    fn runs_group_consecutive_pages_of_one_allocation()''',
'''    #[test]
    fn rdna4_split_sections_preserve_bytes() {
        let (mut pages, mut n) = ([0usize; 5], 5usize);
        assert_eq!(allocate_physical_pages(0, &mut n, pages.as_mut_ptr(), 2), 1);
        assert_eq!(n, 5);
        let lengths = runs(&pages, 0, 5 * PAGE).unwrap().iter()
            .map(|(_, n)| *n).collect::<Vec<_>>();
        assert_eq!(lengths, vec![2, 2, 1]);
        let data = [11u8, 22, 33, 44, 55, 66, 77, 88];
        assert!(write_physical(&pages, 2 * PAGE - 4, &data));
        assert_eq!(&page_bytes(pages[1])[PAGE-4..], &data[..4]);
        assert_eq!(&page_bytes(pages[2])[..4], &data[4..]);
        assert_eq!(XMemFreePhysicalPages(5, pages.as_ptr()), 1);
    }

    #[test]
    fn rdna4_unsplit_remains_compatible() {
        let (mut pages, mut n) = ([0usize; 3], 3usize);
        assert_eq!(allocate_physical_pages(0, &mut n, pages.as_mut_ptr(), usize::MAX), 1);
        let lengths = runs(&pages, 0, 3 * PAGE).unwrap().iter()
            .map(|(_, n)| *n).collect::<Vec<_>>();
        assert_eq!(lengths, vec![3]);
        assert_eq!(XMemFreePhysicalPages(3, pages.as_ptr()), 1);
    }

    #[test]
    fn runs_group_consecutive_pages_of_one_allocation()''')
])
edit('launcher/src/presets.rs', [
('pub const ALL: [&str; 4] = [STABLE, LOOK, EXPERIMENTAL, CUSTOM];',
 'pub const RDNA4: &str = "rdna4";\npub const ALL: [&str; 5] = [RDNA4, STABLE, LOOK, EXPERIMENTAL, CUSTOM];'),
('        EXPERIMENTAL => "Experimental",','        RDNA4 => "RDNA 4",\n        EXPERIMENTAL => "Experimental",'),
('        LOOK => "Stable plus the picture fixes','        RDNA4 => "RX 9060 XT: Series S, 1080p output, 0.67 scale, adaptive workers, pipeline cache, memory budget and split sections. Experimental; Stable is the fallback.",\n        LOOK => "Stable plus the picture fixes'),
('    if preset == EXPERIMENTAL {\n        let name = base.file_name().map(|n| format!("{}-experimental", n.to_string_lossy())).unwrap_or_else(|| "experimental".into());',
 '    if preset == EXPERIMENTAL || preset == RDNA4 {\n        let name = base.file_name().map(|n| format!("{}-{}", n.to_string_lossy(), preset)).unwrap_or_else(|| preset.into());'),
('/// Sets \x60k=v\x60, replacing an earlier value of the same variable.',
'''/// Hardware profile, applied after the general tuning options. Stable remains unchanged.
pub fn apply_rdna4(env: &mut Vec<(&'static str, String)>, processors: usize) {
    let workers = (processors.saturating_mul(3) / 8).clamp(1, 6);
    for (k,v) in [
        ("SCARLETT_OUTPUT", "1920x1080"),
        ("SCARLETT_RENDER_SCALE", "0.67"),
        ("SCARLETT_UPSCALER", "title"),
        ("SCARLETT_OWN_UPSCALER", "1"),
        ("SCARLETT_RAY_TRACING", "0"),
        ("SCARLETT_BVH_BUILDER", "0"),
        ("SCARLETT_PIPELINE_BOOK", "1"),
        ("SCARLETT_CARD_BUFFERS_MB", "1536"),
        ("SCARLETT_CARD_ROOM_FOR_TARGETS_MB", "3072"),
        ("SCARLETT_TEXTURE_ROOM_PERCENT", "85"),
        ("SCARLETT_PREFETCH", "0"),
        ("SCARLETT_INPLACE", "0"),
        ("SCARLETT_INPLACE_PROBE", "0"),
        ("SCARLETT_SECTION_MB", "2"),
    ] {
        set(env, k, v.into());
    }
    for (k,v) in [
        ("SCARLETT_PIPELINE_WORKERS", workers),
        ("SCARLETT_THIN_THREADS", workers),
        ("SCARLETT_UNDER_THREADS", (workers * 2 / 3).max(1)),
        ("SCARLETT_LAND_THREADS", (workers / 2).max(1)),
    ] {
        set(env, k, v.to_string());
    }
}

/// Sets \x60k=v\x60, replacing an earlier value of the same variable.'''),
('    #[test]\n    fn stable_matches_play_ps1()', '''    #[test]
    fn rdna4_profile_tracks_cpu_and_isolates_cache() {
        let mut e = stable_env(Path::new("D:/dump"), Path::new("F:/c"));
        assert!(get(&e, "SCARLETT_SECTION_MB").is_none());
        apply_rdna4(&mut e, 8);
        assert_eq!(get(&e, "SCARLETT_PIPELINE_WORKERS").as_deref(), Some("3"));
        apply_rdna4(&mut e, 16);
        assert_eq!(get(&e, "SCARLETT_PIPELINE_WORKERS").as_deref(), Some("6"));
        assert_eq!(get(&e, "SCARLETT_RAY_TRACING").as_deref(), Some("0"));
        assert_eq!(get(&e, "SCARLETT_SECTION_MB").as_deref(), Some("2"));
        assert_eq!(get(&e, "SCARLETT_RENDER_SCALE").as_deref(), Some("0.67"));
        assert_eq!(cache_for(RDNA4, Path::new("F:/c")), PathBuf::from("F:/c-rdna4"));
        assert_eq!(e.iter().map(|(k,_)| k).collect::<std::collections::HashSet<_>>().len(), e.len());
    }

    #[test]
    fn stable_matches_play_ps1()''')
])
edit('launcher/src/main.rs', [
('fn default_preset() -> String {\n    presets::STABLE.to_string()', 'fn default_preset() -> String {\n    presets::RDNA4.to_string()'),
('assert_eq!(fresh.preset, presets::STABLE, "fresh install: defaults");','assert_eq!(fresh.preset, presets::RDNA4, "fresh install: defaults");'),
('''        // Every run logs the GPU host at info, so a report has enough to diagnose a black or slow''',
'''        if self.config.preset == presets::RDNA4 {
            let processors = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(8);
            presets::apply_rdna4(&mut env, processors);
        }
        // Every run logs the GPU host at info, so a report has enough to diagnose a black or slow''')
])
edit('launcher/src/pages.rs', [
('&["Stable", "Experimental", "Custom"], sel, &[idle, idle, idle], 100.',
 '&["RDNA 4", "Stable", "Look", "Experimental", "Custom"], sel, &[idle, idle, idle, idle, idle], 66.')
])
# Fail closed if a profile switch is absent from the runtime source.
runtime = b'\n'.join(v for k,v in files.items() if k.startswith('engine/') and k.endswith('.rs'))
for k in ['SCARLETT_OUTPUT','SCARLETT_RENDER_SCALE','SCARLETT_UPSCALER','SCARLETT_OWN_UPSCALER','SCARLETT_RAY_TRACING','SCARLETT_BVH_BUILDER','SCARLETT_PIPELINE_BOOK','SCARLETT_CARD_BUFFERS_MB','SCARLETT_CARD_ROOM_FOR_TARGETS_MB','SCARLETT_TEXTURE_ROOM_PERCENT','SCARLETT_PREFETCH','SCARLETT_INPLACE','SCARLETT_INPLACE_PROBE','SCARLETT_SECTION_MB','SCARLETT_PIPELINE_WORKERS','SCARLETT_THIN_THREADS','SCARLETT_UNDER_THREADS','SCARLETT_LAND_THREADS']:
    assert k.encode() in runtime, k
changed = sorted(k for k in before if files[k] != before[k])
assert changed == ['engine/crates/scarlett-hle/src/modules/xmem.rs','launcher/src/main.rs','launcher/src/pages.rs','launcher/src/presets.rs'], changed
files['LOCAL-BUILD-rdna4.diff'] = ''.join(''.join(difflib.unified_diff(before[k].decode().splitlines(True),files[k].decode().splitlines(True),fromfile='original/'+k,tofile='modified/'+k)) for k in changed).encode()
print('RDNA4 patch applied to', changed)
