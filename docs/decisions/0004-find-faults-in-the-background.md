# 4. Find faults in the background

**Decision:** a request with alerts only notes them. Separate workers look for faults, several areas at a time, and remember each meter's answer for a minute.

**Why:** looking for faults means asking meters, and each answer takes time. Done inside the request with 20 ms per answer, the server failed at 100 alerts a second. In the background it accepted 800 a second with replies in 1 ms, and 95% of fault lists were updated within 10 seconds.

**Cost:** the fault list is always slightly behind, and a remembered answer can be up to a minute old. The age of the list has to be measured and shown.

**Also considered**

- *A message queue such as Kafka:* it would keep alerts safe if the server stops. Today they are only in memory and would be lost. One process is enough at this size, so the queue waits until that matters.
- *More alerts in each request:* this helps the server most, when the sender can do it.
