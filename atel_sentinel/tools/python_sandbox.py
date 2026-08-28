"""Safe sandboxed Python execution engine (Code-as-Action / Pydantic Monty pattern).

Allows the AI Agent to execute deterministic scripts chaining Astropy, DuckDB, LanceDB,
and SIMBAD without multi-roundtrip token overhead.
"""

import sys
import io
import math
from typing import Dict, Any, Optional
from loguru import logger
import astropy.units as u
from astropy.coordinates import SkyCoord
from astropy.cosmology import Planck18

from atel_sentinel.storage.duckdb_store import duckdb_store
from atel_sentinel.storage.lancedb_store import lancedb_store
from atel_sentinel.tools.simbad_resolver import resolve_simbad_source
from atel_sentinel.tools.astro_coords import parse_and_validate_coordinates, angular_separation_arcmin
from atel_sentinel.tools.astropy_unit_tools import convert_astronomical_units, standardize_timing_properties, calculate_luminosity_from_redshift


# Safe built-in functions allowed inside the sandbox
SAFE_BUILTINS = {
    "abs": abs,
    "all": all,
    "any": any,
    "bool": bool,
    "dict": dict,
    "enumerate": enumerate,
    "float": float,
    "int": int,
    "len": len,
    "list": list,
    "map": map,
    "max": max,
    "min": min,
    "pow": pow,
    "range": range,
    "reversed": reversed,
    "round": round,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
    "math": math,
}


def create_safe_environment() -> Dict[str, Any]:
    """Builds an isolated execution namespace with pre-injected astronomical domain functions."""
    return {
        "__builtins__": SAFE_BUILTINS,
        "math": math,
        # Astropy & Math Tools
        "SkyCoord": SkyCoord,
        "Planck18": Planck18,
        "convert_units": convert_astronomical_units,
        "standardize_timing": standardize_timing_properties,
        "calc_luminosity": calculate_luminosity_from_redshift,
        "parse_coords": parse_and_validate_coordinates,
        "calc_separation": angular_separation_arcmin,
        # Database & Vector Tools
        "query_alerts": duckdb_store.query_pulsar_and_flux_alerts,
        "cone_search": duckdb_store.query_cone_search,
        "semantic_search": lancedb_store.semantic_search,
        # Catalog Resolver
        "lookup_simbad": resolve_simbad_source,
    }


def execute_sandboxed_python(code_snippet: str) -> Dict[str, Any]:
    """
    Executes a Python code snippet inside a safe restricted environment.
    Captures standard output and returns variable bindings / output result.
    """
    stdout_buffer = io.StringIO()
    old_stdout = sys.stdout
    sys.stdout = stdout_buffer

    env = create_safe_environment()
    
    try:
        # Prevent dangerous system constructs
        blocked_keywords = ["import os", "import sys", "import subprocess", "__import__", "eval(", "exec(", "open("]
        for kw in blocked_keywords:
            if kw in code_snippet:
                raise ValueError(f"Security error: '{kw}' is not allowed in safe scripting mode.")

        # Execute code in safe scope
        exec(code_snippet, env)
        sys.stdout = old_stdout
        captured_output = stdout_buffer.getvalue().strip()

        # Extract result payload: look for 'result' or 'output' variable if defined
        result_payload = env.get("result", env.get("output", None))
        
        # If result is a Pydantic model or complex object, convert
        if hasattr(result_payload, "model_dump"):
            result_payload = result_payload.model_dump()

        logger.info(f"Successfully executed sandboxed Python script ({len(code_snippet)} chars)")
        return {
            "success": True,
            "stdout": captured_output,
            "result": result_payload,
            "error": None
        }
    except Exception as e:
        sys.stdout = old_stdout
        captured_output = stdout_buffer.getvalue().strip()
        logger.warning(f"Sandboxed Python script execution error: {e}")
        return {
            "success": False,
            "stdout": captured_output,
            "result": None,
            "error": str(e)
        }
