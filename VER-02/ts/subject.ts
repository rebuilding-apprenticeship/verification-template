// What your tests import: `import { splitRefund } from "./subject.ts";`
//
// Leave this file as it is. By default it gives you tally's own splitRefund. The checks set
// SPLIT_REFUND_IMPL to run your tests against other implementations.
import { pathToFileURL } from "node:url";

const impl = process.env.SPLIT_REFUND_IMPL;
const mod = impl ? await import(pathToFileURL(impl).href) : await import("../../tally/ts/src/money.ts");

export const splitRefund: (amount: number, parts: number, currency: string) => number[] = mod.splitRefund;
