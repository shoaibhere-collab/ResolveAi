import type {
  LoginRequest,
  SessionIdentity,
  SignupRequest,
} from "@/types/api";

/** Error from a same-origin auth route handler. */
export class AuthClientError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = "AuthClientError";
    this.status = status;
  }
}

async function post(
  path: string,
  payload: unknown,
): Promise<SessionIdentity> {
  let response: Response;

  try {
    response = await fetch(path, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "application/json",
      },
      body: JSON.stringify(payload),
    });
  } catch {
    throw new AuthClientError(
      "Could not reach the server. Check your connection and try again.",
      0,
    );
  }

  let data: unknown;
  try {
    data = await response.json();
  } catch {
    data = undefined;
  }

  if (!response.ok) {
    const details = data as { detail?: unknown } | undefined;
    const message =
      typeof details?.detail === "string" && details.detail.trim()
        ? details.detail
        : "Something went wrong. Please try again.";
    throw new AuthClientError(message, response.status);
  }

  return data as SessionIdentity;
}

/** Send login credentials to the Next route handler. */
export function loginRequest(payload: LoginRequest): Promise<SessionIdentity> {
  return post("/api/auth/login", payload);
}

/** Send signup details to the Next route handler. */
export function signupRequest(
  payload: SignupRequest,
): Promise<SessionIdentity> {
  return post("/api/auth/signup", payload);
}

/** Change the signed-in user's password. */
export function updatePasswordRequest(payload: {
  new_password: string;
}): Promise<SessionIdentity> {
  return post("/api/auth/update-password", payload);
}

/** Clear the session cookie. */
export async function logoutRequest(): Promise<void> {
  await fetch("/api/auth/logout", { method: "POST" });
}
