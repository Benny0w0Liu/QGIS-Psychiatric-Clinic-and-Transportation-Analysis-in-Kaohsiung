from html.parser import HTMLParser
from pathlib import Path

import pandas as pd
from geopy.extra.rate_limiter import RateLimiter
from geopy.geocoders import ArcGIS


class TableRowParser(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self.rows: list[list[str]] = []
        self._row: list[str] | None = None
        self._cell_parts: list[str] = []
        self._in_cell = False

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag == "tr":
            self._row = []
        elif tag in ("td", "th") and self._row is not None:
            self._cell_parts = []
            self._in_cell = True

    def handle_endtag(self, tag: str) -> None:
        if tag in ("td", "th") and self._in_cell and self._row is not None:
            self._row.append(" ".join("".join(self._cell_parts).split()))
            self._in_cell = False
        elif tag == "tr" and self._row is not None:
            self.rows.append(self._row)
            self._row = None

    def handle_data(self, data: str) -> None:
        if self._in_cell:
            self._cell_parts.append(data)


def main() -> None:
    source = Path(__file__).with_name("診所.txt")
    parser = TableRowParser()
    parser.feed(source.read_text(encoding="utf-8-sig"))

    clinics = pd.DataFrame(
        [
            {"診所名": row[0], "地址": row[2]}
            for row in parser.rows
            if len(row) == 4
            and row[0].strip()
            and "高雄市" in row[2]
        ]
    )
    output = Path(__file__).with_name("診所.csv")

    cached_coordinates: dict[tuple[str, str], tuple[float, float]] = {}
    if output.exists():
        existing = pd.read_csv(output, encoding="utf-8-sig")
        for _, row in existing.iterrows():
            if pd.notna(row["Lon"]) and pd.notna(row["Lat"]):
                key = (row["診所名"], row["地址"])
                cached_coordinates[key] = (float(row["Lon"]), float(row["Lat"]))

    clinics["Lon"] = pd.NA
    clinics["Lat"] = pd.NA
    geolocator = ArcGIS(timeout=20)
    geocode = RateLimiter(
        geolocator.geocode,
        min_delay_seconds=1,
        max_retries=2,
        error_wait_seconds=5,
        swallow_exceptions=False,
    )
    for index, row in clinics.iterrows():
        key = (row["診所名"], row["地址"])
        print(key)
        if key not in cached_coordinates:
            location = geocode(row["地址"])
            if location is None:
                raise ValueError(f"Unable to geocode clinic address: {row['地址']}")
            cached_coordinates[key] = (location.longitude, location.latitude)
        clinics.at[index, "Lon"] = cached_coordinates[key][0]
        clinics.at[index, "Lat"] = cached_coordinates[key][1]

    clinics.to_csv(output, index=False, encoding="utf-8-sig")
    print(f"已輸出：{output}")


if __name__ == "__main__":
    main()