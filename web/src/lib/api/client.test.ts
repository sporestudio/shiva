import { api } from "./client";

describe("api", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
    document.cookie = "csrftoken=; max-age=0";
  });

  it("calls the same origin and sends no CSRF token when it only reads", async () => {
    document.cookie = "csrftoken=abc";
    const fetch = vi.fn(() => Promise.resolve(Response.json({ status: "ok" })));
    vi.stubGlobal("fetch", fetch);

    const { data } = await api.GET("/api/health", { fetch });

    const [request] = fetch.mock.calls[0] as unknown as [Request];
    expect(data).toEqual({ status: "ok" });
    expect(request.url).toBe(`${window.location.origin}/api/health`);
    expect(request.headers.has("X-CSRFToken")).toBe(false);
  });
});
