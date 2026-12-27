# Security policy

tystio-viewer imports the modules you name to find their entries, analyzes their source, writes a manifest and serves a page. Importing runs the module's code, so only point it at code you would run. Security issues include a page or manifest that runs script taken from a project's names or strings, code that runs from source the viewer only analyzes and never imports, and a `dev` server on its default host (`127.0.0.1`) that answers requests from other origins.

## Supported versions

| Version | Security fixes |
|---|---|
| 0.3.x | Yes |
| 0.2.x and earlier | No |

## Report a vulnerability

Report privately on GitHub: open the [Security tab](https://github.com/motif-agent/motif-viewer/security) and choose **Report a vulnerability**. Do not open a public issue or pull request for a vulnerability. Include the version, the Python version, a minimal reproduction and the impact you see.

The maintainers acknowledge a report within 7 days and confirm or reject it within 30 days. A confirmed issue is fixed on a private branch and released with a GitHub security advisory; you are credited unless you ask not to be.

The project's governance and the tystio-agent security policy are in the [tystio-agent repository](https://github.com/motif-agent/motif-agent/blob/main/SECURITY.md).
