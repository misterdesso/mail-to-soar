"""Tests for the vendor email parser and environment resolver."""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from parse_vendor_email import (
    parse_vendor_email,
    resolve_environment,
    is_public_ipv4,
    normalize_body,
    extract_fqid,
    extract_hashes,
)

FIXTURES = Path(__file__).resolve().parent / "fixtures"
CONFIG = Path(__file__).resolve().parent.parent / "config"


def load_fixture(name: str) -> str:
    return (FIXTURES / name).read_text()


def load_fqid_map() -> dict:
    return json.loads((CONFIG / "fqid_env_map.example.json").read_text())


class TestHappyPath:
    def setup_method(self):
        self.result = parse_vendor_email(load_fixture("email_happy_path.txt"))

    def test_parse_success(self):
        assert self.result["parse_success"] is True

    def test_fqid_extracted(self):
        assert self.result["fqid"] == "MOH.HQ.MAIN.PROJ001"

    def test_severity(self):
        assert self.result["severity"] == "High"

    def test_alert_title(self):
        assert self.result["alert_title"] == "Suspicious Outbound C2 Traffic"

    def test_ipv4_public_only(self):
        ips = self.result["iocs"]["ipv4"]
        assert "203.0.113.45" in ips
        assert "198.51.100.12" in ips
        assert "10.0.1.55" not in ips

    def test_domains(self):
        domains = self.result["iocs"]["domains"]
        assert "malware-c2.example.com" in domains
        assert "exfil-drop.example.net" in domains

    def test_urls(self):
        urls = self.result["iocs"]["urls"]
        assert "https://malware-c2.example.com/beacon/config.bin" in urls

    def test_sha256(self):
        hashes = self.result["iocs"]["sha256"]
        assert "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855" in hashes

    def test_md5(self):
        hashes = self.result["iocs"]["md5"]
        assert "d41d8cd98f00b204e9800998ecf8427e" in hashes

    def test_md5_not_in_sha256(self):
        md5s = self.result["iocs"]["md5"]
        sha256s = self.result["iocs"]["sha256"]
        for m in md5s:
            for s in sha256s:
                assert m not in s or m == s

    def test_description(self):
        assert "Outbound traffic" in self.result["description"]
        assert "Immediate containment recommended" in self.result["description"]


class TestWrappedHash:
    def setup_method(self):
        self.result = parse_vendor_email(load_fixture("email_wrapped_hash.txt"))

    def test_parse_success(self):
        assert self.result["parse_success"] is True

    def test_fqid(self):
        assert self.result["fqid"] == "MHA.SPF.CID.PROJ042"

    def test_severity_critical(self):
        assert self.result["severity"] == "Critical"

    def test_sha256_unwrapped(self):
        hashes = self.result["iocs"]["sha256"]
        assert "aabbccdd11223344556677889900aabbccdd11223344556677889900aabbccdd" in hashes

    def test_md5(self):
        hashes = self.result["iocs"]["md5"]
        assert "11223344556677889900aabbccddeeff" in hashes

    def test_domain(self):
        assert "dropper-stage.example.org" in self.result["iocs"]["domains"]

    def test_url(self):
        assert "https://dropper-stage.example.org/payload/stage2.exe" in self.result["iocs"]["urls"]


class TestMissingFqid:
    def setup_method(self):
        self.result = parse_vendor_email(load_fixture("email_missing_fqid.txt"))

    def test_parse_failure(self):
        assert self.result["parse_success"] is False

    def test_fqid_none(self):
        assert self.result["fqid"] is None

    def test_still_extracts_severity(self):
        assert self.result["severity"] == "Medium"

    def test_still_extracts_iocs(self):
        assert "198.51.100.77" in self.result["iocs"]["ipv4"]
        assert "suspicious-dns.example.com" in self.result["iocs"]["domains"]

    def test_still_extracts_urls(self):
        assert "https://suspicious-dns.example.com/exfil?data=encoded" in self.result["iocs"]["urls"]


class TestEmptyBody:
    def setup_method(self):
        self.result = parse_vendor_email(load_fixture("email_empty.txt"))

    def test_parse_failure(self):
        assert self.result["parse_success"] is False

    def test_empty_iocs(self):
        iocs = self.result["iocs"]
        assert iocs["ipv4"] == []
        assert iocs["ipv6"] == []
        assert iocs["domains"] == []
        assert iocs["urls"] == []
        assert iocs["md5"] == []
        assert iocs["sha1"] == []
        assert iocs["sha256"] == []

    def test_no_severity(self):
        assert self.result["severity"] is None

    def test_no_alert_title(self):
        assert self.result["alert_title"] is None


class TestIPFiltering:
    def test_private_10x_excluded(self):
        assert not is_public_ipv4("10.0.0.1")
        assert not is_public_ipv4("10.255.255.255")

    def test_private_172x_excluded(self):
        assert not is_public_ipv4("172.16.0.1")
        assert not is_public_ipv4("172.31.255.255")

    def test_private_192168_excluded(self):
        assert not is_public_ipv4("192.168.0.1")
        assert not is_public_ipv4("192.168.255.255")

    def test_loopback_excluded(self):
        assert not is_public_ipv4("127.0.0.1")

    def test_public_ip_included(self):
        assert is_public_ipv4("203.0.113.45")
        assert is_public_ipv4("198.51.100.12")
        assert is_public_ipv4("8.8.8.8")

    def test_invalid_ip(self):
        assert not is_public_ipv4("999.999.999.999")
        assert not is_public_ipv4("not_an_ip")


class TestEnvironmentResolver:
    def setup_method(self):
        self.fqid_map = load_fqid_map()

    def test_known_fqid(self):
        assert resolve_environment("MOH.HQ.MAIN.PROJ001", self.fqid_map) == "MOH-Production"

    def test_another_known_fqid(self):
        assert resolve_environment("GovTech.CSG.CDOI.GCSOC", self.fqid_map) == "GovTech-GCSOC"

    def test_unknown_fqid(self):
        assert resolve_environment("UNKNOWN.AGENCY.SUB.PROJ999", self.fqid_map) == "Vendor-Unmapped"

    def test_none_fqid(self):
        assert resolve_environment(None, self.fqid_map) == "Vendor-Unmapped"

    def test_empty_string_fqid(self):
        assert resolve_environment("", self.fqid_map) == "Vendor-Unmapped"


class TestNormalizeBody:
    def test_crlf_to_lf(self):
        assert normalize_body("line1\r\nline2") == "line1\nline2"

    def test_escaped_crlf(self):
        assert normalize_body("line1\\r\\nline2") == "line1\nline2"

    def test_cr_only(self):
        assert normalize_body("line1\rline2") == "line1\nline2"


class TestHashDedup:
    def test_md5_substring_of_sha256_excluded(self):
        body = "Hash (SHA256): aabbccdd11223344556677889900aabbccdd11223344556677889900aabbccdd"
        hashes = extract_hashes(body)
        assert hashes["sha256"] == ["aabbccdd11223344556677889900aabbccdd11223344556677889900aabbccdd"]
        assert hashes["md5"] == []
