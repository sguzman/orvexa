import json
import subprocess
import sys


def test_preview_cli_counts_only(tmp_path):
    path = tmp_path / "source.json"
    data = dict(schema="chatarium-native-visible-transcript", version=1,
                conversation_id="source-1", title="PRIVATE_TITLE",
                coverage="visible_user_assistant_and_verified_mcp_and_siwc_activity",
                remote_delivery_not_proven=True, assistant_stream_may_be_partial=True,
                message_count=1, messages=[dict(role="user", event_sequence=1, text="PRIVATE_TEXT")])
    path.write_text(json.dumps(data))
    before = path.read_bytes()
    cmd = [sys.executable, "-m", "orvexa", "--preview", "chatarium", str(path)]
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    assert result.returncode == 0, result.stderr
    summary = json.loads(result.stdout)
    assert summary["message_count"] == 1
    assert summary["delivery"] == "unknown"
    assert "PRIVATE" not in result.stdout
    assert path.read_bytes() == before
    data["message_count"] = 2
    path.write_text(json.dumps(data))
    result = subprocess.run(cmd, capture_output=True, text=True, timeout=15)
    assert result.returncode != 0
    assert "PRIVATE" not in result.stderr + result.stdout
