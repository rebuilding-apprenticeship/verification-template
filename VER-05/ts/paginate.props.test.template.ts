// Properties of paginateStatement. See VER-05/contracts.md for what it promises.
//
// Each property is a test that calls fc.assert(fc.property(...)). Write at least two.
import { it } from "node:test";
import assert from "node:assert/strict";

import { fc, CURRENCIES, paginateStatement } from "./subject.ts";
