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

/** ActivityRead */
export interface ActivityRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** User Id */
  user_id: string | null;
  /** User Email */
  user_email: string | null;
  /** Role Names */
  role_names: string[];
  /** Ip */
  ip: string | null;
  /** User Agent */
  user_agent: string | null;
  /** Menu Key */
  menu_key: string | null;
  /** Action */
  action: string;
  /** Granted */
  granted: boolean;
  /** Entity */
  entity: string | null;
  /** Entity Id */
  entity_id: string | null;
  /** Method */
  method: string | null;
  /** Path */
  path: string | null;
  /** Status Code */
  status_code: number | null;
  /** Before */
  before: Record<string, any> | null;
  /** After */
  after: Record<string, any> | null;
  /** Details */
  details: Record<string, any> | null;
}

/**
 * AddressIn
 * A new or edited address (R13). Names are replaced with the provider's own on save.
 */
export interface AddressIn {
  /**
   * Label
   * @maxLength 40
   * @default ""
   */
  label?: string;
  /**
   * Recipient
   * @minLength 2
   * @maxLength 120
   */
  recipient: string;
  /**
   * Phone
   * @pattern ^\+62\d{8,13}$
   */
  phone: string;
  /**
   * Province Id
   * @pattern ^\d{1,20}$
   */
  province_id: string;
  /**
   * City Id
   * @pattern ^\d{1,20}$
   */
  city_id: string;
  /**
   * District Id
   * @pattern ^\d{1,20}$
   */
  district_id: string;
  /**
   * Postal Code
   * @pattern ^\d{5}$
   */
  postal_code: string;
  /**
   * Street
   * @minLength 5
   * @maxLength 300
   */
  street: string;
  /**
   * Notes
   * @maxLength 200
   * @default ""
   */
  notes?: string;
  /**
   * Is Default
   * @default false
   */
  is_default?: boolean;
}

/** AddressRead */
export interface AddressRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Label */
  label: string;
  /** Recipient */
  recipient: string;
  /** Phone */
  phone: string;
  /** Province */
  province: string;
  /** City */
  city: string;
  /** District */
  district: string;
  /** Postal Code */
  postal_code: string;
  /** Street */
  street: string;
  /** Notes */
  notes: string;
  /** Is Default */
  is_default: boolean;
}

/** AdminNoteBody */
export interface AdminNoteBody {
  /**
   * Admin Note
   * @maxLength 1000
   */
  admin_note: string;
}

/** AreaRead */
export interface AreaRead {
  /** Id */
  id: string;
  /** Name */
  name: string;
  /** Postal Code */
  postal_code?: string | null;
}

/**
 * AttributionIn
 * What the browser captured on landing. Unknown keys are ignored, never refused.
 */
export interface AttributionIn {
  /** Utm Source */
  utm_source?: string | null;
  /** Utm Medium */
  utm_medium?: string | null;
  /** Utm Campaign */
  utm_campaign?: string | null;
  /** Utm Term */
  utm_term?: string | null;
  /** Utm Content */
  utm_content?: string | null;
  /** Gclid */
  gclid?: string | null;
  /** Fbclid */
  fbclid?: string | null;
  /** Ttclid */
  ttclid?: string | null;
  /** Landing Path */
  landing_path?: string | null;
  /** First Seen At */
  first_seen_at?: string | null;
}

/**
 * AttributionRead
 * On admin order detail (A4). `source` / `medium` fall back to the click ID's network.
 */
export interface AttributionRead {
  /** Source */
  source: string;
  /** Medium */
  medium: string;
  /** Campaign */
  campaign: string | null;
  /** Utm Term */
  utm_term: string | null;
  /** Utm Content */
  utm_content: string | null;
  /** Gclid */
  gclid: string | null;
  /** Fbclid */
  fbclid: string | null;
  /** Ttclid */
  ttclid: string | null;
  /** Landing Path */
  landing_path: string | null;
  /** First Seen At */
  first_seen_at: string | null;
}

/** AttributionReport */
export interface AttributionReport {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /** Rows */
  rows: AttributionRow[];
  totals: AttributionTotals;
}

/**
 * AttributionRow
 * Paid orders from one source / medium / campaign (A21, R26).
 */
export interface AttributionRow {
  /** Source */
  source: string;
  /** Medium */
  medium: string;
  /** Campaign */
  campaign: string | null;
  /** Orders */
  orders: number;
  /** Revenue */
  revenue: number;
  /** Average Order Value */
  average_order_value: number;
  /** Share */
  share: number;
}

/** AttributionTotals */
export interface AttributionTotals {
  /** Orders */
  orders: number;
  /** Revenue */
  revenue: number;
  /** Attributed Orders */
  attributed_orders: number;
}

/** BannerIn */
export interface BannerIn {
  /**
   * Title
   * @minLength 1
   * @maxLength 120
   */
  title: string;
  /**
   * Subtitle
   * @maxLength 240
   * @default ""
   */
  subtitle?: string;
  /**
   * Cta Label
   * @maxLength 40
   * @default ""
   */
  cta_label?: string;
  /** Link Url */
  link_url?: string | null;
  /**
   * Image Id
   * @format uuid
   */
  image_id: string;
  /** Mobile Image Id */
  mobile_image_id?: string | null;
  /**
   * Placement
   * @default "hero"
   */
  placement?: "hero" | "promo";
  /**
   * Position
   * @default 0
   */
  position?: number;
  /** Starts At */
  starts_at?: string | null;
  /** Ends At */
  ends_at?: string | null;
  /**
   * Is Active
   * @default true
   */
  is_active?: boolean;
}

/** BannerRead */
export interface BannerRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Title */
  title: string;
  /** Subtitle */
  subtitle: string;
  /** Cta Label */
  cta_label: string;
  /** Link Url */
  link_url: string | null;
  image: MediaRead;
  mobile_image: MediaRead | null;
  /** Placement */
  placement: "hero" | "promo";
  /** Position */
  position: number;
  /** Starts At */
  starts_at: string | null;
  /** Ends At */
  ends_at: string | null;
  /** Is Active */
  is_active: boolean;
  /** Is Live */
  is_live: boolean;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** BestSeller */
export interface BestSeller {
  /** Rank */
  rank: number;
  /**
   * Product Id
   * @format uuid
   */
  product_id: string;
  /** Product Name */
  product_name: string;
  /** Variant Id */
  variant_id: string | null;
  /** Variant Name */
  variant_name: string | null;
  /** Sku */
  sku: string | null;
  /** Quantity */
  quantity: number;
  /** Revenue */
  revenue: number;
}

/** BestSellersReport */
export interface BestSellersReport {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /** By */
  by: "quantity" | "revenue";
  /** Level */
  level: "product" | "variant";
  /** Items */
  items: BestSeller[];
}

/** BlibliCredentials */
export interface BlibliCredentials {
  /**
   * Api Seller Key
   * @minLength 8
   * @maxLength 200
   */
  api_seller_key: string;
  /**
   * Business Partner Code
   * @minLength 2
   * @maxLength 40
   * @pattern ^[A-Za-z0-9-]+$
   */
  business_partner_code: string;
  /**
   * Username
   * @minLength 3
   * @maxLength 200
   */
  username: string;
  /**
   * Signature Key
   * @maxLength 200
   * @default ""
   */
  signature_key?: string;
}

/** BlogCount */
export interface BlogCount {
  /** Name */
  name: string;
  /** Count */
  count: number;
}

/** BlogFacets */
export interface BlogFacets {
  /** Categories */
  categories: BlogCount[];
  /** Tags */
  tags: BlogCount[];
}

/** BlogPostIn */
export interface BlogPostIn {
  /**
   * Title
   * @minLength 1
   * @maxLength 160
   */
  title: string;
  /** Slug */
  slug?: string | null;
  /**
   * Excerpt
   * @maxLength 300
   * @default ""
   */
  excerpt?: string;
  /**
   * Body
   * @maxLength 50000
   * @default ""
   */
  body?: string;
  /** Cover Id */
  cover_id?: string | null;
  /** Category */
  category?: string | null;
  /**
   * Tags
   * @maxItems 20
   */
  tags?: string[];
  /** Seo Title */
  seo_title?: string | null;
  /** Meta Description */
  meta_description?: string | null;
  /**
   * Status
   * @default "draft"
   */
  status?: "draft" | "published";
  /** Published At */
  published_at?: string | null;
}

/** BlogPostRead */
export interface BlogPostRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Title */
  title: string;
  /** Slug */
  slug: string;
  /** Excerpt */
  excerpt: string;
  /** Body */
  body: string;
  cover: MediaRead | null;
  /** Category */
  category: string | null;
  /** Tags */
  tags: string[];
  /** Seo Title */
  seo_title: string | null;
  /** Meta Description */
  meta_description: string | null;
  /** Status */
  status: "draft" | "published";
  /** Published At */
  published_at: string | null;
  /** Is Live */
  is_live: boolean;
  /** Author Email */
  author_email: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** Body_admin-media_create */
export interface BodyAdminMediaCreate {
  /** File */
  file: File | Blob;
  /** Purpose */
  purpose: "product" | "banner" | "blog" | "page" | "brand" | "hero";
  /**
   * Alt
   * @maxLength 200
   * @default ""
   */
  alt?: string;
}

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
  /** Logo */
  logo?: string | null;
  /** Logo Inverse */
  logo_inverse?: string | null;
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
  logo?: MediaRead | null;
  logo_inverse?: MediaRead | null;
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
  logo?: MediaRead | null;
  logo_inverse?: MediaRead | null;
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

/** BulkActive */
export interface BulkActive {
  /**
   * Ids
   * @maxItems 200
   * @minItems 1
   */
  ids: string[];
  /** Is Active */
  is_active: boolean;
}

/** BulkResult */
export interface BulkResult {
  /** Updated */
  updated: number;
}

/** CancelBody */
export interface CancelBody {
  /**
   * Reason
   * @minLength 3
   * @maxLength 500
   */
  reason: string;
}

/** CartAdjustment */
export interface CartAdjustment {
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /** Name */
  name: string;
  /** Requested */
  requested: number;
  /** Quantity */
  quantity: number;
  /** Reason */
  reason: "reduced" | "out_of_stock" | "unavailable";
}

/** CartItemIn */
export interface CartItemIn {
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /**
   * Quantity
   * @min 1
   * @max 99
   */
  quantity: number;
}

/**
 * CartItemsIn
 * The guest cart from the browser (D7), for preview and merge.
 */
export interface CartItemsIn {
  /**
   * Items
   * @maxItems 100
   */
  items: CartItemIn[];
}

/** CartLine */
export interface CartLine {
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /** Product Id */
  product_id: string | null;
  /** Product Name */
  product_name: string;
  /** Product Slug */
  product_slug: string | null;
  /** Variant Name */
  variant_name: string;
  /** Sku */
  sku: string;
  image: ProductImageRead | null;
  /** Unit Price */
  unit_price: number;
  /** Compare At Price */
  compare_at_price: number | null;
  /** Price Changed From */
  price_changed_from?: number | null;
  /** Quantity */
  quantity: number;
  /** Requested Quantity */
  requested_quantity: number;
  /** Stock */
  stock: number;
  /** Line Total */
  line_total: number;
  /** Weight Grams */
  weight_grams: number;
  /** Status */
  status: "ok" | "reduced" | "out_of_stock" | "unavailable";
}

/** CartRead */
export interface CartRead {
  /** Lines */
  lines: CartLine[];
  /** Item Count */
  item_count: number;
  /** Subtotal */
  subtotal: number;
  /** Weight Grams */
  weight_grams: number;
  /** Ready */
  ready: boolean;
}

/** CategoryCreate */
export interface CategoryCreate {
  /**
   * Name
   * @minLength 1
   * @maxLength 80
   */
  name: string;
  /** Slug */
  slug?: string | null;
  /** Parent Id */
  parent_id?: string | null;
  /** Pet Type */
  pet_type?: "dog" | "cat" | "both" | null;
  /**
   * Position
   * @default 0
   */
  position?: number;
  /**
   * Description
   * @maxLength 50000
   * @default ""
   */
  description?: string;
  /**
   * Is Active
   * @default true
   */
  is_active?: boolean;
  /** Seo Title */
  seo_title?: string | null;
  /** Meta Description */
  meta_description?: string | null;
}

/** CategoryRead */
export interface CategoryRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Name */
  name: string;
  /** Slug */
  slug: string;
  /** Parent Id */
  parent_id: string | null;
  /** Pet Type */
  pet_type: "dog" | "cat" | "both" | null;
  /** Position */
  position: number;
  /** Description */
  description: string;
  /** Is Active */
  is_active: boolean;
  /** Seo Title */
  seo_title: string | null;
  /** Meta Description */
  meta_description: string | null;
  /**
   * Product Count
   * @default 0
   */
  product_count?: number;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** CategoryUpdate */
export interface CategoryUpdate {
  /** Name */
  name?: string | null;
  /** Slug */
  slug?: string | null;
  /** Parent Id */
  parent_id?: string | null;
  /** Pet Type */
  pet_type?: "dog" | "cat" | "both" | null;
  /** Position */
  position?: number | null;
  /** Description */
  description?: string | null;
  /** Is Active */
  is_active?: boolean | null;
  /** Seo Title */
  seo_title?: string | null;
  /** Meta Description */
  meta_description?: string | null;
}

/** ChannelRead */
export interface ChannelRead {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /** Label */
  label: string;
  /** Status */
  status: "not_connected" | "connected" | "expired" | "error";
  /** Connector Available */
  connector_available: boolean;
  /** Connect Mode */
  connect_mode: "oauth" | "credentials";
  /** Connector Notes */
  connector_notes: string;
  /** Test Orders */
  test_orders: boolean;
  /** Shop Name */
  shop_name: string | null;
  /** Connected At */
  connected_at: string | null;
  /** Last Sync At */
  last_sync_at: string | null;
  /** Last Error */
  last_error: string | null;
  /** Mapped Skus */
  mapped_skus: number;
  /** Unmapped Skus */
  unmapped_skus: number;
  /** Mismatched Skus */
  mismatched_skus: number;
}

/**
 * CheckoutIn
 * `address_id` (a saved address) or `address` (a new one), not both (R13).
 */
export interface CheckoutIn {
  /** Address Id */
  address_id?: string | null;
  address?: AddressIn | null;
  /**
   * Save Address
   * @default false
   */
  save_address?: boolean;
  shipping: ShippingChoice;
  /** Voucher Code */
  voucher_code?: string | null;
  /**
   * Note
   * @maxLength 500
   * @default ""
   */
  note?: string;
  attribution?: AttributionIn | null;
}

/** CheckoutRead */
export interface CheckoutRead {
  /** A customer's own order (P8, P10). Status comes only from the server, never from Snap. */
  order: CustomerOrderRead;
  /** What the payment page needs to open Snap (R15). */
  payment: PaymentSession;
}

/** ConnectStart */
export interface ConnectStart {
  /** Mode */
  mode: "oauth" | "credentials";
  /** Authorize Url */
  authorize_url: string | null;
}

/** ContactIn */
export interface ContactIn {
  /**
   * Name
   * @minLength 2
   * @maxLength 100
   */
  name: string;
  /**
   * Email
   * @format email
   */
  email: string;
  /**
   * Phone
   * @default ""
   * @pattern ^(\+?\d[\d ]{7,17})?$
   */
  phone?: string;
  /**
   * Message
   * @minLength 10
   * @maxLength 2000
   */
  message: string;
  /**
   * Website
   * @maxLength 200
   * @default ""
   */
  website?: string;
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

/** CustomerAddressRead */
export interface CustomerAddressRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Label */
  label: string;
  /** Recipient */
  recipient: string;
  /** Phone */
  phone: string;
  /** Province */
  province: string;
  /** Province Id */
  province_id: string | null;
  /** City */
  city: string;
  /** City Id */
  city_id: string | null;
  /** District */
  district: string;
  /** District Id */
  district_id: string | null;
  /** Postal Code */
  postal_code: string;
  /** Street */
  street: string;
  /** Notes */
  notes: string;
  /** Is Default */
  is_default: boolean;
}

/** CustomerListItem */
export interface CustomerListItem {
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
  /** Is Active */
  is_active: boolean;
  /** Order Count */
  order_count: number;
  /** Total Spend */
  total_spend: number;
  /** Last Order At */
  last_order_at: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
}

/** CustomerOrderItem */
export interface CustomerOrderItem {
  /** Product Name */
  product_name: string;
  /** Variant Name */
  variant_name: string;
  /** Sku */
  sku: string;
  /** Unit Price */
  unit_price: number;
  /** Quantity */
  quantity: number;
  /** Line Total */
  line_total: number;
}

/**
 * CustomerOrderListItem
 * One row of my order history (P10).
 */
export interface CustomerOrderListItem {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Number */
  number: string;
  /** Status */
  status:
    | "pending_payment"
    | "paid"
    | "processing"
    | "shipped"
    | "delivered"
    | "completed"
    | "cancelled"
    | "expired"
    | "refunded";
  /** Item Count */
  item_count: number;
  /** First Item */
  first_item: string;
  /** Other Items */
  other_items: number;
  /** Total */
  total: number;
  /** Courier Service Name */
  courier_service_name: string | null;
  /** Courier Code */
  courier_code: string | null;
  /** Resi */
  resi: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** Expires At */
  expires_at: string | null;
}

/**
 * CustomerOrderRead
 * A customer's own order (P8, P10). Status comes only from the server, never from Snap.
 */
export interface CustomerOrderRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Number */
  number: string;
  /** Status */
  status:
    | "pending_payment"
    | "paid"
    | "processing"
    | "shipped"
    | "delivered"
    | "completed"
    | "cancelled"
    | "expired"
    | "refunded";
  /** Subtotal */
  subtotal: number;
  /** Discount */
  discount: number;
  /** Shipping Cost */
  shipping_cost: number;
  /** Shipping Discount */
  shipping_discount: number;
  /** Total */
  total: number;
  /** Voucher Code */
  voucher_code: string | null;
  /** Shipping Tier */
  shipping_tier: string | null;
  /** Courier Code */
  courier_code: string | null;
  /** Courier Service */
  courier_service: string | null;
  /** Courier Service Name */
  courier_service_name?: string | null;
  /** Shipping Etd */
  shipping_etd: string | null;
  /** Shipping Address */
  shipping_address: Record<string, string>;
  /** Payment Method */
  payment_method: string | null;
  /** Resi */
  resi?: string | null;
  /** Items */
  items: CustomerOrderItem[];
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** Expires At */
  expires_at: string | null;
  /** Paid At */
  paid_at: string | null;
  /** Shipped At */
  shipped_at?: string | null;
  /** Delivered At */
  delivered_at?: string | null;
  /** Completed At */
  completed_at?: string | null;
  /** Cancelled At */
  cancelled_at?: string | null;
  /** Refunded At */
  refunded_at?: string | null;
  /**
   * Timeline
   * @default []
   */
  timeline?: CustomerStatusEvent[];
}

/** CustomerRead */
export interface CustomerRead {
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
  /** Is Active */
  is_active: boolean;
  /** Order Count */
  order_count: number;
  /** Total Spend */
  total_spend: number;
  /** Last Order At */
  last_order_at: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** Average Order Value */
  average_order_value: number;
  /** Refunded Count */
  refunded_count: number;
  /** Addresses */
  addresses: AddressRead[];
  /** Recent Orders */
  recent_orders: OrderListItem[];
}

/**
 * CustomerStatusEvent
 * One step of the order's status timeline (P10, R18). Staff notes stay internal.
 */
export interface CustomerStatusEvent {
  /** To Status */
  to_status:
    | "pending_payment"
    | "paid"
    | "processing"
    | "shipped"
    | "delivered"
    | "completed"
    | "cancelled"
    | "expired"
    | "refunded";
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
}

/** DailySales */
export interface DailySales {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /** Rows */
  rows: DailySalesRow[];
}

/** DailySalesRow */
export interface DailySalesRow {
  /**
   * Day
   * @format date
   */
  day: string;
  /** Channel */
  channel:
    | "shop"
    | "tiktok_shop"
    | "shopee"
    | "tokopedia"
    | "blibli"
    | "lazada";
  /** Orders */
  orders: number;
  /** Quantity */
  quantity: number;
  /** Revenue */
  revenue: number;
}

/** Dashboard */
export interface Dashboard {
  /** Today Revenue */
  today_revenue: number;
  /** Today Orders */
  today_orders: number;
  /** Month Revenue */
  month_revenue: number;
  /** Month Orders */
  month_orders: number;
  /** Awaiting Processing */
  awaiting_processing: number;
  /** Pending Payment */
  pending_payment: number;
  /** Low Stock Variants */
  low_stock_variants: number;
  /** Last 30 Days */
  last_30_days: SalesPoint[];
  /**
   * Reorder Due
   * @default 0
   */
  reorder_due?: number;
  /** Reorder Reminders */
  reorder_reminders?: ReorderReminder[];
}

