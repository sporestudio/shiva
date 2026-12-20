import { fireEvent, render, screen } from "@testing-library/react";

import { changePassword } from "@/lib/auth";

import { NewPassword } from "./NewPassword";

vi.mock("@/lib/auth");

function submit(container: HTMLElement) {
  fireEvent.change(screen.getByLabelText("New password"), { target: { value: "another-corner" } });
  const form = container.querySelector("form");
  if (form) fireEvent.submit(form);
}

describe("NewPassword", () => {
  it("changes the password and offers to sign in", async () => {
    vi.mocked(changePassword).mockResolvedValue({ status: "signed-out" });
    const { container } = render(<NewPassword resetKey="1-abc" />);

    submit(container);

    expect(
      await screen.findByRole("heading", { name: "Your password has changed" }),
    ).toBeInTheDocument();
    expect(changePassword).toHaveBeenCalledWith("1-abc", "another-corner");
    expect(screen.getByRole("link", { name: "Sign in" })).toBeInTheDocument();
  });

  it("offers another link when this one does not work", async () => {
    vi.mocked(changePassword).mockResolvedValue({
      status: "failed",
      errors: [{ param: "key", message: "The password reset token was invalid." }],
    });
    const { container } = render(<NewPassword resetKey="1-ab" />);

    submit(container);

    expect(await screen.findByRole("link", { name: "Ask for another one" })).toHaveAttribute(
      "href",
      "/account?mode=sign-in",
    );
  });

  it.each([
    ["password", "This password is too common."],
    [undefined, "Too many attempts."],
  ])("shows an error about %s", async (param, message) => {
    vi.mocked(changePassword).mockResolvedValue({
      status: "failed",
      errors: [param ? { param, message } : { message }],
    });
    const { container } = render(<NewPassword resetKey="1-abc" />);

    submit(container);

    expect(await screen.findByText(message)).toBeInTheDocument();
  });
});
