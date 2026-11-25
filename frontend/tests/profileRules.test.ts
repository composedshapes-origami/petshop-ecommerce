import { describe, expect, it } from "vitest";

import { profileErrors } from "~/components/account/ProfileCard";

describe("profileErrors (P9)", () => {
  it("accepts an empty profile: both fields are optional", () => {
    expect(profileErrors("", "")).toEqual({ name: undefined, phone: undefined });
    expect(profileErrors("  ", "+62")).toEqual({ name: undefined, phone: undefined });
  });
  it("takes a phone typed the Indonesian way", () => {
    expect(profileErrors("Budi", "0812-3456-7890").phone).toBeUndefined();
    expect(profileErrors("Budi", "6281234567890").phone).toBeUndefined();
  });
  it("refuses a phone that can't be +62 and 8-13 digits", () => {
    expect(profileErrors("Budi", "0812").phone).toBeTruthy();
    expect(profileErrors("Budi", "abc").phone).toBeTruthy();
    expect(profileErrors("Budi", "+62812345678901234").phone).toBeTruthy();
  });
  it("caps the name at 120 characters", () => {
    expect(profileErrors("x".repeat(121), "").name).toBeTruthy();
    expect(profileErrors("x".repeat(120), "").name).toBeUndefined();
  });
});
