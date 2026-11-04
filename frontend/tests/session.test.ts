import { beforeEach, describe, expect, it } from "vitest";

import { useSession } from "~/stores/session";

describe("session store", () => {
  beforeEach(() => useSession.setState({ accessToken: null, status: "unknown" }));

  it("starts unknown until the refresh check runs", () => {
    expect(useSession.getState().status).toBe("unknown");
  });

  it("signs in and out", () => {
    useSession.getState().signIn("tok");
    expect(useSession.getState()).toMatchObject({ accessToken: "tok", status: "authenticated" });
    useSession.getState().signOut();
    expect(useSession.getState()).toMatchObject({ accessToken: null, status: "anonymous" });
  });

  it("never writes the token to localStorage", () => {
    useSession.getState().signIn("secret-token");
    expect(JSON.stringify({ ...localStorage })).not.toContain("secret-token");
  });
});
