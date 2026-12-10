use std::fs;
use std::io::{self, Write};
use std::os::unix::fs::OpenOptionsExt;
use std::path::{Path, PathBuf};
use std::sync::atomic::{AtomicU64, Ordering};
use std::sync::Mutex;
use std::time::{Duration, Instant};

// A client replacement can briefly overlap teardown of the previous capture.
static NEXT_STREAM: AtomicU64 = AtomicU64::new(1);
static LAST_PUBLISHER: Mutex<u64> = Mutex::new(0);

/// One small snapshot in the user's runtime directory. Only managed servers
/// opt in, and a static desktop generates no periodic writes.
pub(super) struct StreamStats {
    path: Option<PathBuf>,
    id: u64,
    since: Instant,
    last_frame: Option<Instant>,
    format: Option<(&'static str, &'static str)>,
    frames: u32,
    encode_time: Duration,
}

impl StreamStats {
    pub(super) fn new() -> Self {
        Self {
            path: std::env::var_os("HYPR_RDP_STATS_DIR").map(|dir| {
                PathBuf::from(dir).join(format!("hyperfusion-rdp-{}.json", std::process::id()))
            }),
            id: NEXT_STREAM.fetch_add(1, Ordering::Relaxed),
            since: Instant::now(),
            last_frame: None,
            format: None,
            frames: 0,
            encode_time: Duration::ZERO,
        }
    }

    pub(super) fn sent(
        &mut self,
        width: u32,
        height: u32,
        codec: &'static str,
        encoder: &'static str,
        encode: Option<Duration>,
    ) {
        let Some(path) = &self.path else { return };
        let now = Instant::now();
        let first = self.format != Some((codec, encoder))
            || self
                .last_frame
                .is_none_or(|last| now.duration_since(last) > Duration::from_secs(3));
        self.last_frame = Some(now);
        if first {
            self.since = now;
            self.frames = 0;
            self.encode_time = Duration::ZERO;
            self.format = Some((codec, encoder));
        }
        self.frames += 1;
        self.encode_time += encode.unwrap_or_default();
        let elapsed = now.duration_since(self.since);
        if !first && elapsed < Duration::from_secs(1) {
            return;
        }
        let mut publisher = LAST_PUBLISHER.lock().unwrap_or_else(|e| e.into_inner());
        if self.id < *publisher {
            self.path = None;
            return;
        }
        *publisher = self.id;
        let snapshot = serde_json::json!({
            "pid": std::process::id(), "width": width, "height": height,
            "codec": codec, "encoder": encoder,
            "fps": if first { None } else { Some(f64::from(self.frames) / elapsed.as_secs_f64()) },
            "encode_ms": encode.map(|_| self.encode_time.as_secs_f64() * 1000.0 / f64::from(self.frames)),
        });
        if let Err(error) = write_snapshot(path, &snapshot) {
            tracing::debug!(%error, "Stream statistics unavailable");
        }
        self.since = now;
        self.frames = 0;
        self.encode_time = Duration::ZERO;
    }
}

fn write_snapshot(path: &Path, snapshot: &serde_json::Value) -> io::Result<()> {
    let temp = path.with_extension("tmp");
    let mut out = fs::OpenOptions::new()
        .create(true)
        .truncate(true)
        .write(true)
        .mode(0o600)
        .open(&temp)?;
    out.write_all(snapshot.to_string().as_bytes())?;
    fs::rename(temp, path)
}

impl Drop for StreamStats {
    fn drop(&mut self) {
        if let Some(path) = self.path.as_ref().filter(|_| self.last_frame.is_some()) {
            let publisher = LAST_PUBLISHER.lock().unwrap_or_else(|e| e.into_inner());
            if self.id == *publisher {
                let _ = fs::remove_file(path);
            }
        }
    }
}

#[cfg(test)]
mod tests {
    use super::*;

    #[test]
    fn reports_successful_frames_resets_after_idle_and_removes_disconnected_stream() {
        let folder =
            std::env::temp_dir().join(format!("hypr-rdp-stats-test-{}", std::process::id()));
        fs::create_dir(&folder).unwrap();
        let path = folder.join("stream.json");
        let read =
            || serde_json::from_slice::<serde_json::Value>(&fs::read(&path).unwrap()).unwrap();
        let mut stats = StreamStats::new();
        stats.path = Some(path.clone());
        stats.sent(640, 480, "Bitmap", "software", None);
        assert!(read()["fps"].is_null());
        stats.sent(
            1280,
            720,
            "AVC420",
            "openh264",
            Some(Duration::from_millis(3)),
        );
        assert_eq!(read()["width"], 1280);
        assert_eq!(read()["encode_ms"], 3.0);
        stats.since = Instant::now() - Duration::from_secs(1);
        stats.sent(
            1280,
            720,
            "AVC420",
            "openh264",
            Some(Duration::from_millis(5)),
        );
        assert!(read()["fps"].as_f64().unwrap() > 0.0);
        assert_eq!(read()["encode_ms"], 5.0);
        stats.last_frame = Some(Instant::now() - Duration::from_secs(60));
        stats.sent(
            1280,
            720,
            "AVC420",
            "openh264",
            Some(Duration::from_millis(8)),
        );
        assert!(read()["fps"].is_null());
        let mut next = StreamStats::new();
        next.path = Some(path.clone());
        next.sent(
            1920,
            1080,
            "AVC420",
            "vaapi",
            Some(Duration::from_millis(2)),
        );
        drop(stats);
        assert_eq!(read()["encoder"], "vaapi");
        drop(next);
        assert!(!path.exists());
        fs::remove_dir(folder).unwrap();
    }
}