/** EmailChangeRequest */
export interface EmailChangeRequest {
  /**
   * New Email
   * @format email
   */
  new_email: string;
}

/** EmailChangeVerify */
export interface EmailChangeVerify {
  /**
   * New Email
   * @format email
   */
  new_email: string;
  /**
   * Code
   * @pattern ^\d{6}$
   */
  code: string;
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

/**
 * FakeOrderIn
 * Local runs only (MARKETPLACE_CHANNELS=fake): an order on a pretend platform.
 */
export interface FakeOrderIn {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /**
   * Platform Order Id
   * @minLength 1
   * @maxLength 100
   */
  platform_order_id: string;
  /**
   * Platform Sku
   * @minLength 1
   * @maxLength 100
   */
  platform_sku: string;
  /**
   * Quantity
   * @min 1
   * @max 1000
   */
  quantity: number;
  /**
   * Unit Price
   * @min 0
   * @max 1000000000
   */
  unit_price: number;
  /**
   * Status
   * @default "paid"
   */
  status?:
    | "unpaid"
    | "paid"
    | "shipped"
    | "completed"
    | "cancelled"
    | "returned";
}

/** FaqIn */
export interface FaqIn {
  /**
   * Question
   * @minLength 3
   * @maxLength 240
   */
  question: string;
  /**
   * Answer
   * @maxLength 50000
   */
  answer: string;
  /**
   * Group
   * @minLength 1
   * @maxLength 60
   * @default "Umum"
   */
  group?: string;
  /**
   * Position
   * @default 0
   */
  position?: number;
  /**
   * Is Active
   * @default true
   */
  is_active?: boolean;
}

/** FaqRead */
export interface FaqRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Question */
  question: string;
  /** Answer */
  answer: string;
  /** Group */
  group: string;
  /** Position */
  position: number;
  /** Is Active */
  is_active: boolean;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** FeeLineIn */
export interface FeeLineIn {
  /** Fee Group */
  fee_group:
    | "promo"
    | "shipping"
    | "free_shipping"
    | "platform"
    | "misc"
    | "tax"
    | "additional_services";
  /**
   * Label
   * @minLength 1
   * @maxLength 80
   */
  label: string;
  /**
   * Fixed Amount
   * @min -1000000000
   * @max 1000000000
   * @default 0
   */
  fixed_amount?: number;
  /**
   * Percent Bp
   * @min 0
   * @max 9999
   * @default 0
   */
  percent_bp?: number;
  /** Cap */
  cap?: number | null;
}

/** FeeLineRead */
export interface FeeLineRead {
  /** Fee Group */
  fee_group:
    | "promo"
    | "shipping"
    | "free_shipping"
    | "platform"
    | "misc"
    | "tax"
    | "additional_services";
  /**
   * Label
   * @minLength 1
   * @maxLength 80
   */
  label: string;
  /**
   * Fixed Amount
   * @min -1000000000
   * @max 1000000000
   * @default 0
   */
  fixed_amount?: number;
  /**
   * Percent Bp
   * @min 0
   * @max 9999
   * @default 0
   */
  percent_bp?: number;
  /** Cap */
  cap?: number | null;
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Position */
  position: number;
}

/** FeeSetIn */
export interface FeeSetIn {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /**
   * Name
   * @minLength 1
   * @maxLength 120
   */
  name: string;
  /** Category Id */
  category_id?: string | null;
  /**
   * Seller Program
   * @maxLength 120
   * @default ""
   */
  seller_program?: string;
  /**
   * Effective From
   * @format date
   */
  effective_from: string;
  /**
   * Percent Base
   * @default "after_seller_voucher"
   */
  percent_base?: "after_seller_voucher" | "price";
  /**
   * Rounding Step
   * @min 0
   * @max 100000
   * @default 0
   */
  rounding_step?: number;
  /**
   * Notes
   * @maxLength 500
   * @default ""
   */
  notes?: string;
  /**
   * Lines
   * @maxItems 30
   * @minItems 1
   */
  lines: FeeLineIn[];
}

/** FeeSetRead */
export interface FeeSetRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /** Name */
  name: string;
  /** Seller Program */
  seller_program: string;
  /**
   * Effective From
   * @format date
   */
  effective_from: string;
  /** Category Id */
  category_id: string | null;
  /** Category Name */
  category_name: string | null;
  /** Percent Base */
  percent_base: "after_seller_voucher" | "price";
  /** Rounding Step */
  rounding_step: number;
  /** Notes */
  notes: string;
  /** Lines */
  lines: FeeLineRead[];
  /** Total Rate Bp */
  total_rate_bp: number;
  /** Fixed Total */
  fixed_total: number;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** FeeSetSummary */
export interface FeeSetSummary {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /** Name */
  name: string;
  /** Seller Program */
  seller_program: string;
  /**
   * Effective From
   * @format date
   */
  effective_from: string;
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

/**
 * HomeContent
 * What the Beranda (homepage) needs from A11 besides banners, products and posts.
 */
export interface HomeContent {
  hero_image: MediaRead | null;
  /** Hero Alt */
  hero_alt: string;
}

/** ImportProductsIn */
export interface ImportProductsIn {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
}

/**
 * ImportProductsResult
 * Draft products made from a platform's unmapped SKUs, each SKU mapped to its variant.
 */
export interface ImportProductsResult {
  /** Products */
  products: number;
  /** Variants */
  variants: number;
  /** Skipped */
  skipped: ImportSkippedRead[];
}

/** ImportSkippedRead */
export interface ImportSkippedRead {
  /** Platform Sku */
  platform_sku: string;
  /** Reason */
  reason: string;
}

/** InventoryItem */
export interface InventoryItem {
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /**
   * Product Id
   * @format uuid
   */
  product_id: string;
  /** Product Name */
  product_name: string;
  /** Variant Name */
  variant_name: string;
  /** Sku */
  sku: string;
  /** Stock */
  stock: number;
  /** Low Stock Threshold */
  low_stock_threshold: number;
  /** Is Low Stock */
  is_low_stock: boolean;
  /** Is Active */
  is_active: boolean;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** JobResult */
export interface JobResult {
  /** Checked */
  checked: number;
  /** Expired */
  expired: number;
  /** Paid */
  paid: number;
}

/**
 * KiriminAjaEvent
 * An express or instant shipment event. Unknown fields are kept as sent.
 */
export interface KiriminAjaEvent {
  /**
   * Method
   * @maxLength 40
   */
  method: string;
  /** Data */
  data?: Record<string, any>[];
  /** Packages */
  packages?: Record<string, any>[];
  [key: string]: any;
}

/** ListedPriceIn */
export interface ListedPriceIn {
  /** Listed Price */
  listed_price: number | null;
}

/** ListingRead */
export interface ListingRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /** Platform Sku */
  platform_sku: string | null;
  /** Platform Item Id */
  platform_item_id: string | null;
  /** Name */
  name: string;
  /** Variant Id */
  variant_id: string | null;
  /** Sku */
  sku: string | null;
  /** Product Name */
  product_name: string | null;
  /** Variant Name */
  variant_name: string | null;
  /** Listed Stock */
  listed_stock: number | null;
  /** Our Stock */
  our_stock: number | null;
  /** Mismatch */
  mismatch: boolean;
  /** Pending Units */
  pending_units: number;
  /** Synced At */
  synced_at: string | null;
}

/** LoginCodeRequest */
export interface LoginCodeRequest {
  /**
   * Email
   * @format email
   */
  email: string;
  /**
   * Scope
   * @default "shop"
   */
  scope?: "shop" | "admin";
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
  /**
   * Scope
   * @default "shop"
   */
  scope?: "shop" | "admin";
}

/** LogoutIn */
export interface LogoutIn {
  /** Push Endpoint */
  push_endpoint?: string | null;
}

/** MappingIn */
export interface MappingIn {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /**
   * Platform Sku
   * @minLength 1
   * @maxLength 100
   */
  platform_sku: string;
  /** Variant Id */
  variant_id: string | null;
}

/** MarketplaceOrderItemRead */
export interface MarketplaceOrderItemRead {
  /** Platform Sku */
  platform_sku: string;
  /** Name */
  name: string;
  /** Variant Id */
  variant_id: string | null;
  /** Sku */
  sku: string | null;
  /** Quantity */
  quantity: number;
  /** Unit Price */
  unit_price: number;
  /** Stock Applied */
  stock_applied: number;
  /** Stock Short */
  stock_short: number;
}

/** MarketplaceOrderRead */
export interface MarketplaceOrderRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /** Platform Order Id */
  platform_order_id: string;
  /** Status */
  status:
    | "unpaid"
    | "paid"
    | "shipped"
    | "completed"
    | "cancelled"
    | "returned";
  /**
   * Ordered At
   * @format date-time
   */
  ordered_at: string;
  /** Total */
  total: number;
  /** Items */
  items: MarketplaceOrderItemRead[];
}

/** MarketplaceSettingsIn */
export interface MarketplaceSettingsIn {
  /**
   * Sales Window Days
   * @min 7
   * @max 365
   */
  sales_window_days: number;
  /**
   * Reminder Days
   * @min 0
   * @max 90
   */
  reminder_days: number;
}

/** MarketplaceSettingsRead */
export interface MarketplaceSettingsRead {
  /** Sales Window Days */
  sales_window_days: number;
  /** Reminder Days */
  reminder_days: number;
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
  /**
   * Staff Status
   * @default "none"
   */
  staff_status?: string;
  /**
   * Can Change Email
   * @default true
   */
  can_change_email?: boolean;
  /**
   * Admin Session
   * @default false
   */
  admin_session?: boolean;
  /** Permissions */
  permissions?: Record<string, string[]>;
  /** Admin Node Ids */
  admin_node_ids?: string[];
}

/** MediaAlt */
export interface MediaAlt {
  /**
   * Alt
   * @maxLength 200
   */
  alt: string;
}

/** MediaRead */
export interface MediaRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Purpose */
  purpose: "product" | "banner" | "blog" | "page" | "brand" | "hero";
  /** Width */
  width: number;
  /** Height */
  height: number;
  /** Alt */
  alt: string;
  /** Urls */
  urls: Record<string, string>;
  /** Src */
  src: string;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
}

/**
 * MenuNodeIn
 * usednd-menu's MenuNode. `children` present (even empty) ⇒ parent.
 */
export interface MenuNodeIn {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /**
   * Text
   * @minLength 1
   * @maxLength 60
   */
  text: string;
  /** Url */
  url?: string | null;
  /** Icon */
  icon?: string | null;
  /** Children */
  children?: MenuNodeIn[] | null;
}

/** MenuNodeOut */
export interface MenuNodeOut {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Text */
  text: string;
  /** Url */
  url?: string | null;
  /** Icon */
  icon?: string | null;
  /** Children */
  children?: MenuNodeOut[] | null;
  /** Permission Key */
  permission_key?: string | null;
}

/** MenuRead */
export interface MenuRead {
  /** Menu Key */
  menu_key: "header" | "footer" | "admin";
  /** Nodes */
  nodes: MenuNodeOut[];
}

/** MenuUpdate */
export interface MenuUpdate {
  /**
   * Nodes
   * @maxItems 200
   */
  nodes: MenuNodeIn[];
}

/** MergeRead */
export interface MergeRead {
  cart: CartRead;
  /** Adjustments */
  adjustments: CartAdjustment[];
}

/** NotificationAck */
export interface NotificationAck {
  /** Ok */
  ok: boolean;
}

/** NotificationRead */
export interface NotificationRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Order Id */
  order_id: string | null;
  /** Payment Id */
  payment_id: string | null;
  /** Order Number */
  order_number: string | null;
  /** Transaction Status */
  transaction_status: string | null;
  /** Signature Valid */
  signature_valid: boolean;
  /** Status Api Checked */
  status_api_checked: boolean;
  /** Result */
  result: string;
  /** Error */
  error: string | null;
  /** Payload */
  payload: Record<string, any>;
  /**
   * Received At
   * @format date-time
   */
  received_at: string;
}

/** OrderItemRead */
export interface OrderItemRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /**
   * Product Id
   * @format uuid
   */
  product_id: string;
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /** Product Name */
  product_name: string;
  /** Variant Name */
  variant_name: string;
  /** Sku */
  sku: string;
  /** Unit Price */
  unit_price: number;
  /** Quantity */
  quantity: number;
  /** Line Total */
  line_total: number;
  /** Discount Share */
  discount_share: number;
  /** Weight Grams */
  weight_grams: number;
}

/** OrderListItem */
export interface OrderListItem {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Number */
  number: string;
  /** Status */
  status:
    | "pending_payment"
    | "paid"
    | "processing"
    | "shipped"
    | "delivered"
    | "completed"
    | "cancelled"
    | "expired"
    | "refunded";
  /** Customer Email */
  customer_email: string;
  /** Customer Name */
  customer_name: string | null;
  /** Item Count */
  item_count: number;
  /** Total */
  total: number;
  /** Payment Method */
  payment_method: string | null;
  /** Shipping Tier */
  shipping_tier: string | null;
  /** Courier Code */
  courier_code: string | null;
  /** Resi */
  resi: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** Paid At */
  paid_at: string | null;
}

/** OrderRead */
export interface OrderRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Number */
  number: string;
  /** Status */
  status:
    | "pending_payment"
    | "paid"
    | "processing"
    | "shipped"
    | "delivered"
    | "completed"
    | "cancelled"
    | "expired"
    | "refunded";
  /**
   * User Id
   * @format uuid
   */
  user_id: string;
  /** Customer Email */
  customer_email: string;
  /** Customer Name */
  customer_name: string | null;
  /** Customer Phone */
  customer_phone: string | null;
  /** Subtotal */
  subtotal: number;
  /** Discount */
  discount: number;
  /** Shipping Cost */
  shipping_cost: number;
  /** Shipping Discount */
  shipping_discount: number;
  /** Total */
  total: number;
  /** Voucher Code */
  voucher_code: string | null;
  /** Shipping Address */
  shipping_address: Record<string, any>;
  /** Shipping Tier */
  shipping_tier: string | null;
  /** Courier Code */
  courier_code: string | null;
  /** Courier Service */
  courier_service: string | null;
  /** Courier Service Name */
  courier_service_name?: string | null;
  /** Shipping Etd */
  shipping_etd: string | null;
  /** Weight Grams */
  weight_grams: number;
  /** Resi */
  resi: string | null;
  /** Payment Method */
  payment_method: string | null;
  /** Customer Note */
  customer_note: string;
  /** Admin Note */
  admin_note: string;
  /** Expires At */
  expires_at: string | null;
  /** Paid At */
  paid_at: string | null;
  /** Shipped At */
  shipped_at: string | null;
  /** Delivered At */
  delivered_at: string | null;
  /** Completed At */
  completed_at: string | null;
  /** Cancelled At */
  cancelled_at: string | null;
  /** Refunded At */
  refunded_at: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
  /** Items */
  items: OrderItemRead[];
  /** History */
  history: StatusHistoryRead[];
  /** Payments */
  payments: PaymentRead[];
  /** Allowed Actions */
  allowed_actions: string[];
  attribution?: AttributionRead | null;
}

/**
 * OriginAddress
 * Where parcels ship from (R16). `district_id` is KiriminAja's area id (D10).
 */
export interface OriginAddress {
  /**
   * Province
   * @default ""
   */
  province?: string;
  /**
   * City
   * @default ""
   */
  city?: string;
  /**
   * District
   * @default ""
   */
  district?: string;
  /**
   * District Id
   * @default ""
   */
  district_id?: string;
  /**
   * Postal Code
   * @default ""
   * @pattern ^(\d{5})?$
   */
  postal_code?: string;
  /**
   * Street
   * @maxLength 300
   * @default ""
   */
  street?: string;
}

/** PackingSlip */
export interface PackingSlip {
  /** Number */
  number: string;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** Store Name */
  store_name: string;
  /** Ship To */
  ship_to: Record<string, any>;
  /** Courier Code */
  courier_code: string | null;
  /** Courier Service */
  courier_service: string | null;
  /** Courier Service Name */
  courier_service_name?: string | null;
  /** Resi */
  resi: string | null;
  /** Weight Grams */
  weight_grams: number;
  /** Items */
  items: OrderItemRead[];
  /** Customer Note */
  customer_note: string;
}

/** PageIn */
export interface PageIn {
  /**
   * Slug
   * @minLength 1
   * @maxLength 120
   * @pattern ^[a-z0-9]+(?:-[a-z0-9]+)*$
   */
  slug: string;
  /**
   * Title
   * @minLength 1
   * @maxLength 160
   */
  title: string;
  /**
   * Body
   * @maxLength 50000
   * @default ""
   */
  body?: string;
  /** Seo Title */
  seo_title?: string | null;
  /** Meta Description */
  meta_description?: string | null;
  /**
   * Is Published
   * @default false
   */
  is_published?: boolean;
}

/** PageRead */
export interface PageRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Slug */
  slug: string;
  /** Title */
  title: string;
  /** Body */
  body: string;
  /** Seo Title */
  seo_title: string | null;
  /** Meta Description */
  meta_description: string | null;
  /** Is Published */
  is_published: boolean;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** Page[ActivityRead] */
