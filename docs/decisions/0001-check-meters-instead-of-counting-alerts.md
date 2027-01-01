# 1. Check meters instead of counting alerts

**Decision:** use alerts only to know where to look, then ask nearby meters before naming a fault.

**Why:** in large outages most alerts never arrive, so a low count can mean a small outage or a huge one. In storms with 3 faults, counting alone was right 35% of the time when it named a device. Checking meters was right 95% of the time.

**Cost:** about 77 meter checks for a storm with 3 faults. A real meter network has limited capacity during a storm, so the number of checks has to stay visible in every test.

**Also considered**

- *An AI model:* slower, costs money for each call, and can't show that an answer is exact. The question has a definite answer that code finds in about a millisecond.
- *More checks for each decision:* going from 2 meters to 20 changed accuracy by less than one percentage point. The limit stays at 5.

**Look again if** checks become slow or limited, or if real outage data shows a different pattern.
