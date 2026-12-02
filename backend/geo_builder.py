import json
import math
import os
from config import DATA_DIR, INDIA_STATES_SIMPLIFIED

INDIA_2019_GEOJSON = os.path.join(DATA_DIR, "india_states_2019.geojson")

GEO_NAME_NORMALIZE = {
    "Jammu & Kashmir": "Jammu and Kashmir",
    "NCT of Delhi": "Delhi",
    "Andaman & Nicobar Island": "Andaman and Nicobar Islands",
    "Dadara & Nagar Havelli": "Dadra and Nagar Haveli",
}


def _simplify_ring(ring, tolerance=0.05):
    """Lightweight Ramer-Douglas-Peucker simplification for lon/lat rings."""
    if len(ring) <= 4:
        return ring

    def perp_dist(pt, start, end):
        if start == end:
            return math.hypot(pt[0] - start[0], pt[1] - start[1])
        dx = end[0] - start[0]
        dy = end[1] - start[1]
        num = abs(dy * pt[0] - dx * pt[1] + end[0] * start[1] - end[1] * start[0])
        den = math.hypot(dx, dy)
        return num / den if den > 0 else 0.0

    def rdp(pts, eps):
        if len(pts) < 3:
            return pts
        dmax = 0.0
        idx = 0
        for i in range(1, len(pts) - 1):
            d = perp_dist(pts[i], pts[0], pts[-1])
            if d > dmax:
                idx = i
                dmax = d
        if dmax > eps:
            res1 = rdp(pts[: idx + 1], eps)
            res2 = rdp(pts[idx:], eps)
            return res1[:-1] + res2
        return [pts[0], pts[-1]]

    simplified = rdp(ring, tolerance)
    return simplified if len(simplified) >= 3 else ring[:3]


def build_india_svg_map():
    """Convert india_states_2019.geojson into lightweight SVG paths for India map."""
    if os.path.exists(INDIA_STATES_SIMPLIFIED):
        with open(INDIA_STATES_SIMPLIFIED, "r", encoding="utf-8") as f:
            return json.load(f)

    if not os.path.exists(INDIA_2019_GEOJSON):
        return {"width": 600, "height": 680, "states": []}

    with open(INDIA_2019_GEOJSON, "r", encoding="utf-8") as f:
        geo = json.load(f)

    # Bounding box for India: lon 68..97.5, lat 6.5..37.5
    min_lon, max_lon = 67.8, 97.6
    min_lat, max_lat = 6.5, 37.3
    cos_mid = math.cos(math.radians(22.0))
    width = 620.0
    lon_span = (max_lon - min_lon) * cos_mid
    lat_span = max_lat - min_lat
    scale = (width - 40.0) / lon_span
    height = lat_span * scale + 40.0

    def project(lon, lat):
        x = 20.0 + (lon - min_lon) * cos_mid * scale
        y = 20.0 + (max_lat - lat) * scale
        return round(x, 1), round(y, 1)

    grouped = {}
    for feat in geo.get("features", []):
        props = feat.get("properties", {})
        raw_name = props.get("ST_NM", "")
        state_name = GEO_NAME_NORMALIZE.get(raw_name, raw_name)
        geom = feat.get("geometry") or {}
        gtype = geom.get("type")
        coords = geom.get("coordinates", [])

        polys = []
        if gtype == "Polygon":
            polys = [coords]
        elif gtype == "MultiPolygon":
            polys = coords

        if state_name not in grouped:
            grouped[state_name] = {
                "state": state_name,
                "st_id": props.get("ST_ID", ""),
                "paths": [],
                "points_for_centroid": [],
                "largest_area": 0.0,
                "main_centroid": (0.0, 0.0),
            }

        for poly in polys:
            if not poly:
                continue
            outer = poly[0]
            simp = _simplify_ring(outer, tolerance=0.04)
            if len(simp) < 3:
                continue
            proj_pts = [project(pt[0], pt[1]) for pt in simp]
            # Compute shoelace area in SVG space to locate main polygon centroid
            area = 0.0
            cx = 0.0
            cy = 0.0
            n = len(proj_pts)
            for i in range(n):
                x0, y0 = proj_pts[i]
                x1, y1 = proj_pts[(i + 1) % n]
                cross = x0 * y1 - x1 * y0
                area += cross
                cx += (x0 + x1) * cross
                cy += (y0 + y1) * cross
            abs_area = abs(area) * 0.5
            if abs_area > 0:
                cx /= (3.0 * area)
                cy /= (3.0 * area)
            else:
                cx = sum(p[0] for p in proj_pts) / n
                cy = sum(p[1] for p in proj_pts) / n

            if abs_area > grouped[state_name]["largest_area"]:
                grouped[state_name]["largest_area"] = abs_area
                grouped[state_name]["main_centroid"] = (round(cx, 1), round(cy, 1))

            d = "M" + "L".join(f"{p[0]},{p[1]}" for p in proj_pts) + "Z"
            grouped[state_name]["paths"].append(d)

    states_out = []
    for name, info in sorted(grouped.items()):
        if not info["paths"]:
            continue
        states_out.append({
            "state": name,
            "st_id": info["st_id"],
            "d": " ".join(info["paths"]),
            "cx": info["main_centroid"][0],
            "cy": info["main_centroid"][1],
        })

    result = {
        "width": round(width),
        "height": round(height),
        "states": states_out,
    }
    with open(INDIA_STATES_SIMPLIFIED, "w", encoding="utf-8") as f:
        json.dump(result, f)
    return result


if __name__ == "__main__":
    res = build_india_svg_map()
    print(f"Built SVG map: {len(res['states'])} states, size {res['width']}x{res['height']}")
