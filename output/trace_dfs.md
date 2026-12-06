# DFS trace on ISV Kestrel

Status: SOLVED. Expanded: 23. Generated: 60.

| Step | State | Successor decisions | Frontier after step |
| --- | --- | --- | --- |
| 1 | (MAINT,F) | COOL->(COOL,F) pushed; FUEL->(FUEL,F) pushed; HUB->(HUB,F) pushed | (HUB,F), (FUEL,F), (COOL,F) |
| 2 | (COOL,F) | FUEL->(FUEL,F) pushed; MAINT->(MAINT,F) not pushed (already expanded) | (HUB,F), (FUEL,F), (FUEL,F) |
| 3 | (FUEL,F) | MAINT->(MAINT,F) not pushed (already expanded); COOL->(COOL,F) not pushed (already expanded) | (HUB,F), (FUEL,F) |
| - | (FUEL,F) | popped a duplicate (already expanded): skipped | (HUB,F) |
| 4 | (HUB,F) | COMM->(COMM,F) pushed; MAINT->(MAINT,F) not pushed (already expanded); MEDB->(MEDB,F) pushed; GALY->(GALY,F) pushed | (GALY,F), (MEDB,F), (COMM,F) |
| 5 | (COMM,F) | HYDR->(HYDR,F) pushed; HUB->(HUB,F) not pushed (already expanded); OBSV->(OBSV,F) pushed | (GALY,F), (MEDB,F), (OBSV,F), (HYDR,F) |
| 6 | (HYDR,F) | LAB->(LAB,F) pushed; CARG->(CARG,F) pushed; COMM->(COMM,F) not pushed (already expanded) | (GALY,F), (MEDB,F), (OBSV,F), (CARG,F), (LAB,F) |
| 7 | (LAB,F) | TRSS->(TRSS,F) pushed; HYDR->(HYDR,F) not pushed (already expanded) | (GALY,F), (MEDB,F), (OBSV,F), (CARG,F), (TRSS,F) |
| 8 | (TRSS,F) | ENGC->(ENGC,F) pushed; CARG->(CARG,F) pushed; LAB->(LAB,F) not pushed (already expanded) | (GALY,F), (MEDB,F), (OBSV,F), (CARG,F), (CARG,F), (ENGC,F) |
| 9 | (ENGC,F) | GIMB->(GIMB,F) pushed; TRSS->(TRSS,F) not pushed (already expanded) | (GALY,F), (MEDB,F), (OBSV,F), (CARG,F), (CARG,F), (GIMB,F) |
| 10 | (GIMB,F) | ENGC->(ENGC,F) not pushed (already expanded); CARG->(CARG,F) pushed | (GALY,F), (MEDB,F), (OBSV,F), (CARG,F), (CARG,F), (CARG,F) |
| 11 | (CARG,F) | TRSS->(TRSS,F) not pushed (already expanded); GIMB->(GIMB,F) not pushed (already expanded); HYDR->(HYDR,F) not pushed (already expanded) | (GALY,F), (MEDB,F), (OBSV,F), (CARG,F), (CARG,F) |
| - | (CARG,F) | popped a duplicate (already expanded): skipped | (GALY,F), (MEDB,F), (OBSV,F), (CARG,F) |
| - | (CARG,F) | popped a duplicate (already expanded): skipped | (GALY,F), (MEDB,F), (OBSV,F) |
| 12 | (OBSV,F) | COMM->(COMM,F) not pushed (already expanded); BRDG->(BRDG,F) pushed | (GALY,F), (MEDB,F), (BRDG,F) |
| 13 | (BRDG,F) | OBSV->(OBSV,F) not pushed (already expanded); GALY->(GALY,F) pushed; VAULT->(VAULT,T) pushed | (GALY,F), (MEDB,F), (VAULT,T), (GALY,F) |
| 14 | (GALY,F) | HUB->(HUB,F) not pushed (already expanded); CREW->(CREW,F) pushed; BRDG->(BRDG,F) not pushed (already expanded) | (GALY,F), (MEDB,F), (VAULT,T), (CREW,F) |
| 15 | (CREW,F) | GALY->(GALY,F) not pushed (already expanded); MEDB->(MEDB,F) pushed; VAULT->(VAULT,T) pushed | (GALY,F), (MEDB,F), (VAULT,T), (VAULT,T), (MEDB,F) |
| 16 | (MEDB,F) | HUB->(HUB,F) not pushed (already expanded); CREW->(CREW,F) not pushed (already expanded) | (GALY,F), (MEDB,F), (VAULT,T), (VAULT,T) |
| 17 | (VAULT,T) | BRDG->(BRDG,T) pushed; CREW->(CREW,T) pushed | (GALY,F), (MEDB,F), (VAULT,T), (CREW,T), (BRDG,T) |
| 18 | (BRDG,T) | OBSV->(OBSV,T) pushed; GALY->(GALY,T) pushed; VAULT->(VAULT,T) not pushed (already expanded) | (GALY,F), (MEDB,F), (VAULT,T), (CREW,T), (GALY,T), (OBSV,T) |
| 19 | (OBSV,T) | COMM->(COMM,T) pushed; BRDG->(BRDG,T) not pushed (already expanded) | (GALY,F), (MEDB,F), (VAULT,T), (CREW,T), (GALY,T), (COMM,T) |
| 20 | (COMM,T) | HYDR->(HYDR,T) pushed; HUB->(HUB,T) pushed; OBSV->(OBSV,T) not pushed (already expanded) | (GALY,F), (MEDB,F), (VAULT,T), (CREW,T), (GALY,T), (HUB,T), (HYDR,T) |
| 21 | (HYDR,T) | LAB->(LAB,T) pushed; CARG->(CARG,T) pushed; COMM->(COMM,T) not pushed (already expanded) | (GALY,F), (MEDB,F), (VAULT,T), (CREW,T), (GALY,T), (HUB,T), (CARG,T), (LAB,T) |
| 22 | (LAB,T) | TRSS->(TRSS,T) pushed; HYDR->(HYDR,T) not pushed (already expanded) | (GALY,F), (MEDB,F), (VAULT,T), (CREW,T), (GALY,T), (HUB,T), (CARG,T), (TRSS,T) |
| 23 | (TRSS,T) | ENGC->(ENGC,T) pushed; CARG->(CARG,T) pushed; LAB->(LAB,T) not pushed (already expanded) | (GALY,F), (MEDB,F), (VAULT,T), (CREW,T), (GALY,T), (HUB,T), (CARG,T), (CARG,T), (ENGC,T) |
| goal | (ENGC,T) | goal test passed (carrying core, at control room): stop | (GALY,F), (MEDB,F), (VAULT,T), (CREW,T), (GALY,T), (HUB,T), (CARG,T), (CARG,T) |
