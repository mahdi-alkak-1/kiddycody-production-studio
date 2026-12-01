# KiddyCody Production Studio — Phase 0 setup report

Prepared on December 1, 2026 (Asia/Beirut).
Project: `C:\Main folder\kiddycody-production-studio`.

Publication note (Phase 1.1): personal machine paths were generalized before the
private GitHub push. The original report is preserved locally in ignored
`.verification/phase1-1-originals/SETUP_REPORT.md`. Phase 0 outcomes are unchanged.

## Scope

Environment preparation only. No production engine, application dependencies, remote repository, paid API calls, or Git commits were created.

## Before setup

- The project directory was empty, including hidden entries.
- OS: Microsoft Windows 11 Home, x64, version 10.0.26300 (registry: 26H2, build 26300.10075). The registry's legacy ProductName says Windows 10 Home; CIM identifies Windows 11 Home.
- Codex CLI: 0.170.0, independently verified with `codex.cmd --version`.
- WinGet: 1.29.380.
- Git and FFmpeg/FFprobe: absent from PATH, relevant installed-package records, and checked standard installation locations. No whole-disk search of personal files was performed.
- Python: an existing, working Python 3.11.9 was registered at a pre-existing installation outside this repository (discoverable with `py -0p`), but absent from PATH. Only its registration and executable version were checked; its files were not changed.
- `python` and `python3` resolved to Windows Store execution aliases, rather than a usable interpreter on PATH. `pip` was unavailable.
- Approximately 628 GB of free disk space was observed during setup.

## Package selection and installations

All three packages were installed from the WinGet community source using exact package IDs. WinGet verified installer hashes before execution. Package metadata and install output are retained in `.setup/`.

| Tool | WinGet ID | Installed version | Scope/location |
| --- | --- | --- | --- |
| Git | Git.Git | 2.56.1.windows.1 | `C:\Program Files\Git\cmd\git.exe` |
| Python | Python.Python.3.13 | 3.13.17, x64 | `%LOCALAPPDATA%\Programs\Python\Python313\python.exe` |
| pip | Bundled with Python | 26.2.2 | `%LOCALAPPDATA%\Programs\Python\Python313\Scripts\pip.exe` |
| FFmpeg / FFprobe | Gyan.FFmpeg | 9.1-full_build-www.gyan.dev | Executables in the directory below |

FFmpeg executable: `%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin\ffmpeg.exe`.

FFprobe executable: `%LOCALAPPDATA%\Microsoft\WinGet\Packages\Gyan.FFmpeg_Microsoft.Winget.Source_8wekyb3d8bbwe\ffmpeg-9.1-full_build\bin\ffprobe.exe`.

Python 3.13 was selected as a supported, established interpreter line within the current PyTorch Windows compatibility range. Version 3.13.17 was the version offered by this WinGet package at setup time; it is not a claim that it is the newest upstream patch. The existing Python 3.11.9 installation was preserved. Future engine dependencies still need their own compatibility and security review.

