# Security & privacy

The viewer performs no network requests or imported command execution. It does not prove that a receipt is truthful, that an agent identity is authentic, or that its check actually ran. SHA-256 agreement proves only byte equality relative to a claimed digest. Do not treat a matching hash as publisher or agent authenticity. Appending or exporting does not change these boundaries. Export contains imported task and receipt strings that may be sensitive; review the JSON before sharing. Locally selected log bytes and transient match state are not exported. Reopening a bundle requires explicitly comparing needed local logs again.

CLI run executes the explicit command you give it as your normal user; it is not a sandbox. Review that command and run it in an isolated checkout under ordinary least-privilege practices. Never paste credentials, customer data, private source, system paths, or raw logs into a public issue or third-party AI. Raw logs can contain secrets, and hashes can leak facts about predictable content. Keep local evidence private by default.

If reporting a vulnerability, avoid including real secrets. Describe reproducible synthetic steps and affected version. If private reporting is available in the repository's Security tab, use that channel. Otherwise request a private way to report it without publishing sensitive details.
