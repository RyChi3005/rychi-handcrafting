/**
 * Who may use the admin. `login` is the `Tailscale-User-Login` header set by `tailscale serve`.
 *
 * Without that header, two stand-ins exist:
 * - `trustedUser` (ADMIN_TRUST_TAILNET=true, name from ADMIN_TRUSTED_USER): a request with no
 *   header is let in under that name, in production too. `tailscale serve` sends no header for
 *   tagged devices, so on an all-tagged tailnet this is the way in. Safe only while the admin port
 *   is bound to 127.0.0.1 and reached solely through `tailscale serve` (see README).
 * - `devUser` (ADMIN_DEV_USER): stands in only when `NODE_ENV !== "production"`.
 * A header, when present, always goes through the allow list. Otherwise a missing login is refused.
 */
// An unset or empty ADMIN_ALLOWED_LOGINS allows any tailnet login; set it in production.
export function isAllowed(
  login: string | null,
  allowList: string | undefined,
  devUser?: string,
  trustedUser?: string | null,
): boolean {
  const header = login?.trim();
  if (!header && trustedUser) return true;
  const user = effectiveLogin(login, devUser);
  if (!user) return false;
  const allowed = (allowList ?? "")
    .split(",")
    .map((s) => s.trim())
    .filter(Boolean);
  return allowed.length === 0 || allowed.includes(user);
}

/** The header's login, else the trusted-tailnet name, else the dev stand-in outside production. */
export function effectiveLogin(login: string | null, devUser?: string, trustedUser?: string | null): string | null {
  const header = login?.trim();
  if (header) return header;
  if (trustedUser) return trustedUser;
  const dev = devUser?.trim();
  return dev && process.env.NODE_ENV !== "production" ? dev : null;
}

/** The editor name for header-less requests when ADMIN_TRUST_TAILNET is on, else null. */
export function tailnetTrustedUser(trust: string | undefined, name: string | undefined): string | null {
  if (!["true", "1", "yes"].includes((trust ?? "").trim().toLowerCase())) return null;
  return name?.trim() || "owner";
}

/** The same, read from the environment at request time (never frozen into the build). */
export function trustedUserFromEnv(): string | null {
  return tailnetTrustedUser(process.env.ADMIN_TRUST_TAILNET, process.env.ADMIN_TRUSTED_USER);
}
