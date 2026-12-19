import { fireEvent, render, screen, waitFor } from "@testing-library/react";
import { describe, expect, it, vi } from "vitest";

const replaceMock = vi.hoisted(() => vi.fn());
const refreshMock = vi.hoisted(() => vi.fn());

vi.mock("next/navigation", () => ({
  useRouter: () => ({ replace: replaceMock, refresh: refreshMock }),
}));

import { UpdatePasswordForm } from "@/components/auth/update-password-form";

import { stubFetch } from "./support";

describe("UpdatePasswordForm", () => {
  it("rejects passwords shorter than 8 characters", async () => {
    const calls = stubFetch(() => ({ body: {} }));
    render(<UpdatePasswordForm />);

    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "1234567" },
    });
    fireEvent.change(screen.getByLabelText("Confirm new password"), {
      target: { value: "1234567" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));

    await screen.findByText("Use at least 8 characters.");
    expect(calls).toHaveLength(0);
  });

  it("rejects passwords longer than 128 characters", async () => {
    render(<UpdatePasswordForm />);
    const long = "a".repeat(129);
    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: long },
    });
    fireEvent.change(screen.getByLabelText("Confirm new password"), {
      target: { value: long },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));

    await screen.findByText("Use no more than 128 characters.");
  });

  it("submits a valid password and redirects to login", async () => {
    const calls = stubFetch(() => ({
      body: {
        user: { must_change_password: false },
        company: {},
        must_change_password: false,
      },
    }));
    render(<UpdatePasswordForm />);

    fireEvent.change(screen.getByLabelText("New password"), {
      target: { value: "a-strong-password" },
    });
    fireEvent.change(screen.getByLabelText("Confirm new password"), {
      target: { value: "a-strong-password" },
    });
    fireEvent.click(screen.getByRole("button", { name: "Update password" }));

    await waitFor(() => expect(replaceMock).toHaveBeenCalledWith("/login"));
    expect(calls[0].url).toBe("/api/auth/update-password");
    expect(JSON.parse(String(calls[0].init?.body))).toEqual({
      new_password: "a-strong-password",
    });
  });
});
