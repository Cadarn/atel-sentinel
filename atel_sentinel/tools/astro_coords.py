"""Astropy coordinate validation, conversion, and HEALPix spatial indexing tool."""

import re
from typing import Optional, List
from loguru import logger
from astropy.coordinates import SkyCoord
import astropy.units as u
from atel_sentinel.models.coordinate import SkyCoordinate


def parse_and_validate_coordinates(raw_text: str) -> Optional[SkyCoordinate]:
    """
    Parses a free-text coordinate string into a fully validated SkyCoordinate model.
    Supports:
      - '14:03:38.58 +54:18:42.1'
      - '23h 24m 17.5s -33d 08m 45s'
      - '18:20:21.94, +07:11:07.3'
      - 'RA = 14:03:38.58, Dec = +54:18:42.1'
    """
    if not raw_text or not raw_text.strip():
        return None

    cleaned = re.sub(r'(?i)(RA\s*[:=\(]?(?:J2000|ICRS)?\s*\)?\s*[:=]?\s*|Dec\s*[:=\(]?(?:J2000|ICRS)?\s*\)?\s*[:=]?\s*)', ' ', raw_text)
    cleaned = re.sub(r'(?i)\(J2000\)', ' ', cleaned)
    cleaned = re.sub(r'(?i)\(ICRS\)', ' ', cleaned)
    cleaned = cleaned.replace(',', ' ').strip()
    cleaned = re.sub(r'\s+', ' ', cleaned)
    
    coord = None
    # 1. Try hours/degrees sexagesimal
    try:
        coord = SkyCoord(cleaned, unit=(u.hourangle, u.deg), frame='icrs')
    except Exception:
        # 2. Try decimal degrees
        try:
            coord = SkyCoord(cleaned, unit=(u.deg, u.deg), frame='icrs')
        except Exception:
            try:
                coord = SkyCoord(cleaned, frame='icrs')
            except Exception as e:
                logger.debug(f"Coordinate parse failed for '{cleaned}': {e}")
                return None

    if coord is None:
        return None

    ra_deg = float(coord.ra.deg)
    dec_deg = float(coord.dec.deg)
    
    # Galactic coordinates
    galactic = coord.galactic
    gal_l = float(galactic.l.deg)
    gal_b = float(galactic.b.deg)
    
    ra_sex = coord.ra.to_string(unit=u.hourangle, sep=':', precision=2, pad=True)
    dec_sex = coord.dec.to_string(unit=u.deg, sep=':', precision=2, alwayssign=True, pad=True)
    
    healpix_idx = calculate_approx_healpix(ra_deg, dec_deg, nside=64)

    return SkyCoordinate(
        raw_text=raw_text.strip(),
        ra_sexagesimal=ra_sex,
        dec_sexagesimal=dec_sex,
        ra_deg=round(ra_deg, 6),
        dec_deg=round(dec_deg, 6),
        galactic_l_deg=round(gal_l, 4),
        galactic_b_deg=round(gal_b, 4),
        healpix_idx_nside64=healpix_idx,
        coord_frame="ICRS"
    )


def extract_coordinates_from_text(text: str) -> List[SkyCoordinate]:
    """Scans text for all coordinate patterns and returns parsed SkyCoordinate objects."""
    found = []
    # Pattern 1: RA: XX:XX:XX.X, Dec: [+-]XX:XX:XX.X
    p1 = re.findall(r'(?:RA\s*[:=\(]?(?:J2000|ICRS)?\s*\)?\s*[:=]?\s*[\d:hms.]+\s*[,;]?\s*Dec\s*[:=\(]?(?:J2000|ICRS)?\s*\)?\s*[:=]?\s*[+-]?[\d:dms.]+)', text, re.IGNORECASE)
    for m in p1:
        c = parse_and_validate_coordinates(m)
        if c:
            found.append(c)

    # Pattern 2: (RA, Dec) = (XXh XXm XXs, [+-]XXd XXm XXs)
    p2 = re.findall(r'[\d]{1,2}h\s*[\d]{1,2}m\s*[\d.]+\s*s?\s*[,;]?\s*[+-][\d]{1,2}d\s*[\d]{1,2}m\s*[\d.]+\s*s?', text, re.IGNORECASE)
    for m in p2:
        c = parse_and_validate_coordinates(m)
        if c and c.ra_deg not in [x.ra_deg for x in found]:
            found.append(c)

    # Pattern 3: XX:XX:XX.X [+-]XX:XX:XX.X
    p3 = re.findall(r'\b\d{2}:\d{2}:\d{2}(?:\.\d+)?\s*[,;]?\s*[+-]\d{2}:\d{2}:\d{2}(?:\.\d+)?\b', text)
    for m in p3:
        c = parse_and_validate_coordinates(m)
        if c and c.ra_deg not in [x.ra_deg for x in found]:
            found.append(c)

    return found


def calculate_approx_healpix(ra_deg: float, dec_deg: float, nside: int = 64) -> int:
    """Calculate standard HEALPix pixel index (Ring scheme) for given (RA, Dec)."""
    import math
    theta = math.radians(90.0 - dec_deg)
    phi = math.radians(ra_deg)
    
    z = math.cos(theta)
    za = abs(z)
    tt = (phi / (0.5 * math.pi)) % 4.0
    
    if za <= 2.0 / 3.0:
        jp = int(nside * (0.5 + tt - 0.75 * z))
        jm = int(nside * (0.5 + tt + 0.75 * z))
        ir = nside + 1 + jp - jm
        kshift = 1 - (ir & 1)
        ip = int((jp + jm - nside + kshift + 1) / 2) + 1
        if ip > 4 * nside:
            ip -= 4 * nside
        return int(2 * nside * (nside - 1) + (ir - nside) * 4 * nside + ip - 1)
    else:
        tp = tt - math.floor(tt)
        tmp = nside * math.sqrt(3.0 * (1.0 - za))
        jp = int(tp * tmp)
        jm = int((1.0 - tp) * tmp)
        ir = jp + jm + 1
        ip = int(tt * ir) + 1
        if ip > 4 * ir:
            ip -= 4 * ir
        if z > 0:
            return int(2 * ir * (ir - 1) + ip - 1)
        else:
            return int(12 * nside * nside - 2 * ir * (ir + 1) + ip - 1)


def angular_separation_arcmin(ra1_deg: float, dec1_deg: float, ra2_deg: float, dec2_deg: float) -> float:
    """Compute angular separation in arcminutes between two sky positions."""
    c1 = SkyCoord(ra=ra1_deg * u.deg, dec=dec1_deg * u.deg, frame='icrs')
    c2 = SkyCoord(ra=ra2_deg * u.deg, dec=dec2_deg * u.deg, frame='icrs')
    return float(c1.separation(c2).arcminute)
