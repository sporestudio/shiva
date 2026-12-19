import { fireEvent, render, screen } from "@testing-library/react";

import { join, requestPasswordLink, signIn } from "@/lib/auth";

import { LibraryCard } from "./LibraryCard";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
vi.mock("@/lib/auth");

function fill(label: string, value: string) {
  fireEvent.change(screen.getByLabelText(label), { target: { value } });
}

describe("LibraryCard", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("joins with the terms accepted, and asks to confirm the address", async () => {
    vi.mocked(join).mockResolvedValue({ status: "confirm-email" });
    render(<LibraryCard initialMode="join" />);

    fill("Email", "ana@example.org");
    fill("Password", "a-quiet-corner");
    fireEvent.click(
      screen.getByRole("checkbox", { name: "I accept the terms and the privacy policy" }),
    );
    fireEvent.submit(screen.getByRole("form", { name: "Join" }));

    expect(await screen.findByText(/Check your email/)).toBeInTheDocument();
    expect(join).toHaveBeenCalledWith("ana@example.org", "a-quiet-corner", true);
  });

  it("signs in without asking for the terms", async () => {
    vi.mocked(signIn).mockResolvedValue({ status: "signed-in" });
    render(<LibraryCard initialMode="join" />);
    fireEvent.click(screen.getByRole("button", { name: "Sign in", pressed: false }));

    expect(screen.queryByRole("checkbox")).not.toBeInTheDocument();
    fill("Email", "ana@example.org");
    fill("Password", "a-quiet-corner");
    fireEvent.submit(screen.getByRole("form", { name: "Sign in" }));

    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
  });

  it("shows an error next to its field", async () => {
    vi.mocked(signIn).mockResolvedValue({
      status: "failed",
      errors: [{ param: "password", message: "The password is not correct." }],
    });
    render(<LibraryCard initialMode="sign-in" />);

    fireEvent.submit(screen.getByRole("form", { name: "Sign in" }));

    expect(await screen.findByText("The password is not correct.")).toBeInTheDocument();
    expect(screen.getByLabelText("Password")).toHaveAccessibleDescription(
      /The password is not correct/,
    );
  });

  it("sends the link for a forgotten password to the address in the form", async () => {
    vi.mocked(requestPasswordLink).mockResolvedValue({ status: "signed-in" });
    render(<LibraryCard initialMode="sign-in" />);
    const send = screen.getByRole("button", { name: "We can email you a link to change it." });

    fireEvent.click(send);
    expect(requestPasswordLink).not.toHaveBeenCalled();

    fill("Email", "ana@example.org");
    fireEvent.click(send);

    expect(await screen.findByText(/is on its way/)).toBeInTheDocument();
    expect(requestPasswordLink).toHaveBeenCalledWith("ana@example.org");
  });
});
