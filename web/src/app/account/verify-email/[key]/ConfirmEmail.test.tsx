import { fireEvent, render, screen } from "@testing-library/react";

import { confirmEmail } from "@/lib/auth";

import { ConfirmEmail } from "./ConfirmEmail";

const push = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ push, refresh: vi.fn() }) }));
vi.mock("@/lib/auth");

describe("ConfirmEmail", () => {
  it("waits for the reader before confirming, then goes to sign in", async () => {
    vi.mocked(confirmEmail).mockResolvedValue({ status: "signed-out" });
    render(<ConfirmEmail confirmationKey="Mg:abc" />);
    expect(confirmEmail).not.toHaveBeenCalled();

    fireEvent.click(screen.getByRole("button", { name: "Confirm my email" }));

    await vi.waitFor(() => {
      expect(push).toHaveBeenCalledWith("/account?mode=sign-in");
    });
    expect(confirmEmail).toHaveBeenCalledWith("Mg:abc");
  });

  it("offers another link when this one does not work", async () => {
    vi.mocked(confirmEmail).mockResolvedValue({
      status: "failed",
      errors: [{ param: "key", message: "The key is invalid or has expired." }],
    });
    render(<ConfirmEmail confirmationKey="old" />);

    fireEvent.click(screen.getByRole("button", { name: "Confirm my email" }));

    expect(await screen.findByRole("link", { name: "Sign in to get another one" })).toHaveAttribute(
      "href",
      "/account?mode=sign-in",
    );
  });

  it("shows any other error", async () => {
    vi.mocked(confirmEmail).mockResolvedValue({
      status: "failed",
      errors: [{ message: "Too many attempts." }],
    });
    render(<ConfirmEmail confirmationKey="Mg:abc" />);

    fireEvent.click(screen.getByRole("button", { name: "Confirm my email" }));

    expect(await screen.findByText("Too many attempts.")).toBeInTheDocument();
  });
});
