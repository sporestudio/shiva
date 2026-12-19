import { csrfToken } from "./csrf";

/*
 * Client of allauth's headless API (/_allauth/), for the browser. It is not
 * part of the OpenAPI schema of the backend, so its answers are typed here.
 * https://docs.allauth.org/en/latest/headless/openapi-specification/
 */

export interface FieldError {
  /** The field it belongs to. Missing when it is about the whole form. */
  param?: string;
  message: string;
}

export type AuthResult =
  | { status: "signed-in" }
  | { status: "signed-out" }
  /** The reader has to open the link in an email first. */
  | { status: "confirm-email" }
  | { status: "failed"; errors: FieldError[] };

interface Answer {
  status: number;
  errors?: FieldError[];
  data?: { flows?: { id: string; is_pending?: boolean }[] };
}

const UNEXPECTED: AuthResult = {
  status: "failed",
  errors: [{ message: "We could not reach the library. Please try again in a moment." }],
};
const TOO_MANY: AuthResult = {
  status: "failed",
  errors: [{ message: "Too many attempts. Please wait a few minutes and try again." }],
};

function read(answer: Answer): AuthResult {
  switch (answer.status) {
    case 200:
    case 409: // Already signed in, perhaps in another tab.
      return { status: "signed-in" };
    case 400:
      return answer.errors?.length ? { status: "failed", errors: answer.errors } : UNEXPECTED;
    case 401:
      return answer.data?.flows?.some(({ id, is_pending }) => id === "verify_email" && is_pending)
        ? { status: "confirm-email" }
        : { status: "signed-out" };
    case 429:
      return TOO_MANY;
    default:
      return UNEXPECTED;
  }
}

async function send(method: "POST" | "DELETE", path: string, body?: object): Promise<AuthResult> {
  try {
    const response = await fetch(`/_allauth/browser/v1/auth/${path}`, {
      method,
      headers: { "Content-Type": "application/json", "X-CSRFToken": await csrfToken() },
      body: body && JSON.stringify(body),
    });
    return read({ ...((await response.json()) as Answer), status: response.status });
  } catch {
    return UNEXPECTED;
  }
}

export function join(email: string, password: string, terms: boolean): Promise<AuthResult> {
  return send("POST", "signup", { email, password, terms });
}

export function signIn(email: string, password: string): Promise<AuthResult> {
  return send("POST", "login", { email, password });
}

export function signOut(): Promise<AuthResult> {
  return send("DELETE", "session");
}

/** Confirm an email address with the key of the link. Does not always sign in. */
export function confirmEmail(key: string): Promise<AuthResult> {
  return send("POST", "email/verify", { key });
}

/** Ask for a link to change the password. Says nothing about who has an account. */
export function requestPasswordLink(email: string): Promise<AuthResult> {
  return send("POST", "password/request", { email });
}

/** Change the password with the key of the link. Does not sign in. */
export function changePassword(key: string, password: string): Promise<AuthResult> {
  return send("POST", "password/reset", { key, password });
}
