# Build a Linux executable

The app uses Python's standard library. `dependencies.txt` pins PyInstaller
and its required supporting packages for the build environment.
The built executable bundles Python. It does not bundle ZFS or `mail`.

## Requirements

- Linux, Python **3.10+** (excluding Python 3.10.0 for PyInstaller), pip and venv support.
- A shared Python library, plus `ldd`, `objdump` and `objcopy` for library inspection.
- On Debian/Ubuntu, install the build prerequisites with:

```bash
sudo apt-get update
sudo apt-get install python3 python3-venv python3-pip python3-dev binutils
```

Build as your ordinary user. Do not run pip or the build as root.
ZFS is needed only to perform application operations, not to compile or run tests.
Tests mock all storage and mail commands.

## Create and use a venv

From the repository root:

```bash
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r dependencies.txt
python -m pip check
./build.sh
deactivate
```

`build.sh` uses `.venv/bin/python`, runs the test suite, creates a single-file
executable with PyInstaller, and checks its `--help` and `--version` output.
It stops on any failed step. Use `./build.sh --help` for its command help.

The equivalent PyInstaller command, after running tests, is:

```bash
.venv/bin/python -m unittest discover -s tests -v
.venv/bin/python -m PyInstaller --clean --noconfirm --onefile \
  --name SnapBeforeLinkingWithOtherOS --distpath dist --workpath build \
  --specpath build SnapBeforeLinkingWithOtherOS.py
./dist/SnapBeforeLinkingWithOtherOS --help
./dist/SnapBeforeLinkingWithOtherOS --version
```

The output is `dist/SnapBeforeLinkingWithOtherOS`. It accepts the same flags as
the Python source. Keep real dataset files outside the repository, or use the
ignored filename `datasets.local.txt`.

## Platform compatibility

PyInstaller builds for the OS and architecture on which it runs. The committed
download is **Linux x86-64**, built with Python 3.14.4 on a **glibc 2.43** system.
It is tested on that environment; compatibility with older glibc systems is not
claimed. Rebuild on the oldest Linux system you intend to support. See
`downloads/linux-x86_64/BUILD-INFO.json` for the exact build and dependency versions.
This program's root/ZFS checks are Linux-specific; a Windows `.exe` is not supplied.

At runtime, a one-file executable extracts bundled libraries to a temporary
directory. That filesystem must allow executable mappings and symbolic links.
Application logs are separate: next to the installed executable when writable,
otherwise under the existing temporary-directory fallback described in README.
External `zfs` and `mail` processes receive the original system library lookup.

## Publish a tested download on next

After the build succeeds, copy only the finished artifact into the platform
download directory and regenerate its checksum:

```bash
mkdir -p downloads/linux-x86_64
install -m 755 dist/SnapBeforeLinkingWithOtherOS \
  downloads/linux-x86_64/SnapBeforeLinkingWithOtherOS
(cd downloads/linux-x86_64 && sha256sum SnapBeforeLinkingWithOtherOS > SHA256SUMS.txt)
```

Update `BUILD-INFO.json` with the actual Python/PyInstaller/platform and dependency
versions; run `python -m pip freeze` inside the build venv to obtain its packages.
Review the artifact for embedded personal paths or credentials before publishing.
`THIRD_PARTY_NOTICES.md` and `licenses/` accompany the current binary.

`.gitignore` excludes `.venv/`, `venv/`, `env/`, `build/`, `dist/`, generated
`.spec` files, bytecode, caches and runtime logs. The selected executable under
`downloads/` is deliberately tracked so it is downloadable from the `next` branch.
The build command does not commit or push anything automatically.

## Official references

- [PyInstaller requirements](https://pyinstaller.org/en/stable/requirements.html)
- [Linux compatibility](https://pyinstaller.org/en/stable/usage.html#making-gnu-linux-apps-forward-compatible)
- [Frozen application paths](https://pyinstaller.org/en/stable/runtime-information.html)
- [External programs and library paths](https://pyinstaller.org/en/stable/common-issues-and-pitfalls.html#launching-external-programs-from-the-frozen-application)
