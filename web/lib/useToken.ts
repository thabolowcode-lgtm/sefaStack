"use client";

import { useEffect, useState } from "react";
import { getToken } from "./auth";

// Returns undefined while the client is still mounting (so the server-rendered
// HTML and the first client render match), then the stored token or null.
export function useToken(): string | null | undefined {
  const [token, setToken] = useState<string | null | undefined>(undefined);
  useEffect(() => {
    setToken(getToken());
  }, []);
  return token;
}
