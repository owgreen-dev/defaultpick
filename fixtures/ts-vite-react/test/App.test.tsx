import { render, screen } from "@testing-library/react";
import { expect, test } from "vitest";
import { App } from "../src/App.tsx";

test("greets the user and shows the unread count", () => {
  render(<App />);
  expect(screen.getByRole("heading").textContent).toBe("Welcome back, Dana!");
  expect(screen.getByText(/You have 3 new messages/)).toBeTruthy();
});
