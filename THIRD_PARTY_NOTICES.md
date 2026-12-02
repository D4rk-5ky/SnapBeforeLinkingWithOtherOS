# Third-party notices for the Linux executable

The executable bundles CPython 3.14 and selected standard-library extensions,
plus the PyInstaller 6.22.3 bootloader and runtime hooks. PyInstaller permits
redistribution of generated applications under its documented licensing exception;
see `licenses/PyInstaller-COPYING.txt` for its full terms.

Bundled shared libraries include libpython3.14, libexpat, zlib, OpenSSL
(libssl/libcrypto), zstd, liblzma and libbz2. Corresponding upstream and
Debian/Ubuntu package copyright/license notices are retained under `licenses/`,
together with referenced common-license texts. Public names/emails in those
notices are upstream attribution, not the repository owner's personal settings.
The OS supplies glibc and the dynamic loader; those are not bundled.

The full venv and build tools are not shipped. The build toolchain versions are
recorded in `downloads/linux-x86_64/BUILD-INFO.json`; the pinned packages are in
`dependencies.txt`. These notices do not assign a new license to the original
application. Keep this file and `licenses/` with redistributions of the binary.
