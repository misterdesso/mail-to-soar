"""
Parse Email

Parses alert email body to extract FQID, severity, alert title, description, and IoCs (IP addresses, domains, URLs, hashes).

Parameters:
    Email Body (str): The plaintext body of the vendor email (from orig_body or orig_text_body)

Returns:
    JSON result with parse_success, fqid, severity, alert_title, description, iocs
"""

from SiemplifyAction import SiemplifyAction # pyright: ignore[reportMissingImports]
from SiemplifyUtils import output_handler # pyright: ignore[reportMissingImports]

import re
from ipaddress import IPv4Address, IPv4Network, AddressValueError

SCRIPT_NAME = "M2S Tools_Parse Vendor Email"

_EXCLUDED_NETWORKS = [
    IPv4Network("10.0.0.0/8"),
    IPv4Network("172.16.0.0/12"),
    IPv4Network("192.168.0.0/16"),
    IPv4Network("127.0.0.0/8"),
    IPv4Network("169.254.0.0/16"),
]

FQID_PATTERN = re.compile(
    r"FQID:\s*([A-Za-z0-9_-]+(?:\.[A-Za-z0-9_-]+){3})"
)
SEVERITY_PATTERN = re.compile(
    r"Severity:\s*(Critical|High|Medium|Low|Informational)", re.IGNORECASE
)
ALERT_TITLE_PATTERN = re.compile(r"Alert Title:\s*(.+)")
DESCRIPTION_PATTERN = re.compile(r"Description:\s*(.*)", re.DOTALL)
IPV4_PATTERN = re.compile(r"\b((?:\d{1,3}\.){3}\d{1,3})\b")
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
    r"(?:Domain|domain):\s*([a-zA-Z0-9](?:[a-zA-Z0-9\-]*[a-zA-Z0-9])?"
    r"(?:\.[a-zA-Z0-9](?:[a-zA-Z0-9\-]*[a-zA-Z0-9])?)*\.[a-zA-Z]{2,})"
)
URL_PATTERN = re.compile(r"https?://[^\s<>\"'\r\n]+")
MD5_PATTERN = re.compile(r"\b([a-fA-F0-9]{32})\b")
SHA1_PATTERN = re.compile(r"\b([a-fA-F0-9]{40})\b")
SHA256_PATTERN = re.compile(r"\b([a-fA-F0-9]{64})\b")


def is_public_ipv4(ip_str):
    try:
        ip = IPv4Address(ip_str)
    except (AddressValueError, ValueError):
        return False
    return not any(ip in net for net in _EXCLUDED_NETWORKS)


def normalize_body(raw_body):
    body = raw_body.replace("\\r\\n", "\n").replace(
        "\r\n", "\n").replace("\r", "\n")
    return body


def unwrap_hash_lines(body):
    body = re.sub(r"(Hash\s*\(SHA256\):)\s*\n\s*", r"\1 ", body)
    body = re.sub(r"(Hash\s*\(SHA1\):)\s*\n\s*", r"\1 ", body)
    body = re.sub(r"(Hash\s*\(MD5\):)\s*\n\s*", r"\1 ", body)
    return body


def extract_ipv4(body):
    candidates = IPV4_PATTERN.findall(body)
    seen = set()
    results = []
    for ip in candidates:
        if ip not in seen and is_public_ipv4(ip):
            seen.add(ip)
            results.append(ip)
    return results


def extract_ipv6(body):
    candidates = IPV6_PATTERN.findall(body)
    return list(dict.fromkeys(candidates))


def extract_domains(body):
    candidates = DOMAIN_PATTERN.findall(body)
    seen = set()
    results = []
    for domain in candidates:
        domain_lower = domain.lower()
        if domain_lower not in seen:
            seen.add(domain_lower)
            results.append(domain_lower)
    return results


def extract_urls(body):
    candidates = URL_PATTERN.findall(body)
    seen = set()
    results = []
    for url in candidates:
        url = url.rstrip(".,;:)")
        if url not in seen:
            seen.add(url)
            results.append(url)
    return results


def extract_hashes(body):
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


@output_handler
def main():
    siemplify = SiemplifyAction()
    siemplify.script_name = SCRIPT_NAME

    email_body = siemplify.parameters.get("Email Body", "")

    body = normalize_body(email_body)
    body = unwrap_hash_lines(body)

    fqid_match = FQID_PATTERN.search(body)
    fqid = fqid_match.group(1) if fqid_match else None

    severity_match = SEVERITY_PATTERN.search(body)
    severity = None
    if severity_match:
        sev = severity_match.group(1)
        severity = "Informative" if sev.lower() == "informational" else sev.capitalize()

    title_match = ALERT_TITLE_PATTERN.search(body)
    alert_title = title_match.group(1).strip() if title_match else None

    desc_match = DESCRIPTION_PATTERN.search(body)
    description = None
    if desc_match:
        desc = desc_match.group(1).strip()
        description = " ".join(desc.split()) if desc else None

    hashes = extract_hashes(body)

    result = {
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
            "md5": hashes["md5"],
            "sha1": hashes["sha1"],
            "sha256": hashes["sha256"],
        },
    }

    siemplify.result.add_result_json(result)

    if result["parse_success"]:
        output_message = (
            f"Parse success. FQID: {fqid}, Severity: {severity}, IoC count: {sum(len(v) for v in result['iocs'].values())}"
        )
        siemplify.end(output_message, "true")
    else:
        output_message = "Parse complete but FQID not found in email body."
        siemplify.end(output_message, "false")


if __name__ == "__main__":
    main()
