# PyPI release runbook

The package is **`atlas-local`** (verified available on PyPI and TestPyPI at
preparation time). Publishing is fully prepared but **never runs without the
owner**: it requires a one-time Trusted Publishing registration and, for
production, pushing a version tag. No API tokens are stored in this
repository.

## What is already automated

- `.github/workflows/release.yml`
  - builds the sdist + wheel,
  - verifies contents with `tools/package_build_check.py`
    (payload completeness, no `__pycache__`/dev files, `twine check`),
  - smoke-installs the built wheel in a clean venv and runs
    `atlas --version` / `atlas init`,
  - **manual dispatch** publishes to **TestPyPI**,
  - **tag push `v*`** publishes to **production PyPI**.
- CI runs the same build/content check on every push
  (`Distribution build and content check`).

## One-time owner setup (Trusted Publishing)

1. Create accounts on https://test.pypi.org and https://pypi.org.
2. On **TestPyPI**: Account → Publishing → "Add a new pending publisher":
   - PyPI project name: `atlas-local`
   - Owner: `Pranav-s79`  · Repository: `Atlas`
   - Workflow name: `release.yml`
   - Environment: `testpypi`
3. On **PyPI**: same, with environment `pypi`.
4. In the GitHub repo settings → Environments, create `testpypi` and `pypi`
   (optionally add a required reviewer to `pypi` for a manual approval gate).

## Release procedure

1. **Rehearsal:** Actions → Release → "Run workflow" (publishes to TestPyPI).
   Then verify from any machine:

   ```sh
   pip install --index-url https://test.pypi.org/simple/ atlas-local
   atlas --version
   ```

2. **Production:** update `version` in `pyproject.toml`, the layer
   `manifest.json`, and `atlas_cli/__init__.py` if they changed; ensure
   CHANGELOG has the release section; then:

   ```sh
   git tag v1.0.0-rc.2
   git push origin v1.0.0-rc.2
   ```

   The tag triggers build, validation, and publication. Note that PEP 440
   normalizes the package version to `1.0.0rc2`.

3. After the first successful publication, confirm the README renders
   correctly on the PyPI project page.

## Version consistency

Three places carry the version and must agree (PEP 440 vs SemVer spelling):

| Location | Format | Current |
|---|---|---|
| `pyproject.toml` `version` | PEP 440 | `1.0.0rc2` |
| `layers/base/manifest.json` `version` | SemVer | `1.0.0-rc.2` |
| `atlas --version` output | SemVer | `1.0.0-rc.2` |

`tests/test_curl_bootstrap.sh` greps the manifest version; update it when the
version changes.

## Explicitly not automated

- Creating the tag (owner action).
- TestPyPI/PyPI account and trusted-publisher registration (owner action).
- GitHub Releases (optional; create manually if wanted).
- Yanking or deleting releases.
