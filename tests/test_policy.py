import argparse
import hashlib
import ipaddress as ip
import json
import os
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import activate
import build


class PolicyTests(unittest.TestCase):
    def test_wireguard_complement(self):
        direct = [ip.IPv4Network("13.107.136.0/22")]
        local = [ip.IPv4Network("198.51.100.1/32")]
        tunnel = list(build.wireguard_destinations(direct, local))
        for address in ("13.107.136.1", "198.51.100.1", "192.168.0.1"):
            self.assertFalse(any(ip.IPv4Address(address) in n for n in tunnel))
        for address in ("13.107.135.255", "13.107.140.0", "8.8.8.8"):
            self.assertTrue(any(ip.IPv4Address(address) in n for n in tunnel))

    def test_exact_allocation_and_incomplete_feed(self):
        data = "2|apnic|test|1|start|end|zone\napnic|CN|ipv4|1.0.1.0|768|date|allocated\n"
        nets = build.china_networks(data)
        self.assertEqual(sum(n.num_addresses for n in nets), 768)
        self.assertEqual(nets[-1].broadcast_address, ip.ip_address("1.0.3.255"))
        with self.assertRaises(ValueError):
            build.china_networks(data.replace("|1|start", "|2|start"))

    def test_microsoft_scope_and_no_auth(self):
        record = {"serviceArea": "SharePoint", "category": "Optimize",
                  "ips": ["13.107.136.0/22", "2603:1000::/24"]}
        other = dict(record, serviceArea="Common", ips=["40.0.0.0/8"])
        ms = build.microsoft_networks(json.dumps([other, record]))
        policy = build.compile_policy("compact", "223.5.5.5", [], ms, [])
        self.assertEqual(policy["direct-ipv4.txt"], "13.107.136.0/22\n")
        self.assertIn("net_gateway", policy["openvpn-routes.conf"])
        self.assertNotIn("microsoftonline", policy["split-dns.conf"])
        self.assertNotIn("sharepoint", build.compile_policy("compact", "1.1.1.1", [], [], [])["split-dns.conf"])

    def test_domains_are_data_and_suffixes_are_unique(self):
        raw = "server=/cn/1.1.1.1\nserver=/a.cn/1.1.1.1\nserver=/example.com/1.1.1.1\n"
        names = build.china_domains(raw)
        rules = build.compile_policy("full", "223.5.5.5", [], [], names)["direct-domains.txt"]
        self.assertEqual(rules.splitlines(), ["+.cn", "+.example.com"])
        with self.assertRaises(ValueError):
            build.china_domains(raw + "conf-file=/unexpected\n")

    def test_failed_feed_preserves_archive(self):
        with tempfile.TemporaryDirectory() as temp:
            dest = Path(temp) / "policy.zip"
            dest.write_bytes(b"previous")
            args = argparse.Namespace(output=dest, profile="compact")
            with patch.object(build, "fetch", return_value="<!doctype html>"), self.assertRaises(ValueError):
                build.build(args)
            self.assertEqual(dest.read_bytes(), b"previous")

    def test_memory_profiles(self):
        with tempfile.TemporaryDirectory() as temp:
            info = Path(temp) / "meminfo"
            info.write_text("MemAvailable: 65536 kB\n")
            activate.check_memory("compact", info)
            with self.assertRaises(RuntimeError):
                activate.check_memory("full", info)
            info.write_text("MemFree: 999999 kB\n")
            with self.assertRaises(RuntimeError):
                activate.check_memory("compact", info)

    @unittest.skipUnless(os.name == "posix" and Path("/proc/meminfo").exists(), "Linux activation")
    def test_generation_switch_noop_and_rollback(self):
        with tempfile.TemporaryDirectory() as tmp:
            root, bundle = Path(tmp) / "rules", Path(tmp) / "bundle.zip"
            def archive(domain):
                files = {"direct-domains.txt": domain.encode(), "direct-ipv4.txt": b"1.0.1.0/24\n"}
                with zipfile.ZipFile(bundle, "w") as z:
                    for name, content in files.items():
                        z.writestr(name, content)
                    z.writestr("manifest.json", json.dumps({"profile": "compact", "files_sha256":
                        {n: hashlib.sha256(data).hexdigest() for n, data in files.items()}}))
            archive("+.cn\n")
            activate.activate(bundle, root, ["true"])
            original = os.readlink(root / "current")
            activate.activate(bundle, root, ["false"])  # unchanged skips service restart
            archive("+.cn\n+.example.com\n")
            with self.assertRaises(subprocess.CalledProcessError):
                activate.activate(bundle, root, ["false"])
            self.assertEqual(os.readlink(root / "current"), original)
            activate.activate(bundle, root, ["true"])
            self.assertEqual(os.readlink(root / "previous"), original)
