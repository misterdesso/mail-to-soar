"""
Format a SOAR playbook export JSON into readable indented form.

Usage:
    python scripts/format_playbook_export.py <input.json> [output.json]

If output path is omitted, prints to stdout.
If output path is the same as input, overwrites in place.
"""

import json
import sys


def main():
    if len(sys.argv) < 2:
        print("Usage: python format_playbook_export.py <input.json> [output.json]")
        sys.exit(1)

    input_path = sys.argv[1]
    output_path = sys.argv[2] if len(sys.argv) > 2 else None

    with open(input_path) as f:
        data = json.load(f)

    formatted = json.dumps(data, indent=2, ensure_ascii=False)

    if output_path:
        with open(output_path, "w") as f:
            f.write(formatted)
            f.write("\n")
        print(f"Formatted: {input_path} -> {output_path}")
    else:
        print(formatted)


if __name__ == "__main__":
    main()
