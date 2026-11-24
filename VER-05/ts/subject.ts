// What your property tests import:
//
//   import { fc, splitRefund, paginateStatement, normalizeDisplayName, CURRENCIES } from "./subject.ts";
//
// Leave this file as it is. `python run.py run VER-05` and the checks set VER05_IMPL to the build your
// tests run against. Runs use a fixed seed (the same examples every run), so a property that fails,
// fails every time. Pass { numRuns } to fc.assert if you need more examples.
import { pathToFileURL } from "node:url";

import fc from "fast-check";

fc.configureGlobal({ seed: 20261117, numRuns: 300 });

const impl = process.env.VER05_IMPL;
if (!impl) throw new Error("No build to test. Run your properties with: python run.py run VER-05");
const mod = await import(pathToFileURL(impl).href);

export { fc };
export const splitRefund: (amount: number, parts: number, currency: string) => number[] = mod.splitRefund;
export const paginateStatement: <T>(entries: T[], pageSize: number) => T[][] = mod.paginateStatement;
export const normalizeDisplayName: (s: string) => string = mod.normalizeDisplayName;
export const CURRENCIES: Record<string, number> = { USD: 2, EUR: 2, GBP: 2, JPY: 0, KWD: 3 };
