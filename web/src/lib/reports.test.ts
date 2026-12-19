import { api } from "./api/client";
import { sendReport } from "./reports";

const REPORT = { reason: "other", message: "Hm", contact_email: "" } as const;

describe("sendReport", () => {
  afterEach(() => {
    vi.restoreAllMocks();
  });

  it.each([
    [204, "sent"],
    [422, "invalid"],
    [429, "too-many"],
    [404, "failed"],
    [500, "failed"],
  ])("reads the answer %i as %s", async (status, result) => {
    vi.spyOn(api, "POST").mockResolvedValue({ response: new Response(null, { status }) });

    expect(await sendReport(1, REPORT)).toBe(result);
  });

  it("fails when the API cannot be reached", async () => {
    vi.spyOn(api, "POST").mockRejectedValue(new TypeError("Failed to fetch"));

    expect(await sendReport(1, REPORT)).toBe("failed");
  });
});
