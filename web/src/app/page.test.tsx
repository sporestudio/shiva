import { render, screen } from "@testing-library/react";

import Home from "./page";

describe("Home", () => {
  it("shows the slogan as the main heading", () => {
    render(<Home />);

    expect(screen.getByRole("heading", { level: 1, name: "Be free to read" })).toBeInTheDocument();
  });
});
