/** Labels and badge tones for statuses (Bahasa Indonesia). */
type Tone = "zinc" | "green" | "yellow" | "red" | "blue";

export const ORDER_STATUS: Record<string, { label: string; tone: Tone }> = {
  pending_payment: { label: "Menunggu bayar", tone: "yellow" },
  paid: { label: "Dibayar", tone: "blue" },
  processing: { label: "Dikemas", tone: "blue" },
  shipped: { label: "Dikirim", tone: "blue" },
  delivered: { label: "Diterima", tone: "green" },
  completed: { label: "Selesai", tone: "green" },
  cancelled: { label: "Dibatalkan", tone: "zinc" },
  expired: { label: "Kedaluwarsa", tone: "zinc" },
  refunded: { label: "Refund", tone: "red" },
};

export const PAYMENT_STATUS: Record<string, { label: string; tone: Tone }> = {
  pending: { label: "Menunggu", tone: "yellow" },
  settlement: { label: "Lunas", tone: "green" },
  capture: { label: "Lunas (kartu)", tone: "green" },
  deny: { label: "Ditolak", tone: "red" },
  cancel: { label: "Batal", tone: "zinc" },
  expire: { label: "Kedaluwarsa", tone: "zinc" },
  failure: { label: "Gagal", tone: "red" },
  refund: { label: "Refund", tone: "red" },
};

export const PAYMENT_METHOD: Record<string, string> = {
  qris: "QRIS",
  credit_card: "Kartu kredit",
  bca_va: "VA BCA",
  bni_va: "VA BNI",
  bri_va: "VA BRI",
  mandiri_bill: "Mandiri Bill",
  permata_va: "VA Permata",
  gopay: "GoPay",
  shopeepay: "ShopeePay",
};

export const SHIPPING_TIER: Record<string, string> = {
  sameday: "Sampai hari ini",
  nextday: "Besok sampai",
  regular: "Reguler",
  cargo: "Kargo",
};

export const NOTIFICATION_RESULT: Record<string, { label: string; tone: Tone }> = {
  applied: { label: "Diterapkan", tone: "green" },
  duplicate: { label: "Duplikat", tone: "zinc" },
  ignored: { label: "Diabaikan", tone: "zinc" },
  invalid_signature: { label: "Tanda tangan salah", tone: "red" },
  unknown_order: { label: "Pesanan tak dikenal", tone: "red" },
  error: { label: "Error", tone: "red" },
  received: { label: "Diterima", tone: "zinc" },
  test: { label: "Tes dari dashboard Midtrans", tone: "zinc" },
};

export const VOUCHER_STATUS: Record<string, { label: string; tone: Tone }> = {
  active: { label: "Aktif", tone: "green" },
  scheduled: { label: "Terjadwal", tone: "blue" },
  expired: { label: "Berakhir", tone: "zinc" },
  used_up: { label: "Habis", tone: "zinc" },
  inactive: { label: "Nonaktif", tone: "zinc" },
};

export const VOUCHER_TYPE: Record<string, string> = {
  percentage: "Persentase",
  fixed: "Potongan tetap",
  free_shipping: "Gratis ongkir",
};
