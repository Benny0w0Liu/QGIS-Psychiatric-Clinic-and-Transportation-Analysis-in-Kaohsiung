# https://tdx.transportdata.tw/api/basic/v2/Bus/Station/City/Kaohsiung
import csv
import json
import os
import sys
import urllib.parse
import urllib.request
from pathlib import Path


BASE_DIR = Path(__file__).resolve().parent
JSON_PATH = BASE_DIR / "bus_station.json"
CSV_PATH = BASE_DIR / "bus_station.csv"


def unique_values(values):
    return list(dict.fromkeys(value for value in values if value not in (None, "")))


def nested_name(value, key):
    if not isinstance(value, dict):
        return ""
    return value.get(key, "") or ""


def get_tdx_access_token():
    client_id = os.getenv("TDX_CLIENT_ID")
    client_secret = os.getenv("TDX_CLIENT_SECRET")
    if not client_id or not client_secret:
        return None

    data = urllib.parse.urlencode({
        "grant_type": "client_credentials",
        "client_id": client_id,
        "client_secret": client_secret,
    }).encode("utf-8")
    request = urllib.request.Request(
        "https://tdx.transportdata.tw/auth/realms/TDXConnect/protocol/openid-connect/token",
        data=data,
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        return json.load(response)["access_token"]


def fetch_stations():
    token = get_tdx_access_token()
    if token is None:
        raise RuntimeError(
            "重新抓取需要設定 TDX_CLIENT_ID 和 TDX_CLIENT_SECRET；"
            "未設定時可使用現有 bus_station.json"
        )

    stations = []
    skip = 0
    page_size = 1000
    headers = {
        "Authorization": f"Bearer {token}",
        "Accept": "application/json",
    }
    while True:
        query = urllib.parse.urlencode({
            "$top": page_size,
            "$skip": skip,
            "$format": "JSON",
        })
        url = (
            "https://tdx.transportdata.tw/api/basic/v2/Bus/"
            f"Station/City/Kaohsiung?{query}"
        )
        request = urllib.request.Request(url, headers=headers)
        with urllib.request.urlopen(request, timeout=60) as response:
            page = json.load(response)
        if not page:
            break
        stations.extend(page)
        if len(page) < page_size:
            break
        skip += page_size

    JSON_PATH.write_text(
        json.dumps(stations, ensure_ascii=False),
        encoding="utf-8",
    )
    return stations


def load_stations():
    if "--refresh" in sys.argv:
        return fetch_stations()
    if not JSON_PATH.exists():
        raise FileNotFoundError(f"找不到資料快取：{JSON_PATH}")
    with JSON_PATH.open("r", encoding="utf-8") as source:
        return json.load(source)


def station_row(station):
    name = station.get("StationName") or {}
    position = station.get("StationPosition") or {}
    stops = station.get("Stops") or []

    route_names_zh = unique_values([
        nested_name(stop.get("RouteName"), "Zh_tw") for stop in stops
    ])
    route_names_en = unique_values([
        nested_name(stop.get("RouteName"), "En") for stop in stops
    ])
    stop_names_zh = unique_values([
        nested_name(stop.get("StopName"), "Zh_tw") for stop in stops
    ])
    stop_names_en = unique_values([
        nested_name(stop.get("StopName"), "En") for stop in stops
    ])

    return {
        "StationUID": station.get("StationUID", ""),
        "StationID": station.get("StationID", ""),
        "StationNameZhTw": nested_name(name, "Zh_tw"),
        "StationNameEn": nested_name(name, "En"),
        "Longitude": position.get("PositionLon", ""),
        "Latitude": position.get("PositionLat", ""),
        "GeoHash": position.get("GeoHash", ""),
        "LocationCityCode": station.get("LocationCityCode", ""),
        "Bearing": station.get("Bearing", ""),
        "UpdateTime": station.get("UpdateTime", ""),
        "VersionID": station.get("VersionID", ""),
        "StopCount": len(stops),
        "StopUIDs": "; ".join(unique_values([stop.get("StopUID") for stop in stops])),
        "StopIDs": "; ".join(unique_values([str(stop.get("StopID")) for stop in stops if stop.get("StopID") is not None])),
        "StopNamesZhTw": "; ".join(stop_names_zh),
        "StopNamesEn": "; ".join(stop_names_en),
        "RouteUIDs": "; ".join(unique_values([stop.get("RouteUID") for stop in stops])),
        "RouteIDs": "; ".join(unique_values([str(stop.get("RouteID")) for stop in stops if stop.get("RouteID") is not None])),
        "RouteNamesZhTw": "; ".join(route_names_zh),
        "RouteNamesEn": "; ".join(route_names_en),
    }


def main():
    stations = load_stations()
    rows = [station_row(station) for station in stations]
    fieldnames = list(rows[0].keys()) if rows else [
        "StationUID", "StationID", "StationNameZhTw", "StationNameEn",
        "Longitude", "Latitude", "GeoHash", "LocationCityCode", "Bearing",
        "UpdateTime", "VersionID", "StopCount", "StopUIDs", "StopIDs",
        "StopNamesZhTw", "StopNamesEn", "RouteUIDs", "RouteIDs",
        "RouteNamesZhTw", "RouteNamesEn",
    ]
    with CSV_PATH.open("w", encoding="utf-8-sig", newline="") as output:
        writer = csv.DictWriter(output, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(rows)
    print(f"已輸出 {len(rows)} 筆站點至：{CSV_PATH}")


if __name__ == "__main__":
    main()
