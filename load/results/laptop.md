# Load test results, 1 January 2027

Output of `load/run.py` on a Windows laptop with 12 logical processors. The load generator ran on the same computer, so it competed for the processor. Each step lasts up to 10 seconds. "Not all sent" means the step ended before every alert was sent, so the final fault lists weren't compared.

**Meters answer at once. Faults are found inside each request** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 400 | 398 | 91 ms | 19 | 0.0 s | 324,357 | not all sent |
| 800 | 611 | 816 ms | 1,893 | 0.0 s | 582,184 | not all sent |
| 1,600 | 1,075 | 838 ms | 5,539 | 0.0 s | 258,200 | not all sent |
| 3,200 | 2,996 | 321 ms | 7,430 | 0.0 s | 75,812 | not all sent |

**Meters answer at once. Faults are found in the background** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 400 | 400 | 1 ms | 0 | 0.21 s | 4,194 | not all sent |
| 800 | 800 | 11 ms | 0 | 0.22 s | 7,990 | not all sent |
| 1,600 | 1,590 | 32 ms | 61 | 0.21 s | 8,911 | 50 of 50 |
| 3,200 | 2,991 | 113 ms | 3,195 | 0.22 s | 6,465 | not all sent |

**The same, 500 areas and 50 alerts in each request** (499,000 homes, 95,463 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 5,000 | 5,000 | 12 ms | 0 | 0.21 s | 47,728 | not all sent |
| 20,000 | 19,800 | 135 ms | 24 | 0.27 s | 93,701 | 500 of 500 |
| 80,000 | 63,450 | 1,137 ms | 791 | 0.36 s | 66,186 | not all sent |

**A meter takes 20 ms. Inside each request** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 100 | 74 | 10,001 ms | 370 | 2.2 s | 38,447 | not all sent |
| 400 | 83 | 10,001 ms | 3,516 | 2.2 s | 38,787 | not all sent |
| 800 | 83 | 10,001 ms | 7,531 | 2.2 s | 38,825 | not all sent |

**A meter takes 20 ms. In the background, one area at a time** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 100 | 100 | 2 ms | 0 | 24.61 s | 1,630 | not all sent |
| 400 | 400 | 1 ms | 0 | 33.89 s, 30 areas never | 1,930 | not all sent |
| 800 | 800 | 1 ms | 0 | 35.44 s, 40 areas never | 1,944 | not all sent |

**A meter takes 20 ms. In the background, 16 areas together, answers remembered** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 100 | 100 | 2 ms | 0 | 1.29 s | 1,221 | not all sent |
| 400 | 400 | 1 ms | 0 | 6.0 s | 4,150 | not all sent |
| 800 | 800 | 1 ms | 0 | 10.24 s | 7,488 | not all sent |

**The same, 50 areas together** (49,900 homes, 9,067 alerts)

| Alerts a second, asked | Reached | 95% of replies within | Failed or not sent | 95% of fault lists updated within | Meters asked | Areas right |
|---|---|---|---|---|---|---|
| 100 | 100 | 2 ms | 0 | 1.19 s | 1,217 | not all sent |
| 400 | 400 | 1 ms | 0 | 4.04 s | 3,102 | not all sent |
| 800 | 800 | 1 ms | 0 | 6.17 s | 5,363 | not all sent |

