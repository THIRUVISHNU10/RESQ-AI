from pathlib import Path
from typing import Any, Dict, Optional

import piexif
from PIL import ExifTags, Image


def _rational_to_float(val: Any) -> float:
    if isinstance(val, tuple) and len(val) == 2:
        num, den = val
        return float(num) / float(den) if den else 0.0
    return float(val)


def _dms_to_decimal(dms: Any, ref: str) -> Optional[float]:
    try:
        deg = _rational_to_float(dms[0])
        minutes = _rational_to_float(dms[1])
        seconds = _rational_to_float(dms[2])
        dec = deg + minutes / 60.0 + seconds / 3600.0
        if str(ref).upper() in ("S", "W"):
            dec = -dec
        return round(dec, 7)
    except Exception:
        return None


def extract_exif_metadata(image_path: str | Path) -> Dict[str, Any]:
    """Extracts GPS coordinates, altitude, focal length, and image dimensions from EXIF."""
    result: Dict[str, Any] = {}
    path = Path(image_path)
    if not path.exists():
        return result

    try:
        with Image.open(path) as img:
            result["image_width"], result["image_height"] = img.size
            exif_bytes = img.info.get("exif")
            if exif_bytes:
                exif_dict = piexif.load(exif_bytes)
                gps_ifd = exif_dict.get("GPS", {})
                if gps_ifd:
                    lat = gps_ifd.get(piexif.GPSIFD.GPSLatitude)
                    lat_ref = gps_ifd.get(piexif.GPSIFD.GPSLatitudeRef, b"N")
                    lon = gps_ifd.get(piexif.GPSIFD.GPSLongitude)
                    lon_ref = gps_ifd.get(piexif.GPSIFD.GPSLongitudeRef, b"E")
                    alt = gps_ifd.get(piexif.GPSIFD.GPSAltitude)
                    alt_ref = gps_ifd.get(piexif.GPSIFD.GPSAltitudeRef, 0)

                    if isinstance(lat_ref, bytes):
                        lat_ref = lat_ref.decode(errors="ignore")
                    if isinstance(lon_ref, bytes):
                        lon_ref = lon_ref.decode(errors="ignore")

                    if lat and lon:
                        dec_lat = _dms_to_decimal(lat, lat_ref)
                        dec_lon = _dms_to_decimal(lon, lon_ref)
                        if dec_lat is not None and dec_lon is not None:
                            result["gps_lat"] = dec_lat
                            result["gps_lon"] = dec_lon
                    if alt is not None:
                        alt_val = _rational_to_float(alt)
                        if alt_ref == 1:
                            alt_val = -alt_val
                        result["gps_alt"] = round(alt_val, 2)

                exif_ifd = exif_dict.get("Exif", {})
                if piexif.ExifIFD.FocalLength in exif_ifd:
                    result["focal_length_mm"] = round(
                        _rational_to_float(exif_ifd[piexif.ExifIFD.FocalLength]), 2
                    )
                if piexif.ExifIFD.DateTimeOriginal in exif_ifd:
                    dt = exif_ifd[piexif.ExifIFD.DateTimeOriginal]
                    result["datetime_original"] = (
                        dt.decode(errors="ignore") if isinstance(dt, bytes) else str(dt)
                    )
            else:
                raw_exif = img.getexif()
                if raw_exif:
                    for tag_id, value in raw_exif.items():
                        tag_name = ExifTags.TAGS.get(tag_id, tag_id)
                        if tag_name == "FocalLength":
                            result["focal_length_mm"] = round(float(value), 2)
    except Exception as exc:
        result["exif_warning"] = str(exc)

    return result


def _decimal_to_dms_rational(deg: float):
    abs_deg = abs(deg)
    d = int(abs_deg)
    m_float = (abs_deg - d) * 60.0
    m = int(m_float)
    s = round((m_float - m) * 60.0 * 10000)
    return ((d, 1), (m, 1), (s, 10000))


def embed_gps_exif(
    image_path: str | Path,
    lat: float,
    lon: float,
    alt: float,
    focal_length_mm: float = 24.0,
) -> None:
    """Writes valid WGS84 GPS and focal length EXIF tags into a JPEG image."""
    path = Path(image_path)
    if path.suffix.lower() not in {".jpg", ".jpeg"}:
        return

    gps_ifd = {
        piexif.GPSIFD.GPSVersionID: (2, 3, 0, 0),
        piexif.GPSIFD.GPSLatitudeRef: b"N" if lat >= 0 else b"S",
        piexif.GPSIFD.GPSLatitude: _decimal_to_dms_rational(lat),
        piexif.GPSIFD.GPSLongitudeRef: b"E" if lon >= 0 else b"W",
        piexif.GPSIFD.GPSLongitude: _decimal_to_dms_rational(lon),
        piexif.GPSIFD.GPSAltitudeRef: 0 if alt >= 0 else 1,
        piexif.GPSIFD.GPSAltitude: (int(round(abs(alt) * 100)), 100),
    }
    exif_ifd = {
        piexif.ExifIFD.FocalLength: (int(round(focal_length_mm * 100)), 100),
    }
    exif_bytes = piexif.dump({"GPS": gps_ifd, "Exif": exif_ifd})
    with Image.open(path) as img:
        img.save(path, format="JPEG", exif=exif_bytes, quality=92)
