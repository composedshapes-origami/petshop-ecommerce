/* eslint-disable */
/* tslint:disable */
// @ts-nocheck
/*
 * ---------------------------------------------------------------
 * ## THIS FILE WAS GENERATED VIA SWAGGER-TYPESCRIPT-API        ##
 * ##                                                           ##
 * ## AUTHOR: acacode                                           ##
 * ## SOURCE: https://github.com/acacode/swagger-typescript-api ##
 * ---------------------------------------------------------------
 */

/** BrandAdminRead */
export interface BrandAdminRead {
  published: BrandVersionRead;
  draft: BrandVersionRead | null;
  /** The editable brand. Defaults match theme.css and seed the first version. */
  defaults: BrandData;
}

/**
 * BrandColors
 * One value per theme token in theme.css (`--color-navy-950` → `navy_950`).
 */
export interface BrandColors {
  /**
   * Navy 950
   * @default "#061f33"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  navy_950?: string;
  /**
   * Navy 900
   * @default "#0a2e4a"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  navy_900?: string;
  /**
   * Navy 700
   * @default "#1d4a6e"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  navy_700?: string;
  /**
   * Sun 400
   * @default "#ffd100"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  sun_400?: string;
  /**
   * Sun 500
   * @default "#f2c200"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  sun_500?: string;
  /**
   * Aqua 100
   * @default "#d4f5f7"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  aqua_100?: string;
  /**
   * Aqua 300
   * @default "#9be6ee"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  aqua_300?: string;
  /**
   * Card
   * @default "#eef5fd"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  card?: string;
  /**
   * Lavender
   * @default "#ede3fb"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  lavender?: string;
  /**
   * Sage
   * @default "#e5eed3"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  sage?: string;
  /**
   * Ink
   * @default "#0a2e4a"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  ink?: string;
  /**
   * Muted
   * @default "#4b6378"
   * @pattern ^#[0-9a-fA-F]{6}$
   */
  muted?: string;
}

/**
 * BrandData
 * The editable brand. Defaults match theme.css and seed the first version.
 */
export interface BrandData {
  /**
   * Store Name
   * @minLength 2
   * @maxLength 60
   * @default "Petshop"
   */
  store_name?: string;
  /**
   * Tagline
   * @maxLength 120
   * @default "Camilan dan perlengkapan terbaik untuk anjing dan kucing Anda."
   */
  tagline?: string;
  /**
   * Legal Name
   * @maxLength 120
   * @default ""
   */
  legal_name?: string;
  /** One value per theme token in theme.css (`--color-navy-950` → `navy_950`). */
  colors?: BrandColors;
  /**
   * Font Display
   * @default "fredoka"
   */
  font_display?:
    | "fredoka"
    | "jost"
    | "nunito"
    | "quicksand"
    | "poppins"
    | "baloo-2"
    | "plus-jakarta-sans"
    | "inter";
  /**
   * Font Body
   * @default "jost"
   */
  font_body?:
    | "fredoka"
    | "jost"
    | "nunito"
    | "quicksand"
    | "poppins"
    | "baloo-2"
    | "plus-jakarta-sans"
    | "inter";
  /**
   * Radius
   * @default "medium"
   */
  radius?: "small" | "medium" | "large";
}

/**
 * BrandPublicRead
 * What the storefront needs. `version` changes on every publish (ETag, favicon ?v=).
 */
export interface BrandPublicRead {
  /**
   * Version
   * @format uuid
   */
  version: string;
  /** The editable brand. Defaults match theme.css and seed the first version. */
  data: BrandData;
}

/** BrandVersionRead */
export interface BrandVersionRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Status */
  status: "draft" | "published" | "archived";
  /** The editable brand. Defaults match theme.css and seed the first version. */
  data: BrandData;
  /** Contrast */
  contrast: ContrastCheck[];
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** Created By Email */
  created_by_email?: string | null;
  /** Published At */
  published_at?: string | null;
  /** Published By Email */
  published_by_email?: string | null;
}

/**
 * ContrastCheck
 * One WCAG 2.2 AA text-contrast pair (N3).
 */
export interface ContrastCheck {
  /** Key */
  key: string;
  /** Foreground */
  foreground: string;
  /** Background */
  background: string;
  /** Ratio */
  ratio: number;
  /** Minimum */
  minimum: number;
  /** Passes */
  passes: boolean;
}

/** ErrorBody */
export interface ErrorBody {
  /** Code */
  code: string;
  /** Message */
  message: string;
  /** Details */
  details?: Record<string, any> | null;
}

/** ErrorResponse */
export interface ErrorResponse {
  error: ErrorBody;
}

/** HTTPValidationError */
export interface HTTPValidationError {
  /** Detail */
  detail?: ValidationError[];
}

