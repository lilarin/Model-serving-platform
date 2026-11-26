import { useEffect, useState } from "react";
import { getBalance } from "./api";
import type { Balance } from "./types";

export function useBalance(apiKey: string) {
  const [balance, setBalance] = useState<Balance | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    let active = true;
    setBalance(null);
    setError("");
    void getBalance(apiKey)
      .then((result) => { if (active) setBalance(result); })
      .catch((reason: unknown) => { if (active) setError(String(reason)); });
    return () => { active = false; };
  }, [apiKey]);

  return { balance, error };
}
