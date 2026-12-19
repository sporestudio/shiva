import { fireEvent, render, screen } from "@testing-library/react";

import { sendReport } from "@/lib/reports";

import { ReportForm } from "./ReportForm";

vi.mock("@/lib/reports", async (original) => ({
  ...(await original<typeof import("@/lib/reports")>()),
  sendReport: vi.fn(),
}));

function fillAndSend(email = "") {
  fireEvent.click(screen.getByRole("radio", { name: "It should not be free" }));
  fireEvent.change(screen.getByLabelText("Tell us more"), {
    target: { value: "I translated it." },
  });
  fireEvent.change(screen.getByLabelText("Email (optional)"), { target: { value: email } });
  fireEvent.submit(screen.getByRole("form", { name: "Report a problem" }));
}

describe("ReportForm", () => {
  beforeEach(() => {
    vi.mocked(sendReport).mockReset();
  });

  it("sends a report without an email address, and says thanks", async () => {
    vi.mocked(sendReport).mockResolvedValue("sent");
    render(<ReportForm bookId={7} />);

    fillAndSend();

    expect(await screen.findByText(/We have your report/)).toBeInTheDocument();
    expect(sendReport).toHaveBeenCalledWith(7, {
      reason: "copyright",
      message: "I translated it.",
      contact_email: "",
    });
    expect(screen.getByRole("link", { name: "Back to the book" })).toHaveAttribute(
      "href",
      "/book/7",
    );
    expect(screen.queryByRole("form")).not.toBeInTheDocument();
  });

  it("requires a reason and an explanation, but not the email address", () => {
    render(<ReportForm bookId={7} />);

    expect(screen.getByRole("radio", { name: "Something else" })).toBeRequired();
    expect(screen.getByLabelText("Tell us more")).toBeRequired();
    expect(screen.getByLabelText("Email (optional)")).not.toBeRequired();
  });

  it.each([
    ["invalid", /check the explanation/],
    ["too-many", /Too many reports/],
    ["failed", /could not send the report/],
  ] as const)("keeps what was written when the answer is %s", async (result, text) => {
    vi.mocked(sendReport).mockResolvedValue(result);
    render(<ReportForm bookId={7} />);

    fillAndSend("ana@example.org");

    expect(await screen.findByText(text)).toBeInTheDocument();
    expect(screen.getByLabelText("Tell us more")).toHaveValue("I translated it.");
    expect(screen.getByLabelText("Email (optional)")).toHaveValue("ana@example.org");
  });
});
