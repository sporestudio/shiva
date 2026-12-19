import { fireEvent, render, screen } from "@testing-library/react";

import { bookEdition } from "@/lib/testing";

import { DownloadCard } from "./DownloadCard";

const { files } = bookEdition();

describe("DownloadCard", () => {
  it("offers the first format and says where the file comes from", () => {
    render(<DownloadCard files={files} sourceName="Project Gutenberg" />);

    expect(screen.getByRole("button", { name: /EPUB/ })).toHaveAttribute("aria-pressed", "true");
    expect(screen.getByRole("link", { name: "Download EPUB free" })).toHaveAttribute(
      "href",
      "/api/files/100",
    );
    expect(screen.getByText("File from Project Gutenberg.")).toBeInTheDocument();
  });

  it("changes the download with the format, and tells a conversion apart", () => {
    render(<DownloadCard files={files} sourceName="Project Gutenberg" />);

    fireEvent.click(screen.getByRole("button", { name: /AZW3/ }));

    expect(screen.getByRole("link", { name: "Download AZW3 free" })).toHaveAttribute(
      "href",
      "/api/files/101",
    );
    expect(screen.getByText("Converted from the Project Gutenberg EPUB.")).toBeInTheDocument();
  });

  it("confirms that the download has started", () => {
    render(<DownloadCard files={files} sourceName="Project Gutenberg" />);
    expect(screen.queryByText(/Your download has started/)).not.toBeInTheDocument();

    fireEvent.click(screen.getByRole("link", { name: "Download EPUB free" }));

    expect(screen.getByText("Your download has started.")).toBeInTheDocument();
  });
});
