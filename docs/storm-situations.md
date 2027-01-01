# Storm situations the simulator must create

Each one should be repeatable from a seed, so that a fix can be tested on the same storm.

| Situation | What happens | What it tests |
|---|---|---|
| One blown fuse | A small group of homes goes dark and most of their alerts arrive | The basic case: name the right fuse |
| Main line down | The whole feeder goes dark and most alerts never arrive | Finding a large fault from few alerts |
| Hidden second fault | A fuse is blown behind a broken line, so repairing the line leaves some homes dark | Noticing who is still out after a repair |
| Noisy alerts | Alerts come late, twice, or from homes that still have power | Ignoring repeats and false alarms |
| Many faults at once | Several unrelated faults start within minutes | Keeping faults apart, and deciding what comes first |

The simulator can already lose and delay alerts. Repeated and false alerts, and storms with several faults, come next.
