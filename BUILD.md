# Building

GitHub does it: a push to `main` builds the installer and tests it on real Windows. To publish a download, open Actions, choose "Build and test", then "Run workflow", and type the version. It is published only if the Windows test passes.

By hand on Linux: `apt install nsis gcc-mingw-w64-x86-64 && python3 build.py`. The version number is in `installer.nsi` and `app/main.py`. `RELEASE.md` holds the release notes: the app shows the bullet points under "English" or "Français" in its update notice, so keep those headings.

`tests/mock.py` stands in for the online services; the other scripts in `tests` run against it. `tests/amx.c` is only for running under Wine on server CPUs.

`tests/agnes_live.py` and `tests/make_looks.py` use the real filming service. Release runs also film one video with the key in the repository secret `AGNES_API_KEY`.