/** HealthRead */
export interface HealthRead {
  /** Status */
  status: "ok" | "degraded";
  /** Database */
  database: "up" | "down";
  /** Timescaledb */
  timescaledb?: string | null;
  /** Version */
  version: string;
}

/** LoginCodeRequest */
export interface LoginCodeRequest {
  /**
   * Email
   * @format email
   */
  email: string;
}

/** LoginCodeSent */
export interface LoginCodeSent {
  /**
   * Status
   * @default "sent"
   */
  status?: "sent";
  /** Resend After */
  resend_after: number;
  /** Expires In */
  expires_in: number;
}

/** LoginVerifyRequest */
export interface LoginVerifyRequest {
  /**
   * Email
   * @format email
   */
  email: string;
  /**
   * Code
   * @pattern ^\d{6}$
   */
  code: string;
}

/** MeRead */
export interface MeRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Email */
  email: string;
  /** Name */
  name: string | null;
  /** Phone */
  phone: string | null;
  /** Roles */
  roles: string[];
  /** Is Superadmin */
  is_superadmin: boolean;
}

/** TokenRead */
export interface TokenRead {
  /** Access Token */
  access_token: string;
  /**
   * Token Type
   * @default "bearer"
   */
  token_type?: "bearer";
  /** Expires In */
  expires_in: number;
  user: MeRead;
}

/** ValidationError */
export interface ValidationError {
  /** Location */
  loc: (string | number)[];
  /** Message */
  msg: string;
  /** Error Type */
  type: string;
  /** Input */
  input?: any;
  /** Context */
  ctx?: object;
}

export interface AdminBrandingRestoreParams {
  /**
   * Version Id
   * @format uuid
   */
  versionId: string;
}

export type QueryParamsType = Record<string | number, any>;
export type ResponseFormat = keyof Omit<Body, "body" | "bodyUsed">;

export interface FullRequestParams extends Omit<RequestInit, "body"> {
  /** set parameter to `true` for call `securityWorker` for this request */
  secure?: boolean;
  /** request path */
  path: string;
  /** content type of request body */
  type?: ContentType;
  /** query params */
  query?: QueryParamsType;
  /** format of response (i.e. response.json() -> format: "json") */
  format?: ResponseFormat;
  /** request body */
  body?: unknown;
  /** base url */
  baseUrl?: string;
  /** request cancellation token */
  cancelToken?: CancelToken;
}

export type RequestParams = Omit<
  FullRequestParams,
  "body" | "method" | "query" | "path"
>;

export interface ApiConfig<SecurityDataType = unknown> {
  baseUrl?: string;
  baseApiParams?: Omit<RequestParams, "baseUrl" | "cancelToken" | "signal">;
  securityWorker?: (
    securityData: SecurityDataType | null,
  ) => Promise<RequestParams | void> | RequestParams | void;
  customFetch?: typeof fetch;
}

export interface HttpResponse<D extends unknown, E extends unknown = unknown>
  extends Response {
  data: D;
  error: E;
}

type CancelToken = Symbol | string | number;

export enum ContentType {
  Json = "application/json",
  JsonApi = "application/vnd.api+json",
  FormData = "multipart/form-data",
  UrlEncoded = "application/x-www-form-urlencoded",
  Text = "text/plain",
}

export class HttpClient<SecurityDataType = unknown> {
  public baseUrl: string = "";
  private securityData: SecurityDataType | null = null;
  private securityWorker?: ApiConfig<SecurityDataType>["securityWorker"];
  private abortControllers = new Map<CancelToken, AbortController>();
  private customFetch = (...fetchParams: Parameters<typeof fetch>) =>
    fetch(...fetchParams);

  private baseApiParams: RequestParams = {
    credentials: "same-origin",
    headers: {},
    redirect: "follow",
    referrerPolicy: "no-referrer",
  };

  constructor(apiConfig: ApiConfig<SecurityDataType> = {}) {
    Object.assign(this, apiConfig);
  }

  public setSecurityData = (data: SecurityDataType | null) => {
    this.securityData = data;
  };

  protected encodeQueryParam(key: string, value: any) {
    const encodedKey = encodeURIComponent(key);
    return `${encodedKey}=${encodeURIComponent(typeof value === "number" ? value : `${value}`)}`;
  }

  protected addQueryParam(query: QueryParamsType, key: string) {
    return this.encodeQueryParam(key, query[key]);
  }

  protected addArrayQueryParam(query: QueryParamsType, key: string) {
    const value = query[key];
    return value.map((v: any) => this.encodeQueryParam(key, v)).join("&");
  }

