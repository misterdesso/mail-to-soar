"""
Parse vendor alert emails to extract FQID, severity, and IoCs.

Designed for use as a Google SecOps SOAR custom action.
Can also run standalone for testing: pipe email body text via stdin.
"""

import json
import re
import sys
from ipaddress import IPv4Address, IPv4Network, AddressValueError


FQID_PATTERN = re.compile(
    r"FQID:\s*([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){3})"
)
SEVERITY_PATTERN = re.compile(
    r"Severity:\s*(Critical|High|Medium|Low|Informational)", re.IGNORECASE
)
ALERT_TITLE_PATTERN = re.compile(r"Alert Title:\s*(.+)")
DESCRIPTION_PATTERN = re.compile(
    r"Description:\s*(.*)", re.DOTALL
)

IPV4_PATTERN = re.compile(
    r"\b((?:\d{1,3}\.){3}\d{1,3})\b"
)
IPV6_PATTERN = re.compile(
    r"\b((?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}|"
    r"(?:[0-9a-fA-F]{1,4}:){1,7}:|"
    r"(?:[0-9a-fA-F]{1,4}:){1,6}:[0-9a-fA-F]{1,4}|"
    r"(?:[0-9a-fA-F]{1,4}:){1,5}(?::[0-9a-fA-F]{1,4}){1,2}|"
    r"(?:[0-9a-fA-F]{1,4}:){1,4}(?::[0-9a-fA-F]{1,4}){1,3}|"
    r"(?:[0-9a-fA-F]{1,4}:){1,3}(?::[0-9a-fA-F]{1,4}){1,4}|"
    r"(?:[0-9a-fA-F]{1,4}:){1,2}(?::[0-9a-fA-F]{1,4}){1,5}|"
    r"[0-9a-fA-F]{1,4}:(?::[0-9a-fA-F]{1,4}){1,6}|"
    r":(?::[0-9a-fA-F]{1,4}){1,7})\b"
)
DOMAIN_PATTERN = re.compile(
    r"(?:Domain|domain):\s*([a-zA-Z0-9](?:[a-zA-Z0-9\-]*[a-zA-Z0-9])?(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9\-]*[a-zA-Z0-9])?)*\.[a-zA-Z]{2,})"
)
URL_PATTERN = re.compile(r"https?://[^\s<>\"'\r\n]+")
MD5_PATTERN = re.compile(r"\b([a-fA-F0-9]{32})\b")
SHA1_PATTERN = re.compile(r"\b([a-fA-F0-9]{40})\b")
SHA256_PATTERN = re.compile(r"\b([a-fA-F0-9]{64})\b")


_EXCLUDED_NETWORKS = [
    IPv4Network("10.0.0.0/8"),
    IPv4Network("172.16.0.0/12"),
    IPv4Network("192.168.0.0/16"),
    IPv4Network("127.0.0.0/8"),
    IPv4Network("169.254.0.0/16"),
]


def is_public_ipv4(ip_str: str) -> bool:
    try:
        ip = IPv4Address(ip_str)
    except (AddressValueError, ValueError):
        return False
    return not any(ip in net for net in _EXCLUDED_NETWORKS)


def normalize_body(raw_body: str) -> str:
    body = raw_body.replace("\\r\\n", "\n").replace("\r\n", "\n").replace("\r", "\n")
    return body


def unwrap_hash_lines(body: str) -> str:
    """Handle hashes that are split across lines by the mail client."""
    body = re.sub(
        r"(Hash\s*\(SHA256\):)\s*\n\s*",
        r"\1 ",
        body,
    )
    body = re.sub(
        r"(Hash\s*\(SHA1\):)\s*\n\s*",
        r"\1 ",
        body,
    )
    body = re.sub(
        r"(Hash\s*\(MD5\):)\s*\n\s*",
        r"\1 ",
        body,
    )
    return body


def extract_fqid(body: str) -> str | None:
    match = FQID_PATTERN.search(body)
    return match.group(1) if match else None


