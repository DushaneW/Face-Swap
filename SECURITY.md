# Security

## Reporting

Please report vulnerabilities privately through GitHub's **Security → Report a vulnerability** on this repository, not in public issues. Include steps to reproduce and the output of `faceswap doctor`.

## Scope and defaults

- The server binds to `127.0.0.1` by default. Exposing it with `--host 0.0.0.0` gives anyone on your network full use of it. There is no authentication.
- Uploaded files live in a per-session temporary folder and are only served back to the session that uploaded them.
- Model files are verified against pinned checksums before they are loaded.
- Reports about bypassing the consent step, the content filter or the output labelling are also in scope.
