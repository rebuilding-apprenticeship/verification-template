// Tests for splitRefund in tally/ts/src/money.ts. Run them with: python run.py run VER-02
//
// Every test says, in a comment starting `// would catch:`, which wrong implementation it would
// catch, for example:
//
//   // would catch: an implementation that drops the remainder, so the parts sum to less than amount
//   test("parts sum to the amount", () => { ... });
//
// Import the function through subject.ts (leave subject.ts alone).
import { test } from "node:test";
import assert from "node:assert/strict";
import { splitRefund } from "./subject.ts";
