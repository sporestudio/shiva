import { serverApi } from "./server";

vi.mock("next/headers", () => ({
  cookies: () => Promise.resolve(new Map([["sessionid", { value: "abc" }]])),
  headers: () => Promise.resolve(new Headers()),
}));

describe("serverApi", () => {
  afterEach(() => {
    vi.unstubAllGlobals();
  });

  it("passes on the session of the visitor", async () => {
    const fetch = vi.fn<(request: Request) => Promise<Response>>(() =>
      Promise.resolve(Response.json({ status: "ok" })),
    );
    vi.stubGlobal("fetch", fetch);

    await (await serverApi()).GET("/api/health");

    expect(fetch.mock.calls[0]?.[0].headers.get("Cookie")).toBe("sessionid=abc");
  });

  it("says how to start the API when it does not answer", async () => {
    vi.stubGlobal("fetch", () => Promise.reject(new TypeError("fetch failed")));
    const api = await serverApi();

    await expect(api.GET("/api/health")).rejects.toThrow(/does not answer.*make dev/);
  });
});
