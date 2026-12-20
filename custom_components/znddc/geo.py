"""国内坐标系转换。

云端接口返回的 ``latC / lonC`` 是 GCJ-02（国测局火星坐标，高德/腾讯底图使用），
而 Home Assistant 的设备追踪与地图按 WGS-84（GPS 原始坐标）渲染。
两者在中国大陆会相差数百米，直接把 GCJ-02 坐标交给 HA 会出现“定位偏到别的地方”。

这里只实现集成真正需要的 GCJ-02 -> WGS-84 方向（用标准偏移量反解），
不引入任何第三方依赖。
"""

from __future__ import annotations

import math

# 克拉索夫斯基椭球参数
_A = 6378245.0  # 长半轴
_EE = 0.00669342162296594323  # 偏心率平方


def _out_of_china(lon: float, lat: float) -> bool:
    """粗略判断是否在中国境外，境外坐标无需转换。"""
    return lon < 72.004 or lon > 137.8347 or lat < 0.8293 or lat > 55.8271


def _transform_lat(lon: float, lat: float) -> float:
    ret = -100.0 + 2.0 * lon + 3.0 * lat + 0.2 * lat * lat
    ret += 0.1 * lon * lat + 0.2 * math.sqrt(abs(lon))
    ret += (20.0 * math.sin(6.0 * lon * math.pi) + 20.0 * math.sin(2.0 * lon * math.pi)) / 3.0
    ret += (20.0 * math.sin(lat * math.pi) + 40.0 * math.sin(lat / 3.0 * math.pi)) / 3.0
    ret += (160.0 * math.sin(lat / 12.0 * math.pi) + 320.0 * math.sin(lat * math.pi / 30.0)) / 3.0
    return ret


def _transform_lon(lon: float, lat: float) -> float:
    ret = 300.0 + lon + 2.0 * lat + 0.1 * lon * lon
    ret += 0.1 * lon * lat + 0.1 * math.sqrt(abs(lon))
    ret += (20.0 * math.sin(6.0 * lon * math.pi) + 20.0 * math.sin(2.0 * lon * math.pi)) / 3.0
    ret += (20.0 * math.sin(lon * math.pi) + 40.0 * math.sin(lon / 3.0 * math.pi)) / 3.0
    ret += (150.0 * math.sin(lon / 12.0 * math.pi) + 300.0 * math.sin(lon / 30.0 * math.pi)) / 3.0
    return ret


def gcj02_to_wgs84(lon: float, lat: float) -> tuple[float, float]:
    """GCJ-02 坐标转 WGS-84。

    返回 ``(经度, 纬度)``；中国境外或非法输入时原样返回。
    """
    if lon is None or lat is None:
        return lon, lat
    if _out_of_china(lon, lat):
        return lon, lat

    dlat = _transform_lat(lon - 105.0, lat - 35.0)
    dlon = _transform_lon(lon - 105.0, lat - 35.0)
    radlat = lat / 180.0 * math.pi
    magic = math.sin(radlat)
    magic = 1 - _EE * magic * magic
    sqrtmagic = math.sqrt(magic)
    dlat = (dlat * 180.0) / ((_A * (1 - _EE)) / (magic * sqrtmagic) * math.pi)
    dlon = (dlon * 180.0) / (_A / sqrtmagic * math.cos(radlat) * math.pi)

    # GCJ-02 = WGS-84 + 偏移量，反解时减去一次偏移即可满足一般定位精度。
    return lon - dlon, lat - dlat


def wgs84_osm_url(lon: float | None, lat: float | None) -> str | None:
    """生成 OpenStreetMap（开源网页地图）链接，坐标使用 WGS-84。"""
    if lon is None or lat is None:
        return None
    return (
        "https://www.openstreetmap.org/?mlat="
        f"{lat:.6f}&mlon={lon:.6f}#map=17/{lat:.6f}/{lon:.6f}"
    )
