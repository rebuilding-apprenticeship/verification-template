// A k6 skeleton for load-testing balance reads (VER-01 claim 5, and VER-09 later).
// k6 isn't installed in this repository and VER-01 doesn't ask you to run it.
//   k6 run -e BASE=http://127.0.0.1:8080 -e TOKEN=alice-token -e ACCOUNT=acc_... tally/load/balance.k6.js
import http from "k6/http";
import { check } from "k6";

export const options = {
  scenarios: {
    reads: { executor: "constant-arrival-rate", rate: 200, timeUnit: "1s", duration: "2m", preAllocatedVUs: 50 },
  },
  thresholds: { http_req_duration: ["p(99)<50"] },
};

export default function () {
  const r = http.get(`${__ENV.BASE}/accounts/${__ENV.ACCOUNT}/balance`, { headers: { Authorization: `Bearer ${__ENV.TOKEN}` } });
  check(r, { "status 200": (res) => res.status === 200 });
}