  protected toQueryString(rawQuery?: QueryParamsType): string {
    const query = rawQuery || {};
    const keys = Object.keys(query).filter(
      (key) => "undefined" !== typeof query[key],
    );
    return keys
      .map((key) =>
        Array.isArray(query[key])
          ? this.addArrayQueryParam(query, key)
          : this.addQueryParam(query, key),
      )
      .join("&");
  }

  protected addQueryParams(rawQuery?: QueryParamsType): string {
    const queryString = this.toQueryString(rawQuery);
    return queryString ? `?${queryString}` : "";
  }

  private contentFormatters: Record<ContentType, (input: any) => any> = {
    [ContentType.Json]: (input: any) =>
      input !== null && (typeof input === "object" || typeof input === "string")
        ? JSON.stringify(input)
        : input,
    [ContentType.JsonApi]: (input: any) =>
      input !== null && (typeof input === "object" || typeof input === "string")
        ? JSON.stringify(input)
        : input,
    [ContentType.Text]: (input: any) =>
      input !== null && typeof input !== "string"
        ? JSON.stringify(input)
        : input,
    [ContentType.FormData]: (input: any) => {
      if (input instanceof FormData) {
        return input;
      }

      return Object.keys(input || {}).reduce((formData, key) => {
        const property = input[key];
        formData.append(
          key,
          property instanceof Blob
            ? property
            : typeof property === "object" && property !== null
              ? JSON.stringify(property)
              : `${property}`,
        );
        return formData;
      }, new FormData());
    },
    [ContentType.UrlEncoded]: (input: any) => this.toQueryString(input),
  };

  protected mergeRequestParams(
    params1: RequestParams,
    params2?: RequestParams,
  ): RequestParams {
    return {
      ...this.baseApiParams,
      ...params1,
      ...(params2 || {}),
      headers: {
        ...(this.baseApiParams.headers || {}),
        ...(params1.headers || {}),
        ...((params2 && params2.headers) || {}),
      },
    };
  }

  protected createAbortSignal = (
    cancelToken: CancelToken,
  ): AbortSignal | undefined => {
    if (this.abortControllers.has(cancelToken)) {
      const abortController = this.abortControllers.get(cancelToken);
      if (abortController) {
        return abortController.signal;
      }
      return void 0;
    }

    const abortController = new AbortController();
    this.abortControllers.set(cancelToken, abortController);
    return abortController.signal;
  };

  public abortRequest = (cancelToken: CancelToken) => {
    const abortController = this.abortControllers.get(cancelToken);

    if (abortController) {
      abortController.abort();
      this.abortControllers.delete(cancelToken);
    }
  };

  public request = async <T = any, E = any>({
    body,
    secure,
    path,
    type,
    query,
    format,
    baseUrl,
    cancelToken,
    ...params
  }: FullRequestParams): Promise<T> => {
    const secureParams =
      ((typeof secure === "boolean" ? secure : this.baseApiParams.secure) &&
        this.securityWorker &&
        (await this.securityWorker(this.securityData))) ||
      {};
    const requestParams = this.mergeRequestParams(params, secureParams);
    const queryString = query && this.toQueryString(query);
    const payloadFormatter = this.contentFormatters[type || ContentType.Json];
    const responseFormat = format || requestParams.format;

    return this.customFetch(
      `${baseUrl || this.baseUrl || ""}${path}${queryString ? `?${queryString}` : ""}`,
      {
        ...requestParams,
        headers: {
          ...(requestParams.headers || {}),
          ...(type && type !== ContentType.FormData
            ? { "Content-Type": type }
            : {}),
        },
        signal:
          (cancelToken
            ? this.createAbortSignal(cancelToken)
            : requestParams.signal) || null,
        body:
          typeof body === "undefined" || body === null
            ? null
            : payloadFormatter(body),
      },
    ).then(async (response) => {
      const r = response as HttpResponse<T, E>;
      r.data = null as unknown as T;
      r.error = null as unknown as E;

      const responseToParse = responseFormat ? response.clone() : response;
      const data = !responseFormat
        ? r
        : await responseToParse[responseFormat]()
            .then((data) => {
              if (r.ok) {
                r.data = data;
              } else {
                r.error = data;
              }
              return r;
            })
            .catch((e) => {
              r.error = e;
              return r;
            });

      if (cancelToken) {
        this.abortControllers.delete(cancelToken);
      }

      if (!response.ok) throw data;
      return data.data;
    });
  };
}

/**
 * @title Petshop API
 * @version 0.1.0
 */
export class Api<
  SecurityDataType extends unknown,
