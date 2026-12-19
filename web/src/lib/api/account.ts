import { cookies } from "next/headers";
import { cache } from "react";

import type { components } from "./schema";
import { serverApi, SESSION_COOKIE } from "./server";

export type Account = components["schemas"]["AccountOut"];
export type Preferences = components["schemas"]["Preferences"];

/** The signed-in reader, or null. Asked once per request, however many components need it. */
export const getAccount = cache(async (): Promise<Account | null> => {
  if (!(await cookies()).has(SESSION_COOKIE)) {
    return null;
  }
  const api = await serverApi();
  const { data, response } = await api.GET("/api/account");
  if (!data && response.status !== 401) {
    throw new Error(`The API answered ${response.status} for the account.`);
  }
  return data ?? null;
});
