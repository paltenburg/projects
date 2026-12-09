# Release versioning

For every user-facing change, increment the visible version of the affected site in its entry HTML, and update the displayed modification date/time (Europe/Amsterdam). This includes HTML, JavaScript, CSS, PWA assets and configuration changes. Voorraad, Layton and Bennema-state use #site-build-version; increment the semantic version there. Filmpje uses #versionTimestamp and data-revision; increment both displayed revision and data-revision and update the time. Ontwikkelpunten uses .build labels; keep all instances synchronized. The optional automatic inline-code build fingerprint supplements, but never replaces, the explicit version. Do not fetch the current GitHub branch version to label an older cached page. Keep labels unobtrusive and visible.

# Shared technical knowledge

Read relevant documentation under `docs/` before modifying integrations. For Marktplaats, start with `docs/marktplaats/README.md` and `access.md`. Record new verified findings with source and date. Keep offline tests separate from live access. Do not silently change the project's synchronization schedule or publication settings. Respect access constraints and never bypass blocks. Document the relevant terms and operational limits.
