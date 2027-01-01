import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_env_example_lists_exactly_the_settings_the_code_reads():
    files = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "*.py"], cwd=ROOT, capture_output=True, text=True, check=True).stdout.split()
    source = "".join((ROOT / name).read_text(encoding="utf-8") for name in files if not name.startswith("tests/"))
    used = set(re.findall(r"getenv\(\s*\"(\w+)\"", source)) | set(re.findall(r"\(\"(\w+_API_KEY)\", \w+Provider\)", source))
    listed = re.findall(r"^#? ?([A-Z_]+)=", (ROOT / ".env.example").read_text(encoding="utf-8"), re.MULTILINE)
    assert sorted(listed) == sorted(used)
