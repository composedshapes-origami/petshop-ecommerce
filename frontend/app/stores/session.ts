import { create } from "zustand";

/**
 * Auth session flags (D4 allows these in Zustand). The access token lives in
 * memory only, never localStorage (D17). The refresh token is an httpOnly
 * cookie the browser sends to /api/v1/auth/*. User details come from
 * React Query (useMe), not from here.
 */
export type SessionStatus = "unknown" | "anonymous" | "authenticated";

interface SessionState {
  accessToken: string | null;
  status: SessionStatus;
  signIn: (accessToken: string) => void;
  signOut: () => void;
}

export const useSession = create<SessionState>()((set) => ({
  accessToken: null,
  status: "unknown",
  signIn: (accessToken) => set({ accessToken, status: "authenticated" }),
  signOut: () => set({ accessToken: null, status: "anonymous" }),
}));
