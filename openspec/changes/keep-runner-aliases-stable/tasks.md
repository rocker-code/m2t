# Tasks

## 1. Keep mutable runner aliases stable

- [x] 1.1 Extend `tests/installer/image_publication_test.py` for P, V and S in the design. Run `python3 -B -m unittest discover -s tests/installer -p 'image_publication_test.py'` offline before the fix and record the failing prerelease alias access alongside the stable and rejection controls.
- [x] 1.2 Restrict both alias loops in `scripts/release-images.py` to stable versions after all shared checks. Rerun the focused tests and confirm P, V and S pass, including exact two-file handoff and stable readback.
- [x] 1.3 Update `docs/wiki/Imagem-do-runner.md` and `docs/installation-global.md`. Preview both guides and check that they distinguish immutable prerelease tags, stable runner aliases and GitHub Latest, with the same review, Minimum proof and handoff for both release types.
- [x] 1.4 Check Python, Git, GnuPG and fixture discovery, then run `python3 -B -m unittest discover -s tests/installer -p '*_test.py'` and strict change validation. Record results and confirm the diff leaves the pipeline and image recipes unchanged.
