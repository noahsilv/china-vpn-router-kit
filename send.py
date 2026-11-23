"""Send one verified public policy member to an owner-configured SSH alias."""
import argparse
import hashlib
import json
import re
import shlex
import subprocess
import zipfile


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("bundle")
    p.add_argument("alias", help="host alias from your local SSH config")
    p.add_argument("directory", help="absolute private directory containing router scripts")
    modes = p.add_subparsers(dest="mode", required=True)
    dns = modes.add_parser("dns")
    dns.add_argument("main_config")
    dns.add_argument("restart_wrapper")
    sync = modes.add_parser("m365")
    for arg in ("table", "wan", "gateway", "tunnel"):
        sync.add_argument(arg)
    a = p.parse_args()
    if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9.-]*", a.alias) or not a.directory.startswith("/"):
        p.error("use an SSH alias and an absolute directory")
    name = "split-dns.conf" if a.mode == "dns" else "m365-ipv4.txt"
    with zipfile.ZipFile(a.bundle) as z:
        manifest = json.loads(z.read("manifest.json"))
        data = z.read(name)
    digest = hashlib.sha256(data).hexdigest()
    if digest != manifest["files_sha256"][name]:
        p.error("policy checksum mismatch")
    base = a.directory.rstrip("/")
    if a.mode == "dns":
        command = ["env", "DNS_MAIN=" + a.main_config,
                   "DNS_RULE_COUNT=" + str(manifest["dns_suffixes"]),
                   "sh", base + "/install-dns.sh", base, a.restart_wrapper]
    else:
        command = ["sh", base + "/save-sync.sh", base, digest, a.table, a.wan, a.gateway, a.tunnel]
    subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "StrictHostKeyChecking=yes",
                    a.alias, shlex.join(command)], input=data, check=True)


if __name__ == "__main__":
    main()
