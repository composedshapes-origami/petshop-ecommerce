import { MemoryRouter, Route, Routes } from "react-router";
import { act, cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import { MobileMenu } from "~/components/layout/SiteHeader";

afterEach(cleanup);

function setup() {
  render(
    <MemoryRouter initialEntries={["/"]}>
      <MobileMenu />
      <Routes>
        <Route path="*" element={<p data-testid="page" />} />
      </Routes>
    </MemoryRouter>,
  );
  const button = screen.getByTestId("menu-button");
  const panel = document.getElementById(button.getAttribute("aria-controls") ?? "");
  if (!panel) throw new Error("menu panel missing");
  return { button, panel };
}

describe("MobileMenu (V3 on phones)", () => {
  it("is closed until the hamburger is pressed", () => {
    const { button, panel } = setup();
    expect(button.getAttribute("aria-expanded")).toBe("false");
    expect(button.getAttribute("aria-label")).toBe("Buka menu");
    expect(panel.hidden).toBe(true);
    fireEvent.click(button);
    expect(button.getAttribute("aria-expanded")).toBe("true");
    expect(button.getAttribute("aria-label")).toBe("Tutup menu");
    expect(panel.hidden).toBe(false);
  });

  it("lists every main page, Belanja once and no separate Anjing/Kucing", () => {
    const { button, panel } = setup();
    fireEvent.click(button);
    const links = [...panel.querySelectorAll("a")].map((a) => [
      a.textContent,
      a.getAttribute("href"),
    ]);
    expect(links).toEqual([
      ["Beranda", "/"],
      ["Belanja", "/belanja"],
      ["Tentang Kami", "/tentang-kami"],
      ["Blog", "/blog"],
      ["Kontak", "/kontak"],
    ]);
  });

  it("closes after following a link, on Escape and on a tap outside", () => {
    const { button, panel } = setup();
    fireEvent.click(button);
    act(() => screen.getByRole("link", { name: "Belanja" }).click());
    expect(panel.hidden).toBe(true);

    fireEvent.click(button);
    fireEvent.keyDown(document, { key: "Escape" });
    expect(panel.hidden).toBe(true);
    expect(document.activeElement).toBe(button);

    fireEvent.click(button);
    fireEvent.pointerDown(screen.getByTestId("page"));
    expect(panel.hidden).toBe(true);
  });
});