def extract_severity(body: str) -> str | None:
    match = SEVERITY_PATTERN.search(body)
    if not match:
        return None
    severity = match.group(1)
    if severity.lower() == "informational":
        return "Informative"
    return severity.capitalize()


def extract_alert_title(body: str) -> str | None:
    match = ALERT_TITLE_PATTERN.search(body)
    return match.group(1).strip() if match else None


def extract_description(body: str) -> str | None:
    match = DESCRIPTION_PATTERN.search(body)
    if not match:
        return None
    desc = match.group(1).strip()
    desc = " ".join(desc.split())
    return desc if desc else None


def extract_ipv4(body: str) -> list[str]:
    candidates = IPV4_PATTERN.findall(body)
    seen = set()
    results = []
    for ip in candidates:
        if ip not in seen and is_public_ipv4(ip):
            seen.add(ip)
            results.append(ip)
    return results


def extract_ipv6(body: str) -> list[str]:
    candidates = IPV6_PATTERN.findall(body)
    seen = set()
    results = []
    for ip in candidates:
        if ip not in seen:
            seen.add(ip)
            results.append(ip)
    return results


def extract_domains(body: str) -> list[str]:
    candidates = DOMAIN_PATTERN.findall(body)
    seen = set()
    results = []
    for domain in candidates:
        domain_lower = domain.lower()
        if domain_lower not in seen:
            seen.add(domain_lower)
            results.append(domain_lower)
    return results


def extract_urls(body: str) -> list[str]:
    candidates = URL_PATTERN.findall(body)
    seen = set()
    results = []
    for url in candidates:
        url = url.rstrip(".,;:)")
        if url not in seen:
            seen.add(url)
            results.append(url)
    return results


def extract_hashes(body: str) -> dict[str, list[str]]:
    sha256_list = list(dict.fromkeys(SHA256_PATTERN.findall(body)))
    sha256_set = set(sha256_list)

    sha1_candidates = SHA1_PATTERN.findall(body)
    sha1_list = []
    sha1_set = set()
    for h in sha1_candidates:
        if h not in sha1_set and not any(h in s for s in sha256_set):
            sha1_set.add(h)
            sha1_list.append(h)

    md5_candidates = MD5_PATTERN.findall(body)
    md5_list = []
    md5_set = set()
    for h in md5_candidates:
        if h not in md5_set and h not in sha1_set and not any(h in s for s in sha256_set):
            md5_set.add(h)
            md5_list.append(h)

    return {
        "md5": [h.lower() for h in md5_list],
        "sha1": [h.lower() for h in sha1_list],
        "sha256": [h.lower() for h in sha256_list],
    }


def parse_vendor_email(raw_body: str) -> dict:
    body = normalize_body(raw_body)
    body = unwrap_hash_lines(body)

    fqid = extract_fqid(body)
    severity = extract_severity(body)
    alert_title = extract_alert_title(body)
    description = extract_description(body)
    hashes = extract_hashes(body)

    return {
        "parse_success": fqid is not None,
        "fqid": fqid,
        "severity": severity,
        "alert_title": alert_title,
        "description": description,
        "iocs": {
            "ipv4": extract_ipv4(body),
            "ipv6": extract_ipv6(body),
            "domains": extract_domains(body),
            "urls": extract_urls(body),
            **hashes,
        },
    }


def resolve_environment(fqid: str | None, fqid_map: dict[str, str]) -> str:
    if not fqid:
        return "UNMAPPED"
    return fqid_map.get(fqid, "UNMAPPED")


def main():
    import argparse

    parser = argparse.ArgumentParser(description="Parse vendor alert email body")
    parser.add_argument(
        "--fqid-map",
        type=str,
        default=None,
        help="Path to FQID→environment JSON mapping file",
    )
    args = parser.parse_args()

    raw_body = sys.stdin.read()
    result = parse_vendor_email(raw_body)

    if args.fqid_map:
        with open(args.fqid_map) as f:
            fqid_map = json.load(f)
        result["environment"] = resolve_environment(result["fqid"], fqid_map)

    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
