import { csrfToken } from "./csrf";

describe("csrfToken", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    document.cookie = "csrftoken=; max-age=0";
  });

  it("reads the token among other cookies", async () => {
    document.cookie = "theme=dark";
    document.cookie = "csrftoken=abc123";

    await expect(csrfToken()).resolves.toBe("abc123");
  });

  it("asks Django for a token when this browser has none", async () => {
    const fetchMock = vi.fn(() => {
      document.cookie = "csrftoken=fresh";
      return Promise.resolve(Response.json({}, { status: 401 }));
    });
    vi.stubGlobal("fetch", fetchMock);

    await expect(csrfToken()).resolves.toBe("fresh");
    expect(fetchMock).toHaveBeenCalledOnce();
  });
});
