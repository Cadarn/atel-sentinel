"""Sample benchmark dataset of historical, real-world, and emerging science Astronomer's Telegrams."""

from typing import List
from atel_sentinel.models.atel import ATelDocument

SAMPLE_ATELS: List[ATelDocument] = [
    ATelDocument(
        telegram_number=16042,
        title="Optical Discovery and Spectroscopic Confirmation of SN 2023ixf in M101",
        published_at="2023-05-19 18:24:00 UTC",
        authors=["K. Itagaki", "S. J. Smartt", "D. J. Wright"],
        subjects=["Supernovae", "Transients", "Optical"],
        raw_text="""
        We report the discovery of a bright new optical transient in the spiral galaxy M101 (NGC 5457).
        The object, designated SN 2023ixf (also reported as ZTF23aabslsp and Gaia23bip), was detected on 2023-05-19.72 UT at an unfiltered magnitude of 14.9.
        
        Coordinates for the transient are:
        RA = 14:03:38.58, Dec = +54:18:42.1 (J2000).
        
        Optical follow-up confirms V = 14.8 +/- 0.1 mag.
        Spectroscopic follow-up obtained with the Liverpool Telescope (SPRAT spectrograph) confirms this is a young Type II core-collapse supernova displaying a blue continuum with prominent flash ionization emission lines of H-alpha, He II, and C IV.
        Referenced: ATel #16040, ATel #16041.
        """,
        url="https://www.astronomerstelegram.org/?read=16042"
    ),
    ATelDocument(
        telegram_number=15432,
        title="MeerKAT Radio Detection of a New Fast Radio Burst FRB 20220610A",
        published_at="2022-06-11 10:15:00 UTC",
        authors=["M. Caleb", "E. Petroff", "B. W. Stappers"],
        subjects=["Fast Radio Bursts", "Radio transients", "Pulsars"],
        raw_text="""
        During routine MeerTRAP observations with the MeerKAT radio telescope array in South Africa on 2022-06-10 at 14:30:12 UTC, we detected an extremely bright, highly dispersed single pulse corresponding to FRB 20220610A.
        
        The pulse was detected at a central frequency of 1284 MHz (L-band) with a peak flux density of 12.4 Jy and a dispersion measure (DM) of 1450.2 pc/cm3.
        
        Best-fit localized coordinates:
        RA (J2000) = 23h 24m 17.5s, Dec (J2000) = -33d 08m 45s (positional uncertainty 2.5 arcsec).
        Multi-wavelength follow-up is strongly encouraged.
        """,
        url="https://www.astronomerstelegram.org/?read=15432"
    ),
    ATelDocument(
        telegram_number=14550,
        title="Swift/XRT and NICER Multi-Wavelength Observations of Galactic Microquasar MAXI J1820+070 in Outburst",
        published_at="2021-04-14 22:10:00 UTC",
        authors=["J. A. Tomsick", "E. Bozzo", "R. Remillard"],
        subjects=["X-ray Binaries", "Black Holes", "Accretion"],
        raw_text="""
        The Neil Gehrels Swift Observatory (Swift/XRT) and NICER on the ISS performed target of opportunity observations of the black hole X-ray binary candidate MAXI J1820+070 (ASASSN-18ey).
        
        The source is located at:
        RA: 18:20:21.94, Dec: +07:11:07.3 (ICRS).
        
        In the 0.5-10 keV band, the source exhibited a high unabsorbed flux of 4.2e-8 erg/cm2/s (150 mCrab), consistent with an active hard-to-soft state transition.
        Timing analysis reveals a strong low-frequency QPO at 0.15 Hz.
        Optical and radio monitoring with the VLA and MeerKAT indicate an associated relativistic jet ejection.
        Referenced ATels: ATel #11418, ATel #11420, ATel #11437.
        """,
        url="https://www.astronomerstelegram.org/?read=14550"
    ),
    ATelDocument(
        telegram_number=11942,
        title="INTEGRAL and Swift Detection of High-Energy Outburst and 9.86s Pulsations from Galactic X-ray Pulsar Swift J0243.6+6124",
        published_at="2018-08-15 14:00:00 UTC",
        authors=["C. Ferrigno", "E. Bozzo", "V. Doroshenko"],
        subjects=["X-ray Pulsars", "Neutron Stars", "High-Energy"],
        raw_text="""
        INTEGRAL/IBIS and Swift observations of the Be/X-ray binary transient Swift J0243.6+6124 detect giant X-ray flaring.
        
        Coordinates: RA = 02:43:40.43, Dec = +61:26:03.8 (J2000).
        
        Timing analysis of Swift/XRT and NICER data clearly detects a spin period of 9.86 s (frequency 0.1014 Hz).
        Binary orbital period is estimated at P_orb = 27.6 days.
        
        In the hard X-ray band (20-60 keV), INTEGRAL measures an intense flux of 240 mCrab.
        Simultaneous optical photometry confirms optical brightening with V = 14.2 mag.
        Referenced ATels: ATel #10809, ATel #10815.
        """,
        url="https://www.astronomerstelegram.org/?read=11942"
    ),
    # Emerging Phenomena Cluster: Fast Blue Optical Transients (FBOTs)
    ATelDocument(
        telegram_number=11727,
        title="ATLAS18qqn (AT2018cow): a fast-evolving, extremely luminous and blue optical transient",
        published_at="2018-06-19 12:00:00 UTC",
        authors=["S. J. Smartt", "D. E. Wright", "K. W. Smith"],
        subjects=["Transients", "Optical", "Unclassified"],
        raw_text="""
        ATLAS discovery of AT2018cow (ATLAS18qqn) on 2018-06-16.24 at g = 14.7 mag.
        Coordinates: RA = 16:16:00.28, Dec = +22:16:04.89 (J2000).
        
        The object rose by >4 magnitudes in under 2 days, showing unprecedented peak luminosity (M_V ~ -20.5) and an extremely blue, featureless continuum with expansion velocities exceeding 0.1c.
        This transient does not match any standard Type Ia or core-collapse supernova template and represents an anomalous fast blue optical transient.
        """,
        url="https://www.astronomerstelegram.org/?read=11727"
    ),
    ATelDocument(
        telegram_number=11737,
        title="Spectroscopic and Swift UVOT follow-up of the fast luminous transient AT2018cow",
        published_at="2018-06-20 20:30:00 UTC",
        authors=["M. R. Drout", "D. Milisavljevic", "R. Margutti"],
        subjects=["Transients", "UV", "Spectroscopy"],
        raw_text="""
        Swift/UVOT and Keck spectroscopy of the anomalous fast blue optical transient AT2018cow confirm UV-bright persistent emission and rapid spectral evolution.
        The lightcurve decay rate is significantly faster than radioactive nickel-56 decay.
        Strong millimeter and radio emission detected by ALMA and VLA suggest central engine driving or shock interaction with dense circumstellar material.
        Referenced: ATel #11727.
        """,
        url="https://www.astronomerstelegram.org/?read=11737"
    )
]


def load_sample_atels() -> List[ATelDocument]:
    """Returns the bundled sample test dataset."""
    return SAMPLE_ATELS
