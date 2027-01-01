# What survives when things go wrong

Each result comes from `uv run checks/disruptions.py`, on simulated storms with 5 faults. It needs no AI key, because a stand-in with simple rules takes the model's place.

| What goes wrong | Result |
|---|---|
| Alerts come late, three times each, and 20% of healthy homes raise a false one | Still finds 93% of visible faults. Names 188 wrong suspects in 100 storms instead of 11, of which 4 look confirmed |
| Only 10% of the usual alerts arrive | **Finds 39% of visible faults instead of 93%** |
| A fault hides behind a bigger one | None of 485 are visible at first. After the first repairs, checking those homes again finds 397 (82%) |
| Six customers send wrong or hostile reports | The job list stays the same in 18 of 19 storms |
| A crew drops out after it was sent | A valid new plan in all 31 cases, with a new approval |
| The model never answers | The plan is ready in 5 seconds instead of 32, after the fix below |
| The program is killed while waiting, or just after sending crews | It resumes, and no crew is sent twice ([tests](../tests/test_workflow.py)) |

## Lost alerts

Without alerts, nothing tells the fault finder where to look. Asking meters directly helps, at a price:

| With 10% of the usual alerts | Visible faults found | Wrong suspects in 100 storms | Meters asked per storm |
|---|---|---|---|
| Alerts only | 39% | 3 | 22 |
| Also ask one home behind every device | 98% | 857 | 628 |
| The same, but a fault without an alert must be confirmed | 66% | 13 | 628 |

About 3% of meters never answer, so one silent meter proves little. The third row is the best balance here. It isn't part of the workflow yet, because asking 628 of 998 meters in a storm may not be realistic.

## A model that never answers

Each call waits for its time limit and then tries again. With many calls in a storm, those waits add up. In this test the limit was 2 seconds, and the plan took 32 seconds. The normal limit is 30 seconds, so the real wait would be far longer.

Now the client stops calling for a minute after 5 failures in a row, and every step uses its simpler fallback at once. The same storm took 5 seconds.

## The report that changed a job list

In one of the 19 storms, a wrong report came from a home whose meter never answers. The fault finder can't tell that from a real outage, so it added a job to inspect it. That costs a patrol a trip, and is better than ignoring a customer.
