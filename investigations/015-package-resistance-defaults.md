---
title: Should thermal-mcp-server keep its invented package resistance?
question: The default of 60 mK/W between chip and plate has no source. An estimate from the chip area gives 10 to 40 for the H100. Keep it, replace it or ask the caller for it?
could_change: Every junction temperature the package prints by default
status: waiting
needs: A choice. Recommended is to use the estimate from the chip area as a band and drop the invented value. Not urgent, because the docs call it a placeholder
---

See `docs/decisions.md` (2026-11-29) and `docs/fidelity-results.md` there.
