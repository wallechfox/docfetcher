# DocFetcher 1.1.27 (unofficial mirror + Ubuntu 16.04 builds)

This repository is an unofficial mirror of the [DocFetcher](https://docfetcher.sourceforge.net/)
source code, imported from SourceForge, with GitHub Actions workflows that build
Ubuntu 16.04 (glibc 2.23, GTK 3.18.9) x86_64 and arm64 (aarch64) packages.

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
| `build-16.04-arm64.yml` | `ubuntu-24.04-arm` | Zulu 21 arm64 JRE + patched SWT 4.17 (arm64) + arm64 natives | `docfetcher-1.1.27-linux-arm64-ubuntu16.04` |
| `build-16.04-x64.yml` | `ubuntu-24.04` | Zulu 21 x64 JRE + patched SWT 4.17 (x86_64) + x86_64 natives | `docfetcher-1.1.27-linux-x64-ubuntu16.04` |

Each artifact contains:

- `DocFetcher-1.1.27-Linux-64bit-Portable.zip`
- `DocFetcher-1.1.27-Linux-64bit-NonPortable.zip`
- `BUILD-INFO.txt`
- `SMOKE-TEST.txt`

Both workflows compile DocFetcher with JDK 21, bundle a Zulu 21 JRE (requires
glibc >= 2.17), and smoke-test the Portable bundle under Xvfb inside an
`ubuntu:16.04` container.

### Why SWT 4.17 instead of upstream SWT 3.126.0

Upstream DocFetcher 1.1.27 bundles SWT 3.126.0 (Eclipse 4.34), which requires
GTK >= 3.22. On Ubuntu 16.04 (GTK 3.18.9) its `libswt-pi3-gtk-*.so` references
symbols that do not exist in GTK 3.18 (`gtk_menu_popup_at_pointer`,
`gtk_native_dialog_run`, `gtk_popover_popdown`, `gdk_device_get_seat`, ...).
The dynamic linker aborts the whole JVM with

```
symbol lookup error: libswt-pi3-gtk-*.so: undefined symbol: gtk_menu_popup_at_pointer
```

as soon as a menu, file dialog or similar GTK 3.20+ code path is reached (e.g.
clicking a UI button).

To make DocFetcher run on Ubuntu 16.04 (x86_64 and arm64), the CI scripts build
a GTK-3.18-compatible SWT 4.17 from the official Eclipse drop
(`swt-4.17-gtk-linux-{x86_64,aarch64}.zip`, classes + `src.zip`):

1. `FileDialog` / `DirectoryDialog` (Java): restore the GTK < 3.20 version check
   and the classic `gtk_file_chooser_dialog_new` + `gtk_dialog_run` implementation
   that Eclipse dropped after SWT 4.15.
2. `os.c`: load `gtk_native_dialog_run` (GTK 3.20) and `gtk_popover_popdown`
   (GTK 3.22) through `GTK_LOAD_FUNCTION` (`dlsym`) instead of direct references,
   so the native library has no undefined GTK 3.20+/3.22+ symbols on GTK 3.18.
3. Rebuild `libswt-pi3-gtk-4936r26.so` and `libswt-gtk-4936r26.so` from source
   against Ubuntu 16.04's GTK 3.18.9 headers (`libgtk-3-dev`) inside an
   `ubuntu:16.04` container, then update `swt.jar` with the patched classes and
   rebuilt libraries.

The scripts are `.github/scripts/build-swt-4.17-gtk318.sh` and
`.github/scripts/patch-swt-4.17-gtk318.py`.

### Build-time modifications

Common to both architectures:

- `build.py`: macOS-only build steps are skipped; documentation is built with a
  Python venv (`Markdown`) instead of `uv`.
- SWT: upstream `swt-4.34-gtk-linux-x86_64.jar` is replaced with the patched
  SWT 4.17 jar (see above).

arm64 (aarch64):

- `HotkeyHandler.java`: uses a no-op hotkey listener on aarch64 (JXGrabKey has
  no arm64 native library).
- `libjnotify.so`: rebuilt for aarch64 from the JNotify Linux native sources
  (<https://github.com/redbooth/jnotify>, LGPL), adapted to the JNotify 0.94
  Java API bundled by DocFetcher. The adaptation patch is in the CI script.
- `docfetcher-daemon-linux`: rebuilt for aarch64 in an Ubuntu 16.04 container.
- x86-only native libraries are removed from the bundle.

x86_64 (amd64):

- `libjnotify.so` and `libJXGrabKey64.so` are kept as shipped.
- `docfetcher-daemon-linux`: upstream ships a 32-bit i386 binary, rebuilt as
  x86_64 in an Ubuntu 16.04 container.

## Smoke tests

`SMOKE-TEST.txt` is produced by `.github/scripts/smoke-test-16.04.sh` inside a
native-architecture `ubuntu:16.04` container under Xvfb (GTK 3.18.9):

1. SWT dialog/menu test (`.github/scripts/SwtSmoke.java`): shows a popup menu,
   opens `DirectoryDialog.open()` and `FileDialog.open()` (cancelled with
   `xdotool` Escape), verifies the classic GTK 3.18 dialog path works.
2. DocFetcher UI test: starts `./DocFetcher.sh`, waits for the main window,
   performs left/right clicks across the window, types text and presses
   Return/Escape, then checks the process is still alive and the log has no
   `symbol lookup error`, `UnsatisfiedLinkError` or `Exception in thread`.

## Notes

- On aarch64, global hotkeys are disabled (no arm64 JXGrabKey native).
- GTK itself may print harmless theme/accessibility warnings on GTK 3.18.
- Smoke tests exercise menu popup, both file dialogs and clicks/typing in the
  main window; full indexing/search of documents is not covered by CI.

## Updating from upstream

The upstream SourceForge Git history is not imported; this repository starts
from a snapshot commit of upstream `master`. To update, download a snapshot of
the new upstream revision, replace the tracked source files, and keep the files
added by this repository (`README.md`, `LICENSE`, `.github/`).
