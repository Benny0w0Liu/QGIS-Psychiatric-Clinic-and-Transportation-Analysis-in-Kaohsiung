from pathlib import Path

import pandas as pd
from pyproj import Transformer


def main() -> None:
    csv_path = Path(__file__).with_name("診所.csv")
    clinics = pd.read_csv(csv_path, encoding="utf-8-sig")

    required_columns = {"Lon", "Lat"}
    missing_columns = required_columns.difference(clinics.columns)
    if missing_columns:
        raise ValueError(f"CSV 缺少必要欄位：{', '.join(sorted(missing_columns))}")

    longitude = pd.to_numeric(clinics["Lon"], errors="raise")
    latitude = pd.to_numeric(clinics["Lat"], errors="raise")
    if longitude.isna().any() or latitude.isna().any():
        raise ValueError("Lon 和 Lat 不可包含空值")
    if not longitude.between(-180, 180).all() or not latitude.between(-90, 90).all():
        raise ValueError("Lon 或 Lat 超出 WGS84 經緯度範圍")

    transformer = Transformer.from_crs("EPSG:4326", "EPSG:3826", always_xy=True)
    clinics["TWD97_X"], clinics["TWD97_Y"] = transformer.transform(
        longitude.to_numpy(),
        latitude.to_numpy(),
    )

    clinics.to_csv(csv_path, index=False, encoding="utf-8-sig")
    print(f"已新增 TWD97_X、TWD97_Y：{csv_path}")


if __name__ == "__main__":
    main()