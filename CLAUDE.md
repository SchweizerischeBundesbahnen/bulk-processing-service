# CLAUDE.md

- Use `uv` for all Python tooling (`uv run tox`, `uv run pytest`, `uv sync`, `uv build`) — never `pip`, `python -m pip`, or bare tool invocations.
- Always use `uv sync --locked` (CI and Dockerfile) — verifies lockfile is consistent with `pyproject.toml`; never `--frozen`.
- Docker builds require `--build-arg APP_IMAGE_VERSION=<version>` for correct versioning; omitting it defaults to `0.0.0`.
- The runtime image is `ubi10/ubi-micro`, without a package manager, uv or curl. System packages go into the `rootfs` stage (`dnf --installroot`), Python and the venv into the `python` stage. The service runs as uid 1000 and writes only to `JOB_STORAGE_DIR` and `LOG_DIR`. Do not rely on `grep`, `sed`, `awk` or `which` at runtime. The healthcheck is the static binary of `intechcore/container-healthcheck`. It reads `PORT` and `TLS_CERT_FILE` like the app.
- Signed commits are required (GPG enforced via git config conditional includes).
- This is the bulk processing backend of the Polarion PDF Exporter. Keep code minimal and generic: the one piece of Polarion-specific logic is the optional verification of Polarion-issued tokens in `app/polarion_auth.py` (off unless `POLARION_JWKS_URL` is set); do not add other Polarion integration or domain-specific functionality.
- Line length is 240 characters (configured in ruff) — do not reformat to shorter lengths.
