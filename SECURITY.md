# Security Policy

## Supported versions

Security fixes are made against the latest release only.

| Version | Supported |
|---|---|
| 1.x | ✅ |

## Reporting a vulnerability

**Please do not open a public issue for security problems.**

Report privately through GitHub: open the repository's **Security** tab and
choose **Report a vulnerability**. You will get an acknowledgement within a few
days, and a fix or a decision within about two weeks. Credit is given in the
release notes unless you prefer otherwise.

## Security model

Lex Fridman Podcast Atlas is designed to run on your own machine, for you alone.

- **Localhost only.** The web server binds to `127.0.0.1:8765` and never to a
  public interface.
- **Browser-origin checks.** Every request's `Host` and `Origin` headers are
  validated, which blocks cross-site requests and DNS-rebinding attacks from
  other web pages you have open.
- **No network at query time.** Search runs against a local embedding index. No
  API key, no account, no telemetry.
- **The only outbound traffic** is the corpus builder (`scrape_lex.py`), which
  fetches the public conversation pages from lexfridman.com and, as a fallback,
  YouTube captions.
- **No code execution from data.** Conversation text and the graph are rendered as
  escaped text; links are restricted to `http(s)`.

Reports about any of these guarantees failing are especially welcome.

## Out of scope

- Running the server on a shared or public host (it is not designed for that).
- Vulnerabilities in third-party dependencies, unless this project uses them in
  an unsafe way. Please report those upstream.
- The unsigned Windows executable being flagged by SmartScreen or antivirus
  heuristics; that is expected for unsigned binaries.
