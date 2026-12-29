# Building

GitHub does it: a push to `main` builds the installer and tests it on real Windows. To publish a download, open Actions, choose "Build and test", then "Run workflow", and type the version. It is published only if the Windows test passes.

By hand on Linux: `apt install nsis gcc-mingw-w64-x86-64 && python3 build.py`. The version number is in `installer.nsi` and `app/main.py`.

`tests/mock.py` stands in for the online services; the other scripts in `tests` run against it. `tests/amx.c` is only for running under Wine on server CPUs.
