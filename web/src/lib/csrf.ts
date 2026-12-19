const COOKIE = "csrftoken=";

/** The CSRF token that Django keeps in a cookie, or an empty string before the first visit. */
function csrfCookie(): string {
  const cookie = document.cookie.split("; ").find((pair) => pair.startsWith(COOKIE));
  return cookie ? decodeURIComponent(cookie.slice(COOKIE.length)) : "";
}

/**
 * The CSRF token, required by every request that changes data. Asks Django
 * for one when this browser has none yet.
 */
export async function csrfToken(): Promise<string> {
  const token = csrfCookie();
  if (token) {
    return token;
  }
  // Any answer sets the cookie; a signed-out visitor gets a 401.
  await fetch("/_allauth/browser/v1/auth/session");
  return csrfCookie();
}
