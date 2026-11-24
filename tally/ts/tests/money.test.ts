import { describe, it } from "node:test";
import assert from "node:assert/strict";

import { ApiError } from "../src/errors.ts";
import { formatAmount, parseAmount, splitRefund } from "../src/money.ts";

describe("parseAmount", () => {
  for (const value of [0, -1, 1.5, "100", null, true, 10 ** 12 + 1]) {
    it(`rejects ${JSON.stringify(value)}`, () => {
      assert.throws(() => parseAmount(value), (e: any) => e instanceof ApiError && e.code === "invalid_amount");
    });
  }
  for (const value of [1, 250, 10 ** 12]) {
    it(`accepts ${value}`, () => assert.equal(parseAmount(value), value));
  }
});

describe("formatAmount", () => {
  const cases: Array<[number, string, string]> = [
    [1234, "USD", "12.34"],
    [5, "EUR", "0.05"],
    [-1234, "GBP", "-12.34"],
    [1234, "JPY", "1234"],
    [1234, "KWD", "1.234"],
    [7, "KWD", "0.007"],
  ];
  for (const [amount, currency, expected] of cases) {
    it(`${amount} ${currency} -> ${expected}`, () => assert.equal(formatAmount(amount, currency), expected));
  }
  it("unknown currency", () => assert.throws(() => formatAmount(100, "XYZ"), ApiError));
});

it("splitRefund even", () => {
  assert.deepEqual(splitRefund(100, 4, "USD"), [25, 25, 25, 25]);
});
