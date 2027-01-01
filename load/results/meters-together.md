# Asking meters together, 1 January 2027 22:19

**Prediction, written before the run:** at 800 alerts a second, 95% of fault lists update within 1.5 seconds, down from 10. The finder asks every home with an alert, one by one, and those checks can run together. The checks inside the fault search stay one by one. The number of meters asked should grow, because alerts are handled sooner.

**A meter takes 20 ms. In the background, 16 areas together, answers remembered** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 800 | 800 | 2 ms | 0 | 7.54 s | 6,936 | not all sent |

**The same, 50 areas together** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 800 | 800 | 1 ms | 0 | 7.09 s | 7,142 | not all sent |

**16 areas together, and up to 200 meters asked at once** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 100 | 100 | 2 ms | 0 | 0.66 s | 1,222 | not all sent |
| 400 | 400 | 5 ms | 0 | 0.68 s | 4,180 | not all sent |
| 800 | 793 | 85 ms | 67 | 0.77 s | 7,889 | not all sent |

