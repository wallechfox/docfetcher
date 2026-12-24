# DocFetcher 1.1.27 (unofficial mirror + Ubuntu 16.04 builds)

This repository is an unofficial mirror of the [DocFetcher](https://docfetcher.sourceforge.net/)
source code, imported from SourceForge, with GitHub Actions workflows that build
Ubuntu 16.04 (glibc 2.23) x86_64 and arm64 (aarch64) packages.

- Upstream project: <https://docfetcher.sourceforge.net/>
- Upstream code: <https://git.code.sf.net/p/docfetcher/code> (branch `master`)
- Imported upstream commit: `1a22d23a029d2368c821ea39c0ddbcf44f91c202` (DocFetcher 1.1.27)
- This repository is **not affiliated with or endorsed by** the DocFetcher author.

## License

DocFetcher is licensed under the **Eclipse Public License 1.0 (EPL-1.0)**; see
[`LICENSE`](LICENSE) (a plain-text copy of `dist/epl-v10.html` included in the
source tree). All original copyright notices and source headers are kept
unchanged.

Bundled third-party libraries under `lib/` remain under their own licenses (see
the license files in each `lib/*` directory and `misc/licenses.zip`).

Changes made in this mirror:

- Added `README.md`, `LICENSE`, `.github/workflows/` and `.github/scripts/`.
- No upstream source files are modified in this repository; patches are applied
  only at build time by the CI scripts.

## Builds

Two workflows run automatically on pushes to `main` (and can be started manually
via **Actions → Run workflow**):

| Workflow | Runner | Output | Artifact |
|---|---|---|---|
| `build-16.04-arm64.yml` | `ubuntu-24.04-arm` | Zulu 21 arm64 JRE + arm64 SWT 3.126.0 + arm64 natives | `docfetcher-1.1.27-linux-arm64-ubuntu16.04` |
| `build-16.04-x64.yml` | `ubuntu-24.04` | Zulu 21 x64 JRE + upstream x86_64 SWT 3.126.0 + x86_64 natives | `docfetcher-1.1.27-linux-x64-ubuntu16.04` |

Each artifact contains:

- `DocFetcher-1.1.27-Linux-64bit-Portable.zip`
- `DocFetcher-1.1.27-Linux-64bit-NonPortable.zip`
- `BUILD-INFO.txt`
- `SMOKE-TEST.txt`

Both workflows compile DocFetcher with JDK 21, bundle a Zulu 21 JRE (requires
glibc >= 2.17), and smoke-test the Portable bundle under Xvfb inside an
`ubuntu:16.04` container.

### Build-time modifications

Common to both architectures:

- `build.py`: macOS-only build steps are skipped; documentation is built with a
  Python venv (`Markdown`) instead of `uv`.

arm64 (aarch64):

- `HotkeyHandler.java`: uses a no-op hotkey listener on aarch64 (JXGrabKey has
  no arm64 native library).
- `libjnotify.so`: rebuilt for aarch64 from the JNotify Linux native sources
  (<https://github.com/redbooth/jnotify>, LGPL), adapted to the JNotify 0.94
  Java API bundled by DocFetcher. The adaptation patch is in the CI script.
- `docfetcher-daemon-linux`: rebuilt for aarch64 in an Ubuntu 16.04 container.
- SWT: the bundled x86_64 SWT jar is removed and replaced with
  `org.eclipse.swt.gtk.linux.aarch64:3.126.0` from Maven Central (sha256
  `313db0d13707218ae0802044d624af0f222d73f015cda2403ba5aece22afc5f9`).
- x86-only native libraries are removed from the bundle.

x86_64 (amd64):

- Upstream x86_64 SWT jar, `libjnotify.so` and `libJXGrabKey64.so` are kept as
  shipped.
- `docfetcher-daemon-linux`: upstream ships a 32-bit i386 binary, rebuilt as
  x86_64 in an Ubuntu 16.04 container.

## Notes

- SWT 3.126.0 requires GTK >= 3.22 and prints warnings on Ubuntu 16.04's GTK
  3.18.9, but the application still starts.
- On aarch64, global hotkeys are disabled (no arm64 JXGrabKey native).
- Smoke tests only verify startup under Xvfb, not full UI/indexing interaction.

## Updating from upstream

The upstream SourceForge Git history is not imported; this repository starts
from a snapshot commit of upstream `master`. To update, download a snapshot of
the new upstream revision, replace the tracked source files, and keep the files
added by this repository (`README.md`, `LICENSE`, `.github/`).
