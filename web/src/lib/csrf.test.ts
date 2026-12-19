import { csrfToken } from "./csrf";

describe("csrfToken", () => {
  afterEach(() => {
    document.cookie = "csrftoken=; max-age=0";
  });

  it("reads the token among other cookies", () => {
    document.cookie = "theme=dark";
    document.cookie = "csrftoken=abc123";

    expect(csrfToken()).toBe("abc123");
  });

  it("is empty before Django sets the cookie", () => {
    expect(csrfToken()).toBe("");
  });
});
