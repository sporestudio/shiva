import { fireEvent, render, screen } from "@testing-library/react";

import type { Account } from "@/lib/api/account";
import { api } from "@/lib/api/client";
import { signOut } from "@/lib/auth";

import { MyAccount } from "./MyAccount";

const refresh = vi.fn();
vi.mock("next/navigation", () => ({ useRouter: () => ({ refresh }) }));
vi.mock("@/lib/auth");
vi.mock("@/lib/api/client", () => ({ api: { PUT: vi.fn(), DELETE: vi.fn() } }));

const put = vi.mocked(api.PUT as (path: string, options: object) => Promise<unknown>);
const del = vi.mocked(api.DELETE as (path: string) => Promise<unknown>);
const ok = { response: new Response() };

const account: Account = {
  email: "ana@example.org",
  preferred_format: "epub",
  book_language: "",
  email_alerts: true,
};

describe("MyAccount", () => {
  beforeEach(() => {
    vi.resetAllMocks();
  });

  it("saves a preference as soon as it changes", async () => {
    put.mockResolvedValue(ok);
    render(<MyAccount account={account} languages={["en", "fr"]} />);

    fireEvent.change(screen.getByRole("combobox", { name: "Book language" }), {
      target: { value: "fr" },
    });

    expect(await screen.findByText("Saved.")).toBeInTheDocument();
    expect(put).toHaveBeenCalledWith("/api/account/preferences", {
      body: { preferred_format: "epub", book_language: "fr", email_alerts: true },
    });
  });

  it("goes back to the old value when it cannot be saved", async () => {
    put.mockRejectedValue(new TypeError("offline"));
    render(<MyAccount account={account} languages={[]} />);
    const alerts = screen.getByRole("checkbox", { name: /Email alerts/ });

    fireEvent.click(alerts);

    expect(await screen.findByText(/We could not reach the library/)).toBeInTheDocument();
    expect(alerts).toBeChecked();
  });

  it("deletes the account only after a second confirmation", async () => {
    del.mockResolvedValue(ok);
    render(<MyAccount account={account} languages={[]} />);

    fireEvent.click(screen.getByRole("button", { name: "Delete account and data" }));
    expect(del).not.toHaveBeenCalled();
    fireEvent.click(screen.getByRole("button", { name: "Delete everything" }));

    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
    expect(del).toHaveBeenCalledWith("/api/account");
  });

  it("signs out", async () => {
    vi.mocked(signOut).mockResolvedValue({ status: "signed-out" });
    render(<MyAccount account={account} languages={[]} />);

    fireEvent.click(screen.getByRole("button", { name: "Sign out" }));

    await vi.waitFor(() => {
      expect(refresh).toHaveBeenCalledOnce();
    });
  });
});
