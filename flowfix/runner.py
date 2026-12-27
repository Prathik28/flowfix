"""Run LibreLane on a design directory inside its container."""
import os
import subprocess
from pathlib import Path

IMAGE = "ghcr.io/librelane/librelane:3.1.1"
PDK = "gf180mcuD"
PDK_VOLUME = "flowfix-pdk"


def _env():
    env = dict(os.environ)
    sock = Path.home() / ".colima/default/docker.sock"
    if "DOCKER_HOST" not in env and sock.exists():
        env["DOCKER_HOST"] = f"unix://{sock}"
    return env


def run(design_dir, tag, config="config.json"):
    """Run the flow. Returns (exit_code, run_dir). The run log is run_dir.log."""
    design_dir = Path(design_dir).resolve()
    runs = design_dir / "runs"
    runs.mkdir(exist_ok=True)
    cmd = [
        "docker", "run", "--rm",
        "-v", f"{PDK_VOLUME}:/pdk", "-v", f"{design_dir}:/work", "-w", "/work",
        IMAGE, "librelane", "--manual-pdk", "--pdk-root", "/pdk", "--pdk", PDK,
        "--run-tag", tag, "--overwrite", config,
    ]
    with open(runs / f"{tag}.log", "w") as log:
        code = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT, env=_env()).returncode
    return code, runs / tag
