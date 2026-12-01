"""Run tests in a new project-local artifact folder without replacing prior runs."""

import pathlib
import subprocess
import sys
import uuid

root = pathlib.Path(__file__).resolve().parents[1]
artifacts = root / ".verification" / f"tests-{uuid.uuid4().hex[:12]}"
artifacts.mkdir(parents=True, exist_ok=False)
result = subprocess.run([sys.executable, "-m", "pytest", "-q", "--tb=short",
                         "--basetemp", str(artifacts / "tmp"),
                         "--junitxml", str(artifacts / "results.xml"), *sys.argv[1:]],
                        cwd=root, capture_output=True, text=True)
(artifacts / "output.txt").write_text(result.stdout + result.stderr, encoding="utf-8")
print(result.stdout, end="")
print(result.stderr, end="", file=sys.stderr)
print(f"Evidence: {artifacts}")
raise SystemExit(result.returncode)
