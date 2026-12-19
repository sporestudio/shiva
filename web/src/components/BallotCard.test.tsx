import { render, screen } from "@testing-library/react";

import { BallotCard } from "./BallotCard";

describe("BallotCard", () => {
  it("keeps its ornaments away from screen readers", () => {
    render(
      <BallotCard sealed>
        <h1>Request slip</h1>
      </BallotCard>,
    );

    expect(screen.getByRole("heading", { name: "Request slip" })).toBeInTheDocument();
    expect(screen.queryByRole("img")).not.toBeInTheDocument();
  });
});
