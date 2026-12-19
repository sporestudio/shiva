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

  it.each([
    ["password", "This password is too common."],
    ["key", "The password reset token was invalid."],
  ])("shows an error about the %s", async (param, message) => {
    vi.mocked(changePassword).mockResolvedValue({
      status: "failed",
      errors: [{ param, message }],
    });
    const { container } = render(<NewPassword resetKey="1-abc" />);

    submit(container);

    expect(await screen.findByText(message)).toBeInTheDocument();
  });
});