export interface PageActivityRead {
  /** Items */
  items: ActivityRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[BlogPostRead] */
export interface PageBlogPostRead {
  /** Items */
  items: BlogPostRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[CustomerListItem] */
export interface PageCustomerListItem {
  /** Items */
  items: CustomerListItem[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[CustomerOrderListItem] */
export interface PageCustomerOrderListItem {
  /** Items */
  items: CustomerOrderListItem[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[FeeSetRead] */
export interface PageFeeSetRead {
  /** Items */
  items: FeeSetRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[InventoryItem] */
export interface PageInventoryItem {
  /** Items */
  items: InventoryItem[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[ListingRead] */
export interface PageListingRead {
  /** Items */
  items: ListingRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[MarketplaceOrderRead] */
export interface PageMarketplaceOrderRead {
  /** Items */
  items: MarketplaceOrderRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[MediaRead] */
export interface PageMediaRead {
  /** Items */
  items: MediaRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[NotificationRead] */
export interface PageNotificationRead {
  /** Items */
  items: NotificationRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[OrderListItem] */
export interface PageOrderListItem {
  /** Items */
  items: OrderListItem[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[PaymentRead] */
export interface PagePaymentRead {
  /** Items */
  items: PaymentRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[ProductListItem] */
export interface PageProductListItem {
  /** Items */
  items: ProductListItem[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[ShopProductCard] */
export interface PageShopProductCard {
  /** Items */
  items: ShopProductCard[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[StockMovementRead] */
export interface PageStockMovementRead {
  /** Items */
  items: StockMovementRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[StockRow] */
export interface PageStockRow {
  /** Items */
  items: StockRow[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[VariantPricing] */
export interface PageVariantPricing {
  /** Items */
  items: VariantPricing[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/** Page[VoucherRead] */
export interface PageVoucherRead {
  /** Items */
  items: VoucherRead[];
  /** Total */
  total: number;
  /** Page */
  page: number;
  /** Page Size */
  page_size: number;
}

/**
 * PaymentCheckRead
 * A11 diagnostics for Midtrans. Says what kind of keys are set, never the keys.
 */
export interface PaymentCheckRead {
  /** Provider */
  provider: string;
  /** Sandbox */
  sandbox: boolean | null;
  /** Server Key */
  server_key: "sandbox" | "standard" | "unknown" | "missing";
  /** Client Key */
  client_key: "sandbox" | "standard" | "unknown" | "missing";
  /** Auth Ok */
  auth_ok: boolean | null;
  /** Message */
  message: string;
  /** Hints */
  hints: string[];
  last_snap_error: SnapFailureRead | null;
}

/** PaymentDetail */
export interface PaymentDetail {
  payment: PaymentRead;
  /** Notifications */
  notifications: NotificationRead[];
}

/** PaymentRead */
export interface PaymentRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /**
   * Order Id
   * @format uuid
   */
  order_id: string;
  /** Order Number */
  order_number?: string | null;
  /** Provider */
  provider: string;
  /** Transaction Id */
  transaction_id: string | null;
  /** Method */
  method: string | null;
  /** Status */
  status: string;
  /** Fraud Status */
  fraud_status: string | null;
  /** Gross Amount */
  gross_amount: number;
  /** Va Number */
  va_number: string | null;
  /** Paid At */
  paid_at: string | null;
  /** Expires At */
  expires_at: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/**
 * PaymentSession
 * What the payment page needs to open Snap (R15).
 */
export interface PaymentSession {
  /**
   * Order Id
   * @format uuid
   */
  order_id: string;
  /** Snap Token */
  snap_token: string | null;
  /** Snap Js Url */
  snap_js_url: string | null;
  /** Client Key */
  client_key: string | null;
  /** Redirect Url */
  redirect_url: string | null;
}

/** PermissionRead */
export interface PermissionRead {
  /** Code */
  code: "list" | "view" | "create" | "update" | "delete" | "export";
  /** Label */
  label: string;
  /** Position */
  position: number;
}

/** PlatformPrice */
export interface PlatformPrice {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  fee_set: FeeSetSummary | null;
  /** Recommended Price */
  recommended_price: number | null;
  /** Estimated Payout */
  estimated_payout: number | null;
  /** Final Payout */
  final_payout: number | null;
  /** Profit */
  profit: number | null;
  /** Margin Bp */
  margin_bp: number | null;
  /** Listed Price */
  listed_price: number | null;
  /** Below Recommendation */
  below_recommendation: boolean;
  /** Error */
  error?: "NO_COST_PRICE" | "NO_FEE_SET" | "RATE_TOO_HIGH" | null;
}

/** PlatformStock */
export interface PlatformStock {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /** Platform Sku */
  platform_sku: string | null;
  /** Listed Stock */
  listed_stock: number | null;
  /** Mismatch */
  mismatch: boolean;
}

/**
 * PriceQuoteIn
 * Forward (price → payout) or backward (required payout → price) for one fee set.
 */
export interface PriceQuoteIn {
  /**
   * Fee Set Id
   * @format uuid
   */
  fee_set_id: string;
  /** Price */
  price?: number | null;
  /** Target Payout */
  target_payout?: number | null;
  /**
   * Seller Voucher
   * @min 0
   * @max 1000000000
   * @default 0
   */
  seller_voucher?: number;
  /**
   * Adjustment
   * @min -1000000000
   * @max 1000000000
   * @default 0
   */
  adjustment?: number;
  /** Hpp */
  hpp?: number | null;
  /**
   * Own Costs
   * @min 0
   * @max 1000000000
   * @default 0
   */
  own_costs?: number;
}

/** PriceQuoteLine */
export interface PriceQuoteLine {
  /** Fee Group */
  fee_group:
    | "promo"
    | "shipping"
    | "free_shipping"
    | "platform"
    | "misc"
    | "tax"
    | "additional_services";
  /** Label */
  label: string;
  /** Fixed Amount */
  fixed_amount: number;
  /** Percent Bp */
  percent_bp: number;
  /** Cap */
  cap: number | null;
  /** Percent Amount */
  percent_amount: number;
  /** Amount */
  amount: number;
}

/** PriceQuoteRead */
export interface PriceQuoteRead {
  fee_set: FeeSetSummary;
  /** Percent Base */
  percent_base: "after_seller_voucher" | "price";
  /** Rounding Step */
  rounding_step: number;
  /** Total Rate Bp */
  total_rate_bp: number;
  /** Price */
  price: number;
  /** Seller Voucher */
  seller_voucher: number;
  /** Base */
  base: number;
  /** Lines */
  lines: PriceQuoteLine[];
  /** Fees Total */
  fees_total: number;
  /** Estimated Payout */
  estimated_payout: number;
  /** Adjustment */
  adjustment: number;
  /** Final Payout */
  final_payout: number;
  /** Hpp */
  hpp: number | null;
  /** Own Costs */
  own_costs: number;
  /** Profit */
  profit: number | null;
  /** Margin Bp */
  margin_bp: number | null;
}

/** ProductCreate */
export interface ProductCreate {
  /**
   * Name
   * @minLength 1
   * @maxLength 160
   */
  name: string;
  /** Slug */
  slug?: string | null;
  /**
   * Description
   * @maxLength 50000
   * @default ""
   */
  description?: string;
  /**
   * Short Description
   * @maxLength 300
   * @default ""
   */
  short_description?: string;
  /** Brand */
  brand?: string | null;
  /** Category Id */
  category_id?: string | null;
  /**
   * Pet Type
   * @default "both"
   */
  pet_type?: "dog" | "cat" | "both";
  /**
   * Tags
   * @maxItems 20
   */
  tags?: string[];
  /** Seo Title */
  seo_title?: string | null;
  /** Meta Description */
  meta_description?: string | null;
  /**
   * Is Active
   * @default false
   */
  is_active?: boolean;
  /**
   * Warranty Months
   * @min 0
   * @max 600
   * @default 0
   */
  warranty_months?: number;
  /**
   * Variants
   * @maxItems 50
   * @minItems 1
   */
  variants: VariantCreate[];
}

/** ProductIds */
export interface ProductIds {
  /**
   * Ids
   * @maxItems 60
   */
  ids: string[];
}

/** ProductImageIn */
export interface ProductImageIn {
  /**
   * Media Id
   * @format uuid
   */
  media_id: string;
  /**
   * Alt
   * @maxLength 200
   * @default ""
   */
  alt?: string;
}

/** ProductImageRead */
export interface ProductImageRead {
  /**
   * Media Id
   * @format uuid
   */
  media_id: string;
  /** Position */
  position: number;
  /** Alt */
  alt: string;
  /** Urls */
  urls: Record<string, string>;
  /** Src */
  src: string;
}

/**
 * ProductImagesUpdate
 * The full ordered list; the first is the cover (R1). Drag-to-reorder sends it again.
 */
export interface ProductImagesUpdate {
  /**
   * Images
   * @maxItems 8
   */
  images: ProductImageIn[];
}

/** ProductListItem */
export interface ProductListItem {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Name */
  name: string;
  /** Slug */
  slug: string;
  /** Brand */
  brand: string | null;
  /** Category Name */
  category_name: string | null;
  /** Pet Type */
  pet_type: "dog" | "cat" | "both";
  /** Is Active */
  is_active: boolean;
  /** Variant Count */
  variant_count: number;
  /** Min Price */
  min_price: number | null;
  /** Max Price */
  max_price: number | null;
  /** Total Stock */
  total_stock: number;
  /** Low Stock Variants */
  low_stock_variants: number;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
}

/** ProductRead */
export interface ProductRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Name */
  name: string;
  /** Slug */
  slug: string;
  /** Description */
  description: string;
  /** Short Description */
  short_description: string;
  /** Brand */
  brand: string | null;
  /** Category Id */
  category_id: string | null;
  /** Category Name */
  category_name: string | null;
  /** Pet Type */
  pet_type: "dog" | "cat" | "both";
  /** Tags */
  tags: string[];
  /** Seo Title */
  seo_title: string | null;
  /** Meta Description */
  meta_description: string | null;
  /** Is Active */
  is_active: boolean;
  /** Warranty Months */
  warranty_months: number;
  /** Variants */
  variants: VariantRead[];
  /** Images */
  images?: ProductImageRead[];
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** ProductUpdate */
export interface ProductUpdate {
  /** Name */
  name?: string | null;
  /** Slug */
  slug?: string | null;
  /** Description */
  description?: string | null;
  /** Short Description */
  short_description?: string | null;
  /** Brand */
  brand?: string | null;
  /** Category Id */
  category_id?: string | null;
  /**
   * Clear Category
   * @default false
   */
  clear_category?: boolean;
  /** Pet Type */
  pet_type?: "dog" | "cat" | "both" | null;
  /** Tags */
  tags?: string[] | null;
  /** Seo Title */
  seo_title?: string | null;
  /** Meta Description */
  meta_description?: string | null;
  /** Is Active */
  is_active?: boolean | null;
  /** Warranty Months */
  warranty_months?: number | null;
}

/** ProfileIn */
export interface ProfileIn {
  /**
   * Name
   * @maxLength 120
   * @default ""
   */
  name?: string;
  /**
   * Phone
   * @default ""
   * @pattern ^(\+62\d{8,13})?$
   */
  phone?: string;
}

/**
 * PublicStoreSettings
 * What the storefront may see (no internal ids).
 */
export interface PublicStoreSettings {
  /** Contact Email */
  contact_email: string;
  /** Phone */
  phone: string;
  /** Whatsapp */
  whatsapp: string;
  /** Whatsapp Message */
  whatsapp_message: string;
  /** Business Hours */
  business_hours: string;
  /** City */
  city: string;
  /** Address */
  address: string;
  social: SocialLinks;
  /** Ga4 Measurement Id */
  ga4_measurement_id: string;
  /** Meta Pixel Id */
  meta_pixel_id: string;
  /** Google Site Verification */
  google_site_verification: string;
}

/** PushAlertsResult */
export interface PushAlertsResult {
  /**
   * Reminders
   * @min 0
   */
  reminders: number;
  /**
   * Unprocessed
   * @min 0
   */
  unprocessed: number;
  /**
   * Reorder
   * @min 0
   */
  reorder: number;
  /**
   * Tokens
   * @min 0
   */
  tokens: number;
  /**
   * Broadcasts
   * @min 0
   */
  broadcasts: number;
  /**
   * Delivered
   * @min 0
   */
  delivered: number;
}

/** PushBroadcastIn */
export interface PushBroadcastIn {
  /**
   * Title
   * @minLength 3
   * @maxLength 60
   */
  title: string;
  /**
   * Body
   * @minLength 3
   * @maxLength 160
   */
  body: string;
  /**
   * Url
   * @minLength 1
   * @maxLength 300
   */
  url: string;
  /** Image Url */
  image_url?: string | null;
  /** Send At */
  send_at?: string | null;
}

/** PushBroadcastList */
export interface PushBroadcastList {
  /** Items */
  items: PushBroadcastRead[];
  /** Enabled */
  enabled: boolean;
  /** Audience Devices */
  audience_devices: number;
  /** Audience Customers */
  audience_customers: number;
}

/** PushBroadcastRead */
export interface PushBroadcastRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Title */
  title: string;
  /** Body */
  body: string;
  /** Url */
  url: string;
  /** Image Url */
  image_url: string | null;
  /** Status */
  status: "scheduled" | "sending" | "sent" | "cancelled";
  /**
   * Scheduled At
   * @format date-time
   */
  scheduled_at: string;
  /** Send Day */
  send_day: string;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** Created By Email */
  created_by_email: string | null;
  /** Sent At */
  sent_at: string | null;
  /** Recipients */
  recipients: number;
  /** Delivered */
  delivered: number;
  /** Failed */
  failed: number;
}

/** PushCategory */
export interface PushCategory {
  /** Key */
  key: string;
  /** Label */
  label: string;
  /** Default */
  default: boolean;
}

/**
 * PushConfig
 * Public. `enabled` false = no VAPID keys: hide every opt-in button (D46).
 */
export interface PushConfig {
  /** Enabled */
  enabled: boolean;
  /** Public Key */
  public_key: string | null;
  /** Broadcasts Enabled */
  broadcasts_enabled: boolean;
  /** Customer Categories */
  customer_categories: PushCategory[];
}

/** PushDeviceRead */
export interface PushDeviceRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Device Key */
  device_key: string;
  /** Audience */
  audience: "customer" | "staff";
  /** Device Label */
  device_label: string;
  /** Categories */
  categories: string[];
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /** Last Sent At */
  last_sent_at: string | null;
  /** Disabled */
  disabled: boolean;
}

/** PushEndpointIn */
export interface PushEndpointIn {
  /**
   * Endpoint
   * @minLength 20
   * @maxLength 1000
   */
  endpoint: string;
}

/** PushKeys */
export interface PushKeys {
  /**
   * P256Dh
   * @minLength 40
   * @maxLength 200
   * @pattern ^[A-Za-z0-9_-]+={0,2}$
   */
  p256dh: string;
  /**
   * Auth
   * @minLength 16
   * @maxLength 100
   * @pattern ^[A-Za-z0-9_-]+={0,2}$
   */
  auth: string;
}

/** PushStaffEvent */
export interface PushStaffEvent {
  /** Key */
  key: string;
  /** Label */
  label: string;
  /** Section */
  section: string;
  /** Section Label */
  section_label: string;
}

/**
 * PushSubscriptionIn
 * What `PushSubscription.toJSON()` gives, plus where and what for.
 */
export interface PushSubscriptionIn {
  /**
   * Endpoint
   * @minLength 20
   * @maxLength 1000
   */
  endpoint: string;
  keys: PushKeys;
  /**
   * Audience
   * @default "customer"
   */
  audience?: "customer" | "staff";
  /** Categories */
  categories?: string[] | null;
  /**
   * Device Label
   * @maxLength 80
   * @default ""
   */
  device_label?: string;
}

/** PushTestIn */
export interface PushTestIn {
  /** Endpoint */
  endpoint?: string | null;
}

/** PushTestResult */
export interface PushTestResult {
  /** Queued */
  queued: boolean;
  /** Devices */
  devices: number;
}

/** QuantityIn */
export interface QuantityIn {
  /**
   * Quantity
   * @min 0
   * @max 99
   */
  quantity: number;
}

/** QuoteIn */
export interface QuoteIn {
  /** District Id */
  district_id?: string | null;
  shipping?: ShippingChoice | null;
  /** Voucher Code */
  voucher_code?: string | null;
}

/** QuoteRead */
export interface QuoteRead {
  /** Subtotal */
  subtotal: number;
  /** Discount */
  discount: number;
  /** Shipping Cost */
  shipping_cost: number;
  /** Shipping Discount */
  shipping_discount: number;
  /** Total */
  total: number;
  /** Voucher Code */
  voucher_code: string | null;
  /** Voucher Error */
  voucher_error: string | null;
}

/**
 * RefundBody
 * Marks a refund done in the Midtrans dashboard (A4). Optionally restocks returned goods.
 */
export interface RefundBody {
  /**
   * Note
   * @minLength 3
   * @maxLength 500
   */
  note: string;
  /**
   * Restock
   * @default false
   */
  restock?: boolean;
}

/** ReorderReminder */
export interface ReorderReminder {
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /** Product Name */
  product_name: string;
  /** Variant Name */
  variant_name: string;
  /** Sku */
  sku: string;
  /** Stock */
  stock: number;
  /**
   * Reorder Date
   * @format date
   */
  reorder_date: string;
}

/** Restock */
export interface Restock {
  /**
   * Quantity
   * @exclusiveMin 0
   * @max 1000000
   */
  quantity: number;
  /**
   * Note
   * @maxLength 300
   * @default ""
   */
  note?: string;
}

/** RetentionRead */
export interface RetentionRead {
  /** Years */
  years: number;
  /** Min Years */
  min_years: number;
  /** Longest Warranty Months */
  longest_warranty_months: number;
  /** Longest Warranty Product */
  longest_warranty_product: string | null;
  /**
   * Cutoff
   * @format date-time
   */
  cutoff: string;
  /** Due */
  due: Record<string, number>;
  /** Updated At */
  updated_at: string | null;
  /** Updated By Email */
  updated_by_email: string | null;
  /** Last Run At */
  last_run_at: string | null;
  /** Last Run Result */
  last_run_result: Record<string, any> | null;
}

/** RetentionRunResult */
export interface RetentionRunResult {
  /** Years */
  years: number;
  /** Cutoff */
  cutoff: string;
  /** Removed */
  removed: Record<string, number>;
}

/** RetentionUpdate */
export interface RetentionUpdate {
  /**
   * Years
   * @min 1
   * @max 50
   */
  years: number;
}

/** RoleCreate */
export interface RoleCreate {
  /**
   * Name
   * @minLength 2
   * @maxLength 60
   */
  name: string;
  /**
   * Description
   * @maxLength 200
   * @default ""
   */
  description?: string;
}

/**
 * RoleGrants
 * `{ action: terminal admin-menu node ids }`, the usednd-menu table's output (D26).
 */
export interface RoleGrants {
  /** List */
  list?: string[];
  /** View */
  view?: string[];
  /** Create */
  create?: string[];
  /** Update */
  update?: string[];
  /** Delete */
  delete?: string[];
  /** Export */
  export?: string[];
}

/** RoleRead */
export interface RoleRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Name */
  name: string;
  /** Description */
  description: string;
  /** Is System */
  is_system: boolean;
  /** User Count */
  user_count: number;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
}

/** RoleUpdate */
export interface RoleUpdate {
  /** Name */
  name?: string | null;
  /** Description */
  description?: string | null;
}

/** SalesPoint */
export interface SalesPoint {
  /**
   * Period
   * @format date
   */
  period: string;
  /** Orders */
  orders: number;
  /** Items */
  items: number;
  /** Revenue */
  revenue: number;
  /** Product Revenue */
  product_revenue: number;
  /** Discount */
  discount: number;
  /** Average Order Value */
  average_order_value: number;
}

/** SalesReport */
export interface SalesReport {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /** Granularity */
  granularity: "day" | "week" | "month";
  /** Points */
  points: SalesPoint[];
  totals: SalesPoint;
}

/** SearchLogIn */
export interface SearchLogIn {
  /**
   * Term
   * @maxLength 200
   */
  term: string;
}

/**
 * SearchTermRow
 * One normalised search term in the range (A22).
 */
export interface SearchTermRow {
  /** Term */
  term: string;
  /** Searches */
  searches: number;
  /** Last Result Count */
  last_result_count: number;
}

/** SearchTermsReport */
export interface SearchTermsReport {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /** Total Searches */
  total_searches: number;
  /** Zero Result Searches */
  zero_result_searches: number;
  /** Top */
  top: SearchTermRow[];
  /** Zero Results */
  zero_results: SearchTermRow[];
}

/** ShipBody */
export interface ShipBody {
  /**
   * Resi
   * @minLength 4
   * @maxLength 60
   * @pattern ^[A-Za-z0-9-]+$
   */
  resi: string;
  /** Courier Code */
  courier_code?: string | null;
  /**
   * Note
   * @maxLength 500
   * @default ""
   */
  note?: string;
}

/** ShippingChoice */
export interface ShippingChoice {
  /** Tier */
  tier: "sameday" | "nextday" | "regular" | "cargo";
  /**
   * Courier Code
   * @maxLength 20
   */
  courier_code: string;
  /**
   * Service Code
   * @maxLength 40
   */
  service_code: string;
}

/** ShippingOptionsRead */
export interface ShippingOptionsRead {
  /** Weight Grams */
  weight_grams: number;
  /** Tiers */
  tiers: ShippingTierOption[];
}

/** ShippingService */
export interface ShippingService {
  /** Courier Code */
  courier_code: string;
  /** Service Code */
  service_code: string;
  /** Service Name */
  service_name: string;
  /** Cost */
  cost: number;
  /** Etd */
  etd: string;
}

/** ShippingTierOption */
export interface ShippingTierOption {
  /** Tier */
  tier: "sameday" | "nextday" | "regular" | "cargo";
  /** Services */
  services: ShippingService[];
}

/** ShopCategory */
export interface ShopCategory {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Name */
  name: string;
  /** Slug */
  slug: string;
  /** Parent Id */
  parent_id: string | null;
  /** Pet Type */
  pet_type: "dog" | "cat" | "both" | null;
  /** Description */
  description: string;
  /** Seo Title */
  seo_title: string | null;
  /** Meta Description */
  meta_description: string | null;
  /** Product Count */
  product_count: number;
}

/**
 * ShopFacets
 * What the filter sidebar offers, for the current pet type.
 */
export interface ShopFacets {
  /** Categories */
  categories: ShopCategory[];
  /** Brands */
  brands: string[];
  /** Min Price */
  min_price: number | null;
  /** Max Price */
  max_price: number | null;
}

/** ShopProduct */
export interface ShopProduct {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Name */
  name: string;
  /** Slug */
  slug: string;
  /** Brand */
  brand: string | null;
  /** Category Name */
  category_name: string | null;
  /** Pet Type */
  pet_type: "dog" | "cat" | "both";
  /** Short Description */
  short_description: string;
  cover: ProductImageRead | null;
  /** Min Price */
  min_price: number;
  /** Max Price */
  max_price: number;
  /** Compare At Price */
  compare_at_price: number | null;
  /** Discount Percent */
  discount_percent: number | null;
  /** On Sale */
  on_sale: boolean;
  /** In Stock */
  in_stock: boolean;
  /** Description */
  description: string;
  /** Tags */
  tags: string[];
  /** Category Slug */
  category_slug: string | null;
  /** Seo Title */
  seo_title: string | null;
  /** Meta Description */
  meta_description: string | null;
  /** Variants */
  variants: ShopVariant[];
  /** Images */
  images: ProductImageRead[];
}

/** ShopProductCard */
export interface ShopProductCard {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Name */
  name: string;
  /** Slug */
  slug: string;
  /** Brand */
  brand: string | null;
  /** Category Name */
  category_name: string | null;
  /** Pet Type */
  pet_type: "dog" | "cat" | "both";
  /** Short Description */
  short_description: string;
  cover: ProductImageRead | null;
  /** Min Price */
  min_price: number;
  /** Max Price */
  max_price: number;
  /** Compare At Price */
  compare_at_price: number | null;
  /** Discount Percent */
  discount_percent: number | null;
  /** On Sale */
  on_sale: boolean;
  /** In Stock */
  in_stock: boolean;
}

/** ShopVariant */
export interface ShopVariant {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Sku */
  sku: string;
  /** Name */
  name: string;
  /** Price */
  price: number;
  /** Compare At Price */
  compare_at_price: number | null;
  /** Discount Percent */
  discount_percent: number | null;
  /** Weight Grams */
  weight_grams: number;
  /** Stock */
  stock: number;
  /** In Stock */
  in_stock: boolean;
  image?: ProductImageRead | null;
}

/**
 * SimulatePaymentIn
 * Local runs only (PAYMENT_GATEWAY=fake).
 */
export interface SimulatePaymentIn {
  /** Status */
  status: "settlement" | "pending" | "expire" | "deny" | "cancel";
  /**
   * Payment Type
   * @default "qris"
   */
  payment_type?:
    | "qris"
    | "gopay"
    | "shopeepay"
    | "bank_transfer"
    | "credit_card";
}

/**
 * SitemapEntry
 * One public URL for /sitemap.xml (M1), as a path on the shop's origin.
 */
export interface SitemapEntry {
  /** Path */
  path: string;
  /** Lastmod */
  lastmod: string | null;
}

/** SnapFailureRead */
export interface SnapFailureRead {
  /**
   * At
   * @format date-time
   */
  at: string;
  /** Http Status */
  http_status: number | null;
  /** Messages */
  messages: string[];
}

/** SocialLinks */
export interface SocialLinks {
  /** Instagram */
  instagram?: string | null;
  /** Tiktok */
  tiktok?: string | null;
  /** Facebook */
  facebook?: string | null;
  /** Youtube */
  youtube?: string | null;
  /** Shopee */
  shopee?: string | null;
  /** Tokopedia */
  tokopedia?: string | null;
}

/** StaffCreate */
export interface StaffCreate {
  /**
   * Email
   * @format email
   */
  email: string;
  /**
   * Name
   * @minLength 1
   * @maxLength 120
   */
  name: string;
  /**
   * Role Ids
   * @minItems 1
   */
  role_ids: string[];
}

/** StaffRead */
export interface StaffRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Email */
  email: string;
  /** Name */
  name: string | null;
  /** Staff Status */
  staff_status: string;
  /** Roles */
  roles: StaffRoleRead[];
  /** Last Login At */
  last_login_at: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
}

/** StaffRoleRead */
export interface StaffRoleRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Name */
  name: string;
}

/** StaffUpdate */
export interface StaffUpdate {
  /** Name */
  name?: string | null;
  /** Role Ids */
  role_ids?: string[] | null;
  /** Staff Status */
  staff_status?: "active" | "suspended" | null;
}

/** StatusChange */
export interface StatusChange {
  /** To */
  to: "processing" | "delivered" | "completed";
  /**
   * Note
   * @maxLength 500
   * @default ""
   */
  note?: string;
}

/** StatusHistoryRead */
export interface StatusHistoryRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** From Status */
  from_status: string | null;
  /** To Status */
  to_status: string;
  /** Source */
  source: string;
  /** User Id */
  user_id: string | null;
  /** User Email */
  user_email?: string | null;
  /** Note */
  note: string;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
}

/** StockMovementRead */
export interface StockMovementRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /** Sku */
  sku?: string | null;
  /** Delta */
  delta: number;
  /** Stock After */
  stock_after: number;
  /** Reason */
  reason:
    | "restock"
    | "adjustment"
    | "reserve"
    | "release"
    | "sale"
    | "return"
    | "cancel"
    | "marketplace_sale";
  /** Note */
  note: string;
  /** User Id */
  user_id: string | null;
  /** User Email */
  user_email?: string | null;
  /** Order Id */
  order_id: string | null;
  /** Marketplace Order Id */
  marketplace_order_id?: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
}

/** StockRow */
export interface StockRow {
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /**
   * Product Id
   * @format uuid
   */
  product_id: string;
  /** Product Name */
  product_name: string;
  /** Variant Name */
  variant_name: string;
  /** Sku */
  sku: string;
  /** Stock */
  stock: number;
  /** Reorder Point */
  reorder_point: number;
  /** Reorder Point Set */
  reorder_point_set: boolean;
  /** Lead Time Days */
  lead_time_days: number | null;
  /** Sold Shop */
  sold_shop: number;
  /** Sold Marketplaces */
  sold_marketplaces: number;
  /** Avg Daily Sales */
  avg_daily_sales: number;
  /** Stock Min Date */
  stock_min_date: string | null;
  /** Reorder Date */
  reorder_date: string | null;
  /** Reorder Due */
  reorder_due: boolean;
  /** Platforms */
  platforms: PlatformStock[];
  /** Mismatch */
  mismatch: boolean;
  /** Oversold Units */
  oversold_units: number;
}

/** StockRowUpdate */
export interface StockRowUpdate {
  /** Reorder Point */
  reorder_point?: number | null;
  /** Lead Time Days */
  lead_time_days?: number | null;
}

/**
 * StockSet
 * Quick edit: the counted stock. The difference becomes an `adjustment` movement.
 */
export interface StockSet {
  /**
   * Stock
   * @min 0
   * @max 1000000
   */
  stock: number;
  /**
   * Note
   * @maxLength 300
   * @default ""
   */
  note?: string;
  /** Low Stock Threshold */
  low_stock_threshold?: number | null;
}

/**
 * StoreSettingsData
 * A11 store settings. The store name and look live in Store branding (A17, D31).
 */
export interface StoreSettingsData {
  /**
   * Contact Email
   * @maxLength 200
   * @default ""
   */
  contact_email?: string;
  /**
   * Phone
   * @default ""
   * @pattern ^(\+62\d{8,13})?$
   */
  phone?: string;
  /**
   * Whatsapp
   * @default ""
   * @pattern ^(62\d{8,13})?$
   */
  whatsapp?: string;
  /**
   * Whatsapp Message
   * @maxLength 300
   * @default "Halo, saya mau tanya tentang pesanan saya."
   */
  whatsapp_message?: string;
  /**
   * Business Hours
   * @maxLength 120
   * @default ""
   */
  business_hours?: string;
  /** Where parcels ship from (R16). `district_id` is KiriminAja's area id (D10). */
  origin?: OriginAddress;
  social?: SocialLinks;
  /**
   * Ga4 Measurement Id
   * @default ""
   * @pattern ^(G-[A-Z0-9]{4,20})?$
   */
  ga4_measurement_id?: string;
  /**
   * Meta Pixel Id
   * @default ""
   * @pattern ^(\d{10,20})?$
   */
  meta_pixel_id?: string;
  /**
   * Google Site Verification
   * @default ""
   * @pattern ^[A-Za-z0-9_-]{0,100}$
   */
  google_site_verification?: string;
  /**
   * Cargo Min Weight Grams
   * @min 0
   * @max 1000000
   * @default 10000
   */
  cargo_min_weight_grams?: number;
  /** Home Hero Image */
  home_hero_image?: string | null;
  /**
   * Home Hero Alt
   * @maxLength 200
   * @default "Anjing dan kucing peliharaan yang sehat dan bahagia"
   */
  home_hero_alt?: string;
}

/** StoreSettingsRead */
export interface StoreSettingsRead {
  /** A11 store settings. The store name and look live in Store branding (A17, D31). */
  data: StoreSettingsData;
  home_hero_image?: MediaRead | null;
  /** Updated At */
  updated_at: string | null;
  /** Updated By Email */
  updated_by_email: string | null;
}

/** SyncPlatformResult */
export interface SyncPlatformResult {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
  /** Ok */
  ok: boolean;
  /**
   * Orders Imported
   * @default 0
   */
  orders_imported?: number;
  /**
   * Orders Updated
   * @default 0
   */
  orders_updated?: number;
  /**
   * Units Sold
   * @default 0
   */
  units_sold?: number;
  /**
   * Units Returned
   * @default 0
   */
  units_returned?: number;
  /**
   * Units Short
   * @default 0
   */
  units_short?: number;
  /**
   * Stock Pushed
   * @default 0
   */
  stock_pushed?: number;
  /** Error */
  error?: string | null;
}

/** SyncResult */
export interface SyncResult {
  /** Platforms */
  platforms: SyncPlatformResult[];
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

/** VariantCreate */
export interface VariantCreate {
  /**
   * Sku
   * @minLength 1
   * @maxLength 64
   * @pattern ^[A-Za-z0-9._-]+$
   */
  sku: string;
  /**
   * Name
   * @minLength 1
   * @maxLength 80
   * @default "Default"
   */
  name?: string;
  /**
   * Price
   * @min 0
   * @max 1000000000
   */
  price: number;
  /** Compare At Price */
  compare_at_price?: number | null;
  /** Cost Price */
  cost_price?: number | null;
  /**
   * Weight Grams
   * @exclusiveMin 0
   * @max 100000
   */
  weight_grams: number;
  /**
   * Stock
   * @min 0
   * @max 1000000
   * @default 0
   */
  stock?: number;
  /**
   * Low Stock Threshold
   * @min 0
   * @max 100000
   * @default 5
   */
  low_stock_threshold?: number;
  /**
   * Position
   * @default 0
   */
  position?: number;
  /**
   * Is Active
   * @default true
   */
  is_active?: boolean;
}

/** VariantPricing */
export interface VariantPricing {
  /**
   * Variant Id
   * @format uuid
   */
  variant_id: string;
  /**
   * Product Id
   * @format uuid
   */
  product_id: string;
  /** Product Name */
  product_name: string;
  /** Variant Name */
  variant_name: string;
  /** Sku */
  sku: string;
  /** Category Name */
  category_name: string | null;
  /** Shop Price */
  shop_price: number;
  /** Hpp */
  hpp: number | null;
  /** Target Payout */
  target_payout: number | null;
  /** Platforms */
  platforms: PlatformPrice[];
}

/** VariantRead */
export interface VariantRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /**
   * Product Id
   * @format uuid
   */
  product_id: string;
  /** Sku */
  sku: string;
  /** Name */
  name: string;
  /** Price */
  price: number;
  /** Compare At Price */
  compare_at_price: number | null;
  /** Cost Price */
  cost_price: number | null;
  /** Weight Grams */
  weight_grams: number;
  /** Stock */
  stock: number;
  /** Low Stock Threshold */
  low_stock_threshold: number;
  /**
   * Is Low Stock
   * @default false
   */
  is_low_stock?: boolean;
  /** Position */
  position: number;
  /** Is Active */
  is_active: boolean;
  /** Image Id */
  image_id?: string | null;
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/**
 * VariantUpdate
 * No `stock` here: stock changes go through Inventory (D9).
 */
export interface VariantUpdate {
  /** Sku */
  sku?: string | null;
  /** Name */
  name?: string | null;
  /** Price */
  price?: number | null;
  /** Compare At Price */
  compare_at_price?: number | null;
  /**
   * Clear Compare At Price
   * @default false
   */
  clear_compare_at_price?: boolean;
  /** Cost Price */
  cost_price?: number | null;
  /** Weight Grams */
  weight_grams?: number | null;
  /** Low Stock Threshold */
  low_stock_threshold?: number | null;
  /** Position */
  position?: number | null;
  /** Is Active */
  is_active?: boolean | null;
  /** Image Id */
  image_id?: string | null;
  /**
   * Clear Image
   * @default false
   */
  clear_image?: boolean;
}

/** VoucherCreate */
export interface VoucherCreate {
  /**
   * Name
   * @minLength 1
   * @maxLength 120
   */
  name: string;
  /**
   * Description
   * @maxLength 500
   * @default ""
   */
  description?: string;
  /** Type */
  type: "percentage" | "fixed" | "free_shipping";
  /**
   * Value
   * @min 0
   * @max 1000000000
   * @default 0
   */
  value?: number;
  /** Max Discount */
  max_discount?: number | null;
  /**
   * Min Subtotal
   * @min 0
   * @max 1000000000
   * @default 0
   */
  min_subtotal?: number;
  /** Starts At */
  starts_at?: string | null;
  /** Ends At */
  ends_at?: string | null;
  /** Usage Limit */
  usage_limit?: number | null;
  /**
   * Per Customer Limit
   * @default 1
   */
  per_customer_limit?: number | null;
  /**
   * First Order Only
   * @default false
   */
  first_order_only?: boolean;
  /**
   * Is Active
   * @default true
   */
  is_active?: boolean;
  /**
   * Show On Shop
   * @default false
   */
  show_on_shop?: boolean;
  /**
   * Product Ids
   * @maxItems 500
   */
  product_ids?: string[];
  /**
   * Category Ids
   * @maxItems 200
   */
  category_ids?: string[];
  /**
   * Code
   * @minLength 3
   * @maxLength 40
   * @pattern ^[A-Za-z0-9_-]+$
   */
  code: string;
}

/** VoucherRead */
export interface VoucherRead {
  /**
   * Id
   * @format uuid
   */
  id: string;
  /** Code */
  code: string;
  /** Name */
  name: string;
  /** Description */
  description: string;
  /** Type */
  type: "percentage" | "fixed" | "free_shipping";
  /** Value */
  value: number;
  /** Max Discount */
  max_discount: number | null;
  /** Min Subtotal */
  min_subtotal: number;
  /** Starts At */
  starts_at: string | null;
  /** Ends At */
  ends_at: string | null;
  /** Usage Limit */
  usage_limit: number | null;
  /** Per Customer Limit */
  per_customer_limit: number | null;
  /** First Order Only */
  first_order_only: boolean;
  /** Is Active */
  is_active: boolean;
  /** Show On Shop */
  show_on_shop: boolean;
  /** Used Count */
  used_count: number;
  /** Status */
  status: "active" | "scheduled" | "expired" | "used_up" | "inactive";
  /** Product Ids */
  product_ids: string[];
  /** Category Ids */
  category_ids: string[];
  /**
   * Created At
   * @format date-time
   */
  created_at: string;
  /**
   * Updated At
   * @format date-time
   */
  updated_at: string;
}

/** VoucherSetActive */
export interface VoucherSetActive {
  /** Is Active */
  is_active: boolean;
}

/** VoucherStats */
export interface VoucherStats {
  /**
   * Voucher Id
   * @format uuid
   */
  voucher_id: string;
  /** Uses */
  uses: number;
  /** Unique Customers */
  unique_customers: number;
  /** Total Discount */
  total_discount: number;
  /** Revoked */
  revoked: number;
  /** First Used At */
  first_used_at: string | null;
  /** Last Used At */
  last_used_at: string | null;
}

/**
 * VoucherUpdate
 * Full replace of the rules (the form sends them all). A used code can't change.
 */
export interface VoucherUpdate {
  /**
   * Name
   * @minLength 1
   * @maxLength 120
   */
  name: string;
  /**
   * Description
   * @maxLength 500
   * @default ""
   */
  description?: string;
  /** Type */
  type: "percentage" | "fixed" | "free_shipping";
  /**
   * Value
   * @min 0
   * @max 1000000000
   * @default 0
   */
  value?: number;
  /** Max Discount */
  max_discount?: number | null;
  /**
   * Min Subtotal
   * @min 0
   * @max 1000000000
   * @default 0
   */
  min_subtotal?: number;
  /** Starts At */
  starts_at?: string | null;
  /** Ends At */
  ends_at?: string | null;
  /** Usage Limit */
  usage_limit?: number | null;
  /**
   * Per Customer Limit
   * @default 1
   */
  per_customer_limit?: number | null;
  /**
   * First Order Only
   * @default false
   */
  first_order_only?: boolean;
  /**
   * Is Active
   * @default true
   */
  is_active?: boolean;
  /**
   * Show On Shop
   * @default false
   */
  show_on_shop?: boolean;
  /**
   * Product Ids
   * @maxItems 500
   */
  product_ids?: string[];
  /**
   * Category Ids
   * @maxItems 200
   */
  category_ids?: string[];
  /**
   * Code
   * @minLength 3
   * @maxLength 40
   * @pattern ^[A-Za-z0-9_-]+$
   */
  code: string;
}

/** WebhookAck */
export interface WebhookAck {
  /**
   * Status
   * @default true
   */
  status?: boolean;
}

/** WishlistMerge */
export interface WishlistMerge {
  /**
   * Product Ids
   * @maxItems 200
   */
  product_ids: string[];
}

/** WishlistRead */
export interface WishlistRead {
  /** Product Ids */
  product_ids: string[];
}

export interface MenusGetParams {
  /** Menu Key */
  menuKey: "header" | "footer";
}

export interface ContentListPostsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Tag */
  tag?: string | null;
  /** Category */
  category?: string | null;
}

export interface ContentGetPostParams {
  /** Slug */
  slug: string;
}

export interface ContentGetPageParams {
  /** Slug */
  slug: string;
}

export interface CatalogListProductsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Category */
  category?: string | null;
  /** Pet Type */
  pet_type?: "dog" | "cat" | null;
  /** Brand */
  brand?: string | null;
  /** Min Price */
  min_price?: number | null;
  /** Max Price */
  max_price?: number | null;
  /**
   * In Stock
   * @default false
   */
  in_stock?: boolean;
  /**
   * On Sale
   * @default false
   */
  on_sale?: boolean;
  /**
   * Sort
   * @default "newest"
   */
  sort?: "newest" | "price_asc" | "price_desc" | "best_selling";
}

export interface CatalogGetProductParams {
  /** Slug */
  slug: string;
}

export interface CatalogListRelatedParams {
  /** Slug */
  slug: string;
}

export interface CatalogGetFacetsParams {
  /** Pet Type */
  pet_type?: string | null;
}

export interface ShippingCitiesParams {
  /**
   * Province Id
   * @pattern ^\d{1,20}$
   */
  provinceId: string;
}

export interface ShippingDistrictsParams {
  /**
   * City Id
   * @pattern ^\d{1,20}$
   */
  cityId: string;
}

export interface CartSetQuantityParams {
  /**
   * Variant Id
   * @format uuid
   */
  variantId: string;
}

export interface CartRemoveParams {
  /**
   * Variant Id
   * @format uuid
   */
  variantId: string;
}

export interface WishlistAddItemParams {
  /**
   * Product Id
   * @format uuid
   */
  productId: string;
}

export interface WishlistRemoveItemParams {
  /**
   * Product Id
   * @format uuid
   */
  productId: string;
}

export interface AddressesUpdateParams {
  /**
   * Address Id
   * @format uuid
   */
  addressId: string;
}

export interface AddressesDeleteParams {
  /**
   * Address Id
   * @format uuid
   */
  addressId: string;
}

export interface CheckoutShippingOptionsParams {
  /**
   * District Id
   * @pattern ^\d{1,20}$
   */
  district_id: string;
}

export interface CheckoutListOrdersParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 50
   * @default 10
   */
  page_size?: number;
  /**
   * Group
   * @default "all"
   */
  group?: "all" | "unpaid" | "processing" | "shipped" | "done" | "cancelled";
}

export interface CheckoutGetOrderParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface CheckoutPaymentParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface PaymentsSimulatePaymentParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface PushDeleteDeviceParams {
  /**
   * Device Id
   * @format uuid
   */
  deviceId: string;
}

export interface AdminExportsProductsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Category Id */
  category_id?: string | null;
  /** Pet Type */
  pet_type?: "dog" | "cat" | "both" | null;
  /** Brand */
  brand?: string | null;
  /** Is Active */
  is_active?: boolean | null;
  /** Low Stock */
  low_stock?: boolean | null;
  /**
   * Sort
   * @default "newest"
   */
  sort?:
    | "newest"
    | "oldest"
    | "name"
    | "price_asc"
    | "price_desc"
    | "stock_asc";
}

export interface AdminExportsProductPricesParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Category Id */
  category_id?: string | null;
  /** Pet Type */
  pet_type?: "dog" | "cat" | "both" | null;
  /** Brand */
  brand?: string | null;
  /** Is Active */
  is_active?: boolean | null;
  /** Low Stock */
  low_stock?: boolean | null;
  /**
   * Sort
   * @default "newest"
   */
  sort?:
    | "newest"
    | "oldest"
    | "name"
    | "price_asc"
    | "price_desc"
    | "stock_asc";
}

export interface AdminExportsInventoryParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Low Stock */
  low_stock?: boolean | null;
  /** Product Id */
  product_id?: string | null;
}

export interface AdminExportsOrdersParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Status */
  status?:
    | "pending_payment"
    | "paid"
    | "processing"
    | "shipped"
    | "delivered"
    | "completed"
    | "cancelled"
    | "expired"
    | "refunded"
    | null;
  /** Payment Method */
  payment_method?: string | null;
  /** Shipping Tier */
  shipping_tier?: "sameday" | "nextday" | "regular" | "cargo" | null;
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
  /**
   * Sort
   * @default "newest"
   */
  sort?: "newest" | "oldest" | "total_desc" | "total_asc";
}

export interface AdminExportsPaymentsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Status */
  status?: string | null;
  /** Method */
  method?: string | null;
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminExportsCustomersParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /**
   * Sort
   * @default "newest"
   */
  sort?: "newest" | "spend_desc" | "last_order_desc" | "orders_desc" | "email";
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminExportsSalesParams {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /**
   * Granularity
   * @default "day"
   */
  granularity?: "day" | "week" | "month";
}

export interface AdminExportsBestSellersParams {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /**
   * By
   * @default "quantity"
   */
  by?: "quantity" | "revenue";
  /**
   * Level
   * @default "product"
   */
  level?: "product" | "variant";
  /**
   * Limit
   * @min 1
   * @max 200
   * @default 20
   */
  limit?: number;
}

export interface AdminExportsActivityParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** User Id */
  user_id?: string | null;
  /** Action */
  action?: string | null;
  /** Menu Key */
  menu_key?: string | null;
  /** Entity */
  entity?: string | null;
  /** Entity Id */
  entity_id?: string | null;
  /** Granted */
  granted?: boolean | null;
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminExportsMarketplacePricingParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Platform */
  platform?:
    | "tiktok_shop"
    | "shopee"
    | "tokopedia"
    | "blibli"
    | "lazada"
    | null;
  /**
   * Profit Mode
   * @default "percent"
   */
  profit_mode?: "amount" | "percent";
  /**
   * Profit Value
   * @min 0
   * @max 1000000000
   * @default 2000
   */
  profit_value?: number;
  /**
   * Seller Voucher
   * @min 0
   * @max 1000000000
   * @default 0
   */
  seller_voucher?: number;
  /**
   * Own Costs
   * @min 0
   * @max 1000000000
   * @default 0
   */
  own_costs?: number;
  /**
   * Adjustment
   * @min -1000000000
   * @max 1000000000
   * @default 0
   */
  adjustment?: number;
  /** As Of */
  as_of?: string | null;
}

export interface AdminBrandingRestoreParams {
  /**
   * Version Id
   * @format uuid
   */
  versionId: string;
}

export interface AdminMenusGetParams {
  /** Menu Key */
  menuKey: "header" | "footer" | "admin";
}

export interface AdminMenusUpdateParams {
  /** Menu Key */
  menuKey: "header" | "footer" | "admin";
}

export interface AdminRolesGetParams {
  /**
   * Role Id
   * @format uuid
   */
  roleId: string;
}

export interface AdminRolesUpdateParams {
  /**
   * Role Id
   * @format uuid
   */
  roleId: string;
}

export interface AdminRolesDeleteParams {
  /**
   * Role Id
   * @format uuid
   */
  roleId: string;
}

export interface AdminRolesGetGrantsParams {
  /**
   * Role Id
   * @format uuid
   */
  roleId: string;
}

export interface AdminRolesSetGrantsParams {
  /**
   * Role Id
   * @format uuid
   */
  roleId: string;
}

export interface AdminUsersGetParams {
  /**
   * User Id
   * @format uuid
   */
  userId: string;
}

export interface AdminUsersUpdateParams {
  /**
   * User Id
   * @format uuid
   */
  userId: string;
}

export interface AdminUsersDeleteParams {
  /**
   * User Id
   * @format uuid
   */
  userId: string;
}

export interface AdminActivityListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** User Id */
  user_id?: string | null;
  /** Action */
  action?: string | null;
  /** Menu Key */
  menu_key?: string | null;
  /** Entity */
  entity?: string | null;
  /** Entity Id */
  entity_id?: string | null;
  /** Granted */
  granted?: boolean | null;
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminActivityGetParams {
  /**
   * Activity Id
   * @format uuid
   */
  activityId: string;
}

export interface AdminCategoriesGetParams {
  /**
   * Category Id
   * @format uuid
   */
  categoryId: string;
}

export interface AdminCategoriesUpdateParams {
  /**
   * Category Id
   * @format uuid
   */
  categoryId: string;
}

export interface AdminCategoriesDeleteParams {
  /**
   * Category Id
   * @format uuid
   */
  categoryId: string;
}

export interface AdminProductsListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Category Id */
  category_id?: string | null;
  /** Pet Type */
  pet_type?: "dog" | "cat" | "both" | null;
  /** Brand */
  brand?: string | null;
  /** Is Active */
  is_active?: boolean | null;
  /** Low Stock */
  low_stock?: boolean | null;
  /**
   * Sort
   * @default "newest"
   */
  sort?:
    | "newest"
    | "oldest"
    | "name"
    | "price_asc"
    | "price_desc"
    | "stock_asc";
}

export interface AdminProductsGetParams {
  /**
   * Product Id
   * @format uuid
   */
  productId: string;
}

export interface AdminProductsUpdateParams {
  /**
   * Product Id
   * @format uuid
   */
  productId: string;
}

export interface AdminProductsDeleteParams {
  /**
   * Product Id
   * @format uuid
   */
  productId: string;
}

export interface AdminProductsSetImagesParams {
  /**
   * Product Id
   * @format uuid
   */
  productId: string;
}

export interface AdminProductsDuplicateParams {
  /**
   * Product Id
   * @format uuid
   */
  productId: string;
}

export interface AdminProductsCreateVariantParams {
  /**
   * Product Id
   * @format uuid
   */
  productId: string;
}

export interface AdminProductsUpdateVariantParams {
  /**
   * Variant Id
   * @format uuid
   */
  variantId: string;
}

export interface AdminProductsDeleteVariantParams {
  /**
   * Variant Id
   * @format uuid
   */
  variantId: string;
}

export interface AdminInventoryListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Low Stock */
  low_stock?: boolean | null;
  /** Product Id */
  product_id?: string | null;
}

export interface AdminInventoryUpdateParams {
  /**
   * Variant Id
   * @format uuid
   */
  variantId: string;
}

export interface AdminInventoryRestockParams {
  /**
   * Variant Id
   * @format uuid
   */
  variantId: string;
}

export interface AdminInventoryListMovementsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Variant Id */
  variant_id?: string | null;
  /** Reason */
  reason?:
    | "restock"
    | "adjustment"
    | "reserve"
    | "release"
    | "sale"
    | "return"
    | "cancel"
    | "marketplace_sale"
    | null;
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminVouchersListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Status */
  status?: "active" | "scheduled" | "expired" | "used_up" | "inactive" | null;
}

export interface AdminVouchersGetParams {
  /**
   * Voucher Id
   * @format uuid
   */
  voucherId: string;
}

export interface AdminVouchersUpdateParams {
  /**
   * Voucher Id
   * @format uuid
   */
  voucherId: string;
}

export interface AdminVouchersDeleteParams {
  /**
   * Voucher Id
   * @format uuid
   */
  voucherId: string;
}

export interface AdminVouchersSetActiveParams {
  /**
   * Voucher Id
   * @format uuid
   */
  voucherId: string;
}

export interface AdminVouchersGetStatsParams {
  /**
   * Voucher Id
   * @format uuid
   */
  voucherId: string;
}

export interface AdminOrdersListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Status */
  status?:
    | "pending_payment"
    | "paid"
    | "processing"
    | "shipped"
    | "delivered"
    | "completed"
    | "cancelled"
    | "expired"
    | "refunded"
    | null;
  /** Payment Method */
  payment_method?: string | null;
  /** Shipping Tier */
  shipping_tier?: "sameday" | "nextday" | "regular" | "cargo" | null;
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
  /**
   * Sort
   * @default "newest"
   */
  sort?: "newest" | "oldest" | "total_desc" | "total_asc";
}

export interface AdminOrdersGetParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface AdminOrdersSetStatusParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface AdminOrdersShipParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface AdminOrdersUpdateResiParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface AdminOrdersCancelParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface AdminOrdersRefundParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface AdminOrdersSetAdminNoteParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface AdminOrdersPackingSlipParams {
  /**
   * Order Id
   * @format uuid
   */
  orderId: string;
}

export interface AdminPaymentsListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Status */
  status?: string | null;
  /** Method */
  method?: string | null;
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminPaymentsListNotificationsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Result */
  result?: string | null;
  /** Signature Valid */
  signature_valid?: boolean | null;
}

export interface AdminPaymentsGetParams {
  /**
   * Payment Id
   * @format uuid
   */
  paymentId: string;
}

export interface AdminCustomersListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /**
   * Sort
   * @default "newest"
   */
  sort?: "newest" | "spend_desc" | "last_order_desc" | "orders_desc" | "email";
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminCustomersGetParams {
  /**
   * User Id
   * @format uuid
   */
  userId: string;
}

export interface AdminReportsSalesParams {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /**
   * Granularity
   * @default "day"
   */
  granularity?: "day" | "week" | "month";
}

export interface AdminReportsBestSellersParams {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /**
   * By
   * @default "quantity"
   */
  by?: "quantity" | "revenue";
  /**
   * Level
   * @default "product"
   */
  level?: "product" | "variant";
  /**
   * Limit
   * @min 1
   * @max 200
   * @default 20
   */
  limit?: number;
}

export interface AdminReportsAttributionParams {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
}

export interface AdminReportsSearchTermsParams {
  /**
   * Date From
   * @format date
   */
  date_from: string;
  /**
   * Date To
   * @format date
   */
  date_to: string;
  /**
   * Limit
   * @min 1
   * @max 200
   * @default 50
   */
  limit?: number;
}

export interface AdminMarketplacePricingListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Platform */
  platform?:
    | "tiktok_shop"
    | "shopee"
    | "tokopedia"
    | "blibli"
    | "lazada"
    | null;
  /**
   * Profit Mode
   * @default "percent"
   */
  profit_mode?: "amount" | "percent";
  /**
   * Profit Value
   * @min 0
   * @max 1000000000
   * @default 2000
   */
  profit_value?: number;
  /**
   * Seller Voucher
   * @min 0
   * @max 1000000000
   * @default 0
   */
  seller_voucher?: number;
  /**
   * Own Costs
   * @min 0
   * @max 1000000000
   * @default 0
   */
  own_costs?: number;
  /**
   * Adjustment
   * @min -1000000000
   * @max 1000000000
   * @default 0
   */
  adjustment?: number;
  /** As Of */
  as_of?: string | null;
}

export interface AdminMarketplacePricingSetListedPriceParams {
  /**
   * Variant Id
   * @format uuid
   */
  variantId: string;
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
}

export interface AdminMarketplacePricingListFeeSetsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Platform */
  platform?:
    | "tiktok_shop"
    | "shopee"
    | "tokopedia"
    | "blibli"
    | "lazada"
    | null;
}

export interface AdminMarketplacePricingGetFeeSetParams {
  /**
   * Fee Set Id
   * @format uuid
   */
  feeSetId: string;
}

export interface AdminMarketplacePricingUpdateFeeSetParams {
  /**
   * Fee Set Id
   * @format uuid
   */
  feeSetId: string;
}

export interface AdminMarketplacePricingDeleteFeeSetParams {
  /**
   * Fee Set Id
   * @format uuid
   */
  feeSetId: string;
}

export interface AdminMarketplaceConnectParams {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
}

export interface AdminMarketplaceConnectCredentialsParams {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
}

export interface AdminMarketplaceDisconnectParams {
  /** Platform */
  platform: "tiktok_shop" | "shopee" | "tokopedia" | "blibli" | "lazada";
}

export interface AdminMarketplaceListListingsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Platform */
  platform?:
    | "tiktok_shop"
    | "shopee"
    | "tokopedia"
    | "blibli"
    | "lazada"
    | null;
  /** Mapped */
  mapped?: boolean | null;
  /** Q */
  q?: string | null;
}

export interface AdminMarketplaceListStockParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Mismatch */
  mismatch?: boolean | null;
  /** Reorder Due */
  reorder_due?: boolean | null;
}

export interface AdminMarketplaceUpdateStockRowParams {
  /**
   * Variant Id
   * @format uuid
   */
  variantId: string;
}

export interface AdminMarketplaceDailySalesParams {
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminMarketplaceListOrdersParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Platform */
  platform?:
    | "tiktok_shop"
    | "shopee"
    | "tokopedia"
    | "blibli"
    | "lazada"
    | null;
  /** Status */
  status?:
    | "unpaid"
    | "paid"
    | "shipped"
    | "completed"
    | "cancelled"
    | "returned"
    | null;
  /** Date From */
  date_from?: string | null;
  /** Date To */
  date_to?: string | null;
}

export interface AdminMediaListParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Purpose */
  purpose?: "product" | "banner" | "blog" | "page" | "brand" | "hero" | null;
}

export interface AdminMediaUpdateParams {
  /**
   * Media Id
   * @format uuid
   */
  mediaId: string;
}

export interface AdminMediaDeleteParams {
  /**
   * Media Id
   * @format uuid
   */
  mediaId: string;
}

export interface AdminPushBroadcastsCancelParams {
  /**
   * Broadcast Id
   * @format uuid
   */
  broadcastId: string;
}

export interface AdminContentUpdateBannerParams {
  /**
   * Banner Id
   * @format uuid
   */
  bannerId: string;
}

export interface AdminContentDeleteBannerParams {
  /**
   * Banner Id
   * @format uuid
   */
  bannerId: string;
}

export interface AdminContentListPostsParams {
  /**
   * Page
   * @min 1
   * @default 1
   */
  page?: number;
  /**
   * Page Size
   * @min 1
   * @max 100
   * @default 20
   */
  page_size?: number;
  /** Q */
  q?: string | null;
  /** Status */
  status?: "draft" | "published" | null;
  /** Tag */
  tag?: string | null;
}

export interface AdminContentGetPostParams {
  /**
   * Post Id
   * @format uuid
   */
  postId: string;
}

export interface AdminContentUpdatePostParams {
  /**
   * Post Id
   * @format uuid
   */
  postId: string;
}

export interface AdminContentDeletePostParams {
  /**
   * Post Id
   * @format uuid
   */
  postId: string;
}

export interface AdminContentUpdateFaqParams {
  /**
   * Faq Id
   * @format uuid
   */
  faqId: string;
}

export interface AdminContentDeleteFaqParams {
  /**
   * Faq Id
   * @format uuid
   */
  faqId: string;
}

export interface AdminContentUpdatePageParams {
  /**
   * Page Id
   * @format uuid
   */
  pageId: string;
}

export interface AdminContentDeletePageParams {
  /**
   * Page Id
   * @format uuid
   */
  pageId: string;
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
     * @summary Log out this device (revokes its refresh token family, removes its push row)
     * @request POST:/api/v1/auth/logout
     */
    authLogout: (data: LogoutIn | null, params: RequestParams = {}) =>
      this.request<void, HTTPValidationError>({
        path: `/api/v1/auth/logout`,
        method: "POST",
        body: data,
        type: ContentType.Json,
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
  menus = {
    /**
     * No description
     *
     * @tags menus
     * @name MenusGet
     * @summary Header or footer menu for the storefront
     * @request GET:/api/v1/menus/{menu_key}
     */
    menusGet: ({ menuKey }: MenusGetParams, params: RequestParams = {}) =>
      this.request<MenuRead, HTTPValidationError>({
        path: `/api/v1/menus/${menuKey}`,
        method: "GET",
        format: "json",
        ...params,
      }),
  };
  content = {
    /**
     * No description
     *
     * @tags content
     * @name ContentListBanners
     * @summary Live banners
     * @request GET:/api/v1/content/banners
     */
    contentListBanners: (params: RequestParams = {}) =>
      this.request<BannerRead[], any>({
        path: `/api/v1/content/banners`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentGetHome
     * @summary Beranda content: the hero photo
     * @request GET:/api/v1/content/home
     */
    contentGetHome: (params: RequestParams = {}) =>
      this.request<HomeContent, any>({
        path: `/api/v1/content/home`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentListPosts
     * @summary Published posts
     * @request GET:/api/v1/content/blog
     */
    contentListPosts: (
      query: ContentListPostsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageBlogPostRead, HTTPValidationError>({
        path: `/api/v1/content/blog`,
        method: "GET",
        query: query,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentGetBlogFacets
     * @summary Blog categories and tags with counts
     * @request GET:/api/v1/content/blog/facets
     */
    contentGetBlogFacets: (params: RequestParams = {}) =>
      this.request<BlogFacets, any>({
        path: `/api/v1/content/blog/facets`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentGetPost
     * @summary One published post
     * @request GET:/api/v1/content/blog/{slug}
     */
    contentGetPost: (
      { slug }: ContentGetPostParams,
      params: RequestParams = {},
    ) =>
      this.request<BlogPostRead, HTTPValidationError>({
        path: `/api/v1/content/blog/${slug}`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentListFaqs
     * @summary Active FAQ
     * @request GET:/api/v1/content/faq
     */
    contentListFaqs: (params: RequestParams = {}) =>
      this.request<FaqRead[], any>({
        path: `/api/v1/content/faq`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentGetPage
     * @summary A published page
     * @request GET:/api/v1/content/pages/{slug}
     */
    contentGetPage: (
      { slug }: ContentGetPageParams,
      params: RequestParams = {},
    ) =>
      this.request<PageRead, HTTPValidationError>({
        path: `/api/v1/content/pages/${slug}`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentGetSettings
     * @summary Public store settings
     * @request GET:/api/v1/content/settings
     */
    contentGetSettings: (params: RequestParams = {}) =>
      this.request<PublicStoreSettings, any>({
        path: `/api/v1/content/settings`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentSitemap
     * @summary Public URLs for /sitemap.xml (M1)
     * @request GET:/api/v1/content/sitemap
     */
    contentSitemap: (params: RequestParams = {}) =>
      this.request<SitemapEntry[], any>({
        path: `/api/v1/content/sitemap`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags content
     * @name ContentSendContact
     * @summary Send a message from the contact form (P12)
     * @request POST:/api/v1/content/contact
     */
    contentSendContact: (data: ContactIn, params: RequestParams = {}) =>
      this.request<any, HTTPValidationError>({
        path: `/api/v1/content/contact`,
        method: "POST",
        body: data,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  catalog = {
    /**
     * No description
     *
     * @tags catalog
     * @name CatalogListProducts
     * @summary Browse and search products
     * @request GET:/api/v1/catalog/products
     */
    catalogListProducts: (
      query: CatalogListProductsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageShopProductCard, HTTPValidationError>({
        path: `/api/v1/catalog/products`,
        method: "GET",
        query: query,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags catalog
     * @name CatalogLogSearch
     * @summary Log a submitted storefront search (term and result count only, R26)
     * @request POST:/api/v1/catalog/search-log
     */
    catalogLogSearch: (data: SearchLogIn, params: RequestParams = {}) =>
      this.request<void, HTTPValidationError>({
        path: `/api/v1/catalog/search-log`,
        method: "POST",
        body: data,
        type: ContentType.Json,
        ...params,
      }),

    /**
     * No description
     *
     * @tags catalog
     * @name CatalogListProductsByIds
     * @summary Cards for a list of product ids (wishlist page)
     * @request POST:/api/v1/catalog/products/by-ids
     */
    catalogListProductsByIds: (data: ProductIds, params: RequestParams = {}) =>
      this.request<ShopProductCard[], HTTPValidationError>({
        path: `/api/v1/catalog/products/by-ids`,
        method: "POST",
        body: data,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags catalog
     * @name CatalogGetProduct
     * @summary One product with its variants
     * @request GET:/api/v1/catalog/products/{slug}
     */
    catalogGetProduct: (
      { slug }: CatalogGetProductParams,
      params: RequestParams = {},
    ) =>
      this.request<ShopProduct, HTTPValidationError>({
        path: `/api/v1/catalog/products/${slug}`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags catalog
     * @name CatalogListRelated
     * @summary Related products
     * @request GET:/api/v1/catalog/products/{slug}/related
     */
    catalogListRelated: (
      { slug }: CatalogListRelatedParams,
      params: RequestParams = {},
    ) =>
      this.request<ShopProductCard[], HTTPValidationError>({
        path: `/api/v1/catalog/products/${slug}/related`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags catalog
     * @name CatalogListCategories
     * @summary Active categories with product counts
     * @request GET:/api/v1/catalog/categories
     */
    catalogListCategories: (params: RequestParams = {}) =>
      this.request<ShopCategory[], any>({
        path: `/api/v1/catalog/categories`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags catalog
     * @name CatalogGetFacets
     * @summary Filter options for the shop sidebar
     * @request GET:/api/v1/catalog/facets
     */
    catalogGetFacets: (
      query: CatalogGetFacetsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<ShopFacets, HTTPValidationError>({
        path: `/api/v1/catalog/facets`,
        method: "GET",
        query: query,
        format: "json",
        ...params,
      }),
  };
  shipping = {
    /**
     * No description
     *
     * @tags shipping
     * @name ShippingProvinces
     * @summary Provinces (KiriminAja coverage)
     * @request GET:/api/v1/shipping/areas/provinces
     */
    shippingProvinces: (params: RequestParams = {}) =>
      this.request<AreaRead[], ErrorResponse>({
        path: `/api/v1/shipping/areas/provinces`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags shipping
     * @name ShippingCities
     * @summary Cities and regencies in a province
     * @request GET:/api/v1/shipping/areas/provinces/{province_id}/cities
     */
    shippingCities: (
      { provinceId }: ShippingCitiesParams,
      params: RequestParams = {},
    ) =>
      this.request<AreaRead[], HTTPValidationError | ErrorResponse>({
        path: `/api/v1/shipping/areas/provinces/${provinceId}/cities`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags shipping
     * @name ShippingDistricts
     * @summary Districts (kecamatan) in a city
     * @request GET:/api/v1/shipping/areas/cities/{city_id}/districts
     */
    shippingDistricts: (
      { cityId }: ShippingDistrictsParams,
      params: RequestParams = {},
    ) =>
      this.request<AreaRead[], HTTPValidationError | ErrorResponse>({
        path: `/api/v1/shipping/areas/cities/${cityId}/districts`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags shipping
     * @name ShippingKiriminajaWebhookCheck
     * @summary Reachability check for the KiriminAja callback URL
     * @request GET:/api/v1/shipping/kiriminaja/webhook
     */
    shippingKiriminajaWebhookCheck: (params: RequestParams = {}) =>
      this.request<WebhookAck, any>({
        path: `/api/v1/shipping/kiriminaja/webhook`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags shipping
     * @name ShippingKiriminajaWebhook
     * @summary KiriminAja shipment event (logged; applied to orders in M4)
     * @request POST:/api/v1/shipping/kiriminaja/webhook
     */
    shippingKiriminajaWebhook: (
      data: KiriminAjaEvent,
      params: RequestParams = {},
    ) =>
      this.request<WebhookAck, HTTPValidationError>({
        path: `/api/v1/shipping/kiriminaja/webhook`,
        method: "POST",
        body: data,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  cart = {
    /**
     * No description
     *
     * @tags cart
     * @name CartPreview
     * @summary Fresh names, prices and stock for a guest cart (nothing is stored)
     * @request POST:/api/v1/cart/preview
     */
    cartPreview: (data: CartItemsIn, params: RequestParams = {}) =>
      this.request<CartRead, HTTPValidationError>({
        path: `/api/v1/cart/preview`,
        method: "POST",
        body: data,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags cart
     * @name CartGet
     * @summary My cart
     * @request GET:/api/v1/cart
     * @secure
     */
    cartGet: (params: RequestParams = {}) =>
      this.request<CartRead, ErrorResponse>({
        path: `/api/v1/cart`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags cart
     * @name CartAdd
     * @summary Add to my cart (adds to an existing line, capped at stock)
     * @request POST:/api/v1/cart/items
     * @secure
     */
    cartAdd: (data: CartItemIn, params: RequestParams = {}) =>
      this.request<CartRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/cart/items`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags cart
     * @name CartSetQuantity
     * @summary Set a line's quantity (0 removes it)
     * @request PUT:/api/v1/cart/items/{variant_id}
     * @secure
     */
    cartSetQuantity: (
      { variantId }: CartSetQuantityParams,
      data: QuantityIn,
      params: RequestParams = {},
    ) =>
      this.request<CartRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/cart/items/${variantId}`,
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
     * @tags cart
     * @name CartRemove
     * @summary Remove a line
     * @request DELETE:/api/v1/cart/items/{variant_id}
     * @secure
     */
    cartRemove: ({ variantId }: CartRemoveParams, params: RequestParams = {}) =>
      this.request<CartRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/cart/items/${variantId}`,
        method: "DELETE",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags cart
     * @name CartMerge
     * @summary Merge the guest cart after login (D7): quantities add up, capped at stock
     * @request POST:/api/v1/cart/merge
     * @secure
     */
    cartMerge: (data: CartItemsIn, params: RequestParams = {}) =>
      this.request<MergeRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/cart/merge`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  account = {
    /**
     * No description
     *
     * @tags account
     * @name AccountUpdateProfile
     * @summary Edit my name and phone
     * @request PATCH:/api/v1/account/profile
     * @secure
     */
    accountUpdateProfile: (data: ProfileIn, params: RequestParams = {}) =>
      this.request<MeRead, ErrorResponse>({
        path: `/api/v1/account/profile`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags account
     * @name AccountRequestEmailChange
     * @summary Email a code to a new address (same answer if it's already in use)
     * @request POST:/api/v1/account/email
     * @secure
     */
    accountRequestEmailChange: (
      data: EmailChangeRequest,
      params: RequestParams = {},
    ) =>
      this.request<LoginCodeSent, ErrorResponse>({
        path: `/api/v1/account/email`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags account
     * @name AccountVerifyEmailChange
     * @summary Enter the code; the email switches and this device stays logged in
     * @request POST:/api/v1/account/email/verify
     * @secure
     */
    accountVerifyEmailChange: (
      data: EmailChangeVerify,
      params: RequestParams = {},
    ) =>
      this.request<MeRead, ErrorResponse>({
        path: `/api/v1/account/email/verify`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  wishlist = {
    /**
     * No description
     *
     * @tags wishlist
     * @name WishlistListWishlist
     * @summary My saved products
     * @request GET:/api/v1/wishlist
     * @secure
     */
    wishlistListWishlist: (params: RequestParams = {}) =>
      this.request<WishlistRead, ErrorResponse>({
        path: `/api/v1/wishlist`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags wishlist
     * @name WishlistAddItem
     * @summary Save a product
     * @request PUT:/api/v1/wishlist/{product_id}
     * @secure
     */
    wishlistAddItem: (
      { productId }: WishlistAddItemParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/wishlist/${productId}`,
        method: "PUT",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags wishlist
     * @name WishlistRemoveItem
     * @summary Remove a saved product
     * @request DELETE:/api/v1/wishlist/{product_id}
     * @secure
     */
    wishlistRemoveItem: (
      { productId }: WishlistRemoveItemParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/wishlist/${productId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags wishlist
     * @name WishlistMerge
     * @summary Add a guest wishlist to the account after login (R7)
     * @request POST:/api/v1/wishlist/merge
     * @secure
     */
    wishlistMerge: (data: WishlistMerge, params: RequestParams = {}) =>
      this.request<WishlistRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/wishlist/merge`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  addresses = {
    /**
     * No description
     *
     * @tags addresses
     * @name AddressesList
     * @summary My addresses
     * @request GET:/api/v1/addresses
     * @secure
     */
    addressesList: (params: RequestParams = {}) =>
      this.request<CustomerAddressRead[], ErrorResponse>({
        path: `/api/v1/addresses`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags addresses
     * @name AddressesCreate
     * @summary Save an address
     * @request POST:/api/v1/addresses
     * @secure
     */
    addressesCreate: (data: AddressIn, params: RequestParams = {}) =>
      this.request<CustomerAddressRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/addresses`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags addresses
     * @name AddressesUpdate
     * @summary Edit an address
     * @request PUT:/api/v1/addresses/{address_id}
     * @secure
     */
    addressesUpdate: (
      { addressId }: AddressesUpdateParams,
      data: AddressIn,
      params: RequestParams = {},
    ) =>
      this.request<CustomerAddressRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/addresses/${addressId}`,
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
     * @tags addresses
     * @name AddressesDelete
     * @summary Delete an address
     * @request DELETE:/api/v1/addresses/{address_id}
     * @secure
     */
    addressesDelete: (
      { addressId }: AddressesDeleteParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/addresses/${addressId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),
  };
  checkout = {
    /**
     * No description
     *
     * @tags checkout
     * @name CheckoutShippingOptions
     * @summary Shipping tiers for my cart to a district (R16)
     * @request GET:/api/v1/checkout/shipping-options
     * @secure
     */
    checkoutShippingOptions: (
      query: CheckoutShippingOptionsParams,
      params: RequestParams = {},
    ) =>
      this.request<ShippingOptionsRead, ErrorResponse>({
        path: `/api/v1/checkout/shipping-options`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags checkout
     * @name CheckoutQuote
     * @summary Subtotal, discount, shipping and total for the current choices
     * @request POST:/api/v1/checkout/quote
     * @secure
     */
    checkoutQuote: (data: QuoteIn, params: RequestParams = {}) =>
      this.request<QuoteRead, ErrorResponse>({
        path: `/api/v1/checkout/quote`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags checkout
     * @name CheckoutPlaceOrder
     * @summary Place the order (reserves stock) and open payment
     * @request POST:/api/v1/checkout
     * @secure
     */
    checkoutPlaceOrder: (data: CheckoutIn, params: RequestParams = {}) =>
      this.request<CheckoutRead, ErrorResponse>({
        path: `/api/v1/checkout`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags checkout
     * @name CheckoutListOrders
     * @summary My order history, newest first (P10)
     * @request GET:/api/v1/orders
     * @secure
     */
    checkoutListOrders: (
      query: CheckoutListOrdersParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageCustomerOrderListItem, ErrorResponse>({
        path: `/api/v1/orders`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags checkout
     * @name CheckoutGetOrder
     * @summary One of my orders, with its status from the server
     * @request GET:/api/v1/orders/{order_id}
     * @secure
     */
    checkoutGetOrder: (
      { orderId }: CheckoutGetOrderParams,
      params: RequestParams = {},
    ) =>
      this.request<CustomerOrderRead, ErrorResponse>({
        path: `/api/v1/orders/${orderId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags checkout
     * @name CheckoutPayment
     * @summary The Snap token to pay a pending order (created if missing); re-checks Midtrans
     * @request POST:/api/v1/orders/{order_id}/payment
     * @secure
     */
    checkoutPayment: (
      { orderId }: CheckoutPaymentParams,
      params: RequestParams = {},
    ) =>
      this.request<PaymentSession, ErrorResponse>({
        path: `/api/v1/orders/${orderId}/payment`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  payments = {
    /**
     * No description
     *
     * @tags payments
     * @name PaymentsMidtransNotification
     * @summary Midtrans HTTP notification (signature-checked, re-checked with the Status API)
     * @request POST:/api/v1/payments/midtrans/notification
     */
    paymentsMidtransNotification: (params: RequestParams = {}) =>
      this.request<NotificationAck, NotificationAck>({
        path: `/api/v1/payments/midtrans/notification`,
        method: "POST",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags payments
     * @name PaymentsExpireOrders
     * @summary Expire unpaid orders past their window (D9 backstop, for an outside scheduler)
     * @request POST:/api/v1/jobs/expire-orders
     */
    paymentsExpireOrders: (params: RequestParams = {}) =>
      this.request<JobResult, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/jobs/expire-orders`,
        method: "POST",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags payments
     * @name PaymentsSimulatePayment
     * @summary Local runs only: pretend Midtrans reported a payment (PAYMENT_GATEWAY=fake)
     * @request POST:/api/v1/dev/orders/{order_id}/simulate-payment
     * @secure
     */
    paymentsSimulatePayment: (
      { orderId }: PaymentsSimulatePaymentParams,
      data: SimulatePaymentIn,
      params: RequestParams = {},
    ) =>
      this.request<CustomerOrderRead, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/dev/orders/${orderId}/simulate-payment`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  jobs = {
    /**
     * No description
     *
     * @tags jobs
     * @name JobsDataRetention
     * @summary Remove business data older than the retention period (R25; run monthly)
     * @request POST:/api/v1/jobs/data-retention
     */
    jobsDataRetention: (params: RequestParams = {}) =>
      this.request<RetentionRunResult, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/jobs/data-retention`,
        method: "POST",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags jobs
     * @name JobsMarketplaceSync
     * @summary Import platform orders and push our stock balance (R24; every 15 minutes)
     * @request POST:/api/v1/jobs/marketplace-sync
     */
    jobsMarketplaceSync: (params: RequestParams = {}) =>
      this.request<SyncResult, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/jobs/marketplace-sync`,
        method: "POST",
        format: "json",
        ...params,
      }),

    /**
     * @description Expiry reminders, paid-but-not-processed orders, reorder dates, expiring platform connections and scheduled A24 broadcasts. Then it sends whatever is queued, so nothing waits for a request to come along.
     *
     * @tags jobs
     * @name JobsPushAlerts
     * @summary Push reminders, staff alerts and due broadcasts, then send (R27; every 10 minutes)
     * @request POST:/api/v1/jobs/push-alerts
     */
    jobsPushAlerts: (params: RequestParams = {}) =>
      this.request<PushAlertsResult, ErrorResponse | HTTPValidationError>({
        path: `/api/v1/jobs/push-alerts`,
        method: "POST",
        format: "json",
        ...params,
      }),
  };
  marketplace = {
    /**
     * No description
     *
     * @tags marketplace
     * @name MarketplaceCallback
     * @summary Platform authorisation callback; redirects to /admin/marketplace
     * @request GET:/api/v1/marketplace/callback
     */
    marketplaceCallback: (params: RequestParams = {}) =>
      this.request<any, void>({
        path: `/api/v1/marketplace/callback`,
        method: "GET",
        ...params,
      }),
  };
  push = {
    /**
     * No description
     *
     * @tags push
     * @name PushGetConfig
     * @summary Is push on, the VAPID public key and the customer categories
     * @request GET:/api/v1/push/config
     */
    pushGetConfig: (params: RequestParams = {}) =>
      this.request<PushConfig, any>({
        path: `/api/v1/push/config`,
        method: "GET",
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags push
     * @name PushListSubscriptions
     * @summary My devices that receive push notifications
     * @request GET:/api/v1/push/subscriptions
     * @secure
     */
    pushListSubscriptions: (params: RequestParams = {}) =>
      this.request<PushDeviceRead[], ErrorResponse>({
        path: `/api/v1/push/subscriptions`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags push
     * @name PushSaveSubscription
     * @summary Turn push on for this device, or change its categories
     * @request POST:/api/v1/push/subscriptions
     * @secure
     */
    pushSaveSubscription: (
      data: PushSubscriptionIn,
      params: RequestParams = {},
    ) =>
      this.request<PushDeviceRead, ErrorResponse>({
        path: `/api/v1/push/subscriptions`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags push
     * @name PushDeleteSubscription
     * @summary Turn push off for this device (by its endpoint)
     * @request DELETE:/api/v1/push/subscriptions
     * @secure
     */
    pushDeleteSubscription: (
      data: PushEndpointIn,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/push/subscriptions`,
        method: "DELETE",
        body: data,
        secure: true,
        type: ContentType.Json,
        ...params,
      }),

    /**
     * No description
     *
     * @tags push
     * @name PushDeleteDevice
     * @summary Remove one of my devices
     * @request DELETE:/api/v1/push/subscriptions/{device_id}
     * @secure
     */
    pushDeleteDevice: (
      { deviceId }: PushDeleteDeviceParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/push/subscriptions/${deviceId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),
  };
  adminExports = {
    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsProducts
     * @summary Products and variants (.xlsx)
     * @request GET:/api/v1/admin/products/export.xlsx
     * @secure
     */
    adminExportsProducts: (
      query: AdminExportsProductsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/products/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsProductPrices
     * @summary Variant prices (.xlsx)
     * @request GET:/api/v1/admin/products/prices/export.xlsx
     * @secure
     */
    adminExportsProductPrices: (
      query: AdminExportsProductPricesParams = {},
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/products/prices/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsInventory
     * @summary Stock per variant (.xlsx)
     * @request GET:/api/v1/admin/inventory/export.xlsx
     * @secure
     */
    adminExportsInventory: (
      query: AdminExportsInventoryParams = {},
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/inventory/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsOrders
     * @summary Orders (.xlsx)
     * @request GET:/api/v1/admin/orders/export.xlsx
     * @secure
     */
    adminExportsOrders: (
      query: AdminExportsOrdersParams = {},
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/orders/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsPayments
     * @summary Payments (.xlsx)
     * @request GET:/api/v1/admin/payments/export.xlsx
     * @secure
     */
    adminExportsPayments: (
      query: AdminExportsPaymentsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/payments/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsCustomers
     * @summary Customers (.xlsx)
     * @request GET:/api/v1/admin/customers/export.xlsx
     * @secure
     */
    adminExportsCustomers: (
      query: AdminExportsCustomersParams = {},
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/customers/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsSales
     * @summary Sales report (.xlsx)
     * @request GET:/api/v1/admin/reports/sales/export.xlsx
     * @secure
     */
    adminExportsSales: (
      query: AdminExportsSalesParams,
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/reports/sales/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsBestSellers
     * @summary Best sellers (.xlsx)
     * @request GET:/api/v1/admin/reports/best-sellers/export.xlsx
     * @secure
     */
    adminExportsBestSellers: (
      query: AdminExportsBestSellersParams,
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/reports/best-sellers/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-exports
     * @name AdminExportsActivity
     * @summary Activity log (.xlsx)
     * @request GET:/api/v1/admin/activity/export.xlsx
     * @secure
     */
    adminExportsActivity: (
      query: AdminExportsActivityParams = {},
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/activity/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
        ...params,
      }),

    /**
     * @description One row per variant and platform, so the client can filter and sum per platform.
     *
     * @tags admin-exports
     * @name AdminExportsMarketplacePricing
     * @summary Marketplace prices (.xlsx)
     * @request GET:/api/v1/admin/marketplace/pricing/export.xlsx
     * @secure
     */
    adminExportsMarketplacePricing: (
      query: AdminExportsMarketplacePricingParams = {},
      params: RequestParams = {},
    ) =>
      this.request<Blob, ErrorResponse>({
        path: `/api/v1/admin/marketplace/pricing/export.xlsx`,
        method: "GET",
        query: query,
        secure: true,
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
      this.request<BrandVersionRead, ErrorResponse>({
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
  adminMenus = {
    /**
     * No description
     *
     * @tags admin-menus
     * @name AdminMenusSidebar
     * @summary The admin menu, filtered to what the current staff member can List
     * @request GET:/api/v1/admin/menus/sidebar
     * @secure
     */
    adminMenusSidebar: (params: RequestParams = {}) =>
      this.request<MenuRead, ErrorResponse>({
        path: `/api/v1/admin/menus/sidebar`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-menus
     * @name AdminMenusGet
     * @summary A menu tree for the Menu Builder
     * @request GET:/api/v1/admin/menus/{menu_key}
     * @secure
     */
    adminMenusGet: (
      { menuKey }: AdminMenusGetParams,
      params: RequestParams = {},
    ) =>
      this.request<MenuRead, ErrorResponse>({
        path: `/api/v1/admin/menus/${menuKey}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-menus
     * @name AdminMenusUpdate
     * @summary Replace a menu tree (usednd-menu onChange)
     * @request PUT:/api/v1/admin/menus/{menu_key}
     * @secure
     */
    adminMenusUpdate: (
      { menuKey }: AdminMenusUpdateParams,
      data: MenuUpdate,
      params: RequestParams = {},
    ) =>
      this.request<MenuRead, ErrorResponse>({
        path: `/api/v1/admin/menus/${menuKey}`,
        method: "PUT",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  adminRoles = {
    /**
     * No description
     *
     * @tags admin-roles
     * @name AdminRolesListPermissions
     * @summary The six actions (read-only, seeded)
     * @request GET:/api/v1/admin/permissions
     * @secure
     */
    adminRolesListPermissions: (params: RequestParams = {}) =>
      this.request<PermissionRead[], ErrorResponse>({
        path: `/api/v1/admin/permissions`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-roles
     * @name AdminRolesList
     * @summary All roles
     * @request GET:/api/v1/admin/roles
     * @secure
     */
    adminRolesList: (params: RequestParams = {}) =>
      this.request<RoleRead[], ErrorResponse>({
        path: `/api/v1/admin/roles`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-roles
     * @name AdminRolesCreate
     * @summary Create a role
     * @request POST:/api/v1/admin/roles
     * @secure
     */
    adminRolesCreate: (data: RoleCreate, params: RequestParams = {}) =>
      this.request<RoleRead, ErrorResponse>({
        path: `/api/v1/admin/roles`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-roles
     * @name AdminRolesGet
     * @summary One role
     * @request GET:/api/v1/admin/roles/{role_id}
     * @secure
     */
    adminRolesGet: (
      { roleId }: AdminRolesGetParams,
      params: RequestParams = {},
    ) =>
      this.request<RoleRead, ErrorResponse>({
        path: `/api/v1/admin/roles/${roleId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-roles
     * @name AdminRolesUpdate
     * @summary Rename a role
     * @request PATCH:/api/v1/admin/roles/{role_id}
     * @secure
     */
    adminRolesUpdate: (
      { roleId }: AdminRolesUpdateParams,
      data: RoleUpdate,
      params: RequestParams = {},
    ) =>
      this.request<RoleRead, ErrorResponse>({
        path: `/api/v1/admin/roles/${roleId}`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-roles
     * @name AdminRolesDelete
     * @summary Delete an unused role
     * @request DELETE:/api/v1/admin/roles/{role_id}
     * @secure
     */
    adminRolesDelete: (
      { roleId }: AdminRolesDeleteParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/roles/${roleId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-roles
     * @name AdminRolesGetGrants
     * @summary A role's grants: { action: admin node ids }
     * @request GET:/api/v1/admin/roles/{role_id}/permissions
     * @secure
     */
    adminRolesGetGrants: (
      { roleId }: AdminRolesGetGrantsParams,
      params: RequestParams = {},
    ) =>
      this.request<RoleGrants, ErrorResponse>({
        path: `/api/v1/admin/roles/${roleId}/permissions`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-roles
     * @name AdminRolesSetGrants
     * @summary Replace a role's grants (usednd-menu RBAC table, actions as columns)
     * @request PUT:/api/v1/admin/roles/{role_id}/permissions
     * @secure
     */
    adminRolesSetGrants: (
      { roleId }: AdminRolesSetGrantsParams,
      data: RoleGrants,
      params: RequestParams = {},
    ) =>
      this.request<RoleGrants, ErrorResponse>({
        path: `/api/v1/admin/roles/${roleId}/permissions`,
        method: "PUT",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  adminUsers = {
    /**
     * No description
     *
     * @tags admin-users
     * @name AdminUsersList
     * @summary All staff
     * @request GET:/api/v1/admin/users
     * @secure
     */
    adminUsersList: (params: RequestParams = {}) =>
      this.request<StaffRead[], ErrorResponse>({
        path: `/api/v1/admin/users`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-users
     * @name AdminUsersCreate
     * @summary Add a staff member by email
     * @request POST:/api/v1/admin/users
     * @secure
     */
    adminUsersCreate: (data: StaffCreate, params: RequestParams = {}) =>
      this.request<StaffRead, ErrorResponse>({
        path: `/api/v1/admin/users`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-users
     * @name AdminUsersGet
     * @summary One staff member
     * @request GET:/api/v1/admin/users/{user_id}
     * @secure
     */
    adminUsersGet: (
      { userId }: AdminUsersGetParams,
      params: RequestParams = {},
    ) =>
      this.request<StaffRead, ErrorResponse>({
        path: `/api/v1/admin/users/${userId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-users
     * @name AdminUsersUpdate
     * @summary Rename, change roles, suspend
     * @request PATCH:/api/v1/admin/users/{user_id}
     * @secure
     */
    adminUsersUpdate: (
      { userId }: AdminUsersUpdateParams,
      data: StaffUpdate,
      params: RequestParams = {},
    ) =>
      this.request<StaffRead, ErrorResponse>({
        path: `/api/v1/admin/users/${userId}`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-users
     * @name AdminUsersDelete
     * @summary Remove staff access (the account stays)
     * @request DELETE:/api/v1/admin/users/{user_id}
     * @secure
     */
    adminUsersDelete: (
      { userId }: AdminUsersDeleteParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/users/${userId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),
  };
  adminActivity = {
    /**
     * No description
     *
     * @tags admin-activity
     * @name AdminActivityList
     * @summary Search the log
     * @request GET:/api/v1/admin/activity
     * @secure
     */
    adminActivityList: (
      query: AdminActivityListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageActivityRead, ErrorResponse>({
        path: `/api/v1/admin/activity`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-activity
     * @name AdminActivityGet
     * @summary One entry
     * @request GET:/api/v1/admin/activity/{activity_id}
     * @secure
     */
    adminActivityGet: (
      { activityId }: AdminActivityGetParams,
      params: RequestParams = {},
    ) =>
      this.request<ActivityRead, ErrorResponse>({
        path: `/api/v1/admin/activity/${activityId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  adminRetention = {
    /**
     * No description
     *
     * @tags admin-retention
     * @name AdminRetentionGet
     * @summary Retention period, longest warranty and what the next run removes
     * @request GET:/api/v1/admin/settings/retention
     * @secure
     */
    adminRetentionGet: (params: RequestParams = {}) =>
      this.request<RetentionRead, ErrorResponse>({
        path: `/api/v1/admin/settings/retention`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-retention
     * @name AdminRetentionUpdate
     * @summary Change the retention period (refused below the longest warranty)
     * @request PUT:/api/v1/admin/settings/retention
     * @secure
     */
    adminRetentionUpdate: (data: RetentionUpdate, params: RequestParams = {}) =>
      this.request<RetentionRead, ErrorResponse>({
        path: `/api/v1/admin/settings/retention`,
        method: "PUT",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  adminCategories = {
    /**
     * No description
     *
     * @tags admin-categories
     * @name AdminCategoriesList
     * @summary All categories
     * @request GET:/api/v1/admin/categories
     * @secure
     */
    adminCategoriesList: (params: RequestParams = {}) =>
      this.request<CategoryRead[], ErrorResponse>({
        path: `/api/v1/admin/categories`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-categories
     * @name AdminCategoriesCreate
     * @summary Create a category
     * @request POST:/api/v1/admin/categories
     * @secure
     */
    adminCategoriesCreate: (data: CategoryCreate, params: RequestParams = {}) =>
      this.request<CategoryRead, ErrorResponse>({
        path: `/api/v1/admin/categories`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-categories
     * @name AdminCategoriesGet
     * @summary One category
     * @request GET:/api/v1/admin/categories/{category_id}
     * @secure
     */
    adminCategoriesGet: (
      { categoryId }: AdminCategoriesGetParams,
      params: RequestParams = {},
    ) =>
      this.request<CategoryRead, ErrorResponse>({
        path: `/api/v1/admin/categories/${categoryId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-categories
     * @name AdminCategoriesUpdate
     * @summary Update a category
     * @request PATCH:/api/v1/admin/categories/{category_id}
     * @secure
     */
    adminCategoriesUpdate: (
      { categoryId }: AdminCategoriesUpdateParams,
      data: CategoryUpdate,
      params: RequestParams = {},
    ) =>
      this.request<CategoryRead, ErrorResponse>({
        path: `/api/v1/admin/categories/${categoryId}`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-categories
     * @name AdminCategoriesDelete
     * @summary Delete an empty category
     * @request DELETE:/api/v1/admin/categories/{category_id}
     * @secure
     */
    adminCategoriesDelete: (
      { categoryId }: AdminCategoriesDeleteParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/categories/${categoryId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),
  };
  adminProducts = {
    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsList
     * @summary Search products
     * @request GET:/api/v1/admin/products
     * @secure
     */
    adminProductsList: (
      query: AdminProductsListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageProductListItem, ErrorResponse>({
        path: `/api/v1/admin/products`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsCreate
     * @summary Create a product with variants
     * @request POST:/api/v1/admin/products
     * @secure
     */
    adminProductsCreate: (data: ProductCreate, params: RequestParams = {}) =>
      this.request<ProductRead, ErrorResponse>({
        path: `/api/v1/admin/products`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsBulkActive
     * @summary Activate or deactivate many
     * @request POST:/api/v1/admin/products/bulk-active
     * @secure
     */
    adminProductsBulkActive: (data: BulkActive, params: RequestParams = {}) =>
      this.request<BulkResult, ErrorResponse>({
        path: `/api/v1/admin/products/bulk-active`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsGet
     * @summary One product
     * @request GET:/api/v1/admin/products/{product_id}
     * @secure
     */
    adminProductsGet: (
      { productId }: AdminProductsGetParams,
      params: RequestParams = {},
    ) =>
      this.request<ProductRead, ErrorResponse>({
        path: `/api/v1/admin/products/${productId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsUpdate
     * @summary Update a product
     * @request PATCH:/api/v1/admin/products/{product_id}
     * @secure
     */
    adminProductsUpdate: (
      { productId }: AdminProductsUpdateParams,
      data: ProductUpdate,
      params: RequestParams = {},
    ) =>
      this.request<ProductRead, ErrorResponse>({
        path: `/api/v1/admin/products/${productId}`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsDelete
     * @summary Delete a product (soft)
     * @request DELETE:/api/v1/admin/products/{product_id}
     * @secure
     */
    adminProductsDelete: (
      { productId }: AdminProductsDeleteParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/products/${productId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsSetImages
     * @summary Set the ordered images (first = cover, max 8)
     * @request PUT:/api/v1/admin/products/{product_id}/images
     * @secure
     */
    adminProductsSetImages: (
      { productId }: AdminProductsSetImagesParams,
      data: ProductImagesUpdate,
      params: RequestParams = {},
    ) =>
      this.request<ProductRead, ErrorResponse>({
        path: `/api/v1/admin/products/${productId}/images`,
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
     * @tags admin-products
     * @name AdminProductsDuplicate
     * @summary Copy as a draft
     * @request POST:/api/v1/admin/products/{product_id}/duplicate
     * @secure
     */
    adminProductsDuplicate: (
      { productId }: AdminProductsDuplicateParams,
      params: RequestParams = {},
    ) =>
      this.request<ProductRead, ErrorResponse>({
        path: `/api/v1/admin/products/${productId}/duplicate`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsCreateVariant
     * @summary Add a variant
     * @request POST:/api/v1/admin/products/{product_id}/variants
     * @secure
     */
    adminProductsCreateVariant: (
      { productId }: AdminProductsCreateVariantParams,
      data: VariantCreate,
      params: RequestParams = {},
    ) =>
      this.request<VariantRead, ErrorResponse>({
        path: `/api/v1/admin/products/${productId}/variants`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsUpdateVariant
     * @summary Update a variant
     * @request PATCH:/api/v1/admin/products/variants/{variant_id}
     * @secure
     */
    adminProductsUpdateVariant: (
      { variantId }: AdminProductsUpdateVariantParams,
      data: VariantUpdate,
      params: RequestParams = {},
    ) =>
      this.request<VariantRead, ErrorResponse>({
        path: `/api/v1/admin/products/variants/${variantId}`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-products
     * @name AdminProductsDeleteVariant
     * @summary Delete a variant (soft)
     * @request DELETE:/api/v1/admin/products/variants/{variant_id}
     * @secure
     */
    adminProductsDeleteVariant: (
      { variantId }: AdminProductsDeleteVariantParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/products/variants/${variantId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),
  };
  adminInventory = {
    /**
     * No description
     *
     * @tags admin-inventory
     * @name AdminInventoryList
     * @summary Stock per variant
     * @request GET:/api/v1/admin/inventory
     * @secure
     */
    adminInventoryList: (
      query: AdminInventoryListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageInventoryItem, ErrorResponse>({
        path: `/api/v1/admin/inventory`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-inventory
     * @name AdminInventoryUpdate
     * @summary Quick edit: set the counted stock
     * @request PATCH:/api/v1/admin/inventory/{variant_id}
     * @secure
     */
    adminInventoryUpdate: (
      { variantId }: AdminInventoryUpdateParams,
      data: StockSet,
      params: RequestParams = {},
    ) =>
      this.request<VariantRead, ErrorResponse>({
        path: `/api/v1/admin/inventory/${variantId}`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-inventory
     * @name AdminInventoryRestock
     * @summary Add received stock
     * @request POST:/api/v1/admin/inventory/{variant_id}/restock
     * @secure
     */
    adminInventoryRestock: (
      { variantId }: AdminInventoryRestockParams,
      data: Restock,
      params: RequestParams = {},
    ) =>
      this.request<VariantRead, ErrorResponse>({
        path: `/api/v1/admin/inventory/${variantId}/restock`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-inventory
     * @name AdminInventoryListMovements
     * @summary Stock movement history
     * @request GET:/api/v1/admin/inventory/movements
     * @secure
     */
    adminInventoryListMovements: (
      query: AdminInventoryListMovementsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageStockMovementRead, ErrorResponse>({
        path: `/api/v1/admin/inventory/movements`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),
  };
  adminVouchers = {
    /**
     * No description
     *
     * @tags admin-vouchers
     * @name AdminVouchersList
     * @summary Search vouchers
     * @request GET:/api/v1/admin/vouchers
     * @secure
     */
    adminVouchersList: (
      query: AdminVouchersListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageVoucherRead, ErrorResponse>({
        path: `/api/v1/admin/vouchers`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-vouchers
     * @name AdminVouchersCreate
     * @summary Create a voucher
     * @request POST:/api/v1/admin/vouchers
     * @secure
     */
    adminVouchersCreate: (data: VoucherCreate, params: RequestParams = {}) =>
      this.request<VoucherRead, ErrorResponse>({
        path: `/api/v1/admin/vouchers`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-vouchers
     * @name AdminVouchersGet
     * @summary One voucher
     * @request GET:/api/v1/admin/vouchers/{voucher_id}
     * @secure
     */
    adminVouchersGet: (
      { voucherId }: AdminVouchersGetParams,
      params: RequestParams = {},
    ) =>
      this.request<VoucherRead, ErrorResponse>({
        path: `/api/v1/admin/vouchers/${voucherId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-vouchers
     * @name AdminVouchersUpdate
     * @summary Replace a voucher's rules
     * @request PUT:/api/v1/admin/vouchers/{voucher_id}
     * @secure
     */
    adminVouchersUpdate: (
      { voucherId }: AdminVouchersUpdateParams,
      data: VoucherUpdate,
      params: RequestParams = {},
    ) =>
      this.request<VoucherRead, ErrorResponse>({
        path: `/api/v1/admin/vouchers/${voucherId}`,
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
     * @tags admin-vouchers
     * @name AdminVouchersDelete
     * @summary Delete an unused voucher
     * @request DELETE:/api/v1/admin/vouchers/{voucher_id}
     * @secure
     */
    adminVouchersDelete: (
      { voucherId }: AdminVouchersDeleteParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/vouchers/${voucherId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-vouchers
     * @name AdminVouchersSetActive
     * @summary Turn on or off
     * @request PATCH:/api/v1/admin/vouchers/{voucher_id}/active
     * @secure
     */
    adminVouchersSetActive: (
      { voucherId }: AdminVouchersSetActiveParams,
      data: VoucherSetActive,
      params: RequestParams = {},
    ) =>
      this.request<VoucherRead, ErrorResponse>({
        path: `/api/v1/admin/vouchers/${voucherId}/active`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-vouchers
     * @name AdminVouchersGetStats
     * @summary Usage stats
     * @request GET:/api/v1/admin/vouchers/{voucher_id}/stats
     * @secure
     */
    adminVouchersGetStats: (
      { voucherId }: AdminVouchersGetStatsParams,
      params: RequestParams = {},
    ) =>
      this.request<VoucherStats, ErrorResponse>({
        path: `/api/v1/admin/vouchers/${voucherId}/stats`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  adminOrders = {
    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersList
     * @summary Search orders
     * @request GET:/api/v1/admin/orders
     * @secure
     */
    adminOrdersList: (
      query: AdminOrdersListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageOrderListItem, ErrorResponse>({
        path: `/api/v1/admin/orders`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersGet
     * @summary One order with items and history
     * @request GET:/api/v1/admin/orders/{order_id}
     * @secure
     */
    adminOrdersGet: (
      { orderId }: AdminOrdersGetParams,
      params: RequestParams = {},
    ) =>
      this.request<OrderRead, ErrorResponse>({
        path: `/api/v1/admin/orders/${orderId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersSetStatus
     * @summary processing / delivered / completed
     * @request PATCH:/api/v1/admin/orders/{order_id}/status
     * @secure
     */
    adminOrdersSetStatus: (
      { orderId }: AdminOrdersSetStatusParams,
      data: StatusChange,
      params: RequestParams = {},
    ) =>
      this.request<OrderRead, ErrorResponse>({
        path: `/api/v1/admin/orders/${orderId}/status`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersShip
     * @summary Enter the resi and mark shipped
     * @request POST:/api/v1/admin/orders/{order_id}/ship
     * @secure
     */
    adminOrdersShip: (
      { orderId }: AdminOrdersShipParams,
      data: ShipBody,
      params: RequestParams = {},
    ) =>
      this.request<OrderRead, ErrorResponse>({
        path: `/api/v1/admin/orders/${orderId}/ship`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersUpdateResi
     * @summary Correct the resi
     * @request PATCH:/api/v1/admin/orders/{order_id}/resi
     * @secure
     */
    adminOrdersUpdateResi: (
      { orderId }: AdminOrdersUpdateResiParams,
      data: ShipBody,
      params: RequestParams = {},
    ) =>
      this.request<OrderRead, ErrorResponse>({
        path: `/api/v1/admin/orders/${orderId}/resi`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersCancel
     * @summary Cancel an unpaid order
     * @request POST:/api/v1/admin/orders/{order_id}/cancel
     * @secure
     */
    adminOrdersCancel: (
      { orderId }: AdminOrdersCancelParams,
      data: CancelBody,
      params: RequestParams = {},
    ) =>
      this.request<OrderRead, ErrorResponse>({
        path: `/api/v1/admin/orders/${orderId}/cancel`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersRefund
     * @summary Mark refunded (done in Midtrans)
     * @request POST:/api/v1/admin/orders/{order_id}/refund
     * @secure
     */
    adminOrdersRefund: (
      { orderId }: AdminOrdersRefundParams,
      data: RefundBody,
      params: RequestParams = {},
    ) =>
      this.request<OrderRead, ErrorResponse>({
        path: `/api/v1/admin/orders/${orderId}/refund`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersSetAdminNote
     * @summary Internal note
     * @request PATCH:/api/v1/admin/orders/{order_id}/admin-note
     * @secure
     */
    adminOrdersSetAdminNote: (
      { orderId }: AdminOrdersSetAdminNoteParams,
      data: AdminNoteBody,
      params: RequestParams = {},
    ) =>
      this.request<OrderRead, ErrorResponse>({
        path: `/api/v1/admin/orders/${orderId}/admin-note`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-orders
     * @name AdminOrdersPackingSlip
     * @summary Data for the packing slip and label
     * @request GET:/api/v1/admin/orders/{order_id}/packing-slip
     * @secure
     */
    adminOrdersPackingSlip: (
      { orderId }: AdminOrdersPackingSlipParams,
      params: RequestParams = {},
    ) =>
      this.request<PackingSlip, ErrorResponse>({
        path: `/api/v1/admin/orders/${orderId}/packing-slip`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  adminPayments = {
    /**
     * No description
     *
     * @tags admin-payments
     * @name AdminPaymentsList
     * @summary Midtrans transactions
     * @request GET:/api/v1/admin/payments
     * @secure
     */
    adminPaymentsList: (
      query: AdminPaymentsListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PagePaymentRead, ErrorResponse>({
        path: `/api/v1/admin/payments`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-payments
     * @name AdminPaymentsListNotifications
     * @summary Raw webhook log: signature failures, duplicates
     * @request GET:/api/v1/admin/payments/notifications
     * @secure
     */
    adminPaymentsListNotifications: (
      query: AdminPaymentsListNotificationsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageNotificationRead, ErrorResponse>({
        path: `/api/v1/admin/payments/notifications`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-payments
     * @name AdminPaymentsGet
     * @summary One payment and its notifications
     * @request GET:/api/v1/admin/payments/{payment_id}
     * @secure
     */
    adminPaymentsGet: (
      { paymentId }: AdminPaymentsGetParams,
      params: RequestParams = {},
    ) =>
      this.request<PaymentDetail, ErrorResponse>({
        path: `/api/v1/admin/payments/${paymentId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  adminCustomers = {
    /**
     * No description
     *
     * @tags admin-customers
     * @name AdminCustomersList
     * @summary Search customers
     * @request GET:/api/v1/admin/customers
     * @secure
     */
    adminCustomersList: (
      query: AdminCustomersListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageCustomerListItem, ErrorResponse>({
        path: `/api/v1/admin/customers`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-customers
     * @name AdminCustomersGet
     * @summary One customer: orders, spend, addresses
     * @request GET:/api/v1/admin/customers/{user_id}
     * @secure
     */
    adminCustomersGet: (
      { userId }: AdminCustomersGetParams,
      params: RequestParams = {},
    ) =>
      this.request<CustomerRead, ErrorResponse>({
        path: `/api/v1/admin/customers/${userId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  adminReports = {
    /**
     * No description
     *
     * @tags admin-reports
     * @name AdminReportsSales
     * @summary Revenue, orders and AOV by day, week or month
     * @request GET:/api/v1/admin/reports/sales
     * @secure
     */
    adminReportsSales: (
      query: AdminReportsSalesParams,
      params: RequestParams = {},
    ) =>
      this.request<SalesReport, ErrorResponse>({
        path: `/api/v1/admin/reports/sales`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-reports
     * @name AdminReportsBestSellers
     * @summary Top products or variants by quantity or revenue
     * @request GET:/api/v1/admin/reports/best-sellers
     * @secure
     */
    adminReportsBestSellers: (
      query: AdminReportsBestSellersParams,
      params: RequestParams = {},
    ) =>
      this.request<BestSellersReport, ErrorResponse>({
        path: `/api/v1/admin/reports/best-sellers`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-reports
     * @name AdminReportsAttribution
     * @summary Paid orders and revenue by ad source, medium and campaign (A21, R26)
     * @request GET:/api/v1/admin/reports/attribution
     * @secure
     */
    adminReportsAttribution: (
      query: AdminReportsAttributionParams,
      params: RequestParams = {},
    ) =>
      this.request<AttributionReport, ErrorResponse>({
        path: `/api/v1/admin/reports/attribution`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-reports
     * @name AdminReportsSearchTerms
     * @summary Top storefront search terms and zero-result terms (A22, R26)
     * @request GET:/api/v1/admin/reports/search-terms
     * @secure
     */
    adminReportsSearchTerms: (
      query: AdminReportsSearchTermsParams,
      params: RequestParams = {},
    ) =>
      this.request<SearchTermsReport, ErrorResponse>({
        path: `/api/v1/admin/reports/search-terms`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-reports
     * @name AdminReportsDashboard
     * @summary Today, this month, work waiting, low stock, 30-day chart
     * @request GET:/api/v1/admin/dashboard
     * @secure
     */
    adminReportsDashboard: (params: RequestParams = {}) =>
      this.request<Dashboard, ErrorResponse>({
        path: `/api/v1/admin/dashboard`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  adminMarketplacePricing = {
    /**
     * No description
     *
     * @tags admin-marketplace-pricing
     * @name AdminMarketplacePricingList
     * @summary Recommended selling price per variant and platform
     * @request GET:/api/v1/admin/marketplace/pricing
     * @secure
     */
    adminMarketplacePricingList: (
      query: AdminMarketplacePricingListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageVariantPricing, ErrorResponse>({
        path: `/api/v1/admin/marketplace/pricing`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace-pricing
     * @name AdminMarketplacePricingQuote
     * @summary One calculation with its breakdown: price → payout, or payout → price
     * @request POST:/api/v1/admin/marketplace/pricing/quote
     * @secure
     */
    adminMarketplacePricingQuote: (
      data: PriceQuoteIn,
      params: RequestParams = {},
    ) =>
      this.request<PriceQuoteRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/pricing/quote`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace-pricing
     * @name AdminMarketplacePricingSetListedPrice
     * @summary Record the price the variant is listed at on a platform
     * @request PUT:/api/v1/admin/marketplace/pricing/{variant_id}/{platform}/listed-price
     * @secure
     */
    adminMarketplacePricingSetListedPrice: (
      { variantId, platform }: AdminMarketplacePricingSetListedPriceParams,
      data: ListedPriceIn,
      params: RequestParams = {},
    ) =>
      this.request<ListedPriceIn, ErrorResponse>({
        path: `/api/v1/admin/marketplace/pricing/${variantId}/${platform}/listed-price`,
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
     * @tags admin-marketplace-pricing
     * @name AdminMarketplacePricingListFeeSets
     * @summary Fee rate sets, newest first per platform
     * @request GET:/api/v1/admin/marketplace/fee-sets
     * @secure
     */
    adminMarketplacePricingListFeeSets: (
      query: AdminMarketplacePricingListFeeSetsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageFeeSetRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/fee-sets`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace-pricing
     * @name AdminMarketplacePricingCreateFeeSet
     * @summary Add a dated fee rate set
     * @request POST:/api/v1/admin/marketplace/fee-sets
     * @secure
     */
    adminMarketplacePricingCreateFeeSet: (
      data: FeeSetIn,
      params: RequestParams = {},
    ) =>
      this.request<FeeSetRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/fee-sets`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace-pricing
     * @name AdminMarketplacePricingGetFeeSet
     * @summary One fee rate set
     * @request GET:/api/v1/admin/marketplace/fee-sets/{fee_set_id}
     * @secure
     */
    adminMarketplacePricingGetFeeSet: (
      { feeSetId }: AdminMarketplacePricingGetFeeSetParams,
      params: RequestParams = {},
    ) =>
      this.request<FeeSetRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/fee-sets/${feeSetId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace-pricing
     * @name AdminMarketplacePricingUpdateFeeSet
     * @summary Change a fee rate set (its lines are replaced)
     * @request PUT:/api/v1/admin/marketplace/fee-sets/{fee_set_id}
     * @secure
     */
    adminMarketplacePricingUpdateFeeSet: (
      { feeSetId }: AdminMarketplacePricingUpdateFeeSetParams,
      data: FeeSetIn,
      params: RequestParams = {},
    ) =>
      this.request<FeeSetRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/fee-sets/${feeSetId}`,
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
     * @tags admin-marketplace-pricing
     * @name AdminMarketplacePricingDeleteFeeSet
     * @summary Delete a fee rate set
     * @request DELETE:/api/v1/admin/marketplace/fee-sets/{fee_set_id}
     * @secure
     */
    adminMarketplacePricingDeleteFeeSet: (
      { feeSetId }: AdminMarketplacePricingDeleteFeeSetParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/marketplace/fee-sets/${feeSetId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),
  };
  adminMarketplace = {
    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceListChannels
     * @summary The five platforms: connection status, SKU counts, last sync
     * @request GET:/api/v1/admin/marketplace/channels
     * @secure
     */
    adminMarketplaceListChannels: (params: RequestParams = {}) =>
      this.request<ChannelRead[], ErrorResponse>({
        path: `/api/v1/admin/marketplace/channels`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceConnect
     * @summary Start connecting a platform (SUPERADMIN only): where to send the browser
     * @request POST:/api/v1/admin/marketplace/channels/{platform}/connect
     * @secure
     */
    adminMarketplaceConnect: (
      { platform }: AdminMarketplaceConnectParams,
      params: RequestParams = {},
    ) =>
      this.request<ConnectStart, ErrorResponse>({
        path: `/api/v1/admin/marketplace/channels/${platform}/connect`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceConnectCredentials
     * @summary Connect a platform with the seller's API key (Blibli; SUPERADMIN only)
     * @request POST:/api/v1/admin/marketplace/channels/{platform}/credentials
     * @secure
     */
    adminMarketplaceConnectCredentials: (
      { platform }: AdminMarketplaceConnectCredentialsParams,
      data: BlibliCredentials,
      params: RequestParams = {},
    ) =>
      this.request<ChannelRead[], ErrorResponse>({
        path: `/api/v1/admin/marketplace/channels/${platform}/credentials`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceDisconnect
     * @summary Stop syncing a platform (SUPERADMIN only)
     * @request POST:/api/v1/admin/marketplace/channels/{platform}/disconnect
     * @secure
     */
    adminMarketplaceDisconnect: (
      { platform }: AdminMarketplaceDisconnectParams,
      params: RequestParams = {},
    ) =>
      this.request<ChannelRead[], ErrorResponse>({
        path: `/api/v1/admin/marketplace/channels/${platform}/disconnect`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceSync
     * @summary Import platform orders now and push our stock balance
     * @request POST:/api/v1/admin/marketplace/sync
     * @secure
     */
    adminMarketplaceSync: (params: RequestParams = {}) =>
      this.request<SyncResult, ErrorResponse>({
        path: `/api/v1/admin/marketplace/sync`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceListListings
     * @summary Platform SKUs, unmapped first
     * @request GET:/api/v1/admin/marketplace/listings
     * @secure
     */
    adminMarketplaceListListings: (
      query: AdminMarketplaceListListingsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageListingRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/listings`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceSetMapping
     * @summary Link a platform SKU to our variant (or unlink it)
     * @request PUT:/api/v1/admin/marketplace/listings/mapping
     * @secure
     */
    adminMarketplaceSetMapping: (data: MappingIn, params: RequestParams = {}) =>
      this.request<SyncResult, ErrorResponse>({
        path: `/api/v1/admin/marketplace/listings/mapping`,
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
     * @tags admin-marketplace
     * @name AdminMarketplaceImportProducts
     * @summary Make draft products from a platform's unmapped SKUs and map them
     * @request POST:/api/v1/admin/marketplace/listings/import-products
     * @secure
     */
    adminMarketplaceImportProducts: (
      data: ImportProductsIn,
      params: RequestParams = {},
    ) =>
      this.request<ImportProductsResult, ErrorResponse>({
        path: `/api/v1/admin/marketplace/listings/import-products`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceListStock
     * @summary One balance per variant, platform stock, mismatches and reorder dates
     * @request GET:/api/v1/admin/marketplace/stock
     * @secure
     */
    adminMarketplaceListStock: (
      query: AdminMarketplaceListStockParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageStockRow, ErrorResponse>({
        path: `/api/v1/admin/marketplace/stock`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceUpdateStockRow
     * @summary Set a variant's minimum stock and supplier lead time
     * @request PATCH:/api/v1/admin/marketplace/stock/{variant_id}
     * @secure
     */
    adminMarketplaceUpdateStockRow: (
      { variantId }: AdminMarketplaceUpdateStockRowParams,
      data: StockRowUpdate,
      params: RequestParams = {},
    ) =>
      this.request<StockRowUpdate, ErrorResponse>({
        path: `/api/v1/admin/marketplace/stock/${variantId}`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceGetSettings
     * @summary Replenishment settings: sales window and reminder days
     * @request GET:/api/v1/admin/marketplace/settings
     * @secure
     */
    adminMarketplaceGetSettings: (params: RequestParams = {}) =>
      this.request<MarketplaceSettingsRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/settings`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceUpdateSettings
     * @summary Change the replenishment settings
     * @request PUT:/api/v1/admin/marketplace/settings
     * @secure
     */
    adminMarketplaceUpdateSettings: (
      data: MarketplaceSettingsIn,
      params: RequestParams = {},
    ) =>
      this.request<MarketplaceSettingsRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/settings`,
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
     * @tags admin-marketplace
     * @name AdminMarketplaceDailySales
     * @summary Orders, units and revenue per WIB day: our shop next to each platform
     * @request GET:/api/v1/admin/marketplace/sales/daily
     * @secure
     */
    adminMarketplaceDailySales: (
      query: AdminMarketplaceDailySalesParams = {},
      params: RequestParams = {},
    ) =>
      this.request<DailySales, ErrorResponse>({
        path: `/api/v1/admin/marketplace/sales/daily`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceListOrders
     * @summary Imported platform orders, newest first
     * @request GET:/api/v1/admin/marketplace/orders
     * @secure
     */
    adminMarketplaceListOrders: (
      query: AdminMarketplaceListOrdersParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageMarketplaceOrderRead, ErrorResponse>({
        path: `/api/v1/admin/marketplace/orders`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-marketplace
     * @name AdminMarketplaceFakeOrder
     * @summary Local runs only: an order on a pretend platform, then a sync
     * @request POST:/api/v1/admin/marketplace/dev/fake-order
     * @secure
     */
    adminMarketplaceFakeOrder: (
      data: FakeOrderIn,
      params: RequestParams = {},
    ) =>
      this.request<SyncResult, ErrorResponse>({
        path: `/api/v1/admin/marketplace/dev/fake-order`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  adminMedia = {
    /**
     * No description
     *
     * @tags admin-media
     * @name AdminMediaCreate
     * @summary Upload an image (JPG, PNG, WebP)
     * @request POST:/api/v1/admin/media
     * @secure
     */
    adminMediaCreate: (
      data: BodyAdminMediaCreate,
      params: RequestParams = {},
    ) =>
      this.request<MediaRead, ErrorResponse>({
        path: `/api/v1/admin/media`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.FormData,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-media
     * @name AdminMediaList
     * @summary Media library
     * @request GET:/api/v1/admin/media
     * @secure
     */
    adminMediaList: (
      query: AdminMediaListParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageMediaRead, ErrorResponse>({
        path: `/api/v1/admin/media`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-media
     * @name AdminMediaUpdate
     * @summary Change the alt text
     * @request PATCH:/api/v1/admin/media/{media_id}
     * @secure
     */
    adminMediaUpdate: (
      { mediaId }: AdminMediaUpdateParams,
      data: MediaAlt,
      params: RequestParams = {},
    ) =>
      this.request<MediaRead, ErrorResponse>({
        path: `/api/v1/admin/media/${mediaId}`,
        method: "PATCH",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-media
     * @name AdminMediaDelete
     * @summary Delete an unused image
     * @request DELETE:/api/v1/admin/media/{media_id}
     * @secure
     */
    adminMediaDelete: (
      { mediaId }: AdminMediaDeleteParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/media/${mediaId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),
  };
  adminNotifications = {
    /**
     * No description
     *
     * @tags admin-notifications
     * @name AdminNotificationsEvents
     * @summary Staff events this person may receive (sections they can List)
     * @request GET:/api/v1/admin/notifikasi/events
     * @secure
     */
    adminNotificationsEvents: (params: RequestParams = {}) =>
      this.request<PushStaffEvent[], ErrorResponse>({
        path: `/api/v1/admin/notifikasi/events`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-notifications
     * @name AdminNotificationsTest
     * @summary Send a test notification to this device (or all my devices)
     * @request POST:/api/v1/admin/notifikasi/test
     * @secure
     */
    adminNotificationsTest: (data: PushTestIn, params: RequestParams = {}) =>
      this.request<PushTestResult, ErrorResponse>({
        path: `/api/v1/admin/notifikasi/test`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),
  };
  adminPushBroadcasts = {
    /**
     * No description
     *
     * @tags admin-push-broadcasts
     * @name AdminPushBroadcastsList
     * @summary Broadcasts with their counts, and how many customers would get one
     * @request GET:/api/v1/admin/content/push
     * @secure
     */
    adminPushBroadcastsList: (params: RequestParams = {}) =>
      this.request<PushBroadcastList, ErrorResponse>({
        path: `/api/v1/admin/content/push`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-push-broadcasts
     * @name AdminPushBroadcastsCreate
     * @summary Send a broadcast now or schedule it (one per WIB day)
     * @request POST:/api/v1/admin/content/push
     * @secure
     */
    adminPushBroadcastsCreate: (
      data: PushBroadcastIn,
      params: RequestParams = {},
    ) =>
      this.request<PushBroadcastRead, ErrorResponse>({
        path: `/api/v1/admin/content/push`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-push-broadcasts
     * @name AdminPushBroadcastsCancel
     * @summary Cancel a scheduled broadcast
     * @request POST:/api/v1/admin/content/push/{broadcast_id}/cancel
     * @secure
     */
    adminPushBroadcastsCancel: (
      { broadcastId }: AdminPushBroadcastsCancelParams,
      params: RequestParams = {},
    ) =>
      this.request<PushBroadcastRead, ErrorResponse>({
        path: `/api/v1/admin/content/push/${broadcastId}/cancel`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),
  };
  adminContent = {
    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentListBanners
     * @summary All banners
     * @request GET:/api/v1/admin/content/banners
     * @secure
     */
    adminContentListBanners: (params: RequestParams = {}) =>
      this.request<BannerRead[], ErrorResponse>({
        path: `/api/v1/admin/content/banners`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentCreateBanner
     * @summary Create a banner
     * @request POST:/api/v1/admin/content/banners
     * @secure
     */
    adminContentCreateBanner: (data: BannerIn, params: RequestParams = {}) =>
      this.request<BannerRead, ErrorResponse>({
        path: `/api/v1/admin/content/banners`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentUpdateBanner
     * @summary Update a banner
     * @request PUT:/api/v1/admin/content/banners/{banner_id}
     * @secure
     */
    adminContentUpdateBanner: (
      { bannerId }: AdminContentUpdateBannerParams,
      data: BannerIn,
      params: RequestParams = {},
    ) =>
      this.request<BannerRead, ErrorResponse>({
        path: `/api/v1/admin/content/banners/${bannerId}`,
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
     * @tags admin-content
     * @name AdminContentDeleteBanner
     * @summary Delete a banner
     * @request DELETE:/api/v1/admin/content/banners/{banner_id}
     * @secure
     */
    adminContentDeleteBanner: (
      { bannerId }: AdminContentDeleteBannerParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/content/banners/${bannerId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentListPosts
     * @summary Blog posts
     * @request GET:/api/v1/admin/content/blog
     * @secure
     */
    adminContentListPosts: (
      query: AdminContentListPostsParams = {},
      params: RequestParams = {},
    ) =>
      this.request<PageBlogPostRead, ErrorResponse>({
        path: `/api/v1/admin/content/blog`,
        method: "GET",
        query: query,
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentCreatePost
     * @summary Write a post
     * @request POST:/api/v1/admin/content/blog
     * @secure
     */
    adminContentCreatePost: (data: BlogPostIn, params: RequestParams = {}) =>
      this.request<BlogPostRead, ErrorResponse>({
        path: `/api/v1/admin/content/blog`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentGetPost
     * @summary One post
     * @request GET:/api/v1/admin/content/blog/{post_id}
     * @secure
     */
    adminContentGetPost: (
      { postId }: AdminContentGetPostParams,
      params: RequestParams = {},
    ) =>
      this.request<BlogPostRead, ErrorResponse>({
        path: `/api/v1/admin/content/blog/${postId}`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentUpdatePost
     * @summary Update a post
     * @request PUT:/api/v1/admin/content/blog/{post_id}
     * @secure
     */
    adminContentUpdatePost: (
      { postId }: AdminContentUpdatePostParams,
      data: BlogPostIn,
      params: RequestParams = {},
    ) =>
      this.request<BlogPostRead, ErrorResponse>({
        path: `/api/v1/admin/content/blog/${postId}`,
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
     * @tags admin-content
     * @name AdminContentDeletePost
     * @summary Delete a post (soft)
     * @request DELETE:/api/v1/admin/content/blog/{post_id}
     * @secure
     */
    adminContentDeletePost: (
      { postId }: AdminContentDeletePostParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/content/blog/${postId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentListFaqs
     * @summary All FAQ entries
     * @request GET:/api/v1/admin/content/faq
     * @secure
     */
    adminContentListFaqs: (params: RequestParams = {}) =>
      this.request<FaqRead[], ErrorResponse>({
        path: `/api/v1/admin/content/faq`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentCreateFaq
     * @summary Add an FAQ entry
     * @request POST:/api/v1/admin/content/faq
     * @secure
     */
    adminContentCreateFaq: (data: FaqIn, params: RequestParams = {}) =>
      this.request<FaqRead, ErrorResponse>({
        path: `/api/v1/admin/content/faq`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentUpdateFaq
     * @summary Update an FAQ entry
     * @request PUT:/api/v1/admin/content/faq/{faq_id}
     * @secure
     */
    adminContentUpdateFaq: (
      { faqId }: AdminContentUpdateFaqParams,
      data: FaqIn,
      params: RequestParams = {},
    ) =>
      this.request<FaqRead, ErrorResponse>({
        path: `/api/v1/admin/content/faq/${faqId}`,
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
     * @tags admin-content
     * @name AdminContentDeleteFaq
     * @summary Delete an FAQ entry
     * @request DELETE:/api/v1/admin/content/faq/{faq_id}
     * @secure
     */
    adminContentDeleteFaq: (
      { faqId }: AdminContentDeleteFaqParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/content/faq/${faqId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentListPages
     * @summary Static pages
     * @request GET:/api/v1/admin/content/pages
     * @secure
     */
    adminContentListPages: (params: RequestParams = {}) =>
      this.request<PageRead[], ErrorResponse>({
        path: `/api/v1/admin/content/pages`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentCreatePage
     * @summary Create a page
     * @request POST:/api/v1/admin/content/pages
     * @secure
     */
    adminContentCreatePage: (data: PageIn, params: RequestParams = {}) =>
      this.request<PageRead, ErrorResponse>({
        path: `/api/v1/admin/content/pages`,
        method: "POST",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentUpdatePage
     * @summary Update a page
     * @request PUT:/api/v1/admin/content/pages/{page_id}
     * @secure
     */
    adminContentUpdatePage: (
      { pageId }: AdminContentUpdatePageParams,
      data: PageIn,
      params: RequestParams = {},
    ) =>
      this.request<PageRead, ErrorResponse>({
        path: `/api/v1/admin/content/pages/${pageId}`,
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
     * @tags admin-content
     * @name AdminContentDeletePage
     * @summary Delete a page
     * @request DELETE:/api/v1/admin/content/pages/{page_id}
     * @secure
     */
    adminContentDeletePage: (
      { pageId }: AdminContentDeletePageParams,
      params: RequestParams = {},
    ) =>
      this.request<void, ErrorResponse>({
        path: `/api/v1/admin/content/pages/${pageId}`,
        method: "DELETE",
        secure: true,
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentGetSettings
     * @summary Store settings
     * @request GET:/api/v1/admin/content/settings
     * @secure
     */
    adminContentGetSettings: (params: RequestParams = {}) =>
      this.request<StoreSettingsRead, ErrorResponse>({
        path: `/api/v1/admin/content/settings`,
        method: "GET",
        secure: true,
        format: "json",
        ...params,
      }),

    /**
     * No description
     *
     * @tags admin-content
     * @name AdminContentUpdateSettings
     * @summary Save store settings
     * @request PUT:/api/v1/admin/content/settings
     * @secure
     */
    adminContentUpdateSettings: (
      data: StoreSettingsData,
      params: RequestParams = {},
    ) =>
      this.request<StoreSettingsRead, ErrorResponse>({
        path: `/api/v1/admin/content/settings`,
        method: "PUT",
        body: data,
        secure: true,
        type: ContentType.Json,
        format: "json",
        ...params,
      }),

    /**
     * @description Says whether Midtrans accepts our server key and why it last refused a payment. Asks Midtrans about a made-up order id, so nothing is created or charged.
     *
     * @tags admin-content
     * @name AdminContentCheckPayment
     * @summary Check the Midtrans setup
     * @request POST:/api/v1/admin/content/settings/payment-check
     * @secure
     */
    adminContentCheckPayment: (params: RequestParams = {}) =>
      this.request<PaymentCheckRead, ErrorResponse>({
        path: `/api/v1/admin/content/settings/payment-check`,
        method: "POST",
        secure: true,
        format: "json",
        ...params,
      }),
  };
}
