"""Reject deliberately incomplete release evidence using memory-only read overrides."""
import contextlib
import hashlib
import io
import json
import runpy
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
VERSION = sys.argv[1] if len(sys.argv) > 1 else json.loads((ROOT / "foundation/package.json").read_text("utf-8"))["version"]
assert VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"}
CHECKER = ROOT / "scripts/verify-release.py"
FINAL = ROOT / "foundation/evidence" / VERSION
original_read = Path.read_text
original_write = Path.write_text
original_argv = sys.argv[:]


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


cases = [
    ("missing_d_cross_round", FINAL / "integration-cross.json", lambda value: value["rounds"].pop()),
    ("wrong_full_preview_sha", FINAL / "integration-cross.json", lambda value: value["rounds"][0].update(rendered_preview_sha256="0" * 64)),
    ("wrong_final_apk", ROOT / f"apps/android/evidence/{VERSION}/verification.json", lambda value: value.update(apk_sha256="0" * 64)),
    ("wrong_agent3_golden_count", FINAL / "verification.json", lambda value: value["agent_workflows"].update(shared_valid=13)),
    ("wrong_backend_source", FINAL / "agent-integration.json", lambda value: value["source_sha256"].update({"foundation/server.mjs": "0" * 64})),
    ("unpassed_d_cross_check", FINAL / "integration-cross.json", lambda value: value["checks"].update(no_write_before_confirmation=False)),
]

if VERSION == "0.7.0-alpha.1":
    cases.extend([
        ("missing_voice_cross_round", FINAL / "voice-cross.json", lambda value: value["rounds"].pop()),
        ("wrong_voice_full_preview_sha", FINAL / "voice-cross.json", lambda value: value["rounds"][0].update(rendered_preview_sha256="0" * 64)),
        ("wrong_voice_backend_source", FINAL / "voice-integration.json", lambda value: value["source_sha256"].update({"foundation/voice-runtime.mjs": "0" * 64})),
        ("voice_no_send_before_apply_check_false", FINAL / "voice-cross.json", lambda value: value["checks"].update(no_chat_or_business_write_before_explicit_send=False)),
        ("voice_real_asr_false_claim", FINAL / "voice-integration.json", lambda value: value.update(real_asr_tested=True)),
        ("wrong_voice1_golden_count", FINAL / "verification.json", lambda value: value["voice_workflows"].update(shared_valid=13)),
        ("voice_audio_invalid_sample_count", FINAL / "voice-cross.json", lambda value: value["rounds"][0]["audio"].update(samples=0)),
        ("windows_voice_mic_release_check_missing", ROOT / f"apps/windows/evidence/{VERSION}/voice-verification.json", lambda value: value["checks"].pop("explicitMicReleased")),
        ("windows_voice_wrong_runtime", ROOT / f"apps/windows/evidence/{VERSION}/voice-verification.json", lambda value: value.update(sourceAggregateSha256="0" * 64)),
        ("windows_life500_wrong_final_output_digest", ROOT / f"apps/windows/evidence/{VERSION}/node-final-inputs.json", lambda value: value["outputSha256"].update({"life-500-sync.json": "0" * 64})),
        ("voice_ui_wait_after_send_rejected", FINAL / "voice-cross.json", lambda value: value["rounds"][1].update(pre_send_ui_wait={"send_clicked_before_wait": True})),
        ("integration_review_original_response_missing", FINAL / "integration-cross.json", lambda value: value["review_observations"].pop()),
    ])

checks = []
baseline = {str(path): digest(path) for _, path, _ in cases}
if (FINAL / "release.json").exists():
    baseline[str(FINAL / "release.json")] = digest(FINAL / "release.json")
baseline_outputs = []


def capture_baseline(path, data, *args, **kwargs):
    assert path.resolve() == (FINAL / "release.json").resolve(), "Baseline unexpectedly tried another write"
    value = json.loads(data)
    assert value["passed"] is True and value["version"] == VERSION and value["verifier_sha256"] == digest(CHECKER)
    baseline_outputs.append(data)
    return len(data)


# A later, unrelated failure must not masquerade as successful rejection of a
# mutated field. Prove the entire unmodified gate passes in this same process,
# with only its final report write captured in memory, before every negative set.
try:
    Path.write_text = capture_baseline
    sys.argv = [str(CHECKER), VERSION]
    with contextlib.redirect_stdout(io.StringIO()):
        runpy.run_path(str(CHECKER), run_name="__main__")
finally:
    Path.write_text = original_write
    sys.argv = original_argv[:]
assert len(baseline_outputs) == 1, "Unmodified read-only baseline did not reach the final success report"
print("unmodified_read_only_baseline: passed", flush=True)
try:
    for name, target, mutate in cases:
        calls = [0]

        def read(path, *args, **kwargs):
            text = original_read(path, *args, **kwargs)
            if path.resolve() == target.resolve():
                value = json.loads(text)
                mutate(value)
                calls[0] += 1
                return json.dumps(value, ensure_ascii=False)
            return text

        def reject_write(path, *args, **kwargs):
            raise RuntimeError("A negative run reached a write; expected an earlier assertion")

        Path.read_text, Path.write_text = read, reject_write
        sys.argv = [str(CHECKER), VERSION]
        rejected = False
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                runpy.run_path(str(CHECKER), run_name="__main__")
        except AssertionError:
            rejected = True
        finally:
            Path.read_text, Path.write_text = original_read, original_write
            sys.argv = original_argv[:]
        assert calls[0] > 0, f"Negative scenario did not reach its intended evidence: {name}"
        assert rejected, f"Incomplete evidence unexpectedly accepted: {name}"
        checks.append({"name": name, "rejected": True, "read_overrides": calls[0]})
        print(name + ": rejected", flush=True)
finally:
    Path.read_text, Path.write_text = original_read, original_write
    sys.argv = original_argv

assert all(digest(Path(path)) == expected for path, expected in baseline.items()), "Real evidence changed during memory-only negative checks"
report = {"version": VERSION, "passed": True, "checked_at": datetime.now(timezone.utc).isoformat(),
          "verifier_sha256": digest(CHECKER), "harness_sha256": digest(Path(__file__)), "checks": checks,
          "real_evidence_unchanged": True, "unmodified_read_only_baseline_passed": True,
          "baseline_success_report_sha256": hashlib.sha256(baseline_outputs[0].encode("utf-8")).hexdigest(),
          "scope": "Unmodified full read-only baseline first; memory-only Path.read_text overrides; all writes blocked during each negative run."}
(FINAL / "release-negative.json").write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", "utf-8")
print(json.dumps({"passed": True, "rejected": len(checks)}, ensure_ascii=False))
