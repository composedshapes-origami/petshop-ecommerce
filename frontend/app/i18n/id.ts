// UI strings, Bahasa Indonesia (CLAUDE.md rule 10). English is P2: add en.ts with the same keys.
export const id = {
  brand: "Petshop",
  nav: {
    home: "Beranda",
    shop: "Belanja",
    dog: "Anjing",
    cat: "Kucing",
    about: "Tentang Kami",
    blog: "Blog",
    contact: "Kontak",
    cart: "Keranjang",
  },
  home: {
    title: "Camilan & kebutuhan anjing dan kucing",
    lead: "Treats, snack, dan perlengkapan pilihan untuk sahabat berbulu Anda.",
    cta: "Belanja Sekarang",
  },
  cart: {
    title: "Keranjang Saya",
    empty: "Keranjang Anda masih kosong.",
    continue: "Lanjut Belanja",
    checkout: "Checkout",
    loginToCheckout: "Masuk untuk checkout",
    items: (n: number) => `${n} barang`,
  },
  system: {
    apiUp: "API tersambung",
    apiDown: "API tidak tersambung",
  },
  notFound: {
    title: "Halaman tidak ditemukan",
    lead: "Maaf, halaman yang Anda cari tidak ada.",
    back: "Kembali ke Beranda",
  },
} as const;

export const t = id;
