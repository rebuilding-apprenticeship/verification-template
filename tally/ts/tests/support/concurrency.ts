// A small concurrency harness: start N calls at the same instant and collect what happened.

/**
 * Start every call behind one gate, then open it, so they all begin together.
 * Returns each call's result (or the error it threw), in the order given.
 */
export async function runTogether<T>(calls: Array<() => Promise<T>>): Promise<Array<T | Error>> {
  let open!: () => void;
  const gate = new Promise<void>((r) => (open = r));
  const running = calls.map(async (call) => {
    await gate;
    try {
      return await call();
    } catch (e) {
      return e as Error;
    }
  });
  open();
  return Promise.all(running);
}
