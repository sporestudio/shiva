import { changePassword, join, signIn, signOut } from "./auth";

const fetchMock = vi.fn<typeof fetch>();

function answer(status: number, body: object = {}) {
  fetchMock.mockResolvedValueOnce(Response.json({ status, ...body }, { status }));
}

describe("auth", () => {
  beforeEach(() => {
    fetchMock.mockReset();
    vi.stubGlobal("fetch", fetchMock);
    document.cookie = "csrftoken=abc";
  });

  it("sends the credentials with the CSRF token", async () => {
    answer(200);

    await expect(signIn("ana@example.org", "secret")).resolves.toEqual({ status: "signed-in" });

    const [path, init] = fetchMock.mock.calls[0] ?? [];
    expect(path).toBe("/_allauth/browser/v1/auth/login");
    expect(new Headers(init?.headers).get("X-CSRFToken")).toBe("abc");
    expect(init?.body).toBe('{"email":"ana@example.org","password":"secret"}');
  });

  it("tells a reader who has to confirm the address from one who is signed out", async () => {
    answer(401, { data: { flows: [{ id: "login" }, { id: "verify_email", is_pending: true }] } });
    await expect(join("ana@example.org", "secret", true)).resolves.toEqual({
      status: "confirm-email",
    });

    answer(401, { data: { flows: [{ id: "login" }] } });
    await expect(signOut()).resolves.toEqual({ status: "signed-out" });
  });

  it("passes on the errors of the form", async () => {
    const errors = [{ param: "password", message: "This password is too common." }];
    answer(400, { errors });

    await expect(changePassword("key", "password")).resolves.toEqual({ status: "failed", errors });
  });

  it.each([
    ["too many attempts", () => Promise.resolve(Response.json({}, { status: 429 })), /Too many/],
    ["a server error", () => Promise.resolve(new Response("<html>", { status: 500 })), /reach/],
    ["no connection", () => Promise.reject(new TypeError("offline")), /reach/],
  ])("explains %s", async (_, respond, message) => {
    fetchMock.mockImplementationOnce(respond);

    await expect(signIn("ana@example.org", "secret")).resolves.toMatchObject({
      status: "failed",
      errors: [{ message: expect.stringMatching(message) as string }],
    });
  });
});
