"""
Resolve Environment

Resolves FQID to a SOAR environment using the map stored in the M2S Tools integration configuration.

Integration Configuration:
    FQID Environment Map (str): JSON object mapping FQID strings to environment names

Parameters:
    FQID (str): ID extracted from email (4 parts, dot-separated)

Returns:
    JSON result with environment name and mapping status
"""

from SiemplifyAction import SiemplifyAction # pyright: ignore[reportMissingImports]
from SiemplifyUtils import output_handler # pyright: ignore[reportMissingImports]

import json

SCRIPT_NAME = "M2S Tools_Resolve Environment"
FALLBACK_ENVIRONMENT = "UNMAPPED"


@output_handler
def main():
    siemplify = SiemplifyAction()
    siemplify.script_name = SCRIPT_NAME

    fqid = siemplify.parameters.get("FQID", "").strip()

    fqid_map_raw = siemplify.get_configuration("M2S Tools").get(
        "FQID Environment Map", "{}"
    )

    try:
        fqid_map = json.loads(fqid_map_raw)
    except (json.JSONDecodeError, TypeError):
        siemplify.LOGGER.error(
            "Failed to parse 'FQID Environment Map' from integration configuration."
        )
        fqid_map = {}

    if not fqid:
        environment = FALLBACK_ENVIRONMENT
        mapped = False
    elif fqid in fqid_map:
        environment = fqid_map[fqid]
        mapped = True
    else:
        environment = FALLBACK_ENVIRONMENT
        mapped = False

    result = {
        "fqid": fqid if fqid else None,
        "environment": environment,
        "mapped": mapped,
    }

    siemplify.result.add_result_json(result)

    if mapped:
        output_message = f"FQID '{fqid}' resolved to environment: {environment}"
    elif not fqid:
        output_message = f"Missing FQID. Default to: {FALLBACK_ENVIRONMENT}"
    else:
        output_message = f"FQID '{fqid}' not found in environment map. Default to: {FALLBACK_ENVIRONMENT}"

    siemplify.end(output_message, environment)


if __name__ == "__main__":
    main()
