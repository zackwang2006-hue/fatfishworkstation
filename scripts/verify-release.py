"""Independently check shipped files against final source and build outputs."""
import hashlib
import json
import re
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

if not __debug__:
    raise RuntimeError("Release verification requires Python assertions; remove -O/PYTHONOPTIMIZE")

ROOT = Path(__file__).resolve().parent.parent
VERSION = sys.argv[1] if len(sys.argv) > 1 else json.loads((ROOT / "foundation/package.json").read_text("utf-8"))["version"]
assert re.fullmatch(r"\d+\.\d+\.\d+(?:-[a-z0-9.]+)?", VERSION)


def sha(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


backend_evidence = None
if VERSION == "0.5.0-alpha.1":
    foundation = ROOT / "foundation"
    backend = json.loads((foundation / f"evidence/{VERSION}/verification.json").read_text("utf-8"))
    assert backend["release"]["version"] == VERSION and backend["release"]["database_schema"] == 5 and backend["release"]["protocol_version"] == 4
    tap_path = foundation / f"evidence/{VERSION}/tests.tap"
    tap = tap_path.read_text("utf-8")
    counts = {key: int(re.search(r"^# " + key + r" (\d+)$", tap, re.M).group(1)) for key in ["tests", "pass", "fail", "cancelled", "skipped", "todo"]}
    assert counts["tests"] == counts["pass"] == backend["tests"]["total"] == backend["tests"]["passed"] and counts["tests"] >= 392
    assert all(counts[key] == 0 for key in ["fail", "cancelled", "skipped", "todo"]) and backend["tests"]["failed"] == 0
    paths = [p for p in foundation.rglob("*") if p.is_file() and p.suffix in {".mjs", ".json"} and not {"data", "evidence", "node_modules"}.intersection(p.relative_to(foundation).parts)]
    # Match verify.mjs path spelling and lexicographic hashing on its host.
    names = {str(p.relative_to(foundation)).replace("/", "\\") if backend["environment"]["os"] == "win32" else p.relative_to(foundation).as_posix(): p for p in paths}
    digest = hashlib.sha256()
    for name in sorted(names):
        digest.update(name.encode("utf-8")); digest.update(names[name].read_bytes())
    assert digest.hexdigest() == backend["build_sha256"], "Backend source differs from tested full-suite report"
    integration = json.loads((foundation / f"evidence/{VERSION}/billing-integration.json").read_text("utf-8"))
    required_integration = {"confirmation_and_response_loss_idempotency", "same_file_without_transaction_id_deduplicates", "manual_create_cannot_bypass_strong_duplicate_keys", "shared_provenance_protects_undo", "overlap_keeps_evidence_without_double_expense", "immutable_revision_and_stale_preview_rejected", "undo_and_reimport_releases_occupancy", "uncertain_channel_refund_transfer_visible_not_booked", "full_50000_atomic_confirm_bounded_pages_exact_total", "full_50000_atomic_undo", "runtime_sources_unchanged_during_test"}
    assert integration["passed"] is True and required_integration <= set(integration["checks"]) and all(value is True for value in integration["checks"].values())
    assert integration["metrics"]["result_records"] == 50000
    required_sources = {"scripts/verify-bill-integration.mjs", "foundation/billing-parser.mjs", "foundation/billing-parser-helper.py", "foundation/billing-store.mjs", "foundation/store.mjs", "foundation/server.mjs", "foundation/attachments.mjs", "foundation/contracts/record.mjs", "foundation/contracts/bill.mjs"}
    assert set(integration["source_sha256"]) == required_sources
    for name, expected in integration["source_sha256"].items():
        assert sha(ROOT / name) == expected, f"Billing integration source changed after test: {name}"
    refresh = json.loads((foundation / f"evidence/{VERSION}/local-refresh.json").read_text("utf-8"))
    assert refresh["version"] == VERSION and refresh["from_schema"] == 4 and refresh["to_schema"] == 5 and all(value is True for value in refresh["checks"].values())
    backend_evidence = {"tests": counts["tests"], "tests_tap_sha256": sha(tap_path), "build_sha256": digest.hexdigest(), "billing_integration_run_id": integration["run_id"], "actual_local_refresh_verified": True}

elif VERSION == "0.6.0-alpha.1":
    foundation = ROOT / "foundation"
    backend = json.loads((foundation / f"evidence/{VERSION}/verification.json").read_text("utf-8"))
    assert backend["release"]["version"] == VERSION and backend["release"]["database_schema"] == 6 and backend["release"]["protocol_version"] == 4 and backend["release"]["chat_version"] == 1
    tap_path = foundation / f"evidence/{VERSION}/tests.tap"
    tap = tap_path.read_text("utf-8")
    counts = {key: int(re.search(r"^# " + key + r" (\d+)$", tap, re.M).group(1)) for key in ["tests", "pass", "fail", "cancelled", "skipped", "todo"]}
    assert counts["tests"] == counts["pass"] == backend["tests"]["total"] == backend["tests"]["passed"] and counts["tests"] >= 469
    assert all(counts[key] == 0 for key in ["fail", "cancelled", "skipped", "todo"])
    paths = [p for p in foundation.rglob("*") if p.is_file() and p.suffix in {".mjs", ".json"} and not {"data", "evidence", "node_modules"}.intersection(p.relative_to(foundation).parts)]
    names = {str(p.relative_to(foundation)).replace("/", "\\") if backend["environment"]["os"] == "win32" else p.relative_to(foundation).as_posix(): p for p in paths}
    digest = hashlib.sha256()
    for name in sorted(names):
        digest.update(name.encode("utf-8")); digest.update(names[name].read_bytes())
    assert digest.hexdigest() == backend["build_sha256"], "Backend source differs from final tested report"
    integration = json.loads((foundation / f"evidence/{VERSION}/chat-integration.json").read_text("utf-8"))
    required = {"public_catalog_contains_no_secret_or_private_endpoint", "probe_is_not_generation", "sse_disconnect_does_not_cancel_and_full_reply_persists", "lost_receipt_replays_without_second_model_request", "durable_event_cursor_resumes_after_disconnect", "upstream_eof_keeps_partial_and_does_not_claim_success", "cancel_keeps_partial_and_stops_request", "server_restart_marks_interrupted_without_paid_retry", "bundle_restore_retains_chat_revokes_old_device_and_fences_old_requests", "runtime_sources_unchanged_during_test"}
    assert integration["version"] == VERSION and integration["passed"] is True and required <= set(integration["checks"]) and all(value is True for value in integration["checks"].values())
    required_sources = {"scripts/verify-chat-integration.mjs", "foundation/server.mjs", "foundation/store.mjs", "foundation/chat-store.mjs", "foundation/chat-runtime.mjs", "foundation/contracts/chat.mjs", "foundation/providers/index.mjs", "foundation/providers/common.mjs", "foundation/providers/openai-chat.mjs", "foundation/providers/codex.mjs", "foundation/attachments.mjs", "foundation/bundle.mjs", "foundation/backup.mjs"}
    assert set(integration["source_sha256"]) == required_sources
    for name, expected in integration["source_sha256"].items():
        assert sha(ROOT / name) == expected, f"Chat integration source changed: {name}"
    refresh = json.loads((foundation / f"evidence/{VERSION}/local-refresh.json").read_text("utf-8"))
    required_refresh = {"snapshot_integrity", "database_integrity", "legacy_rows_unchanged", "six_empty_chat_tables_added", "new_chat_sequence_zero", "attachments_unchanged", "chat_capability_and_unconfigured_providers", "existing_credentials_work", "old_protocol_rejected"}
    assert refresh["version"] == VERSION and refresh["from_schema"] == 5 and refresh["to_schema"] == 6 and required_refresh <= set(refresh["checks"]) and all(value is True for value in refresh["checks"].values())
    probes = [json.loads(p.read_text("utf-8")) for p in (foundation / f"evidence/{VERSION}").glob("codex-native-handshake-*.json")]
    assert any(p["version"] == VERSION and p["passed"] is True and p["source_sha256"] == sha(foundation / "providers/codex.mjs") and len(p["probes"]) == 2 and all(x["code"] == "PROVIDER_AUTH_REQUIRED" and x["scope"] == "local_cli_handshake_and_auth_only_no_generation" and x["status"] == "login_required" and x["ok"] is False for x in p["probes"]) for p in probes), "Actual CLI repeat handshake not bound to final adapter"
    backend_evidence = {"tests": counts["tests"], "tests_tap_sha256": sha(tap_path), "build_sha256": digest.hexdigest(), "chat_integration_run_id": integration["run_id"], "actual_local_refresh_verified": True, "real_logged_in_model_tested": False}


if VERSION in {"0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    foundation = ROOT / "foundation"
    final = foundation / f"evidence/{VERSION}"
    backend = json.loads((final / "verification.json").read_text("utf-8"))
    assert backend["release"]["version"] == VERSION and backend["release"]["database_schema"] == ({"0.6.0-alpha.3": 8, "0.6.0-alpha.4": 9, "0.7.0-alpha.1": 10}.get(VERSION, 7)) and backend["release"]["protocol_version"] == 4 and backend["release"]["chat_version"] == 2
    tap_path = final / "tests.tap"
    tap = tap_path.read_text("utf-8")
    counts = {key: int(re.search(r"^# " + key + r" (\d+)$", tap, re.M).group(1)) for key in ["tests", "pass", "fail", "cancelled", "skipped", "todo"]}
    assert counts["tests"] == counts["pass"] == backend["tests"]["total"] == backend["tests"]["passed"] and counts["tests"] >= ({"0.6.0-alpha.3": 621, "0.6.0-alpha.4": 655, "0.7.0-alpha.1": 729}.get(VERSION, 558))
    assert all(counts[key] == 0 for key in ["fail", "cancelled", "skipped", "todo"])
    paths = [p for p in foundation.rglob("*") if p.is_file() and p.suffix in {".mjs", ".json", ".py", ".sha256"} and not {"data", "evidence", "node_modules"}.intersection(p.relative_to(foundation).parts)]
    names = {str(p.relative_to(foundation)).replace("/", "\\") if backend["environment"]["os"] == "win32" else p.relative_to(foundation).as_posix(): p for p in paths}
    digest = hashlib.sha256()
    for name in sorted(names):
        digest.update(name.encode("utf-8")); digest.update(names[name].read_bytes())
    assert digest.hexdigest() == backend["build_sha256"], "Agent backend differs from final tested snapshot"
    integration = json.loads((final / "agent-integration.json").read_text("utf-8"))
    required = {"capabilities_and_controlled_tools", "source_extraction_provenance_and_date_checkpoint", "confirm_and_identical_replay_one_business_command", "undo_then_old_confirm_receipt_cannot_resurrect", "missing_facts_block_confirmation", "cancel_draft_changes_no_business", "stale_business_versions_never_overwritten", "post_commit_audit_loss_reconciles_without_repeat", "unknown_and_partial_tools_never_execute", "agent_round_limit_stops_generation", "file_import_uses_real_parser_and_review_before_ledger", "restart_preserves_pending_proposal_without_model_retry", "restore_fences_old_proposals_and_devices", "runtime_sources_unchanged_during_test"}
    if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"}:
        required |= {"original_id_restore_preview_confirm_and_undo", "row_correction_new_revision_undo_without_ledger_write", "link_schedule_completion_then_separate_achievement_confirmation", "note_to_map_reference_preserves_original_rich_content"}
    assert integration["passed"] is True and integration["version"] == VERSION and required <= set(integration["checks"]) and all(v is True for v in integration["checks"].values())
    assert set(integration["source_sha256"]) == {p.relative_to(ROOT).as_posix() for p in paths} | {"scripts/verify-agent-integration.mjs"}
    for name, expected in integration["source_sha256"].items():
        assert sha(ROOT / name) == expected, f"Agent integration input changed: {name}"
    chat = json.loads((final / "chat-integration.json").read_text("utf-8"))
    assert chat["passed"] is True and len(chat["checks"]) == 10 and all(v is True for v in chat["checks"].values()) and chat["upstream_generation_requests"] == 4
    for name, expected in chat["source_sha256"].items():
        assert sha(ROOT / name) == expected
    probe = json.loads((final / "codex-agent-probe.json").read_text("utf-8"))
    assert probe["passed"] is True and probe["version"] == VERSION and probe["cli_version"] == "0.163.0" and probe["tool_count"] == ({"0.6.0-alpha.3": 13, "0.6.0-alpha.4": 16, "0.7.0-alpha.1": 16}.get(VERSION, 12))
    assert set(probe["checks"]) == {"two_real_cli_handshakes_without_auth", "actual_cli_accepts_dynamic_tool_schema", "no_turn_or_generation_started"} and all(v is True for v in probe["checks"].values())
    for name, expected in probe["source_sha256"].items():
        assert sha(ROOT / name) == expected
    refresh = json.loads((final / "local-refresh.json").read_text("utf-8"))
    required_refresh = {"snapshot_integrity", "database_integrity", "legacy_rows_unchanged", "three_empty_agent_tables_added", "new_agent_sequence_zero", "attachments_unchanged", "chat2_agent1_capabilities", "existing_credentials_work", "old_protocol_rejected"}
    if VERSION in {"0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
        required_refresh = {"snapshot_integrity", "database_integrity", "legacy_rows_unchanged", "four_memory_tables_with_default_persona_settings_disabled_skills", "no_memory_jobs_or_owner_requests_generated", "attachments_unchanged", "chat2_agent2_memory1_capabilities", "existing_credentials_work", "old_protocol_rejected"}
    if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"}:
        required_refresh = {"snapshot_integrity", "database_integrity", "legacy_rows_unchanged", "no_tables_added_or_removed", "all_existing_sequences_preserved", "attachments_unchanged", "chat2_agent3_memory1_capabilities", "existing_credentials_work", "old_protocol_rejected"}
    if VERSION == "0.7.0-alpha.1":
        required_refresh = {"snapshot_integrity", "database_integrity", "legacy_rows_unchanged", "two_empty_voice_tables_added", "all_existing_sequences_preserved", "attachments_unchanged", "chat2_agent3_memory1_capabilities", "voice1_capability", "existing_credentials_work", "old_protocol_rejected"}
    assert refresh["version"] == VERSION and refresh["from_schema"] == ({"0.6.0-alpha.3": 7, "0.6.0-alpha.4": 8, "0.7.0-alpha.1": 9}.get(VERSION, 6)) and refresh["to_schema"] == ({"0.6.0-alpha.3": 8, "0.6.0-alpha.4": 9, "0.7.0-alpha.1": 10}.get(VERSION, 7)) and required_refresh <= set(refresh["checks"]) and all(v is True for v in refresh["checks"].values())
    benchmark = json.loads((foundation / "contracts/agent-benchmark.json").read_text("utf-8"))
    assert benchmark["status"] == "unscored_real_models_pending" and len(benchmark["cases"]) == 50 and len({c["id"] for c in benchmark["cases"]}) == 50
    assert sha(foundation / "contracts/agent-benchmark.json") == (foundation / "contracts/agent-benchmark.sha256").read_text("utf-8").strip()
    backend_evidence = {"tests": counts["tests"], "tests_tap_sha256": sha(tap_path), "build_sha256": digest.hexdigest(), "agent_integration_run_id": integration["run_id"], "chat_regression_run_id": chat["run_id"], "codex_schema_probe_run_id": probe["run_id"], "actual_local_refresh_verified": True, "real_model_benchmark_scored": False}


if VERSION in {"0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    assert backend["release"]["agent_version"] == (3 if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"} else 2) and backend["release"]["memory_version"] == 1
    assert backend["tests"]["failed"] == 0 and backend["memory_workflows"]["real_model_semantics_verified"] is False
    for domain, valid, invalid in [("memory", 10, 20), ("agent", 14, 25) if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"} else ("agent", 10, 20)]:
        fixtures = foundation / f"contracts/{domain}-fixtures.json"
        cases = json.loads(fixtures.read_text("utf-8"))
        assert (len(cases["valid"]), len(cases["invalid"])) == (valid, invalid)
        assert backend[domain + "_workflows"]["fixture_sha256"] == sha(fixtures)
        assert (backend[domain + "_workflows"]["shared_valid"], backend[domain + "_workflows"]["shared_invalid"]) == (valid, invalid)
    memory = json.loads((final / "memory-integration.json").read_text("utf-8"))
    required_memory = {"versioned_persona_and_disabled_skill_metadata", "automatic_extraction_uses_exact_user_source_unicode_sha_and_usage", "plain_cross_conversation_retrieves_current_memory", "owner_correction_replays_once_and_interrupts_inflight_context", "correction_fences_old_user_and_assistant_history_but_keeps_audit", "deletion_cancels_late_extraction_and_removes_retrieval", "history_fence_remains_when_memory_retrieval_is_disabled", "locked_deleted_key_cannot_be_auto_resurrected", "conflicting_facts_require_owner_resolution", "invalid_batch_is_atomic_and_explicit_retry_is_idempotent", "explicit_backfill_is_bounded_original_provider_and_stable_receipt", "enabled_skill_delegates_existing_tools_and_still_requires_owner_confirmation", "restart_preserves_owner_fences_without_paid_job_replay", "restore_retains_memory_suppressions_revokes_devices_and_pauses_extraction", "coalesced_memory_feed_preserves_monotonic_snapshots", "runtime_sources_unchanged_during_test", "chat_receipt_retry_does_not_repeat_extraction_or_generation"}
    assert memory["version"] == VERSION and memory["passed"] is True and memory["error"] is None
    assert required_memory <= set(memory["checks"]) and all(v is True for v in memory["checks"].values())
    assert memory["provider_requests"]["chat"] > 0 and memory["provider_requests"]["extraction"] > 0
    assert set(memory["source_sha256"]) == {p.relative_to(ROOT).as_posix() for p in paths} | {"scripts/verify-memory-integration.mjs"}
    for name, expected in memory["source_sha256"].items():
        assert sha(ROOT / name) == expected, f"Memory HTTP input changed: {name}"
    required_chat = {"public_catalog_contains_no_secret_or_private_endpoint", "probe_is_not_generation", "sse_disconnect_does_not_cancel_and_full_reply_persists", "lost_receipt_replays_without_second_model_request", "durable_event_cursor_resumes_after_disconnect", "upstream_eof_keeps_partial_and_does_not_claim_success", "cancel_keeps_partial_and_stops_request", "server_restart_marks_interrupted_without_paid_retry", "bundle_restore_retains_chat_revokes_old_device_and_fences_old_requests", "runtime_sources_unchanged_during_test"}
    assert chat["version"] == VERSION and set(chat["checks"]) == required_chat
    assert set(chat["source_sha256"]) == {p.relative_to(ROOT).as_posix() for p in paths} | {"scripts/verify-chat-regression.mjs"}
    assert set(probe["source_sha256"]) == {"foundation/providers/codex.mjs", "foundation/providers/agent-context.mjs", "foundation/agent-tools.mjs", "scripts/verify-agent-codex-native.mjs"}
    corpus = json.loads((foundation / "contracts/memory-benchmark.json").read_text("utf-8"))
    assert corpus["status"] == "unscored_real_models_pending" and len(corpus["cases"]) == len({c["id"] for c in corpus["cases"]}) == 50
    assert sha(foundation / "contracts/memory-benchmark.json") == (foundation / "contracts/memory-benchmark.sha256").read_text("utf-8").strip()
    launcher = json.loads((final / "launcher.json").read_text("utf-8"))
    assert launcher["version"] == VERSION and launcher["server_schema"] == ({"0.6.0-alpha.4": 9, "0.7.0-alpha.1": 10}.get(VERSION, 8)) and launcher["protocol"] == 4
    required_launcher = {"cold_start_hidden", "survives_launcher_exit", "path_with_spaces", "existing_process_reused", "wrong_database_refused", "incomplete_restore_refused", "unrelated_service_untouched", "protocol_capabilities"}
    assert required_launcher <= set(launcher["checks"]) and all(v is True for v in launcher["checks"].values())
    if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"}:
        assert backend["integration_workflows"]["tests"] >= 25
    backend_evidence.update(memory_integration_run_id=memory["run_id"], memory_real_model_benchmark_scored=False, launcher_sha256=sha(final / "launcher.json"))

if VERSION == "0.7.0-alpha.1":
    assert backend["release"]["voice_version"] == 1
    voice_fixture_path = foundation / "contracts/voice-fixtures.json"
    voice_fixtures = json.loads(voice_fixture_path.read_text("utf-8"))
    assert voice_fixtures["version"] == 1 and (len(voice_fixtures["valid"]), len(voice_fixtures["invalid"])) == (14, 20)
    workflow = backend["voice_workflows"]
    assert workflow["tests"] >= 74 and (workflow["shared_valid"], workflow["shared_invalid"]) == (14, 20)
    assert workflow["fixture_sha256"] == sha(voice_fixture_path) and workflow["real_asr_quality_verified"] is False
    voice_http = json.loads((foundation / f"evidence/{VERSION}/voice-integration.json").read_text("utf-8"))
    required_voice_http = {
        "catalog_distinguishes_asr_and_exposes_no_credentials", "create_upload_are_unpaid_and_metadata_replay_is_immutable",
        "actual_multipart_and_one_start_preserve_full_text_without_business_writes", "other_device_rejected_and_terminal_replay_cannot_charge_again",
        "cancel_after_completion_preserves_actual_terminal_state", "cancel_before_start_never_invokes_provider",
        "cancel_fences_late_transcript_and_deletes_audio", "empty_text_is_not_command_and_provider_failures_are_sanitized",
        "actual_lost_start_response_recovers_same_request_without_second_asr", "invalid_actual_audio_cannot_reach_asr",
        "restart_retains_transcript_but_never_replays_unfinished_asr", "backup_restore_fences_old_epoch_devices_and_unconfirmed_voice",
        "frozen_runtime_sources_unchanged",
    }
    assert voice_http["version"] == VERSION and voice_http["passed"] is True and voice_http["error"] is None
    assert set(voice_http["checks"]) == required_voice_http and all(v is True for v in voice_http["checks"].values())
    assert voice_http["real_asr_tested"] is False and voice_http["physical_s23_tested"] is False
    assert set(voice_http["source_sha256"]) == {p.relative_to(ROOT).as_posix() for p in paths} | {"scripts/verify-voice-integration.mjs", "scripts/voice-test-audio.mjs"}
    for name, expected in voice_http["source_sha256"].items():
        assert sha(ROOT / name) == expected, f"Voice HTTP input changed: {name}"
    assert [r["mode"] for r in voice_http["provider_requests"]] == ["ok", "held", "empty", "error", "broken", "ok", "restart"]
    for request in voice_http["provider_requests"]:
        assert request["audio"]["samples"] == 16000 and request["audio"]["bytes"] == 32044 and request["audio"]["duration_ms"] == 1000
        assert request["audio"]["rms"] > 0 and re.fullmatch(r"[a-f0-9]{64}", request["audio"]["sha256"])
    assert len({r["audio"]["sha256"] for r in voice_http["provider_requests"]}) == 1
    corpus_path = foundation / "contracts/voice-benchmark.json"
    corpus = json.loads(corpus_path.read_text("utf-8"))
    assert sha(corpus_path) == (foundation / "contracts/voice-benchmark.sha256").read_text("utf-8").strip()
    assert len(corpus["cases"]) == len({c["id"] for c in corpus["cases"]}) == corpus["target"]["samples"] == 50
    assert corpus["target"]["normalized_micro_cer_max"] == 0.1
    for platform in ["windows", "android"]:
        assert sum(c["platform"] == platform for c in corpus["cases"]) == corpus["target"][platform] == 25
    score = json.loads((foundation / f"evidence/{VERSION}/voice-benchmark-status.json").read_text("utf-8"))
    assert score["status"] == "unscored" and score["real_asr_tested"] is False and score["samples"] == 0
    assert score["benchmark_sha256"] == sha(corpus_path) and "normalized_cer" not in score
    backend_evidence.update(voice_http_run_id=voice_http["run_id"], voice_http_sha256=sha(foundation / f"evidence/{VERSION}/voice-integration.json"), voice_real_asr_tested=False, voice_benchmark_status_sha256=sha(foundation / f"evidence/{VERSION}/voice-benchmark-status.json"))

windows = ROOT / "apps/windows"
staged = windows / "dist/WhaleWorkbench-win32-x64"
app = staged / "resources/app"
assert json.loads((app / "package.json").read_text("utf-8"))["version"] == VERSION
sources = {"package.json": windows / "package.json",
           "scripts/electron-smoke.mjs": windows / "scripts/electron-smoke.mjs"}
# Every first-party runtime module belongs in the staged app, including modules
# added by this batch. Do not allow a stale hard-coded list to miss new files.
for path in windows.iterdir():
    if path.is_file() and path.suffix in {".mjs", ".cjs"}:
        sources[path.name] = path
for directory in ["ui", "assets"]:
    for path in (windows / directory).rglob("*"):
        if path.is_file():
            sources[path.relative_to(windows).as_posix()] = path
contract_names = ["event.mjs", "record.mjs", "draft.mjs"]
if VERSION in {"0.4.0-alpha.1", "0.5.0-alpha.1", "0.6.0-alpha.1", "0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    # This complete 0.4 contract is explicitly shipped by build.ps1, including
    # shared tree helpers/fixtures; record validation is currently self-contained.
    contract_names.append("life.mjs")
if VERSION in {"0.5.0-alpha.1", "0.6.0-alpha.1", "0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    contract_names.append("bill.mjs")
if VERSION in {"0.6.0-alpha.1", "0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    contract_names.append("chat.mjs")
if VERSION in {"0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    contract_names.append("agent.mjs")
    sources["scripts/agent-native.mjs"] = windows / "scripts/agent-native.mjs"
if VERSION in {"0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    contract_names.append("memory.mjs")
    sources["scripts/memory-native.mjs"] = windows / "scripts/memory-native.mjs"
if VERSION == "0.7.0-alpha.1":
    contract_names.append("voice.mjs")
    sources["scripts/voice-native.mjs"] = windows / "scripts/voice-native.mjs"
for subdir, names in {"client": ["offline-queue.mjs", "server-cache.mjs"],
                      "contracts": contract_names}.items():
    for name in names:
        sources[f"vendor/foundation/{subdir}/{name}"] = ROOT / "foundation" / subdir / name
# Follow shared imports rather than missing newly required contract modules.
for name in re.findall(r"['\"]\.\./contracts/([A-Za-z0-9_-]+\.mjs)['\"]", (windows / "shared.mjs").read_text("utf-8")):
    sources[f"vendor/foundation/contracts/{name}"] = ROOT / "foundation/contracts" / name
pending = [path for name, path in sources.items() if name.startswith("vendor/foundation/")]
visited = set()
while pending:
    original = pending.pop().resolve()
    if original in visited:
        continue
    visited.add(original)
    for relative in re.findall(r"(?:from\s*|import\s*\()\s*['\"](\.{1,2}/[^'\"]+\.mjs)['\"]", original.read_text("utf-8")):
        dependency = (original.parent / relative).resolve()
        name = "vendor/foundation/" + dependency.relative_to(ROOT / "foundation").as_posix()
        sources[name] = dependency
        pending.append(dependency)
actual = {path.relative_to(app).as_posix() for path in app.rglob("*") if path.is_file()}
assert actual == set(sources), f"Unexpected or missing packaged source: {actual ^ set(sources)}"
source_hashes = {}
for name, original in sources.items():
    source_hashes[name] = sha(original)
    assert sha(app / name) == source_hashes[name], f"Stale Windows source: {name}"
windows_evidence = None
if VERSION in {"0.6.0-alpha.1", "0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    final = windows / f"evidence/{VERSION}"
    frozen = json.loads((final / "source-freeze.json").read_text("utf-8"))
    assert {row["path"]: row["sha256"] for row in frozen["files"]} == source_hashes
    inputs = json.loads((final / "node-final-inputs.json").read_text("utf-8-sig"))
    assert inputs["frozenRuntimeAggregate"] == frozen["aggregateSha256"]
    assert len(inputs["files"]) >= 20
    for row in inputs["files"]:
        assert sha(ROOT / row["path"]) == row["sha256"], f"Windows Node input changed after verification: {row['path']}"
    tap = (final / "tests.tap").read_text("utf-8")
    counts = {key: int(re.search(r"^# " + key + r" (\d+)$", tap, re.M).group(1)) for key in ["tests", "pass", "fail", "cancelled", "skipped", "todo"]}
    assert counts["tests"] == counts["pass"] >= (165 if VERSION == "0.7.0-alpha.1" else 149 if VERSION == "0.6.0-alpha.4" else 140 if VERSION == "0.6.0-alpha.3" else 129 if VERSION == "0.6.0-alpha.2" else 116) and all(counts[key] == 0 for key in ["fail", "cancelled", "skipped", "todo"])
    chat = json.loads((final / "chat-verification.json").read_text("utf-8"))
    assert chat["ok"] is True and chat["sourceAggregateSha256"] == frozen["aggregateSha256"] and chat["saved"] == 20 and len(chat["durations"]) == 20 and max(chat["durations"]) <= 1000
    for key in ["actualInputControls", "partialVisible", "disconnectResume", "cancelRetry", "eofRetry", "attachmentCacheVerified"]:
        assert chat[key] is True
    for key in ["ok", "actualNewProcess", "twentyFullDraftsMatched", "privateAttachmentChecksumVerified", "offlineMountedHistory", "stableCursor", "reconnectNoDuplicate"]:
        assert chat["forcedReopen"][key] is True
    windows_evidence = {"node_tests": counts["tests"], "node_final_inputs_sha256": sha(final / "node-final-inputs.json"), "native_chat_sha256": sha(final / "chat-verification.json"), "frozen_aggregate": frozen["aggregateSha256"]}
    if VERSION in {"0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
        agent = json.loads((final / "agent-verification.json").read_text("utf-8"))
        required_agent = {"firstCredentialForceKillReopen", "noWriteBeforeConfirm", "actualMountedPreview", "completeBeforeAfter", "sourceVisible", "confirmedBusinessSync", "businessNavigation", "undoBusinessSync", "cancelNoWrite", "stalePreviewBlocked", "completeBillPreview201", "billConfirmed201", "lostReceiptRetained", "offlineReadOnly", "pendingDecisionForceKillReopen", "stableRequestId", "noDuplicate"}
        if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"}:
            required_agent |= {"renderedSourceDisclosure", "originalSourceNavigation", "restoreCompletePreview", "restoreNoWriteBeforeConfirm", "restoreOriginalId", "restoreUndo", "billRowCompletePreview", "billRowNoWriteBeforeConfirm", "billRowFreshCachedRevision", "billRowNavigation", "billRowUndoNewRevision", "credentialChangeInvalidatesPreview", "credentialChangeNoBusinessWrite"}
        assert agent["ok"] is True and agent["version"] == VERSION and agent["sourceAggregateSha256"] == frozen["aggregateSha256"]
        assert required_agent <= set(agent["checks"]) and all(v is True for v in agent["checks"].values())
        assert agent["counts"]["billPreviewRows"] == agent["counts"]["billConfirmedRows"] == 201 and agent["counts"]["proposals"] == (8 if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"} else 5)
        for key in ["ok", "actualNewProcess", "offlineMountedPreview", "completeSourcesRestored", "stableRequestId", "exactIntentBodyRestored", "receiptRecovery", "noDuplicate"]:
            assert agent["forcedReopen"][key] is True
        assert agent["forcedReopen"]["recordVersion"] == 1
        windows_evidence["native_agent_sha256"] = sha(final / "agent-verification.json")
if VERSION in {"0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    assert frozen["version"] == VERSION and len(frozen["files"]) == len(source_hashes)
    for row in frozen["files"]:
        assert row["bytes"] == (app / row["path"]).stat().st_size
    frozen_aggregate = hashlib.sha256(json.dumps([{"bytes": row["bytes"], "path": row["path"], "sha256": row["sha256"]} for row in frozen["files"]], ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
    assert frozen_aggregate == frozen["aggregateSha256"], "Frozen runtime aggregate not derived from actual package inventory"
    assert inputs["ok"] is True and inputs["verifiedUnchangedAfterRun"] is True and inputs["failed"] == 0 and inputs["tests"] == counts["tests"]
    assert inputs["testLogSha256"] == sha(final / "tests.tap") == sha(final / inputs["retainedRunLog"])
    excluded = {"data", ".test-data", ".smoke-data", "node_modules", "evidence", "dist", ".git"}
    suffixes = {".mjs", ".cjs", ".json", ".js", ".html", ".css", ".ps1", ".py"}
    expected_node_inputs = {p.relative_to(ROOT).as_posix(): p for folder in [windows, foundation] for p in folder.rglob("*") if p.is_file() and p.suffix in suffixes and not excluded.intersection(p.relative_to(folder).parts)}
    assert len(inputs["files"]) == len(expected_node_inputs) and {r["path"] for r in inputs["files"]} == set(expected_node_inputs), "Node test inputs missing new runtime/test sources"
    assert inputs["inputAggregateSha256"] == hashlib.sha256(json.dumps(inputs["files"], ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
    for row in inputs["files"]:
        assert row["bytes"] == expected_node_inputs[row["path"]].stat().st_size
    native_memory = json.loads((final / "memory-verification.json").read_text("utf-8"))
    required = {"chatNavigation", "fixedPersonaVersionAddress", "actualSearchControls", "fullUnicodeSources", "completeCorrectionPreview", "noMutationBeforeConfirm", "cancelNoWrite", "correctedLocked", "originalChatStillAccessible", "deletedSuppressionVisible", "staleReviewBlocked", "skillExplicitVersionEnable", "pauseQueuesNoInvocation", "resumeQueuedTask", "explicitTaskRetry", "unknownUsageNotZero", "explicitBoundedBackfill", "lostReceiptDurable", "forcedReopen", "offlineSources", "offlineCannotConfirm", "stableRequestId", "noDuplicate", "noBusinessWrites"}
    assert native_memory["ok"] is True and native_memory["version"] == VERSION and native_memory["sourceAggregateSha256"] == frozen["aggregateSha256"]
    assert required <= set(native_memory["checks"]) and all(v is True for v in native_memory["checks"].values())
    for key in ["ok", "actualNewProcess", "offlineFullSourceRestored", "offlineCannotConfirm", "deviceIdentityStable", "exactOwnerIntentRestored", "stableRequestId", "noDuplicate"]:
        assert native_memory["forcedReopen"][key] is True
    assert native_memory["forcedReopen"]["finalVersion"] == 2 and native_memory["forcedReopen"]["request_id"]
    assert native_memory["counts"]["memories"] >= 6 and native_memory["counts"]["requests"] >= 11 and native_memory["counts"]["sources"] >= 1
    windows_evidence["native_memory_sha256"] = sha(final / "memory-verification.json")
    legacy = json.loads((final / "verification.json").read_text("utf-8"))
    legacy_stages = ["initial", "reopen", "migration", "schemaMigration", "schemaTwoMigration", "compatibility", "notesEditor", "notesReopen", "forcedTermination", "forcedReopen"]
    assert legacy["version"] == VERSION and all(legacy[name]["ok"] is True for name in legacy_stages)
    assert legacy["sourceAggregateSha256"] == frozen["aggregateSha256"] and legacy["inputs_unchanged"] is True and legacy["runtimeFileCount"] == len(source_hashes)
    legacy_runtime_hash = hashlib.sha256(json.dumps([{"path": r["path"], "bytes": r["bytes"], "sha256": r["sha256"]} for r in frozen["files"]], ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
    assert legacy["runtimeBeforeSha256"] == legacy["runtimeAfterSha256"] == legacy_runtime_hash
    assert datetime.fromisoformat(frozen["capturedAt"]) <= datetime.fromisoformat(legacy["startedAt"]) <= datetime.fromisoformat(legacy["checkedAt"])

    assert legacy["schemaMigration"]["toSchema"] == legacy["schemaTwoMigration"]["toSchema"] == legacy["notesReopen"]["schema"] == (9 if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"} else 8)
    for name in ["schemaMigration", "schemaTwoMigration"]:
        assert legacy[name]["originalCommandPreserved"] is True and legacy[name]["consistentBackupCreated"] is True and legacy[name]["idempotentLegacyReplay"] is True
    assert legacy["forcedTermination"]["forcedOwnedChildTermination"] is True and legacy["forcedTermination"]["normalQuitRequested"] is False
    assert legacy["forcedReopen"]["realElectronReopened"] is True and legacy["forcedReopen"]["allSavedTextMatched"] is True and legacy["forcedReopen"]["notes"] == 20
    provenance = json.loads((final / "test-provenance.json").read_text("utf-8"))
    assert provenance["productionAggregate"] == frozen["aggregateSha256"] and provenance["node"]["inputAggregateSha256"] == inputs["inputAggregateSha256"]
    assert provenance["node"]["logSha256"] == sha(final / "tests.tap") and provenance["node"]["verifiedUnchangedAfterRun"] is True
    for row in provenance["tests"]:
        assert sha(ROOT / row["path"]) == row["sha256"] and (ROOT / row["path"]).stat().st_size == row["bytes"]
    assert {"apps/windows/scripts/memory-native.mjs", "apps/windows/scripts/smoke.mjs", "apps/windows/scripts/electron-smoke.mjs"} <= {r["path"] for r in provenance["tests"]}
    native_legacy = provenance["native"]["legacy"]
    assert native_legacy["sourceAggregateSha256"] == frozen["aggregateSha256"] and native_legacy["checkedAt"] == legacy["checkedAt"] and native_legacy["stages"] == legacy_stages and native_legacy["allPassed"] is True
    offline_bills = json.loads((final / "bill-offline100.json").read_text("utf-8"))
    assert offline_bills["ok"] is True and offline_bills["commands"] == offline_bills["uniqueEntities"] == 100
    assert (offline_bills["creates"], offline_bills["edits"], offline_bills["deletes"], offline_bills["reopens"]) == (40, 40, 20, 4)
    assert offline_bills["lostAckReplay"] is True and offline_bills["allPayloadsVerified"] is True
    windows_evidence.update(native_legacy_sha256=sha(final / "verification.json"), test_provenance_sha256=sha(final / "test-provenance.json"))

if VERSION == "0.7.0-alpha.1":
    node_outputs = {name: sha(final / name) for name in ("bill-offline100.json", "life-500-sync.json")}
    assert inputs["outputSha256"] == provenance["node"]["outputSha256"] == node_outputs
    life500 = json.loads((final / "life-500-sync.json").read_text("utf-8-sig"))
    assert life500["ok"] is True and life500["totalNodes"] == life500["commandsSent"] == 500
    assert life500["maxPathNodes"] == 8 and life500["dependencyRoundsIncludingFinalNoop"] == 9
    assert life500["onePublicSyncCall"] is True and life500["individualDurableReceipts"] is True
    assert isinstance(life500["syncElapsedMs"], (int, float)) and 0 <= life500["syncElapsedMs"] < float("inf")
    assert re.search(r"^ok \d+ - 500 nodes with eight-level path persist offline and synchronize in dependency rounds with durable individual receipts$", tap, re.M)
    incident_path = final / "historical-report-output-incident.json"
    incident = json.loads(incident_path.read_text("utf-8-sig"))
    assert incident["original_life_final_sha256"] is None and incident["original_life_final_sha256_reason"]
    assert incident["bill_report_unchanged_content_matches_alpha4_provenance"] is True
    assert incident["affected_reverification_scope"] and incident["correction"] and len(incident["items"]) == 2
    corrected = incident["correction_verified"]
    assert corrected["node_tests"] == inputs["tests"] and corrected["inputAggregateSha256"] == inputs["inputAggregateSha256"]
    assert corrected["outputSha256"] == node_outputs and corrected["finishedAt"] == inputs["finishedAt"]
    assert corrected["old_reports_unchanged_after_corrected_run"] is True
    assert {Path(item["path"]).name for item in incident["items"]} == set(node_outputs)
    for item in incident["items"]:
        assert Path(item["path"]).parent == windows / "evidence/0.6.0-alpha.4"
        assert Path(item["preserved_current_output"]).parent == final
        assert sha(Path(item["preserved_current_output"])) == sha(Path(item["path"])) == item["current_sha256"]
    earlier = incident["retained_earlier_candidate"]
    assert earlier["same_as_original_final_not_claimed"] is True and sha(Path(earlier["path"])) == earlier["sha256"]
    windows_evidence.update(node_output_sha256=node_outputs, historical_report_incident_sha256=sha(incident_path),
        historical_report_limitations=["The original 0.6.0-alpha.4 top-level life-500-sync.json timing report was overwritten by a misrouted later test. Its original final digest and independent copy are unavailable; retained candidate data is not a replacement for that final report."])
    native_voice = json.loads((final / "voice-verification.json").read_text("utf-8"))
    assert native_voice["ok"] is True and native_voice["version"] == VERSION and native_voice["sourceAggregateSha256"] == frozen["aggregateSha256"]
    assert native_voice["inputs_unchanged"] is True and native_voice["runtimeFileCount"] == len(source_hashes)
    required_voice = {"noUnarmedMicrophonePermission", "permissionDeniedRecoverable", "realGetUserMediaWorkletWav", "explicitMicReleased", "serverAudioDeleted", "unknownUsage", "noChatOrBusinessBeforeApply", "fullEditablePreviewTextOnly", "atomicFillWithoutSend", "sendOriginalChatDraft", "cancelRecordingNoUpload", "emptyTranscriptCannotApply", "draftChangeRequiresReReview", "displayedReviewHashRaceRejected", "mergedLimitNoTruncation", "cancelRunningDiscardsLateText", "pageLeaveStopsMicrophone", "duplicateStartRejected", "identitySwitchStopsAndIsolates", "twentyActualEditableForms", "lostStartReceiptNoImplicitRetry", "rendererReloadRetainsPending"}
    assert required_voice <= set(native_voice["checks"]) and all(v is True for v in native_voice["checks"].values())
    required_reopen = {"ok", "actualNewProcess", "twentyEditedFormsMatched", "offlineFullPreview", "interruptedRecordingCleaned", "noLiveMicrophone", "pendingTaskSameRequestIds", "readOnlyRecoveryNoNewASR", "consumeReplayNoDuplicateAppend", "oldTaskCannotOverwriteConsumed"}
    assert required_reopen <= set(native_voice["forcedReopen"]) and all(native_voice["forcedReopen"][key] is True for key in required_reopen)
    assert native_voice["saved"] == len(native_voice["durations"]) == 20 and min(native_voice["durations"]) >= 0
    assert native_voice["maxPersistedMs"] == max(native_voice["durations"]) <= 1000
    capture = native_voice["capture"]
    assert capture["synthetic"] is True and capture["realEnvironmentMicrophone"] is False and capture["realASR"] is False
    assert capture["input_rate"] == 48000 and len(capture["calls"]) == len({c["task_id"] for c in capture["calls"]}) == 24
    for call in capture["calls"]:
        assert 1600 <= call["sample_count"] <= 960000 and call["bytes"] == 44 + 2 * call["sample_count"]
        assert 0.1 < call["nonzero_ratio"] <= 1 and re.fullmatch(r"[a-f0-9]{64}", call["sha256"])
    run_path = Path(native_voice["outputPath"])
    assert native_voice == json.loads((run_path / "voice-verification.json").read_text("utf-8"))
    native_details = json.loads((run_path / "voice-native.json").read_text("utf-8"))
    assert native_details["ok"] is True and native_details["checks"] == native_voice["checks"]
    assert native_details["durations"] == native_voice["durations"] and native_details["saved"] == 20
    assert capture == json.loads((run_path / "voice-capture-proof.json").read_text("utf-8"))
    assert native_voice["forcedReopen"] == json.loads((run_path / "voice-reopen.json").read_text("utf-8"))
    killed = json.loads((run_path / "forced-termination.json").read_text("utf-8"))
    assert killed["ok"] is True and killed["forcedOwnedChildTermination"] is True and killed["normalQuitRequested"] is False
    assert sha(Path(native_voice["privateRun"]) / "explicit-synthetic-tone.wav") == capture["input_sha256"]
    assert {"apps/windows/scripts/voice-native.mjs", "apps/windows/scripts/voice-smoke.mjs"} <= {r["path"] for r in provenance["tests"]}
    windows_evidence.update(native_voice_sha256=sha(final / "voice-verification.json"), voice_capture_sha256=sha(run_path / "voice-capture-proof.json"), voice_real_asr_tested=False)

portable = windows / f"dist/WhaleWorkbench-{VERSION}-win-x64-portable.zip"
with zipfile.ZipFile(portable) as archive:
    names = [item.filename for item in archive.infolist() if not item.is_dir()]
    staged_files = {path.relative_to(staged).as_posix(): path for path in staged.rglob("*") if path.is_file()}
    assert len(names) == len(set(names)), "Duplicate ZIP member"
    assert set(names) == set(staged_files), "Portable ZIP inventory differs from staged app"
    for name in names:
        assert hashlib.sha256(archive.read(name)).hexdigest() == sha(staged_files[name]), f"Stale ZIP file: {name}"
android = ROOT / "apps/android"
apk = android / f"dist/jingjing-{VERSION}.apk"
build_apk = android / "app/build/outputs/apk/debug/app-debug.apk"
assert sha(apk) == sha(build_apk), "Shipped APK differs from Gradle output"
android_evidence = None
if VERSION == "0.5.0-alpha.1":
    verified = json.loads((android / f"evidence/{VERSION}/verification.json").read_text("utf-8-sig"))
    assert verified["apk_sha256"] == sha(apk)
    assert verified["test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
    direct = sum(verified["final_app_code_suite_results"].values())
    assert direct == verified["final_app_code_assertion_count"] and direct >= 77
    assert verified["signature"]["v2_verified"] is True and verified["lint"]["errors"] == 0
    android_evidence = {"final_app_code_assertions": direct,
        "same_turn_reused_assertions": verified["pre_scheduler_candidate_reuse"]["unique_assertion_count"] + verified["same_turn_candidate_reuse"]["unique_assertion_count"],
        "historical_graphics_reused_assertions": verified["graphics_reuse"]["unique_assertion_count"],
        "verification_sha256": sha(android / f"evidence/{VERSION}/verification.json")}
elif VERSION == "0.6.0-alpha.1":
    final = android / f"evidence/{VERSION}"
    verified = json.loads((final / "verification.json").read_text("utf-8-sig"))
    assert verified["status"] == "passed" and verified["version"] == VERSION and verified["local_schema"] == 7
    assert verified["apk_sha256"] == sha(apk) and verified["test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
    rows = verified["final_app_code_suite_results"]
    required_suites = {"chat_ui", "chat_reopen", "chat_network", "chat_network_reopen", "chat_copy", "chat_contract", "billing_scheduler_http", "billing_undo_race", "billing_undo_reopen"}
    assert required_suites <= {row["suite"] for row in rows} and len({row["suite"] for row in rows}) == len(rows)
    for row in rows:
        assert row["status"] == "passed" and row["direct_run"] is True and row["assertions"] > 0 and row["apk_sha256"] == sha(apk) and row["test_apk_sha256"] == verified["test_apk_sha256"]
        log = Path(row["log"]).read_text("utf-8-sig")
        assert "INSTRUMENTATION_CODE: -1" in log and "FAIL" not in log and len(re.findall(r"^INSTRUMENTATION_STATUS: stream=PASS ", log, re.M)) == row["assertions"]
    direct = sum(row["assertions"] for row in rows)
    assert direct == verified["direct_assertions"] >= 67
    reused = verified["reused_results"]
    assert len({row["suite"] for row in reused}) == len(reused) and not ({row["suite"] for row in rows} & {row["suite"] for row in reused})
    for row in reused:
        assert row["status"] == "passed" and row["direct_run"] is False and row["reuse_kind"] == "same_session_previous_candidate" and row["reason"] and row["unchanged_source_scope"]
        log = Path(row["log"]).read_text("utf-8-sig")
        assert "INSTRUMENTATION_CODE: -1" in log and "FAIL" not in log and len(re.findall(r"^INSTRUMENTATION_STATUS: stream=PASS ", log, re.M)) == row["assertions"]
    assert sum(row["assertions"] for row in reused) == verified["same_session_reused_assertions"] >= 246
    assert verified["lint"]["errors"] == 0 and verified["signature"]["passed"] is True
    assert "Verified using v2 scheme (APK Signature Scheme v2): true" in Path(verified["signature"]["main_log"]).read_text("utf-8-sig")
    assert len(verified["performance"]["save_durations_ms"]) == 20 and max(verified["performance"]["save_durations_ms"]) <= 1000
    android_evidence = {"final_app_code_assertions": direct, "same_turn_reused_assertions": verified["same_session_reused_assertions"], "historical_reused_assertions": 0, "verification_sha256": sha(final / "verification.json")}
elif VERSION in {"0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    final = android / f"evidence/{VERSION}"
    verified = json.loads((final / "verification.json").read_text("utf-8-sig"))
    assert verified["status"] == "passed" and verified["version"] == VERSION
    assert (verified["version_code"], verified["local_schema"], verified["protocol"], verified["agent_version"]) == ({"0.6.0-alpha.3": (10, 9, 4, 2), "0.6.0-alpha.4": (11, 9, 4, 3), "0.7.0-alpha.1": (12, 9, 4, 3)}.get(VERSION, (9, 8, 4, 1)))
    assert verified["inputs_unchanged"] is True and verified["current_fingerprint_matches"] is True
    assert verified["apk_sha256"] == sha(apk)
    assert verified["test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk") == sha(Path(verified["test_apk"]["path"]))
    required_suites = {"agent_contract", "agent_network", "agent_reopen", "agent_navigation", "foundation", "schedule", "protocol", "draft_contract", "life_contract", "billing_contract", "billing_scheduler", "chat_contract", "chat_network", "chat_network_reopen", "chat_ui", "chat_reopen", "chat_copy", "billing_scheduler_http", "billing_undo_race", "billing_undo_reopen"}
    rows = verified["final_app_code_suite_results"]
    assert required_suites <= {r["suite"] for r in rows} and len({r["suite"] for r in rows}) == len(rows)
    for row in rows:
        assert row["status"] == "passed" and row["direct_run"] is True and row["assertions"] > 0
        assert row["apk_sha256"] == sha(apk) and row["test_apk_sha256"] == verified["test_apk_sha256"]
        log = Path(row["log"]).read_text("utf-8-sig")
        assert "INSTRUMENTATION_CODE: -1" in log and "FAIL" not in log
        assert len(re.findall(r"^INSTRUMENTATION_STATUS: stream=PASS ", log, re.M)) == row["assertions"]
        runs = json.loads(Path(row["result_file"]).read_text("utf-8-sig"))
        if isinstance(runs, dict):
            runs = [runs]
        matching = [r for r in runs if r["suite"] == row["suite"]]
        assert len(matching) == 1 and matching[0]["passed"] is True and matching[0]["direct_run"] is True
        assert matching[0]["main_sha256"] == row["apk_sha256"] and matching[0]["test_sha256"] == row["test_apk_sha256"] and matching[0]["log"] == row["log"]
    direct = sum(r["assertions"] for r in rows)
    assert direct == verified["direct_assertions"] >= 329
    assert sum(r["assertions"] for r in rows if r["suite"].startswith("agent_")) == verified["agent_acceptance"]["agent_direct_checks"] >= 64
    assert verified["reused_results"] == [] and verified["historical_reuse"] == [] and verified["same_session_reused_assertions"] == 0
    assert verified["lint"]["passed"] is True and verified["lint"]["errors"] == 0 and verified["signature"]["passed"] is True
    for key in ["main_log", "test_log"]:
        assert "Verified using v2 scheme (APK Signature Scheme v2): true" in Path(verified["signature"][key]).read_text("utf-8-sig")
    import xml.etree.ElementTree as ET
    assert not any(i.attrib.get("severity") in {"Error", "Fatal"} for i in ET.parse(verified["lint"]["log"]).getroot().iter("issue"))
    for pkg, expected in [("cn.jingjing.workstation.dev", sha(apk)), ("cn.jingjing.workstation.dev.test", verified["test_apk_sha256"])]:
        assert verified["installed_artifacts"][pkg]["matches_build"] is True and verified["installed_artifacts"][pkg]["sha256"] == expected
    perf = verified["performance"]
    assert len(perf["save_durations_ms"]) == perf["actual_mounted_chat_forms"] == perf["force_stop_reopened_forms"] == 20
    assert max(perf["save_durations_ms"]) <= 1000 and perf["forced_refresh_used"] is False
    assert 1800 <= perf["healthy_sync_interval_ms"] <= 2500
    accept = verified["agent_acceptance"]
    assert accept["full_bill_original_rows"] == 51 and accept["bill_original_pages"] == 2
    for key in ["bill_confirm_and_undo_ui_and_repository_gate", "bill_undo_uses_result_deadline_not_proposal_expiry", "schema7_to8_all_legacy_table_bytes_preserved_with_rollback", "old_epoch_blocks_action_and_new_token_api_creation", "no_receipt_overlay_resurrection"]:
        assert accept[key] is True
    assert verified["http_fixture_sha256"] == {name: sha(android / name) for name in verified["http_fixture_sha256"]}
    android_evidence = {"final_app_code_assertions": direct, "agent_assertions": accept["agent_direct_checks"], "same_turn_reused_assertions": 0, "historical_reused_assertions": 0, "verification_sha256": sha(final / "verification.json")}
if VERSION in {"0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    assert verified["memory_version"] == 1 and verified["chat_version"] == 2
    expected_memory_suites = {"memory_contract": 38, "memory_network": 8, "memory_reopen": 2, "memory_identity": 3, "memory_forms": 21, "memory_forms_reopen": 1}
    by_suite = {row["suite"]: row for row in rows}
    assert set(expected_memory_suites) <= set(by_suite)
    assert {name: by_suite[name]["assertions"] for name in expected_memory_suites} == expected_memory_suites
    assert len(rows) >= 26 and direct >= 403
    memory_acceptance = verified["memory_acceptance"]
    assert memory_acceptance["direct_checks"] == sum(by_suite[name]["assertions"] for name in expected_memory_suites) == 73
    assert (memory_acceptance["shared_entities_valid"], memory_acceptance["shared_entities_invalid"]) == (10, 20)
    required_memory_acceptance = {"complete_original_source_utf8_sha_and_codepoint_span", "full_correction_delete_preview_and_cutoff_explanation", "automatic_extraction_explicit_pause_retry_bounded_backfill", "fixed_persona_owner_address_and_package_version", "skill_version_sha_enable_disable_confirmation", "independent_memory_cursor_strict_atomic_pages", "server_epoch_authenticated_device_isolation", "unverified_device_old_mounted_detail_read_only", "verified_alternate_device_never_drains_old_owner_queue", "original_device_restore_drains_original_request_once", "lost_committed_receipt_replay_no_duplicate", "stale_receipt_never_resurrects_deleted_memory", "schema8_to9_migration_preserves_all_legacy_tables_with_rollback"}
    assert all(memory_acceptance[key] is True for key in required_memory_acceptance)
    assert memory_acceptance["offline_owner_intents_storage_reopen"] == 100 and memory_acceptance["source_body_cache_scope"]
    assert len(memory_acceptance["save_durations_ms"]) == memory_acceptance["actual_mounted_memory_forms"] == memory_acceptance["force_stop_reopened_forms"] == 20
    assert memory_acceptance["normal_debounce_ms"] == 500
    assert memory_acceptance["minimum_ms"] == min(memory_acceptance["save_durations_ms"]) >= 0
    assert memory_acceptance["maximum_ms"] == max(memory_acceptance["save_durations_ms"]) <= 1000
    form_evidence = json.loads((final / "memory-forms-expected.json").read_text("utf-8-sig"))
    assert len(form_evidence["rows"]) == 20 and form_evidence["durations_ms"] == memory_acceptance["save_durations_ms"]
    assert (verified["agent_acceptance"]["shared_entities_valid"], verified["agent_acceptance"]["shared_entities_invalid"]) == ((14, 25) if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"} else (10, 20))
    assert verified["agent_acceptance"]["agent_direct_checks"] >= (74 if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"} else 65)
    required_http_fixtures = {"scripts/memory-network-fixture.mjs", "scripts/agent-network-fixture.mjs", "scripts/chat-network-fixture.mjs", "scripts/billing-fault-fixture.mjs"}
    if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"}:
        required_http_fixtures |= {"scripts/integration-network-fixture.mjs", "scripts/large-history-fixture.mjs"}
    if VERSION == "0.7.0-alpha.1":
        required_http_fixtures.add("scripts/voice-network-fixture.mjs")
    assert {name.replace("\\", "/") for name in verified["http_fixture_sha256"]} == required_http_fixtures
    android_evidence.update(memory_assertions=73, memory_form_evidence_sha256=sha(final / "memory-forms-expected.json"))
if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"}:
    expected_integration_suites = {"integration_contract": 3, "integration_network": 12, "integration_reopen": 2, "draft_rich_network": 4}
    assert set(expected_integration_suites) <= set(by_suite)
    assert {name: by_suite[name]["assertions"] for name in expected_integration_suites} == expected_integration_suites
    assert len(rows) >= 30 and direct >= 433
    acceptance = verified["integration_acceptance"]
    assert (acceptance["agent_version"], acceptance["shared_valid"], acceptance["shared_invalid"], acceptance["direct_checks"]) == (3, 14, 25, 17)
    required = {"full_original_id_restore_five_domains", "restore_no_dependency_cascade", "restore_72_hour_undo", "bill_row_complete_raw_account_before_after_review", "bill_row_confirm_no_ledger_effects", "bill_row_undo_appends_revision", "normal_sync_persists_current_batch_and_row", "authenticated_agent_state_device_cache_namespace", "legacy_unbound_journal_read_only_preserved", "credential_hash_bound_original_owner_intents", "mounted_review_identity_change_fail_closed", "same_device_credential_rotation_requires_full_review", "offline_original_restore_intent_force_stop_reopen", "indexed_single_record_lookup_preserves_full_materialization_semantics", "independent_business_pull_failure_recovery_refreshes_unchanged_proposal_latest_row", "full_before_decision_exact_account_and_explicit_null_references"}
    assert all(acceptance[key] is True for key in required)
    assert acceptance["large_history_final_direct_checks"] == by_suite["draft_rich_network"]["assertions"] == 4
    history = verified["large_history_acceptance"]
    assert history == json.loads((final / "large-history-reproduction.json").read_text("utf-8"))
    assert history["status"] == "passed" and history["original_unchanged"] is True and history["final_direct_checks"] == 4
    assert history["baseline_counts"] == {"records": 439, "changes": 702, "commands": 708, "proposals": 10}
    assert history["original_before"] == history["original_after"] == history["original"] and set(history["original"]) == {"", "-wal", "-shm"}
    for suffix, binding in history["original"].items():
        original = Path(history["original_path"] + suffix)
        assert sha(original) == binding["sha256"] and original.stat().st_size == binding["bytes"]
    candidate = history["final_candidate"]
    assert candidate["passed"] is True and candidate["direct_run"] is True and candidate["suite"] == "draft_rich_network"
    assert candidate["main_sha256"] == sha(apk) and candidate["test_sha256"] == verified["test_apk_sha256"] and candidate["log"] == by_suite["draft_rich_network"]["log"]
    assert candidate["elapsed_ms"] > 0 and len(history["final_outcomes"]) == 4
    stage_log = Path(history["stage_log"])
    observed_stages = [{"phase": phase, "elapsed_ms": int(elapsed)} for phase, elapsed in re.findall(r"D20_PROFILE: ([a-z0-9_]+) elapsed_ms=(\d+)", stage_log.read_text("utf-8"))]
    assert len(observed_stages) == 11 and observed_stages == history["stage_durations"]
    http_log = Path(history["http"]["timing_log"])
    http = [json.loads(line) for line in http_log.read_text("utf-8").splitlines() if line]
    starts, finishes = [r for r in http if r["phase"] == "start"], [r for r in http if r["phase"] == "finish"]
    assert len(starts) == len(finishes) == history["http"]["request_count"] == history["http"]["completed_count"] == 129
    assert len({r["id"] for r in starts}) == 129 and {r["id"] for r in starts} == {r["id"] for r in finishes}
    assert history["http"]["status_counts"] == {str(status): sum(r["status"] == status for r in finishes) for status in {r["status"] for r in finishes}} == {"200": 128, "409": 1}
    assert history["http"]["max_completed_duration_ms"] == max(r["elapsed_ms"] for r in finishes)
    assert len(history["earlier_attempts"]) == 2 and all(row["counted_in_final"] is False for row in history["earlier_attempts"])
    assert history["limits"]
    android_evidence.update(large_history_sha256=sha(final / "large-history-reproduction.json"), large_history_stage_log_sha256=sha(stage_log), large_history_http_log_sha256=sha(http_log))
    android_evidence.update(integration_assertions=17, large_history_assertions=4)
if VERSION == "0.7.0-alpha.1":
    assert verified["voice_version"] == 1
    expected_voice_suites = {"voice_contract": 40, "voice_network": 18, "voice_reopen": 3, "voice_text_reopen": 2, "voice_applied_reopen": 1, "voice_forms": 21, "voice_forms_reopen": 1}
    assert set(expected_voice_suites) <= set(by_suite)
    assert {name: by_suite[name]["assertions"] for name in expected_voice_suites} == expected_voice_suites
    assert len(rows) >= 37 and direct >= 519
    voice_acceptance = verified["voice_acceptance"]
    assert voice_acceptance["voice_version"] == 1 and voice_acceptance["voice_namespace_schema"] == 9
    assert (voice_acceptance["shared_valid"], voice_acceptance["shared_invalid"]) == (14, 20)
    assert voice_acceptance["direct_checks"] == sum(by_suite[name]["assertions"] for name in expected_voice_suites) == 86
    required_voice_acceptance = {"synthetic_audio_only", "actual_native_permission_denial_and_explicit_recovery", "canonical_16k_mono_pcm16_wav_hard_60_seconds", "explicit_create_upload_start_only_paid_boundary", "lost_committed_start_receipt_get_only_recovery", "real_provider_failure_empty_result_and_running_cancel", "late_response_credential_guard", "home_and_rotation_stop_recording", "process_reopen_never_restarts_capture_or_paid_task", "full_transcript_actual_input_and_confirmation", "open_apply_review_rejects_concurrent_actual_voice_edit", "open_rebase_review_rejects_concurrent_actual_chat_edit", "original_draft_full_cas_preserves_ids_provider_attachments", "empty_or_combined_16k_overflow_preserves_both_texts", "sqlite_atomic_apply_and_consumed_marker", "consumed_process_reopen_never_appends_twice", "no_automatic_chat_memory_or_business_write", "separate_chat_send_and_agent_full_confirmation", "unknown_asr_usage_stays_unknown"}
    assert all(voice_acceptance[key] is True for key in required_voice_acceptance)
    assert voice_acceptance["terminal_top_status_never_claims_recording_or_transcribing"] is True
    assert voice_acceptance["real_microphone_quality_tested"] is False and voice_acceptance["capture_source"] and voice_acceptance["audio_cleanup"] and voice_acceptance["identity_scope"]
    assert voice_acceptance["actual_mounted_voice_forms"] == voice_acceptance["force_stop_reopened_forms"] == len(voice_acceptance["save_durations_ms"]) == 20
    assert voice_acceptance["normal_debounce_ms"] == 500
    assert voice_acceptance["minimum_ms"] == min(voice_acceptance["save_durations_ms"]) >= 450
    assert voice_acceptance["maximum_ms"] == max(voice_acceptance["save_durations_ms"]) <= 1000
    voice_form_path = final / "voice-forms-expected.json"
    voice_forms = json.loads(voice_form_path.read_text("utf-8-sig"))
    assert voice_forms["durations_ms"] == voice_acceptance["save_durations_ms"] and len(voice_forms["rows"]) == 20
    for timing in ("input_queue_ms", "observed_durations_ms", "observation_after_save_ms"):
        assert voice_forms[timing] == voice_acceptance[timing] and len(voice_forms[timing]) == 20
        assert all(type(value) is int and value >= 0 for value in voice_forms[timing])
    for duration, queue, observed, observation in zip(voice_forms["durations_ms"], voice_forms["input_queue_ms"], voice_forms["observed_durations_ms"], voice_forms["observation_after_save_ms"]):
        assert type(duration) is int and 0 <= queue <= duration <= observed
        assert observed - duration == observation
    assert len({row["conversation_id"] for row in voice_forms["rows"]}) == len({row["session"]["id"] for row in voice_forms["rows"]}) == 20
    for row in voice_forms["rows"]:
        session = row["session"]
        assert session["scope"] == voice_forms["scope"] and session["epoch"] == voice_forms["epoch"] and session["conversation_id"] == row["conversation_id"]
        assert session["applied"] is False and session["cancelled"] is False and session["transcript_received"] is True and session["edited"] is True
        assert session["state"] == session["task"]["status"] == "completed" and session["task"]["audio_state"] == "deleted"
        assert session["local_audio_deleted"] is True and session["base_draft"]["text"] == ""
        assert session["task"]["id"] == session["id"] and session["task"]["device_id"] == session["device_id"]
        assert session["task"]["audio"]["sha256"] == session["body"]["audio_sha256"] and session["task"]["audio"]["bytes"] == session["body"]["audio_bytes"]
    assert any(item["id"] == "ANDROID-VOICE-07" for item in verified["manual_remaining"])
    android_evidence.update(voice_assertions=86, voice_forms_sha256=sha(voice_form_path), voice_real_microphone_quality_tested=False)

build = json.loads((android / f"evidence/{VERSION}/build.json").read_text("utf-8-sig"))
assert build["sha256"] == sha(apk) and build["bytes"] == apk.stat().st_size
assert re.search(r"versionName\s+(['\"])" + re.escape(VERSION) + r"\1", (android / "app/build.gradle").read_text("utf-8"))
android_sources = {path.relative_to(android).as_posix(): sha(path)
                   for path in (android / "app/src/main").rglob("*") if path.is_file()}
if VERSION in {"0.4.0-alpha.1", "0.5.0-alpha.1", "0.6.0-alpha.1", "0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    assert build["inputs_unchanged"] is True, "Build inputs changed during Gradle execution"
    assert build["source_sha256"] == android_sources, "Android source differs from frozen build inputs"
    required_inputs = {"app/build.gradle", "build.gradle", "settings.gradle", "gradle.properties", "scripts/build.ps1"}
    optional_inputs = {"local.properties", "gradle/wrapper/gradle-wrapper.properties", "gradle/wrapper/gradle-wrapper.jar"}
    expected_inputs = required_inputs | {name for name in optional_inputs if (android / name).is_file()}
    assert set(build["build_input_sha256"]) == expected_inputs, "Incomplete Android build-input manifest"
    assert build["build_input_sha256"] == {name: sha(android / name) for name in expected_inputs}
    assert build["test_source_sha256"] == {
        path.relative_to(android).as_posix(): sha(path)
        for path in (android / "app/src/androidTest").rglob("*") if path.is_file()
    }, "Test bridge source differs from frozen build inputs"
    assert build["test_apk"]["sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
for name in android_sources:
    assert (android / name).stat().st_mtime_ns <= build_apk.stat().st_mtime_ns, f"APK predates source: {name}"
with zipfile.ZipFile(apk) as archive:
    assert "AndroidManifest.xml" in archive.namelist() and "classes.dex" in archive.namelist()
    assert not any(re.search(r"(?:credentials\.local\.json|\.sqlite(?:-wal|-shm)?|(?:^|/)\.env)$", name)
                   for name in archive.namelist()), "Private file present in APK"
cross_name = "agent-cross.json" if VERSION in {"0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"} else "native-cross.json"
cross = json.loads((ROOT / f"foundation/evidence/{VERSION}" / cross_name).read_text("utf-8"))
assert cross["passed"] and len(cross["rounds"]) == 20
if VERSION not in {"0.6.0-alpha.1", "0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    assert cross["p95_ms"] <= 5000
elif VERSION == "0.6.0-alpha.1":
    # Chat timing includes generation, unlike the historical business mutation
    # sync gate. Report every latency; this is not a real model response SLA.
    required_cross = {"twenty_native_chat_exchanges", "partial_visible_cross_device", "cancel_retains_partial", "explicit_retry_no_duplicate_user", "attachment_reference_and_cache", "provider_not_automatically_retried"}
    assert cross["version"] == VERSION and cross["provider_calls"] == 22 and required_cross <= set(cross["checks"]) and all(value is True for value in cross["checks"].values())
    assert cross["client_fingerprints"]["backend_source_sha256"] == {p.relative_to(foundation).as_posix(): sha(p) for p in paths}, "Native cross did not use the final backend sources"
    assert all(row["mounted"] for row in cross["rounds"])
    assert all(sum(row["source"] == source for row in cross["rounds"]) == 10 for source in ["windows", "android"])
    assert cross["client_fingerprints"]["harness_sha256"] == sha(ROOT / "scripts/verify-chat-cross.mjs")
    assert cross["client_fingerprints"]["android_test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
    test_root = android / "app/src/androidTest"
    assert cross["client_fingerprints"]["android_test_source_sha256"] == {path.relative_to(test_root).as_posix(): sha(path) for path in test_root.rglob("*") if path.is_file()}
elif VERSION in {"0.6.0-alpha.2", "0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    required_cross = {"twenty_full_preview_confirm_exchanges", "no_business_write_before_confirmation", "five_business_types_four_each", "true_receipts_and_business_cache_agree", "other_client_undo_and_tombstone", "other_client_cancel_writes_no_record", "no_automatic_model_resubmission"}
    assert cross["version"] == VERSION and cross["provider_calls"] == 42 and required_cross <= set(cross["checks"]) and all(v is True for v in cross["checks"].values())
    assert all(row["full_preview"] is True and row["confirmed_business_matches"] is True for row in cross["rounds"])
    assert all(row["rendered_body_and_fields_checked"] is True and row["rendered_preview_sha256"] == sha(Path(cross["private_evidence"]) / f"rendered-preview-{row['round']}.txt") for row in cross["rounds"])
    assert all(sum(row["source"] == source for row in cross["rounds"]) == 10 for source in ["windows", "android"])
    assert all(sum(row["entity_type"] == kind for row in cross["rounds"]) == 4 for kind in ["event", "note", "life_node", "achievement", "bill_entry"])
    assert cross["client_fingerprints"]["backend_source_sha256"] == {p.relative_to(foundation).as_posix(): sha(p) for p in paths}
    assert cross["client_fingerprints"]["harness_sha256"] == sha(ROOT / "scripts/verify-agent-cross.mjs")
    assert cross["client_fingerprints"]["android_test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
    test_root = android / "app/src/androidTest"
    assert cross["client_fingerprints"]["android_test_source_sha256"] == {p.relative_to(test_root).as_posix(): sha(p) for p in test_root.rglob("*") if p.is_file()}
if VERSION in {"0.3.0-alpha.3", "0.4.0-alpha.1", "0.5.0-alpha.1"}:
    if VERSION == "0.5.0-alpha.1":
        assert all(row.get("mounted") for row in cross["rounds"]), "Detached billing editor in cross-device evidence"
        for kind in ["bill_account", "bill_entry"]:
            for source in ["windows", "android"]:
                assert sum(row.get("type") == kind and row["source"] == source for row in cross["rounds"]) == 5
        harness, fixtures = "verify-bill-cross.mjs", "bill-cross-fixtures.mjs"
    elif VERSION == "0.4.0-alpha.1":
        assert all(row.get("mounted") for row in cross["rounds"]), "Detached life editor in cross-device evidence"
        for kind in ["life_node", "achievement"]:
            for source in ["windows", "android"]:
                assert sum(row.get("type") == kind and row["source"] == source for row in cross["rounds"]) == 5
        assert all(row["target_image_cached"] for row in cross["rounds"] if row["type"] == "achievement")
        harness, fixtures = "verify-life-cross.mjs", "life-cross-fixtures.mjs"
        assert cross["client_fingerprints"]["image_fixtures_sha256"] == sha(ROOT / "scripts/native-cross-fixtures.mjs")
    else:
        assert all(row.get("blocks", 0) >= 7 and row.get("target_image_cached") for row in cross["rounds"]), "Rich content/image cross-device coverage missing"
        harness, fixtures = "verify-native-cross.mjs", "native-cross-fixtures.mjs"
    assert cross["client_fingerprints"]["harness_sha256"] == sha(ROOT / "scripts" / harness), "Native cross harness changed after execution"
    assert cross["client_fingerprints"]["fixtures_sha256"] == sha(ROOT / "scripts" / fixtures), "Native cross fixtures changed after execution"
    assert cross["client_fingerprints"]["android_test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk"), "Cross-device test used a different test bridge APK"
    test_root = android / "app/src/androidTest"
    assert cross["client_fingerprints"]["android_test_source_sha256"] == {
        path.relative_to(test_root).as_posix(): sha(path) for path in test_root.rglob("*") if path.is_file()
    }, "Android instrumentation source changed after cross-device verification"
if VERSION in {"0.6.0-alpha.3", "0.6.0-alpha.4", "0.7.0-alpha.1"}:
    memory_cross = json.loads((foundation / f"evidence/{VERSION}/memory-cross.json").read_text("utf-8"))
    assert memory_cross["passed"] is True and memory_cross["version"] == VERSION and memory_cross["error"] is None
    assert memory_cross["physical_s23_tested"] is False and memory_cross["real_model_tested"] is False
    required = {"twenty_bidirectional_corrections_and_deletions", "complete_user_source_and_values_rendered", "owner_confirmation_precedes_memory_change", "full_synced_entity_and_suppression_match_server", "no_automatic_model_resubmission", "cancel_review_leaves_memory_unchanged", "pause_resume_cross_client", "skill_enable_disable_cross_client"}
    assert required <= set(memory_cross["checks"]) and all(v is True for v in memory_cross["checks"].values())
    rows = memory_cross["rounds"]
    assert len(rows) == 20 and {r["round"] for r in rows} == set(range(1, 21)) and memory_cross["provider_calls"] == 40
    assert len({r["request_id"] for r in rows}) == len({r["memory_id"] for r in rows}) == 20
    for source in ["windows", "android"]:
        for action in ["correct", "delete"]:
            assert sum(r["source"] == source and r["action"] == action for r in rows) == 5
    for row in rows:
        assert row["target"] != row["source"] and row["target"] in {"windows", "android"}
        assert row["full_source_and_value_rendered"] is True and row["full_review_rendered"] is True and row["result_matches_server"] is True
        assert row["rendered_sha256"] == sha(Path(memory_cross["private_evidence"]) / f"rendered-memory-{row['round']}.txt")
        assert row["elapsed_ms"] >= 0 and re.fullmatch(r"[a-f0-9]{64}", row["source_sha256"])
    assert memory_cross["p95_ms"] == sorted(r["elapsed_ms"] for r in rows)[18]
    fingerprints = memory_cross["client_fingerprints"]
    assert fingerprints["harness_sha256"] == sha(ROOT / "scripts/verify-memory-cross.mjs")
    assert fingerprints["backend_source_sha256"] == {p.relative_to(foundation).as_posix(): sha(p) for p in paths}
    assert fingerprints["windows_source_sha256"] == source_hashes
    assert fingerprints["android_apk_sha256"] == sha(apk) and fingerprints["android_test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
    test_root = android / "app/src/androidTest"
    assert fingerprints["android_test_source_sha256"] == {p.relative_to(test_root).as_posix(): sha(p) for p in test_root.rglob("*") if p.is_file()}
    backend_evidence["memory_native_cross_run_id"] = memory_cross["run_id"]
if VERSION in {"0.6.0-alpha.4", "0.7.0-alpha.1"}:
    integration_cross = json.loads((foundation / f"evidence/{VERSION}/integration-cross.json").read_text("utf-8"))
    assert integration_cross["passed"] is True and integration_cross["version"] == VERSION and integration_cross["error"] is None
    assert integration_cross["physical_s23_tested"] is False and integration_cross["real_model_tested"] is False
    required = {"twenty_new_proposals_full_review_confirm_and_other_client_undo", "no_write_before_confirmation", "row_decision_never_books_ledger", "full_client_cache_matches_current_server"}
    assert required <= set(integration_cross["checks"]) and all(v is True for v in integration_cross["checks"].values())
    drows = integration_cross["rounds"]
    assert len(drows) == 20 and {r["round"] for r in drows} == set(range(1, 21)) and integration_cross["provider_calls"] == 40
    assert len({r["proposal_id"] for r in drows}) == 20
    for source in ["windows", "android"]:
        for kind in ["restore_record", "bill_decision"]:
            assert sum(r["source"] == source and r["kind"] == kind for r in drows) == 5
    for row in drows:
        assert row["target"] != row["source"] and row["target"] in {"windows", "android"}
        assert row["full_preview"] is True and row["full_result_cache_matches"] is True
        assert row["rendered_preview_sha256"] == sha(Path(integration_cross["private_evidence"]) / f"rendered-preview-{row['round']}.txt")
        assert row["elapsed_ms"] >= 0 and set(row["stages_ms"]) == {"through_proposal", "review", "confirm", "result_sync"} and all(v >= 0 for v in row["stages_ms"].values())
    assert integration_cross["p95_ms"] == sorted(r["elapsed_ms"] for r in drows)[18]
    fingerprints = integration_cross["client_fingerprints"]
    assert fingerprints["harness_sha256"] == sha(ROOT / "scripts/verify-integration-cross.mjs")
    assert fingerprints["backend_source_sha256"] == {p.relative_to(foundation).as_posix(): sha(p) for p in paths}
    assert fingerprints["windows_source_sha256"] == source_hashes
    assert fingerprints["android_apk_sha256"] == sha(apk) and fingerprints["android_test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
    test_root = android / "app/src/androidTest"
    assert fingerprints["android_test_source_sha256"] == {p.relative_to(test_root).as_posix(): sha(p) for p in test_root.rglob("*") if p.is_file()}
    backend_evidence["integration_native_cross_run_id"] = integration_cross["run_id"]
    if VERSION == "0.7.0-alpha.1":
        assert integration_cross["review_wait_policy"] == {"original_deadline_ms": 15000, "diagnostic_deadline_ms": 35000, "action_reissued": False}
        observations = integration_cross["review_observations"]
        assert len(observations) == len({o["request_id"] for o in observations}) == 20
        assert {o["proposal_id"] for o in observations} == {r["proposal_id"] for r in drows}
        rows_by_proposal = {r["proposal_id"]: r for r in drows}
        deadline_digests = {}
        for observation in observations:
            request_id = observation["request_id"]
            assert re.fullmatch(r"[A-Za-z0-9_-]{1,120}", request_id)
            assert observation["proof_file"] == f"review-response-{request_id}.json"
            proof_path = Path(integration_cross["private_evidence"]) / observation["proof_file"]
            assert sha(proof_path) == observation["proof_sha256"]
            proof = json.loads(proof_path.read_text("utf-8"))
            assert {k: v for k, v in proof.items() if k != "response"} == {k: v for k, v in observation.items() if k not in {"proof_file", "proof_sha256"}}
            assert observation["original_deadline_ms"] == 15000 and observation["diagnostic_deadline_ms"] == 35000
            assert observation["action_reissued"] is False and 0 <= observation["elapsed_ms"] <= 35100
            assert observation["original_deadline_exceeded"] is (observation["elapsed_ms"] > 15000)
            assert type(observation["deadline_observation_written"]) is bool
            response = proof["response"]
            assert response["ok"] is True and response["request_id"] == request_id and response["bridge_elapsed_ms"] == observation["elapsed_ms"]
            review = response["agent_review"]
            assert review["mounted"] is True and review["full_preview"] is True and review["proposal"]["id"] == observation["proposal_id"]
            source = rows_by_proposal[observation["proposal_id"]]["source"]
            assert review["proposal"]["status"] == ("pending" if source == "windows" else "confirmed")
            assert review["confirm_enabled" if source == "windows" else "undo_enabled"] is True
            timings = response["timings"]
            assert type(timings["received_at"]) is int and type(timings["result_ready_at"]) is int and timings["result_ready_at"] >= timings["received_at"]
            deadline_path = Path(integration_cross["private_evidence"]) / f"review-deadline-{request_id}.json"
            if observation["deadline_observation_written"]:
                deadline = json.loads(deadline_path.read_text("utf-8"))
                assert deadline["request_id"] == request_id and deadline["proposal_id"] == observation["proposal_id"]
                assert deadline["original_deadline_ms"] == 15000 and deadline["diagnostic_deadline_ms"] == 35000 and deadline["action_reissued"] is False
                assert 15000 < deadline["elapsed_ms"] <= observation["elapsed_ms"] + 0.01
                deadline_digests[deadline_path.name] = sha(deadline_path)
            else:
                assert not deadline_path.exists()
        backend_evidence.update(integration_native_cross_sha256=sha(foundation / f"evidence/{VERSION}/integration-cross.json"), integration_review_observations=20,
            integration_review_original_15s_exceeded=sum(o["original_deadline_exceeded"] for o in observations),
            integration_review_deadline_sha256=deadline_digests,
            integration_review_wait_scope="Same original review request, 15-second observation and 35-second diagnostic wait; no action reissue and no pure synchronization SLA claim.")
if VERSION == "0.7.0-alpha.1":
    voice_cross = json.loads((foundation / f"evidence/{VERSION}/voice-cross.json").read_text("utf-8"))
    assert voice_cross["version"] == VERSION and voice_cross["passed"] is True and voice_cross["error"] is None
    assert voice_cross["real_asr_tested"] is False and voice_cross["real_model_tested"] is False and voice_cross["physical_s23_tested"] is False
    required_voice_cross = {"twenty_record_edit_send_confirm_exchanges", "no_chat_or_business_write_before_explicit_send", "no_business_write_before_confirmation", "actual_pcm_audio_validated", "full_raw_text_and_edited_draft_checked", "true_receipts_and_business_cache_agree", "no_automatic_model_resubmission"}
    assert set(voice_cross["checks"]) == required_voice_cross and all(v is True for v in voice_cross["checks"].values())
    voice_rounds = voice_cross["rounds"]
    assert len(voice_rounds) == voice_cross["asr_calls"] == len(voice_cross["audio_calls"]) == 20 and voice_cross["provider_calls"] == 40
    assert [r["round"] for r in voice_rounds] == list(range(1, 21))
    for field in ["task_id", "conversation_id", "run_id", "proposal_id", "command_id"]:
        assert len({r[field] for r in voice_rounds}) == 20
    for index, row in enumerate(voice_rounds):
        expected_source = "windows" if index % 2 == 0 else "android"
        assert row["source"] == expected_source and row["target"] == ("android" if expected_source == "windows" else "windows")
        assert row["entity_type"] == "event" and row["full_preview"] is True and row["rendered_body_and_fields_checked"] is True and row["confirmed_business_matches"] is True
        audio = row["audio"]
        assert audio == voice_cross["audio_calls"][index] and audio["round"] == index + 1 and audio["task_id"] == row["task_id"]
        assert isinstance(audio["samples"], int) and 1600 <= audio["samples"] <= 960000
        assert audio["bytes"] == 44 + 2 * audio["samples"] <= 2097152 and audio["duration_ms"] == (audio["samples"] + 15) // 16
        assert audio["rms"] > 0 and re.fullmatch(r"[a-f0-9]{64}", audio["sha256"])
        raw_text = f"voice-case-{index} 明天下午三点去图书馆，金额0.29元。鲸鲸 🐳 <script>literal</script>。" + "完整转写不可截断。" * 35
        edited = f"原有聊天草稿 {index}\nvoice-case-{index} 修改为十二月十日下午四点，金额29.50元。" + raw_text
        assert row["raw_transcript_sha256"] == hashlib.sha256(raw_text.encode("utf-8")).hexdigest()
        assert row["edited_draft_sha256"] == hashlib.sha256(edited.encode("utf-8")).hexdigest()
        pre_send_wait = row["pre_send_ui_wait"]
        if pre_send_wait is not None:
            assert row["source"] == "android" and pre_send_wait["send_clicked_before_wait"] is False
            bridge_id = pre_send_wait["failed_bridge_request_id"]
            assert re.fullmatch(r"[A-Za-z0-9_-]{1,120}", bridge_id)
            assert pre_send_wait["reason"] == "AssertionError: return from voice did not show exact saved draft"
            assert pre_send_wait["conversation_id"] == row["conversation_id"] and 0 <= pre_send_wait["elapsed_ms"] <= 31000
            proof_path = Path(voice_cross["private_evidence"]) / f"pre-send-ready-{bridge_id}.json"
            assert sha(proof_path) == pre_send_wait["proof_sha256"]
            ready_proof = json.loads(proof_path.read_text("utf-8"))
            assert {k: v for k, v in ready_proof.items() if k not in {"draft", "chat_visible"}} == {k: v for k, v in pre_send_wait.items() if k != "proof_sha256"}
            before = ready_proof["server_counts_before"]
            assert set(before) == {"records", "commands", "chat_messages", "chat_runs", "chat_requests", "memory_jobs"}
            assert before == ready_proof["server_counts_after"] and all(type(v) is int and v >= 0 for v in before.values())
            draft, visible = ready_proof["draft"], ready_proof["chat_visible"]
            assert visible["mounted"] is True
            assert visible["conversation_id"] == ready_proof["observed_conversation_id"] == ready_proof["voice_conversation_id"] == ready_proof["conversation_id"] == row["conversation_id"]
            assert visible["input"] == draft["text"] == edited
            assert draft["provider_id"] == "fixture" and draft["attachments"] == [] and draft["run_id"] == row["run_id"]
            failure_path = Path(voice_cross["private_evidence"]) / f"bridge-failure-{bridge_id}.json"
            bridge_failure = json.loads(failure_path.read_text("utf-8"))
            assert bridge_failure["ok"] is False and bridge_failure["request_id"] == bridge_id and bridge_failure["error"] == pre_send_wait["reason"]
        preview = Path(voice_cross["private_evidence"]) / f"rendered-preview-{index + 1}.txt"
        assert row["rendered_preview_sha256"] == sha(preview)
        rendered = preview.read_text("utf-8")
        assert raw_text in rendered and "29.50" in rendered and "图书馆" in rendered
        assert re.fullmatch(r"[a-f0-9]{64}", row["proposal_sha256"])
        assert row["elapsed_ms"] >= 0 and set(row["stages_ms"]) == {"record_to_transcript", "edit_apply", "send_bridge", "through_target_proposal", "review", "confirm_bridge", "result_sync"}
        assert all(isinstance(v, (float, int)) and v >= 0 for v in row["stages_ms"].values())
    assert voice_cross["p95_ms"] == sorted(r["elapsed_ms"] for r in voice_rounds)[18]
    fingerprints = voice_cross["client_fingerprints"]
    assert fingerprints["harness_sha256"] == sha(ROOT / "scripts/verify-voice-cross.mjs")
    assert fingerprints["audio_fixture_sha256"] == sha(ROOT / "scripts/voice-test-audio.mjs")
    assert fingerprints["backend_source_sha256"] == {p.relative_to(foundation).as_posix(): sha(p) for p in paths}
    assert fingerprints["windows_source_sha256"] == source_hashes
    assert fingerprints["android_apk_sha256"] == sha(apk) and fingerprints["android_test_apk_sha256"] == sha(android / "app/build/outputs/apk/androidTest/debug/app-debug-androidTest.apk")
    test_root = android / "app/src/androidTest"
    assert fingerprints["android_test_source_sha256"] == {p.relative_to(test_root).as_posix(): sha(p) for p in test_root.rglob("*") if p.is_file()}
    backend_evidence.update(voice_native_cross_run_id=voice_cross["run_id"], voice_native_cross_sha256=sha(foundation / f"evidence/{VERSION}/voice-cross.json"))
    send_gate_path = foundation / f"evidence/{VERSION}/voice-send-gate.json"
    send_gate = json.loads(send_gate_path.read_text("utf-8"))
    assert send_gate["version"] == VERSION and send_gate["passed"] is True
    required_send_gate = {"ordinary_send_once", "exact_pre_send_wait_preserves_android_six_field_draft", "unknown_never_retries", "already_sent_never_retries", "other_client_never_retries", "changed_original_ids_rejected", "wrong_conversation_times_out_and_preserves_observation"}
    assert set(send_gate["checks"]) == required_send_gate and all(v is True for v in send_gate["checks"].values())
    assert send_gate["native_tested"] is False and send_gate["real_asr_tested"] is False and send_gate["scope"]
    assert send_gate["harness_sha256"] == fingerprints["harness_sha256"]
    assert send_gate["verifier_sha256"] == sha(ROOT / "scripts/verify-voice-send-gate.mjs")
    harness_source = (ROOT / "scripts/verify-voice-cross.mjs").read_bytes().decode("utf-8")
    helper_start = harness_source.index("  async function sendOriginalDraft(")
    helper_end = harness_source.index("  for(let index=0;index<20;index++){", helper_start)
    assert send_gate["helper_sha256"] == hashlib.sha256(harness_source[helper_start:helper_end].encode("utf-8")).hexdigest()
    backend_evidence.update(voice_send_gate_sha256=sha(send_gate_path), voice_send_gate_simulated_checks=7,
        voice_send_gate_native_tested=False, voice_native_pre_send_ui_wait_rounds=sum(r["pre_send_ui_wait"] is not None for r in voice_rounds))

assert cross["client_fingerprints"]["android_apk_sha256"] == sha(apk), "Cross-device test used a different APK"
assert cross["client_fingerprints"]["windows_source_sha256"] == source_hashes, "Cross-device test used different Windows source"
artifacts = []
for path in [windows / f"dist/WhaleWorkbench-{VERSION}-setup.exe", portable, apk]:
    artifacts.append({"file": path.relative_to(ROOT).as_posix(), "bytes": path.stat().st_size, "sha256": sha(path)})
installation = json.loads((windows / f"evidence/{VERSION}/installation.json").read_text("utf-8-sig"))
required_install_checks = {
    "custom_install_directory_refused", "refusal_created_no_registry",
    "fresh_version_installed", "fresh_executable_present",
    "fresh_uninstall_removed_application", "fresh_uninstall_removed_registry",
    "old_version_installed", "old_executable_present", "new_version_registered",
    "fixed_install_location", "installed_executable_matches_package",
    "installed_application_version", "installed_source_file_count",
    "upgrade_preserved_profile", "upgrade_preserved_unknown_file",
    "locked_file_failure_preserved_registry", "locked_file_failure_preserved_marker",
    "repair_after_blocked_uninstall", "uninstall_removed_application",
    "uninstall_removed_registry", "uninstall_preserved_profile", "uninstall_preserved_unknown_file",
}
required_install_checks.update("installed_source_matches_" + name.replace("/", "\\") for name in sources)
assert required_install_checks <= set(installation["checks"]), "Required installation checks absent"
assert all(value is True for value in installation["checks"].values()), "Installation checks incomplete"
assert installation["new_version"] == VERSION
assert installation["new_installer_sha256"] == artifacts[0]["sha256"], "Final setup differs from installed/tested setup"
report = {"version": VERSION, "verified_at": datetime.now(timezone.utc).isoformat(), "passed": True,
          "verifier_sha256": sha(Path(__file__)),
          "windows_source_hashes": source_hashes, "android_source_hashes": android_sources,
          "portable_all_files_match": True, "apk_matches_gradle_output": True, "installer_matches_tested_output": True,
          "native_cross_run_id": cross["run_id"], "native_cross_p95_ms": cross["p95_ms"], "artifacts": artifacts}
if backend_evidence is not None:
    report["backend_evidence"] = backend_evidence
if android_evidence is not None:
    report["android_evidence"] = android_evidence
if windows_evidence is not None:
    report["windows_evidence"] = windows_evidence
output = ROOT / f"foundation/evidence/{VERSION}/release.json"
output.parent.mkdir(parents=True, exist_ok=True)
output.write_text(json.dumps(report, ensure_ascii=False, indent=2) + "\n", "utf-8")
print(json.dumps({"passed": True, "windows_sources": len(source_hashes), "android_sources": len(android_sources),
                  "artifacts": artifacts, "evidence": str(output)}, ensure_ascii=False))
