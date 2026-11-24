import { api } from "~/api/client";
import type {
  AdminReportsAttributionParams,
  AdminReportsBestSellersParams,
  AdminReportsSalesParams,
} from "~/api/generated/api";

import { adminKey, useAdminQuery } from "./common";

export const useDashboard = () =>
  useAdminQuery(adminKey("reports", "dashboard"), () => api.adminReports.adminReportsDashboard());

export const useSalesReport = (q: AdminReportsSalesParams) =>
  useAdminQuery(adminKey("reports", "sales", q), () => api.adminReports.adminReportsSales(q));

export const useBestSellers = (q: AdminReportsBestSellersParams) =>
  useAdminQuery(adminKey("reports", "best", q), () => api.adminReports.adminReportsBestSellers(q));

export const useAttributionReport = (q: AdminReportsAttributionParams) =>
  useAdminQuery(adminKey("reports", "attribution", q), () =>
    api.adminReports.adminReportsAttribution(q),
  );
