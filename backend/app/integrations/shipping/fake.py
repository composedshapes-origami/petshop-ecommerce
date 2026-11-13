"""A made-up shipping provider for tests and local runs (SHIPPING_PROVIDER=fake).

Two provinces, three cities, a handful of districts, and prices that grow with
weight. Same-day only within one city, like the real couriers.
"""

from dataclasses import dataclass, field

from app.integrations.shipping import Area, RateQuote, ShippingUnavailableError

PROVINCES = [Area("6", "DKI Jakarta"), Area("9", "Jawa Barat")]
CITIES = {
    "6": [Area("152", "Jakarta Selatan", "12000"), Area("153", "Jakarta Timur", "13000")],
    "9": [Area("55", "Bekasi", "17000")],
}
DISTRICTS = {
    "152": [Area("2096", "Kebayoran Baru"), Area("2097", "Tebet")],
    "153": [Area("2110", "Cakung"), Area("2111", "Duren Sawit")],
    "55": [Area("771", "Bekasi Barat"), Area("772", "Bekasi Timur")],
}
CITY_OF = {d.id: city for city, ds in DISTRICTS.items() for d in ds}

# (courier, service code, name, group, price per started kg, etd)
SERVICES = [
    ("jne", "REG23", "JNE Reguler", "regular", 11_000, "2-3"),
    ("sicepat", "REG", "SiCepat Reguler", "regular", 10_000, "2-3"),
    ("jne", "YES23", "JNE YES", "next_day", 22_000, "1"),
    ("jnt", "SDS", "J&T Same Day", "same_day", 25_000, "0"),
    ("jne", "JTR23", "JNE Trucking", "cargo", 6_000, "4-6"),
]


@dataclass
class FakeShippingProvider:
    name: str = "fake"
    calls: list[str] = field(default_factory=lambda: [])
    down: bool = False

    def _hit(self, what: str) -> None:
        self.calls.append(what)
        if self.down:
            raise ShippingUnavailableError("fake provider is down")

    async def provinces(self) -> list[Area]:
        self._hit("provinces")
        return list(PROVINCES)

    async def cities(self, province_id: str) -> list[Area]:
        self._hit(f"cities:{province_id}")
        return list(CITIES.get(province_id, []))

    async def districts(self, city_id: str) -> list[Area]:
        self._hit(f"districts:{city_id}")
        return list(DISTRICTS.get(city_id, []))

    async def rates(
        self, origin_district_id: str, destination_district_id: str, weight_grams: int, value: int
    ) -> list[RateQuote]:
        self._hit(f"rates:{origin_district_id}:{destination_district_id}:{weight_grams}")
        kg = max(1, -(-weight_grams // 1000))
        same_city = CITY_OF.get(origin_district_id) == CITY_OF.get(destination_district_id)
        quotes: list[RateQuote] = []
        for courier, code, name, group, per_kg, etd in SERVICES:
            if group == "same_day" and not same_city:
                continue
            if group == "cargo" and kg < 10:
                continue  # trucking has a 10 kg minimum
            quotes.append(RateQuote(courier, code, name, group, per_kg * kg, etd))
        return quotes
