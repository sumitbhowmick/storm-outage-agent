// Send storm alerts at a fixed rate, whether or not the server keeps up. Started by load/run.py.
import http from "k6/http";
import { SharedArray } from "k6/data";
import exec from "k6/execution";
import { Counter } from "k6/metrics";

const batches = new SharedArray("batches", () => JSON.parse(open(__ENV.BATCHES)));
const accepted = new Counter("accepted");

export const options = {
  scenarios: {
    surge: {
      executor: "constant-arrival-rate",
      rate: Number(__ENV.RATE),
      timeUnit: "1s",
      duration: `${__ENV.SECONDS}s`,
      preAllocatedVUs: 50,
      maxVUs: 400,
    },
  },
  summaryTrendStats: ["med", "p(95)", "max"],
};

export default function () {
  const batch = batches[exec.scenario.iterationInTest % batches.length];
  const reply = http.post(`${__ENV.URL}/alerts`, JSON.stringify(batch), { headers: { "Content-Type": "application/json" }, timeout: "10s" });
  if (reply.status === 202) accepted.add(batch.homes.length);
}