References: [Python supported versions](https://devguide.python.org/versions/), [PyTorch installation compatibility](https://docs.pytorch.org/get-started/).

Installation command pattern (used once for each exact ID above):

```powershell
winget install --id Git.Git --exact --source winget --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
winget install --id Python.Python.3.13 --exact --source winget --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
winget install --id Gyan.FFmpeg --exact --source winget --scope user --silent --accept-package-agreements --accept-source-agreements --disable-interactivity
```

Although user scope was requested for Git, the installer reported possible administrator elevation and installed successfully under Program Files. No outstanding approval was required to finish Git installation.

## PATH and virtual environment

The initial PATH was saved in `.setup/environment-before.json`. Git's installer added `C:\Program Files\Git\cmd` to the machine PATH. Python's installer prepended its interpreter, Scripts, and Launcher directories to the user PATH, ahead of the Windows Store aliases. All original user and machine PATH entries were verified as retained.

WinGet added FFmpeg's `bin` directory (shown above) to the user PATH and registered ffmpeg, ffprobe, and ffplay command aliases. No manual persistent PATH changes were necessary. The final PATH snapshot is `.setup/environment-after.json`; resolved executable locations are in `.setup/resolved-executables.json`. Final verification refreshed the test process from the persisted machine and user PATH values.

A project-local virtual environment was created with Python 3.13.17:

```powershell
& "$env:LOCALAPPDATA\Programs\Python\Python313\python.exe" -m venv .venv
.\.venv\Scripts\python.exe -m pip --version
.\.venv\Scripts\python.exe -m pip check
```

Virtual environment isolation, pip 26.2.2, SSL initialization (OpenSSL 3.5.9), and SQLite 3.50.4 passed. No third-party Python libraries were installed. Activation is optional; direct use of `.venv\Scripts\python.exe` avoids requiring a PowerShell execution-policy change.

## Git initialization

```powershell
git init --initial-branch=main .
git status --short --branch
git remote -v
```

The repository is local, on `main`, with no commits and no remotes. No global Git configuration or identity was changed. `.gitignore` excludes `.venv/`, `.setup/`, and Python bytecode.

## Final verification

All Phase 0 checks passed. These commands succeeded using the persisted Windows PATH:

```powershell
git --version
python --version
pip --version
python -m pip check
py -0p
ffmpeg -version
ffprobe -version
.\.venv\Scripts\python.exe .\scripts\verify_environment.py
```

The Python launcher lists both 3.13 and the preserved 3.11 installation, with 3.13 as its default. Windows CMD activation via `.venv\Scripts\activate.bat` also passed, resolving Python to the project virtual environment.

The repeatable smoke test verified:

- Python 3.13 virtual environment isolation, SSL initialization, pip availability, and `pip check` with no broken requirements.
- Git's repository root, absence of remotes, and blob hashing against an independently computed expected SHA-1.
- FFmpeg generation of a one-second, 320x240, 24 fps MP4 with H.264 video and AAC audio.
- FFprobe JSON parsing and assertions for video codec, dimensions, audio codec, and duration.
- Complete decoding of both generated streams with FFmpeg error handling enabled.

Evidence is retained in `.setup/smoke-summary.log` and `.setup/smoke-5rii9dud/results.json`. The generated `smoke.mp4` and Git sample are retained in that same artifact directory. Each future smoke-test run creates a fresh directory and refuses media output overwrite.

Remaining blockers: none for Phase 0. Restart existing terminal hosts if they retain an old PATH. GPU acceleration, AI providers, network API integration, and production-library compatibility are outside this phase and were not tested.

## Observations and error handling

- The Python issue was diagnosed as missing PATH visibility, rather than a missing installation. A separate current project interpreter was installed without changing the existing installation.
- WinGet package-list queries returned “No installed package found” for Git and FFmpeg, confirming the inventory checks; this was expected before installation.
- Downloads spent time without console progress. WinGet diagnostics and download-file timestamps confirmed activity, and downloads were allowed to finish. A read-only HTTP check confirmed the Git installer URL was reachable.
- The initial package inventory accepted the Microsoft Store source agreement. Subsequent package inspection and installations explicitly used only `--source winget`.
- PowerShell rejected `.setup/configure-path.ps1` because script execution is disabled. No policy was changed or bypassed. Verification continued through directly issued commands, and installer-managed PATH configuration proved sufficient. The unused helper remains as an audit artifact; it is not required for setup or normal project use.
- Existing terminal processes can retain an old PATH. Open a new terminal (restart the terminal-hosting app if necessary) after setup.

## Project directory contents

```text
kiddycody-production-studio/
  .git/                         Local repository metadata
  .gitignore                    Environment/artifact exclusions
  .venv/                        Python 3.13 project virtual environment
  .setup/                       PATH snapshots, package metadata, logs, smoke artifacts
  scripts/
    verify_environment.py       Repeatable Phase 0 smoke tests
  SETUP_REPORT.md               This report
```

## Preservation and boundaries

No pre-existing personal files or directories were deleted. No existing software was uninstalled. No unrelated project was modified. No security controls or execution policies were disabled. Changes outside this project were limited to prerequisite installation, package-manager installation activity, and necessary PATH configuration. Existing PATH entries were retained; the original PATH was not reset or replaced with a fixed list.
