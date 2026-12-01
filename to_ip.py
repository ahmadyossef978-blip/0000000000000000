#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
to_ip.py — تحويل اسم نطاق (DNS) إلى عنوان IP.

الاستخدام:
    python to_ip.py example.com
    python to_ip.py https://www.example.com/path
    python to_ip.py example.com other.org        # أكثر من نطاق

يطبع عناوين IPv4 و IPv6 المحلولة (DNS) لكل اسم نطاق.
"""
from __future__ import annotations

import socket
import sys
import urllib.parse


def extract_host(value: str) -> str:
    """استخرج اسم المضيف من رابط كامل أو نطاق مجرّد."""
    v = value.strip()
    if not v:
        return ""
    if "://" not in v:
        v = "http://" + v
    parts = urllib.parse.urlsplit(v)
    host = parts.hostname or ""
    return host.strip().lower()


def resolve_ips(host: str) -> tuple[list[str], list[str]]:
    """يرجع (IPv4_list, IPv6_list) للمضيف. يرفع socket.gaierror إن تعذّر."""
    infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    ipv4: set[str] = set()
    ipv6: set[str] = set()
    for info in infos:
        family = info[0]
        ip = info[4][0]
        if family == socket.AF_INET:
            ipv4.add(ip)
        elif family == socket.AF_INET6:
            # أزل %scope إن وُجد
            ipv6.add(ip.split("%", 1)[0])
    return sorted(ipv4), sorted(ipv6)


def to_ip(value: str) -> dict:
    host = extract_host(value)
    if not host:
        raise ValueError(f"لا يمكن استخراج اسم مضيف من: {value!r}")
    # إن كان عنوان IP صريحًا، أرجعه كما هو
    try:
        socket.inet_pton(socket.AF_INET, host)
        return {"input": value, "host": host, "ipv4": [host], "ipv6": [], "all": [host]}
    except OSError:
        pass
    try:
        socket.inet_pton(socket.AF_INET6, host)
        return {"input": value, "host": host, "ipv4": [], "ipv6": [host], "all": [host]}
    except OSError:
        pass
    ipv4, ipv6 = resolve_ips(host)
    return {"input": value, "host": host, "ipv4": ipv4, "ipv6": ipv6, "all": ipv4 + ipv6}


def main(argv: list[str]) -> int:
    targets = argv[1:]
    if not targets:
        print(__doc__)
        print("اكتب اسم نطاق، مثال: python to_ip.py example.com", file=sys.stderr)
        return 2
    rc = 0
    for target in targets:
        try:
            info = to_ip(target)
        except (socket.gaierror, ValueError) as e:
            print(f"{target}: تعذّر حلّ DNS — {e}", file=sys.stderr)
            rc = 1
            continue
        print(f"{info['host']}:")
        for ip in info["ipv4"]:
            print(f"  IPv4  {ip}")
        for ip in info["ipv6"]:
            print(f"  IPv6  {ip}")
        if not info["all"]:
            print("  (لا عناوين)")
    return rc


if __name__ == "__main__":
    sys.exit(main(sys.argv))
