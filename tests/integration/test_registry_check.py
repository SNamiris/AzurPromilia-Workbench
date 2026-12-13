import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CHECK = ROOT / "scripts" / "check_registry.py"


def test_check_registry_cli(tmp_path):
    result = subprocess.run([sys.executable, "-X", "utf8", str(CHECK)], cwd=tmp_path,
                            encoding="utf-8", capture_output=True)
    assert result.returncode == 0, result.stderr
    rule_count = len(list((ROOT / "data" / "rules").rglob("*.yaml")))
    assert f"8 份注册表与 {rule_count} 份 YAML 规则" in result.stdout


def test_check_registry_detects_changed_rule_bytes(tmp_path):
    rules = tmp_path / "rules"
    shutil.copytree(ROOT / "data" / "rules", rules)
    with (rules / "common_actions.yaml").open("ab") as file:
        file.write(b"\n# changed bytes\n")
    result = subprocess.run([sys.executable, "-X", "utf8", str(CHECK), "--rules-dir", str(rules)],
                            cwd=tmp_path, encoding="utf-8", capture_output=True)
    assert result.returncode == 1
    assert "yaml/common_actions.yaml 的 SHA-256 与注册表不一致" in result.stderr