> extends HttpClient<SecurityDataType> {
  system = {
    /**
     * No description
     *
     * @tags system
     * @name SystemHealth
     * @summary Liveness and database check (N6)
     * @request GET:/api/v1/health
     */
    systemHealth: (params: RequestParams = {}) =>
      this.request<HealthRead, HealthRead>({
        path: `/api/v1/health`,
        method: "GET",
        format: "json",
        ...params,
      }),
  };
  auth = {
    /**
     * No description
     *
     * @tags auth
     * @name AuthRequestCode
     * @summary Email a 6-digit login code (same answer whether or not the account exists)
     * @request POST:/api/v1/auth/code
     */
    authRequestCode: (data: LoginCodeRequest, params: RequestParams = {}) =>
      this.request<LoginCodeSent, HTTPValidationError | ErrorResponse>({
        path: `/api/v1/auth/code`,
        method: "POST",
        body: data,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags auth
     * @name AuthVerify
     * @summary Check the code and log in; a new email becomes a customer account
     * @request POST:/api/v1/auth/verify
     */
    authVerify: (data: LoginVerifyRequest, params: RequestParams = {}) =>
      this.request<TokenRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/auth/verify`,
        method: "POST",
        body: data,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags auth
     * @name AuthRefresh
     * @summary Rotate the refresh cookie and get a new access token
     * @request POST:/api/v1/auth/refresh
     */
    authRefresh: (params: RequestParams = {}) =>
      this.request<TokenRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/auth/refresh`,
        method: "POST",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags auth
     * @name AuthLogout
     * @summary Log out this device (revokes its refresh token family)
     * @request POST:/api/v1/auth/logout
     */
    authLogout: (params: RequestParams = {}) =>
      this.request<void, HTTPValidationError>({
        path: `/api/v1/auth/logout`,
        method: "POST",
        ...params,
      }),

    /**
     * No description
     *
     * @tags auth
     * @name AuthMe
     * @summary The logged-in user
     * @request GET:/api/v1/auth/me
     * @secure
     */
    authMe: (params: RequestParams = {}) =>
      this.request<MeRead, ErrorResponse>({
        path: `/api/v1/auth/me`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  brand = {
    /**
     * No description
     *
     * @tags brand
     * @name BrandGet
     * @summary The published store brand
     * @request GET:/api/v1/brand
     */
    brandGet: (params: RequestParams = {}) =>
      this.request<BrandPublicRead, void | HTTPValidationError>({
        path: `/api/v1/brand`,
        method: "GET",
        format: "json",
        ...params,
      }),
  };
  adminBranding = {
    /**
     * No description
     *
     * @tags admin-branding
     * @name AdminBrandingGet
     * @summary Published brand, current draft and defaults
     * @request GET:/api/v1/admin/branding
     * @secure
     */
    adminBrandingGet: (params: RequestParams = {}) =>
      this.request<BrandAdminRead, ErrorResponse>({
        path: `/api/v1/admin/branding`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-branding
     * @name AdminBrandingUpdate
     * @summary Save the draft (contrast warnings included, never blocks)
     * @request PUT:/api/v1/admin/branding/draft
     * @secure
     */
    adminBrandingUpdate: (data: BrandData, params: RequestParams = {}) =>
      this.request<BrandVersionRead, ErrorResponse>({
        path: `/api/v1/admin/branding/draft`,
        method: "PUT",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-branding
     * @name AdminBrandingDelete
     * @summary Discard the draft
     * @request DELETE:/api/v1/admin/branding/draft
     * @secure
     */
    adminBrandingDelete: (params: RequestParams = {}) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/branding/draft`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-branding
     * @name AdminBrandingPublish
     * @summary Publish the draft (refused if contrast fails)
     * @request POST:/api/v1/admin/branding/publish
     * @secure
     */
    adminBrandingPublish: (params: RequestParams = {}) =>
      this.request<BrandVersionRead, ErrorResponse>({
        path: `/api/v1/admin/branding/publish`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-branding
     * @name AdminBrandingList
     * @summary Published and archived versions, newest first
     * @request GET:/api/v1/admin/branding/versions
     * @secure
     */
    adminBrandingList: (params: RequestParams = {}) =>
      this.request<BrandVersionRead[], ErrorResponse>({
        path: `/api/v1/admin/branding/versions`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-branding
     * @name AdminBrandingRestore
     * @summary Copy an earlier version into the draft
     * @request POST:/api/v1/admin/branding/versions/{version_id}/restore
     * @secure
     */
    adminBrandingRestore: (
      { versionId }: AdminBrandingRestoreParams,
      params: RequestParams = {},
    ) =>
      this.request<BrandVersionRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/admin/branding/versions/${versionId}/restore`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-branding
     * @name AdminBrandingReset
     * @summary Replace the draft with the default brand
     * @request POST:/api/v1/admin/branding/reset
     * @secure
     */
    adminBrandingReset: (params: RequestParams = {}) =>
      this.request<BrandVersionRead, ErrorResponse>({
        path: `/api/v1/admin/branding/reset`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),
  };
}
