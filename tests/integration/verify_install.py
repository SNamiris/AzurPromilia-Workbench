"""Smoke-test the sdist-derived wheel with both dependency profiles outside the checkout."""

import argparse
import json
import os
import re
import subprocess
import tempfile
import time
import venv
from pathlib import Path
from urllib.request import Request, urlopen


def request(base, path, payload=None):
    if payload is None:
        req = Request(base + path)
    else:
        req = Request(base + path, data=json.dumps(payload).encode(), method="PUT",
                      headers={"Content-Type": "application/json"})
    with urlopen(req, timeout=5) as response:
        return json.load(response)


def verify_service(cli, work, env):
    web = work / "web"
    web.mkdir()
    (web / "index.html").write_text("<main>installed workbench</main>", encoding="utf-8")
    log_path = work / "serve.log"
    with log_path.open("wb") as log:
        process = subprocess.Popen([cli, "serve", "--port", "0", "--web-dist-dir", web], cwd=work,
                                   env=env, stdout=log, stderr=subprocess.STDOUT)
        try:
            deadline = time.monotonic() + 20
            while time.monotonic() < deadline:
                output = log_path.read_text(encoding="utf-8")
                match = re.search(r"Uvicorn running on (http://127\.0\.0\.1:\d+)", output)
                if match:
                    base = match[1]
                    break
                if process.poll() is not None:
                    raise RuntimeError(output)
                time.sleep(0.05)
            else:
                raise RuntimeError(f"服务启动超时\n{output}")

            health = request(base, "/api/health")
            assert health["status"] == "ok" and health["frontend_built"]
            assert len(request(base, "/api/catalog")["soulessence"]) == 77
            teams = "/api/presets/teams"
            summary = next(row for row in request(base, teams) if row["name"] == "han_youyou_pdf_case4")
            assert summary["protected"] and summary["source"] == "builtin"
            builtin = request(base, "/api/presets/teams/han_youyou_pdf_case4")
            for kind in ("heroes", "kibos", "globals"):
                assert request(base, f"/api/presets/{kind}") == []
            saved = request(base, f"{teams}/installed-user", {"config": builtin["config"]})
            assert saved["config"] == builtin["config"]
            assert next(row for row in request(base, teams) if row["name"] == "installed-user")["source"] == "user"
            with urlopen(base + "/rotation", timeout=5) as response:
                assert response.read() == b"<main>installed workbench</main>"
        finally:
            process.terminate()
            process.wait(timeout=10)


def verify_profile(wheel, external, server):
    work = external / ("server" if server else "base")
    work.mkdir()
    environment = work / "venv"
    venv.EnvBuilder(with_pip=True).create(environment)
    windows = os.name == "nt"
    bin_dir = environment / ("Scripts" if windows else "bin")
    python = bin_dir / ("python.exe" if windows else "python")
    cli = bin_dir / ("ap-workbench.exe" if windows else "ap-workbench")
    env = {key: value for key, value in os.environ.items()
           if not key.startswith("APW_") and key not in {"PYTHONPATH", "PYTHONHOME"}}
    user_data = work / "user-data"
    env.update(PYTHONUTF8="1", LOCALAPPDATA=str(user_data), XDG_DATA_HOME=str(user_data))

    profile = "[server]" if server else ""
    subprocess.run([python, "-m", "pip", "install", "--disable-pip-version-check", "--no-cache-dir",
                    f"azurpromilia-workbench{profile} @ {wheel.as_uri()}"], cwd=work, env=env, check=True)

    def run(*args):
        return subprocess.run(args, cwd=work, env=env, check=True, capture_output=True, encoding="utf-8").stdout

    assert "build-registry" in run(cli, "--help")
    assert "panel" in run(python, "-m", "ap_workbench", "--help")
    panel = json.loads(run(cli, "panel", "--example", "han_youyou_pdf_case4", "--format", "json"))
    assert panel["slots"][0]["hero"]["name"] == "寒悠悠"
    paths = json.loads(run(python, "-c", """
import json
import sys
from importlib.util import find_spec

import ap_workbench.engine
from ap_workbench.paths import builtin_presets_dir, checkout_root, registry_dir, user_presets_dir, web_dist_dir
from ap_workbench.registry.loader import load_registry

assert checkout_root() is None and web_dist_dir() is None
assert len(load_registry()) == 8
assert not any(name.startswith(('fastapi', 'uvicorn', 'ap_workbench.registry.compiler')) for name in sys.modules)
print(json.dumps({'builtin': str(builtin_presets_dir()), 'registry': str(registry_dir()),
                  'user': str(user_presets_dir()), 'server': find_spec('fastapi') is not None}))
"""))
    assert environment in Path(paths["registry"]).parents
    builtin_root = Path(paths["builtin"])
    assert environment in builtin_root.parents
    user_root = Path(paths["user"])
    assert paths["server"] == server
    assert user_root.resolve().is_relative_to(user_data.resolve()) and not user_root.exists()
    if server:
        verify_service(cli, work, env)
        assert (user_root / "teams" / "installed-user.yaml").is_file()
        assert not (builtin_root / "teams" / "installed-user.yaml").exists()
    print(f"通过仓外安装验证 {profile or '基础版'}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dist", type=Path)
    args = parser.parse_args()
    wheel, = args.dist.resolve().glob("azurpromilia_workbench-*.whl")
    sdist, = args.dist.resolve().glob("azurpromilia_workbench-*.tar.gz")
    assert sdist.is_file()
    with tempfile.TemporaryDirectory(prefix="ap-workbench-install-") as directory:
        for server in (False, True):
            verify_profile(wheel, Path(directory), server)


if __name__ == "__main__":
    main()
