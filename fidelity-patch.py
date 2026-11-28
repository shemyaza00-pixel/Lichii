# Only executed against the exact SHA256-reviewed source.
before = dict(files)
def edit(path, changes):
    raw = files[path]
    crlf = b'\r\n' in raw
    s = raw.decode('utf-8').replace('\r\n','\n')
    for old,new in changes:
        assert s.count(old)==1, (path, old[:90], s.count(old))
        s=s.replace(old,new,1)
    files[path]=(s.replace('\n','\r\n') if crlf else s).encode()

# A genuine shader correctness backport, adapted to the older whole-wave simulator.
# VIctorious 1a7d783a05a08ea4debe17a5de35849f86135e83, upstream VIctory #2493.
edit('engine/crates/scarlett-shader/src/emit/wave.rs',[
('fn simulate(insts: &[Inst], wave: u32, saved: Value) -> Left {',
'''// Inline float literals have a different representation in half precision.
fn wave_inline_constant(name: &str, c: u16) -> Option<u32> {
    if name == "v_add_f16" && (240..=248).contains(&c) {
        return Some([0x3800,0xB800,0x3C00,0xBC00,0x4000,0xC000,0x4400,0xC400,0x3118][usize::from(c-240)]);
    }
    crate::resource::inline(c)
}

fn simulate(insts: &[Inst], wave: u32, saved: Value) -> Left {'''),
('Operand::Const(c) => one(crate::resource::inline(c).map_or(Sym::Unknown, Sym::K)),',
 'Operand::Const(c) => one(wave_inline_constant(name, c).map_or(Sym::Unknown, Sym::K)),'),
('    #[test]\n    fn dpp_lanes_follow_the_isa()',
'''    #[test]
    fn fidelity_f16_inline_values() {
        assert_eq!(wave_inline_constant("v_add_f16", 128), Some(0));
        for (i, expected) in [0x3800,0xB800,0x3C00,0xBC00,0x4000,0xC000,0x4400,0xC400,0x3118].into_iter().enumerate() {
            assert_eq!(wave_inline_constant("v_add_f16", 240+i as u16), Some(expected));
            assert!(!Op::AddH.identity(expected));
        }
        assert_eq!(wave_inline_constant("v_add_f32", 240), crate::resource::inline(240));
    }

    #[test]
    fn dpp_lanes_follow_the_isa()''')
])

# VIctorious ec441ab76d746545e3cd554c1a478372173f2174 / VIctory #1324:
# Handle concurrent publication without silently accepting a different output.
edit('engine/crates/scarlett-pipeline/src/cache.rs',[
('''        let published = written.and_then(|()| std::fs::rename(&tmp, &path));
        if published.is_err() {
            let _ = std::fs::remove_file(&tmp);
        }
        published?;
        Ok(path)''',
'''        if let Err(err) = written {
            let _ = std::fs::remove_file(&tmp);
            return Err(err.into());
        }
        if let Err(err) = std::fs::rename(&tmp, &path) {
            let _ = std::fs::remove_file(&tmp);
            // Another worker can have published this entry while we converted.
            // Accept it only if its bytes equal this converter's result.
            if !std::fs::read(&path).is_ok_and(|existing| existing == output) {
                return Err(err.into());
            }
        }
        Ok(path)'''),
('    #[test]\n    fn staging_retries_collisions_without_changing_existing_files()',
'''    #[cfg(windows)]
    #[test]
    fn fidelity_concurrent_publication_accepts_only_identical_bytes() {
        use std::os::windows::fs::OpenOptionsExt;
        struct RacingUpper {
            cache: Cache,
            held: std::sync::Mutex<Option<std::fs::File>>,
            wrong: bool,
        }
        impl Converter for RacingUpper {
            fn id(&self) -> &'static str { "fidelity.test.upper" }
            fn version(&self) -> u32 { 1 }
            fn convert(&self, input: &[u8]) -> Result<Vec<u8>> {
                let output = input.to_ascii_uppercase();
                let path = self.cache.path_for(&CacheKey::new(self, input));
                std::fs::create_dir_all(path.parent().unwrap())?;
                std::fs::write(&path, if self.wrong { &b"WRONG"[..] } else { &output[..] })?;
                *self.held.lock().unwrap() = Some(std::fs::OpenOptions::new()
                    .read(true).share_mode(1).open(path)?);
                Ok(output)
            }
        }
        for wrong in [false, true] {
            let tmp = tempfile::tempdir().unwrap();
            let cache = Cache::open(tmp.path().join("cache")).unwrap();
            let conv = RacingUpper { cache: cache.clone(), held: Default::default(), wrong };
            let result = cache.get_or_convert(&conv, b"abc");
            assert_eq!(result.is_err(), wrong);
            if let Ok(path) = result { assert_eq!(std::fs::read(path).unwrap(), b"ABC"); }
        }
    }

    #[test]
    fn staging_retries_collisions_without_changing_existing_files()''')
])

