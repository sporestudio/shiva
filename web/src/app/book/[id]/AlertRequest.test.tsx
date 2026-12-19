import { fireEvent, render, screen } from "@testing-library/react";

import { keepBook, removeBook } from "@/lib/shelves";

import { AlertRequest } from "./AlertRequest";

vi.mock("@/lib/shelves", () => ({
  keepBook: vi.fn(),
  removeBook: vi.fn(),
  NOT_SAVED: "Not saved.",
}));

describe("AlertRequest", () => {
  it("takes a visitor without an account to join", () => {
    render(<AlertRequest bookId={6} following={null} />);

    expect(screen.getByRole("link", { name: "Alert me" })).toHaveAttribute("href", "/account");
  });

  it("saves the alert and removes it", async () => {
    vi.mocked(keepBook).mockResolvedValue(true);
    vi.mocked(removeBook).mockResolvedValue(true);
    render(<AlertRequest bookId={6} following={false} />);

    fireEvent.click(screen.getByRole("button", { name: "Alert me" }));
    expect(await screen.findByText("Alert saved in your library.")).toBeInTheDocument();
    expect(keepBook).toHaveBeenCalledWith(6, "alert");

    fireEvent.click(screen.getByRole("button", { name: "Remove alert", pressed: true }));
    expect(await screen.findByText(/We email you if/)).toBeInTheDocument();
    expect(removeBook).toHaveBeenCalledWith(6, "alert");
  });

  it("does not claim an alert that was not saved", async () => {
    vi.mocked(keepBook).mockResolvedValue(false);
    render(<AlertRequest bookId={6} following={false} />);

    fireEvent.click(screen.getByRole("button", { name: "Alert me" }));

    expect(await screen.findByText("Not saved.")).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Alert me", pressed: false })).toBeInTheDocument();
  });
});
