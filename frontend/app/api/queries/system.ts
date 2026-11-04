import { queryOptions, useQuery } from "@tanstack/react-query";

import { api, isHttpResponse } from "../client";
import type { HealthRead } from "../generated/api";

export const systemKeys = {
  all: ["system"] as const,
  health: () => [...systemKeys.all, "health"] as const,
};

/**
 * /health answers 503 with a body when degraded. Treat that as data, not an
 * error, so the UI can say what's wrong.
 */
async function fetchHealth(): Promise<HealthRead> {
  try {
    return await api.system.systemHealth();
  } catch (err) {
    if (isHttpResponse<HealthRead, HealthRead>(err) && err.error) return err.error;
    return { status: "degraded", database: "down", timescaledb: null, version: "unknown" };
  }
}

export const healthQuery = () =>
  queryOptions({ queryKey: systemKeys.health(), queryFn: fetchHealth, staleTime: 30_000 });

export const useHealth = () => useQuery(healthQuery());