# VIctory-RDNA a5886a041c210d21023f15f80fbf7937bb56f979:
# one hash lookup instead of two when accumulating ordered refresh ranges.
edit('engine/crates/scarlett-gpu/src/host.rs',[
('''        match self.index.get(&key) {
            Some(&at) => {
                let r = &mut self.refreshes[at];
                (r.1, r.2) = (r.1.min(address), r.2.max(end));
            }
            None => {
                self.index.insert(key, self.refreshes.len());
                self.refreshes.push((shadow.clone(), address, end));
            }
        }''',
'''        match self.index.entry(key) {
            std::collections::hash_map::Entry::Occupied(entry) => {
                let r = &mut self.refreshes[*entry.get()];
                (r.1, r.2) = (r.1.min(address), r.2.max(end));
            }
            std::collections::hash_map::Entry::Vacant(entry) => {
                entry.insert(self.refreshes.len());
                self.refreshes.push((shadow.clone(), address, end));
            }
        }''')
])

# Fidelity is the default. Explicitly distinguish the two console profiles.
edit('launcher/src/presets.rs',[
('pub const ALL: [&str; 4] = [STABLE, LOOK, EXPERIMENTAL, CUSTOM];',
'''pub const FIDELITY_S: &str = "fidelity-s";
pub const FIDELITY_X: &str = "fidelity-x";
pub const ALL: [&str; 6] = [FIDELITY_S, FIDELITY_X, STABLE, LOOK, EXPERIMENTAL, CUSTOM];
pub fn is_fidelity(preset: &str) -> bool {
    matches!(preset, FIDELITY_S | FIDELITY_X)
}'''),
('        EXPERIMENTAL => "Experimental",','        FIDELITY_S => "Fidelity S",\n        FIDELITY_X => "Fidelity X",\n        EXPERIMENTAL => "Experimental",'),
('        EXPERIMENTAL => "Stable plus unproven switches:', '        FIDELITY_S | FIDELITY_X => "Native console settings; real BVH lighting requested, no forced render scale, no fake ambient, wait for pipelines, full title-owned texture streaming. Experimental fidelity; no gameplay validation.",\n        EXPERIMENTAL => "Stable plus unproven switches:'),
('    if preset == EXPERIMENTAL {\n        let name = base.file_name().map(|n| format!("{}-experimental", n.to_string_lossy())).unwrap_or_else(|| "experimental".into());',
 '    if preset == EXPERIMENTAL || is_fidelity(preset) {\n        let name = base.file_name().map(|n| format!("{}-{}", n.to_string_lossy(), preset)).unwrap_or_else(|| preset.into());'),
('    "SCARLETT_RENDER_SCALE",\n];','    "SCARLETT_RENDER_SCALE",\n];'), # verify anchor (no change)
('/// Sets \x60k=v\x60, replacing an earlier value of the same variable.',
'''/// Preserve the work of the chosen console profile. No resolution override,
/// fake light, frame generation or shader omission requested.
pub fn apply_fidelity(env: &mut Vec<(&'static str, String)>, processors: usize) {
    let pipeline_workers = (processors / 2).clamp(2, 8);
    let list_workers = (processors / 2).clamp(2, 8);
    env.retain(|(k,_)| !NOT_IN_BUNDLED.contains(k) && !matches!(*k, "SCARLETT_OUTPUT" | "SCARLETT_RENDER_SCALE"));
    for (k,v) in [
        ("SCARLETT_RAY_TRACING", "1"),
        ("SCARLETT_BVH_BUILDER", "1"),
        ("SCARLETT_RT_RESOLVE", "1"),
        ("SCARLETT_ACTIVATE_RAYS", "1"),
        ("SCARLETT_BVH_QUARANTINE", "0"),
        ("SCARLETT_AMBIENT", "0"),
        ("SCARLETT_AMBIENT_AIR", "0"),
        ("SCARLETT_TEXTURE_NO_WAIT", "0"),
        ("SCARLETT_PIPELINE_WAIT_MS", "500"),
        ("SCARLETT_PIPELINE_BOOK", "1"),
        ("SCARLETT_OWN_UPSCALER", "1"),
        ("SCARLETT_UPSCALER", "title"),
        ("SCARLETT_SKIP_PIPELINES", ""),
        ("SCARLETT_PREFETCH", "0"),
        ("SCARLETT_INPLACE", "0"),
        ("SCARLETT_INPLACE_PROBE", "0"),
        ("SCARLETT_TEXTURE_ROOM_PERCENT", "90"),
        ("SCARLETT_CARD_ROOM_FOR_TARGETS_MB", "3072"),
    ] {
        set(env, k, v.into());
    }
    set(env, "SCARLETT_PIPELINE_WORKERS", pipeline_workers.to_string());
    set(env, "SCARLETT_THIN_THREADS", list_workers.to_string());
}

/// Sets \x60k=v\x60, replacing an earlier value of the same variable.'''),
('    #[test]\n    fn stable_matches_play_ps1()',
'''    #[test]
    fn fidelity_keeps_rendering_and_separates_caches() {
        let mut e = stable_env(Path::new("D:/dump"), Path::new("F:/c"));
        set(&mut e, "SCARLETT_RENDER_SCALE", "0.67".into());
        set(&mut e, "SCARLETT_OUTPUT", "1920x1080".into());
        apply_fidelity(&mut e, 8);
        for k in ["SCARLETT_RAY_TRACING", "SCARLETT_BVH_BUILDER", "SCARLETT_RT_RESOLVE", "SCARLETT_ACTIVATE_RAYS", "SCARLETT_PIPELINE_BOOK"] {
            assert_eq!(get(&e,k).as_deref(),Some("1"));
        }
        assert_eq!(get(&e,"SCARLETT_PIPELINE_WAIT_MS").as_deref(),Some("500"));
        assert!(get(&e,"SCARLETT_RENDER_SCALE").is_none());
        assert!(get(&e,"SCARLETT_OUTPUT").is_none());
        assert_eq!(get(&e,"SCARLETT_AMBIENT").as_deref(),Some("0"));
        assert_eq!(get(&e,"SCARLETT_TEXTURE_NO_WAIT").as_deref(),Some("0"));
        assert_eq!(get(&e,"SCARLETT_PIPELINE_WORKERS").as_deref(),Some("4"));
        apply_fidelity(&mut e,16);
        assert_eq!(get(&e,"SCARLETT_PIPELINE_WORKERS").as_deref(),Some("8"));
        assert_eq!(cache_for(FIDELITY_S, Path::new("F:/c")), PathBuf::from("F:/c-fidelity-s"));
        assert_eq!(cache_for(FIDELITY_X, Path::new("F:/c")), PathBuf::from("F:/c-fidelity-x"));
    }

    #[test]
    fn stable_matches_play_ps1()''')
])
edit('launcher/src/main.rs',[
('fn default_preset() -> String {\n    presets::STABLE.to_string()', 'fn default_preset() -> String {\n    presets::FIDELITY_S.to_string()'),
('        Ok(c) => c,\n        Err(_) => {\n            let _ = std::fs::rename(path, path.with_extension("json.bad"));',
'''        Ok(mut c) => {
            let c: &mut Config = &mut c;
            if c.preset == "rdna4" || c.preset == presets::STABLE {
                c.preset = presets::FIDELITY_S.into();
            }
            c
            .clone()
        },
        Err(_) => {
            let _ = std::fs::rename(path, path.with_extension("json.bad"));'''),
('        if self.config.preset == presets::CUSTOM {\n            return engine::world_args(&self.config, game);\n        }\n        vec!',
'''        if self.config.preset == presets::CUSTOM {
            return engine::world_args(&self.config, game);
        }
        if self.config.preset == presets::FIDELITY_X {
            return vec!["run".into(), game.join(GAME_EXE).display().to_string(), "--execute".into(), "--console".into(), "series-x".into()];
        }
        vec!'''),
('''        // Every run logs the GPU host at info, so a report has enough to diagnose a black or slow''',
'''        if presets::is_fidelity(&self.config.preset) {
            let processors = std::thread::available_parallelism().map(|n| n.get()).unwrap_or(8);
            presets::apply_fidelity(&mut env, processors);
        }
        // Every run logs the GPU host at info, so a report has enough to diagnose a black or slow'''),
('''            for k in presets::CLEARED {
                runtime::clear_switch(&mut cmd, k);
            }''',
'''            for k in presets::CLEARED {
                runtime::clear_switch(&mut cmd, k);
            }
            if presets::is_fidelity(&self.config.preset) {
                for k in ["SCARLETT_OUTPUT", "SCARLETT_RENDER_SCALE", "SCARLETT_AB"] {
                    runtime::clear_switch(&mut cmd, k);
                }
            }'''),
('assert_eq!(fresh.preset, presets::STABLE, "fresh install: defaults");','assert_eq!(fresh.preset, presets::FIDELITY_S, "fresh install: defaults");')
])
# Config is Clone, but don't need cloning; keep the type explicit without shadowing.
edit('launcher/src/main.rs',[
('''            let c: &mut Config = &mut c;
            if c.preset == "rdna4" || c.preset == presets::STABLE {
                c.preset = presets::FIDELITY_S.into();
            }
            c
            .clone()''',
'''            if c.preset == "rdna4" || c.preset == presets::STABLE {
                c.preset = presets::FIDELITY_S.into();
            }
            c'''),
('match serde_json::from_slice(&bytes) {','match serde_json::from_slice::<Config>(&bytes) {')
])
edit('launcher/src/pages.rs',[
('&["Stable", "Experimental", "Custom"], sel, &[idle, idle, idle], 100.',
 '&["Fidelity S", "Fidelity X", "Stable", "Look", "Experimental", "Custom"], sel, &[idle, idle, idle, idle, idle, idle], 65.')
])
# Separate artifacts and source changes; never reuse original EXEs.
changed=sorted(k for k in before if before[k]!=files[k])
assert changed==['engine/crates/scarlett-gpu/src/host.rs','engine/crates/scarlett-pipeline/src/cache.rs','engine/crates/scarlett-shader/src/emit/wave.rs','launcher/src/main.rs','launcher/src/pages.rs','launcher/src/presets.rs'], changed
files['LOCAL-BUILD-fidelity.diff']=''.join(''.join(difflib.unified_diff(before[k].decode().splitlines(True),files[k].decode().splitlines(True),fromfile='original/'+k,tofile='modified/'+k)) for k in changed).encode()
print('Fidelity patch applied:',changed)
