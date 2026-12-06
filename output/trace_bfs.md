# BFS trace on ISV Kestrel

Status: SOLVED. Expanded: 32. Generated: 84.

| Step | State | Successor decisions | Frontier after step |
| --- | --- | --- | --- |
| 1 | (MAINT,F) | COOL->(COOL,F) enqueued; FUEL->(FUEL,F) enqueued; HUB->(HUB,F) enqueued | (COOL,F), (FUEL,F), (HUB,F) |
| 2 | (COOL,F) | FUEL->(FUEL,F) duplicate, skipped; MAINT->(MAINT,F) duplicate, skipped | (FUEL,F), (HUB,F) |
| 3 | (FUEL,F) | MAINT->(MAINT,F) duplicate, skipped; COOL->(COOL,F) duplicate, skipped | (HUB,F) |
| 4 | (HUB,F) | COMM->(COMM,F) enqueued; MAINT->(MAINT,F) duplicate, skipped; MEDB->(MEDB,F) enqueued; GALY->(GALY,F) enqueued | (COMM,F), (MEDB,F), (GALY,F) |
| 5 | (COMM,F) | HYDR->(HYDR,F) enqueued; HUB->(HUB,F) duplicate, skipped; OBSV->(OBSV,F) enqueued | (MEDB,F), (GALY,F), (HYDR,F), (OBSV,F) |
| 6 | (MEDB,F) | HUB->(HUB,F) duplicate, skipped; CREW->(CREW,F) enqueued | (GALY,F), (HYDR,F), (OBSV,F), (CREW,F) |
| 7 | (GALY,F) | HUB->(HUB,F) duplicate, skipped; CREW->(CREW,F) duplicate, skipped; BRDG->(BRDG,F) enqueued | (HYDR,F), (OBSV,F), (CREW,F), (BRDG,F) |
| 8 | (HYDR,F) | LAB->(LAB,F) enqueued; CARG->(CARG,F) enqueued; COMM->(COMM,F) duplicate, skipped | (OBSV,F), (CREW,F), (BRDG,F), (LAB,F), (CARG,F) |
| 9 | (OBSV,F) | COMM->(COMM,F) duplicate, skipped; BRDG->(BRDG,F) duplicate, skipped | (CREW,F), (BRDG,F), (LAB,F), (CARG,F) |
| 10 | (CREW,F) | GALY->(GALY,F) duplicate, skipped; MEDB->(MEDB,F) duplicate, skipped; VAULT->(VAULT,T) enqueued | (BRDG,F), (LAB,F), (CARG,F), (VAULT,T) |
| 11 | (BRDG,F) | OBSV->(OBSV,F) duplicate, skipped; GALY->(GALY,F) duplicate, skipped; VAULT->(VAULT,T) duplicate, skipped | (LAB,F), (CARG,F), (VAULT,T) |
| 12 | (LAB,F) | TRSS->(TRSS,F) enqueued; HYDR->(HYDR,F) duplicate, skipped | (CARG,F), (VAULT,T), (TRSS,F) |
| 13 | (CARG,F) | TRSS->(TRSS,F) duplicate, skipped; GIMB->(GIMB,F) enqueued; HYDR->(HYDR,F) duplicate, skipped | (VAULT,T), (TRSS,F), (GIMB,F) |
| 14 | (VAULT,T) | BRDG->(BRDG,T) enqueued; CREW->(CREW,T) enqueued | (TRSS,F), (GIMB,F), (BRDG,T), (CREW,T) |
| 15 | (TRSS,F) | ENGC->(ENGC,F) enqueued; CARG->(CARG,F) duplicate, skipped; LAB->(LAB,F) duplicate, skipped | (GIMB,F), (BRDG,T), (CREW,T), (ENGC,F) |
| 16 | (GIMB,F) | ENGC->(ENGC,F) duplicate, skipped; CARG->(CARG,F) duplicate, skipped | (BRDG,T), (CREW,T), (ENGC,F) |
| 17 | (BRDG,T) | OBSV->(OBSV,T) enqueued; GALY->(GALY,T) enqueued; VAULT->(VAULT,T) duplicate, skipped | (CREW,T), (ENGC,F), (OBSV,T), (GALY,T) |
| 18 | (CREW,T) | GALY->(GALY,T) duplicate, skipped; MEDB->(MEDB,T) enqueued; VAULT->(VAULT,T) duplicate, skipped | (ENGC,F), (OBSV,T), (GALY,T), (MEDB,T) |
| 19 | (ENGC,F) | GIMB->(GIMB,F) duplicate, skipped; TRSS->(TRSS,F) duplicate, skipped | (OBSV,T), (GALY,T), (MEDB,T) |
| 20 | (OBSV,T) | COMM->(COMM,T) enqueued; BRDG->(BRDG,T) duplicate, skipped | (GALY,T), (MEDB,T), (COMM,T) |
| 21 | (GALY,T) | HUB->(HUB,T) enqueued; CREW->(CREW,T) duplicate, skipped; BRDG->(BRDG,T) duplicate, skipped | (MEDB,T), (COMM,T), (HUB,T) |
| 22 | (MEDB,T) | HUB->(HUB,T) duplicate, skipped; CREW->(CREW,T) duplicate, skipped | (COMM,T), (HUB,T) |
| 23 | (COMM,T) | HYDR->(HYDR,T) enqueued; HUB->(HUB,T) duplicate, skipped; OBSV->(OBSV,T) duplicate, skipped | (HUB,T), (HYDR,T) |
| 24 | (HUB,T) | COMM->(COMM,T) duplicate, skipped; MAINT->(MAINT,T) enqueued; MEDB->(MEDB,T) duplicate, skipped; GALY->(GALY,T) duplicate, skipped | (HYDR,T), (MAINT,T) |
| 25 | (HYDR,T) | LAB->(LAB,T) enqueued; CARG->(CARG,T) enqueued; COMM->(COMM,T) duplicate, skipped | (MAINT,T), (LAB,T), (CARG,T) |
| 26 | (MAINT,T) | COOL->(COOL,T) enqueued; FUEL->(FUEL,T) enqueued; HUB->(HUB,T) duplicate, skipped | (LAB,T), (CARG,T), (COOL,T), (FUEL,T) |
| 27 | (LAB,T) | TRSS->(TRSS,T) enqueued; HYDR->(HYDR,T) duplicate, skipped | (CARG,T), (COOL,T), (FUEL,T), (TRSS,T) |
| 28 | (CARG,T) | TRSS->(TRSS,T) duplicate, skipped; GIMB->(GIMB,T) enqueued; HYDR->(HYDR,T) duplicate, skipped | (COOL,T), (FUEL,T), (TRSS,T), (GIMB,T) |
| 29 | (COOL,T) | FUEL->(FUEL,T) duplicate, skipped; MAINT->(MAINT,T) duplicate, skipped | (FUEL,T), (TRSS,T), (GIMB,T) |
| 30 | (FUEL,T) | MAINT->(MAINT,T) duplicate, skipped; COOL->(COOL,T) duplicate, skipped | (TRSS,T), (GIMB,T) |
| 31 | (TRSS,T) | ENGC->(ENGC,T) enqueued; CARG->(CARG,T) duplicate, skipped; LAB->(LAB,T) duplicate, skipped | (GIMB,T), (ENGC,T) |
| 32 | (GIMB,T) | ENGC->(ENGC,T) duplicate, skipped; CARG->(CARG,T) duplicate, skipped | (ENGC,T) |
| goal | (ENGC,T) | goal test passed (carrying core, at control room): stop | (empty) |
