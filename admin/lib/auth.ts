import "server-only";
import { headers } from "next/headers";
import { effectiveLogin, isAllowed, trustedUserFromEnv } from "./allowed";

export const LOGIN_HEADER = "tailscale-user-login";

/**
 * The signed-in editor's login, checked again here (not only in proxy.ts): Server Actions and
 * route handlers must authorize on their own. Throws when the request is not allowed.
 */
export async function currentLogin(): Promise<string> {
  const header = (await headers()).get(LOGIN_HEADER);
  const devUser = process.env.ADMIN_DEV_USER;
  const trustedUser = trustedUserFromEnv();
  if (!isAllowed(header, process.env.ADMIN_ALLOWED_LOGINS, devUser, trustedUser)) {
    throw new Error("Not allowed");
  }
  return effectiveLogin(header, devUser, trustedUser)!;
}
