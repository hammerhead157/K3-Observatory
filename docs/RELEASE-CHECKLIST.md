# Source distribution and verification checklist

1. Confirm code license, appropriate authorship/credit, and data-license status for exact catalog release and changed table.
2. Inspect only staged allowlisted files; no raw real data, embedded observational HTML, chat/Obsidian/Excel, source conversation IDs, personal file paths or credentials. No broad copies or broad Git add.
3. Limited amended synthetic-preview retest reported Dec 24 at 19:54 Eastern: selection, search, filter, zoom/reset and Overview passed; audit and cross-match unavailable with no undefined counts or empty JSON. This is not a comprehensive UI run (exports, all other paths and external requests not reported). Separately validate the source-only build/reproduction path on lawful pinned inputs, including null/missing/partial cross-match metadata and real-data audit display; verify generated observational HTML, real-data hashes, exports and no unintended external requests. Record manual smoke, builder checks and scientific validation as distinct evidence.
4. Use a local credential/PII scan before commit. Static marker check performed during staging is not a professional security audit. Check git status and explicit staged diff. Do not accidentally include ignored generated files using forced adds.
5. Distribute only the reviewed source-only tree, never the private artifact/archive directory. Keep generated data, credentials and private records excluded.
6. Maintain any repository URL and release commit hash in a separate provenance register; private archive records never become repository content.

