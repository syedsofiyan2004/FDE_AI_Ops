import { useCallback, useEffect, useState } from "react";

type Remote<T> = { state: "loading" } | { state: "ready"; data: T } | { state: "error"; error: unknown };

export function useRemote<T>(load: () => Promise<T>) {
  const [remote, setRemote] = useState<Remote<T>>({ state: "loading" });
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let active = true;
    load().then(
      (data) => { if (active) setRemote({ state: "ready", data }); },
      (error: unknown) => { if (active) setRemote({ state: "error", error }); },
    );
    return () => { active = false; };
  }, [load, attempt]);
  const retry = useCallback(() => {
    setRemote({ state: "loading" });
    setAttempt((value) => value + 1);
  }, []);
  /** Loads again but keeps the current data on screen, so open panels and dialogs stay mounted. */
  const reload = useCallback(() => setAttempt((value) => value + 1), []);
  return { remote, retry, reload, setRemote };
}
