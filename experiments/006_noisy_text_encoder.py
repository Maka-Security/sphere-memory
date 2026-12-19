"""Experiment 006 — Last Gate: Noisy & Paraphrased Text Cues (CPU, stdlib-only).

Removes exact `cue_key` hashing and tests 3 realistic security-text difficulty
tiers (mild reorder/version drift, synonym paraphrase, multi-hop noisy symptom)
plus negative controls (abstention) across:
  1. exact_hash_sphere   (SHA-256 of raw text -> proves fragility on 1-char drift)
  2. simhash_2d_sphere   (2D SimHash projection -> tests 3D angular LSH alone)
  3. minhash_sphere      (sector angular gate + MinHash/Jaccard LSH + 1-hop spread)
  4. hybrid_sql_sphere   (token-overlap exact floor + sphere 1-hop spread)
  5. keyword_recency     (flat Jaccard/token-overlap baseline)
  6. sqlite_exact        (exact SQLite key lookup baseline)
"""

from __future__ import annotations

import hashlib
import math
import random
import sqlite3
import time
from dataclasses import dataclass

from sphere_memory import SphereMemory, rad_to_urad

SECTORS: dict[str, tuple[float, float]] = {
    "web": (1.0, 1.4),
    "auth": (2.2, 1.3),
    "net": (3.4, 1.6),
    "iot": (4.6, 1.8),
    "rev": (5.6, 1.1),
}

# Realistic (sector, stored_text, mild_query, paraphrase_query, winning_tool)
TEMPLATES: list[tuple[str, str, str, str, str]] = [
    ("web", "open tcp 80 nginx 1.18.0 reverse proxy default page", "nginx 1.24.0 tcp 80 open proxy", "http web server running nginx port 80", "nikto_scan"),
    ("web", "apache httpd 2.4.49 cgi-bin directory listing enabled", "httpd 2.4.50 apache cgi-bin enabled", "apache web server exposing cgi scripts", "gobuster_scan"),
    ("web", "wordpress 6.1 wp-login.php xmlrpc.php accessible", "wp-login.php wordpress 6.4 xmlrpc", "blog cms site with xmlrpc endpoint", "wpscan_analyze"),
    ("web", "php login form id parameter mysql syntax error", "mysql error php login id param", "database syntax error on web form input", "sqlmap_scan"),
    ("web", "tomcat 9.0 manager html basic auth port 8080", "port 8080 tomcat manager basic auth", "java servlet admin console on 8080", "gobuster_scan"),
    ("web", "iis 10.0 asp.net debug header trace enabled", "asp.net iis 10 debug trace header", "microsoft web server trace method open", "nikto_scan"),
    ("web", "graphql endpoint introspection query enabled", "introspection graphql query open", "api schema discovery via graphql", "dirb_scan"),
    ("web", "jenkins 2.319 script console unauthenticated", "jenkins script console no auth", "ci build server groovy console exposed", "nikto_scan"),
    ("web", "grafana 8.2 public plugin path traversal", "grafana plugin traversal 8.3", "metrics dashboard local file read bug", "gobuster_scan"),
    ("web", "drupal 9.3 changelog.txt user register open", "drupal user register changelog", "cms site showing version changelog", "dirb_scan"),
    ("auth", "openssh 8.2p1 password authentication enabled port 22", "ssh port 22 openssh password auth", "remote shell allowing password login", "hydra_attack"),
    ("auth", "vsftpd 3.0.3 anonymous ftp login allowed port 21", "ftp 21 vsftpd anonymous allowed", "file transfer server accepts guest login", "hydra_attack"),
    ("auth", "smb port 445 null session guest share readable", "port 445 smb guest null session", "windows file sharing allows anonymous access", "enum4linux_scan"),
    ("auth", "ldap port 389 anonymous bind base dn readable", "ldap 389 anonymous bind dn", "directory service permits unauthenticated lookup", "enum4linux_scan"),
    ("auth", "rdp port 3389 nla disabled weak lockout", "3389 rdp nla off lockout weak", "remote desktop without network level auth", "hydra_attack"),
    ("auth", "mysql 3306 root remote login no ssl", "3306 mysql root remote login", "database server allows remote admin", "hydra_attack"),
    ("auth", "postgres 5432 trust auth pg_hba misconfigured", "5432 postgres trust auth", "sql backend accepts unauthenticated client", "hydra_attack"),
    ("auth", "winrm 5985 basic auth ntlm enabled", "5985 winrm ntlm basic auth", "windows remote management accepts basic creds", "hydra_attack"),
    ("auth", "snmp udp 161 public community string", "udp 161 snmp community public", "network monitoring agent default read string", "enum4linux_scan"),
    ("auth", "telnet port 23 cleartext root prompt", "port 23 telnet root prompt", "legacy unencrypted terminal login banner", "hydra_attack"),
    ("net", "dns port 53 axfr zone transfer permitted", "port 53 dns axfr transfer", "nameserver leaks full domain records", "amass_scan"),
    ("net", "crt.sh wildcard cert exposes dev subdomains", "wildcard cert dev subdomains crt.sh", "tls transparency logs list internal hosts", "amass_scan"),
    ("net", "large /16 subnet tcp syn sweep high rate", "subnet /16 high rate syn sweep", "fast port discovery across wide ip range", "masscan_scan"),
    ("net", "bgp asn announces unused public ipv4 block", "asn bgp public ipv4 block", "organization ip range discovery from asn", "amass_scan"),
    ("net", "filtered firewall drops icmp needs syn scan", "firewall icmp drop syn scan", "host blocks ping probes scan tcp ports", "nmap_scan"),
    ("net", "udp 500 ikev1 aggressive mode psk hash", "ikev1 udp 500 aggressive mode", "vpn gateway leaks pre-shared key hash", "nmap_scan"),
    ("net", "smtp 25 vrfy expn user enumeration open", "smtp 25 vrfy user enum", "mail server confirms valid email accounts", "nmap_scan"),
    ("net", "ntp 123 monlist amplification enabled", "ntp 123 monlist enabled", "time server exposes recent client list", "nmap_scan"),
    ("net", "nfs 2049 export root_squash disabled", "nfs 2049 no root_squash export", "linux network share mounts world readable", "nmap_scan"),
    ("net", "redis 6379 no requirepass bound 0.0.0.0", "redis 6379 no password 0.0.0.0", "in-memory cache open without auth", "nmap_scan"),
    ("iot", "roku ecp port 8060 xml device-info exposed", "port 8060 roku ecp device-info", "smart tv media player remote control api", "nikto_scan"),
    ("iot", "chromecast port 8008 eureka_info json", "8008 chromecast eureka_info", "streaming dongle status api on 8008", "nikto_scan"),
    ("iot", "samsung tizen tv port 8001 websocket api", "8001 samsung tizen websocket", "television local websocket control port", "nmap_scan"),
    ("iot", "mqtt broker 1883 anonymous subscribe wildcard", "mqtt 1883 anonymous wildcard", "iot message broker lets anyone read topics", "nmap_scan"),
    ("iot", "rtsp camera 554 unauthenticated stream", "rtsp 554 camera no auth", "ip webcam video feed open without creds", "nmap_scan"),
    ("iot", "upnp ssdp udp 1900 igd port mapping", "upnp 1900 igd port mapping", "router allows automatic port forwarding", "nmap_scan"),
    ("iot", "airplay port 7000 server-info plist", "7000 airplay server-info", "wireless screen casting endpoint exposed", "nmap_scan"),
    ("iot", "ip camera web ui cgi default admin password", "camera web ui default admin", "embedded surveillance login default creds", "hydra_attack"),
    ("iot", "printer 9100 pjl jetdirect filesystem read", "9100 printer pjl jetdirect", "network printer raw command port open", "nmap_scan"),
    ("iot", "zigbee bridge 8080 unauthenticated config", "zigbee bridge 8080 config open", "smart home hub control panel no password", "gobuster_scan"),
    ("rev", "elf x64 binary stripped hardcoded aes key", "stripped elf x64 hardcoded aes", "compiled linux executable embedded secret", "list_strings"),
    ("rev", "arm firmware squashfs shadow password hash", "arm squashfs firmware shadow", "router firmware image contains passwd file", "list_strings"),
    ("rev", "pe32 dll suspicious strcpy buffer overflow", "pe32 dll strcpy overflow", "windows library unsafe string copy call", "decompile_function"),
    ("rev", "mach-o binary objc_msgsend license check", "mach-o objc_msgsend license", "macos executable serial validation routine", "decompile_function"),
    ("rev", "elf main calls strcmp against flag string", "elf strcmp flag check main", "binary compares user input to secret", "list_strings"),
    ("rev", "xor obfuscated c2 url inside rodata", "rodata xor c2 url obfuscated", "malware sample hides callback address", "list_strings"),
    ("rev", "custom crc32 checksum validates packet header", "crc32 checksum packet header", "proprietary protocol integrity function", "decompile_function"),
    ("rev", "kernel module ioctl dispatch missing bounds", "ioctl kernel module bounds check", "driver handler lacks length validation", "decompile_function"),
    ("rev", "upx packed binary imports loadlibrary", "upx packed loadlibrary imports", "compressed executable dynamic api resolve", "list_strings"),
    ("rev", "bootloader uart command parser stack smash", "uart bootloader parser overflow", "embedded firmware serial debug shell", "decompile_function"),
]

# Synonym expansion map (tiny domain lexicon, stdlib-only)
SYNONYMS: dict[str, tuple[str, ...]] = {
    "http": ("web", "nginx", "apache", "httpd", "80"),
    "server": ("httpd", "service", "daemon", "broker"),
    "ssh": ("openssh", "shell", "22"),
    "shell": ("ssh", "telnet", "terminal"),
    "ftp": ("vsftpd", "21", "transfer"),
    "smb": ("445", "windows", "share", "sharing"),
    "database": ("mysql", "postgres", "sql", "3306", "5432"),
    "sql": ("mysql", "postgres", "database"),
    "cms": ("wordpress", "drupal", "blog"),
    "tv": ("roku", "samsung", "tizen", "television", "chromecast"),
    "television": ("tv", "samsung", "tizen", "roku"),
    "camera": ("webcam", "rtsp", "554", "surveillance"),
    "webcam": ("camera", "rtsp", "554"),
    "binary": ("elf", "executable", "pe32", "mach-o", "firmware"),
    "executable": ("binary", "elf", "pe32", "mach-o"),
    "creds": ("password", "auth", "login", "credential"),
    "password": ("creds", "auth", "login", "passwd"),
    "anonymous": ("guest", "unauthenticated", "null"),
    "unauthenticated": ("anonymous", "guest", "no_auth"),
    "dns": ("nameserver", "53", "domain", "axfr"),
    "mail": ("smtp", "25", "email"),
    "vpn": ("ikev1", "500", "psk"),
    "cache": ("redis", "6379"),
    "router": ("upnp", "igd", "firmware", "1900"),
    "ping": ("icmp", "filtered", "firewall"),
    "directory": ("ldap", "389", "dn", "listing"),
    "printer": ("9100", "pjl", "jetdirect"),
    "overflow": ("strcpy", "smash", "bounds"),
}

NEGATIVES: list[tuple[str, str]] = [
    ("web", "quantum blockchain toaster firmware 9999"),
    ("auth", "satellite transponder orbital telemetry 4242"),
    ("net", "underwater sonar acoustic modem 7777"),
    ("iot", "industrial cryo freezer helium valve 6161"),
    ("rev", "fpga bitstream verilog nuclear clock"),
    ("web", "cobol mainframe batch payroll tape"),
    ("auth", "biometric retinal iris scanner 3131"),
    ("net", "lora ham radio weather balloon 433"),
    ("iot", "tractor gps autopilot canbus 1212"),
    ("rev", "quantum annealing annealing schedule json"),
]


def _tokens(text: str, *, expand: bool = True) -> set[str]:
    clean = "".join(ch.lower() if ch.isalnum() or ch in "._/" else " " for ch in text)
    toks = {w.strip("._/") for w in clean.split() if len(w.strip("._/")) >= 2}
    if not expand:
        return toks
    out = set(toks)
    for w in toks:
        for syn in SYNONYMS.get(w, ()):
            out.add(syn)
    return out


def _shingles(text: str, k: int = 3) -> set[str]:
    s = " ".join(sorted(_tokens(text, expand=True)))
    if len(s) < k:
        return {s}
    return {s[i:i + k] for i in range(len(s) - k + 1)}


def _minhash_sig(features: set[str], num_perm: int = 64) -> tuple[int, ...]:
    if not features:
        return (0,) * num_perm
    sig = [0xFFFFFFFFFFFFFFFF] * num_perm
    for f in features:
        fb = f.encode("utf-8")
        h0 = int.from_bytes(hashlib.blake2b(fb, digest_size=8).digest(), "big")
        h1 = int.from_bytes(hashlib.sha256(fb).digest()[:8], "big") | 1
        for i in range(num_perm):
            v = (h0 + i * h1) & 0xFFFFFFFFFFFFFFFF
            if v < sig[i]:
                sig[i] = v
    return tuple(sig)


def _minhash_sim(a: tuple[int, ...], b: tuple[int, ...]) -> float:
    return sum(1 for x, y in zip(a, b) if x == y) / len(a)


def _exact_hash_angles(sector: str, text: str) -> tuple[int, int]:
    bt, bp = SECTORS[sector]
    d = hashlib.sha256(f"{sector}:{text}".encode("utf-8")).digest()
    u1 = int.from_bytes(d[:4], "big") / 0xFFFFFFFF
    u2 = int.from_bytes(d[4:8], "big") / 0xFFFFFFFF
    return rad_to_urad(bt + (u1 * 2 - 1) * 0.25), rad_to_urad(max(0.05, min(math.pi - 0.05, bp + (u2 * 2 - 1) * 0.25)))


def _simhash_2d_angles(sector: str, text: str) -> tuple[int, int]:
    bt, bp = SECTORS[sector]
    vx, vy = 0.0, 0.0
    for tok in _tokens(text, expand=True):
        d = hashlib.blake2b(tok.encode("utf-8"), digest_size=8).digest()
        wx = (int.from_bytes(d[:4], "big") / 0xFFFFFFFF) * 2.0 - 1.0
        wy = (int.from_bytes(d[4:8], "big") / 0xFFFFFFFF) * 2.0 - 1.0
        vx += wx
        vy += wy
    norm = math.hypot(vx, vy) or 1.0
    return rad_to_urad(bt + (vx / norm) * 0.22), rad_to_urad(max(0.05, min(math.pi - 0.05, bp + (vy / norm) * 0.22)))


def main() -> None:
    rng = random.Random(42)
    mem_exact = SphereMemory(radius_mode="log", radial_step=0.2, max_nodes=2000, max_depth=3)
    mem_sim = SphereMemory(radius_mode="log", radial_step=0.2, max_nodes=2000, max_depth=3)
    mem_mh = SphereMemory(radius_mode="log", radial_step=0.2, max_nodes=2000, max_depth=3)

    conn = sqlite3.connect(":memory:")
    conn.execute("CREATE TABLE items (id TEXT PRIMARY KEY, sector TEXT, text TEXT, tool TEXT)")

    node_tool: dict[str, str] = {}
    node_text: dict[str, str] = {}
    node_sig: dict[str, tuple[int, ...]] = {}
    node_toks: dict[str, set[str]] = {}
    target_nid: dict[int, str] = {}
    flat_items: list[tuple[int, str, str, str, set[str]]] = []

    # First 35 templates are direct (tool stored on parent); last 15 are multi-hop (tool ONLY on linked child!)
    for idx, (sec, stored, _mild, _para, tool) in enumerate(TEMPLATES):
        is_mh = idx >= 35
        parent_text = stored
        child_text = f"remediation_node_{idx:02d} winning_tool={tool}" if is_mh else ""

        te, pe = _exact_hash_angles(sec, parent_text)
        ts, ps = _simhash_2d_angles(sec, parent_text)

        ne = mem_exact.spawn(theta_urad=te, phi_urad=pe, kind="battle", payload=parent_text, node_id=f"B{idx}")
        ns = mem_sim.spawn(theta_urad=ts, phi_urad=ps, kind="battle", payload=parent_text, node_id=f"B{idx}")
        nm = mem_mh.spawn(theta_urad=ts, phi_urad=ps, kind="battle", payload=parent_text, node_id=f"B{idx}")

        node_text[nm.id] = parent_text
        node_sig[nm.id] = _minhash_sig(_shingles(parent_text))
        node_toks[nm.id] = _tokens(parent_text, expand=False)

        if not is_mh:
            target_nid[idx] = nm.id
            node_tool[nm.id] = tool
            conn.execute("INSERT INTO items VALUES (?, ?, ?, ?)", (nm.id, sec, parent_text, tool))
            flat_items.append((idx, nm.id, sec, tool, _tokens(parent_text, expand=True)))
        else:
            conn.execute("INSERT INTO items VALUES (?, ?, ?, ?)", (nm.id, sec, parent_text, ""))
            flat_items.append((idx, nm.id, sec, "", _tokens(parent_text, expand=True)))
            for m in (mem_exact, mem_sim, mem_mh):
                c = m.split(f"B{idx}", cue=child_text, dtheta_urad=rad_to_urad(0.25), dphi_urad=rad_to_urad(0.20), kind="finding")
                assert c is not None
                m.link(f"B{idx}", c.id, kind="assoc", weight=1.2)
                if m is mem_mh:
                    target_nid[idx] = c.id
                    node_tool[c.id] = tool
                    node_text[c.id] = child_text
                    node_sig[c.id] = _minhash_sig(_shingles(child_text))
                    node_toks[c.id] = _tokens(child_text, expand=False)
                    conn.execute("INSERT INTO items VALUES (?, ?, ?, ?)", (c.id, sec, child_text, tool))
                    flat_items.append((1000 + idx, c.id, sec, tool, _tokens(child_text, expand=True)))

    conn.commit()

    def _has_tool(nids: list[str], target_tool: str) -> bool:
        return any(node_tool.get(n) == target_tool for n in nids)

    def _recall_minhash(sec: str, qtext: str, *, top_k: int = 5, min_sim: float = 0.14, decay: float = 0.7) -> list[str]:
        # Angular sector gate (wide sigma=0.50 -> only checks this sector's neighborhood)
        bt, bp = SECTORS[sec]
        cands = mem_mh.recall(rad_to_urad(bt), rad_to_urad(bp), top_k=60, sigma=0.50, spread_threshold=1.1)
        qsig = _minhash_sig(_shingles(qtext))
        qtoks = _tokens(qtext, expand=True)
        act: dict[str, float] = {}
        for nid, _ in cands:
            sim = _minhash_sim(qsig, node_sig[nid])
            if sim >= min_sim:
                r = mem_mh.radius(nid)
                act[nid] = sim / (1.0 + 0.1 * r)
        spread = dict(act)
        for nid, e in act.items():
            for nbr, _k, w in mem_mh.adj.get(nid, ()):
                if nbr != "G0":
                    spread[nbr] = spread.get(nbr, 0.0) + e * decay * w
        return [nid for nid, _ in sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]]

    def _recall_hybrid_sql_sphere(sec: str, qtext: str, *, top_k: int = 5) -> list[str]:
        qtoks = _tokens(qtext, expand=True)
        act: dict[str, float] = {}
        for _seq, nid, s, _tool, ftoks in flat_items:
            if s != sec:
                continue
            ov = len(qtoks & ftoks)
            if ov >= 2:
                r = mem_mh.radius(nid)
                act[nid] = (ov / max(1, len(qtoks))) / (1.0 + 0.1 * r)
        spread = dict(act)
        for nid, e in act.items():
            for nbr, _k, w in mem_mh.adj.get(nid, ()):
                if nbr != "G0":
                    spread[nbr] = spread.get(nbr, 0.0) + e * 0.75 * w
        return [nid for nid, _ in sorted(spread.items(), key=lambda kv: (-kv[1], kv[0]))[:top_k]]

    def _recall_keyword(qtext: str, *, top_k: int = 5) -> list[str]:
        qtoks = _tokens(qtext, expand=True)
        scored = []
        for seq, nid, _s, _tool, ftoks in flat_items:
            ov = len(qtoks & ftoks)
            if ov >= 2:
                scored.append((ov, seq, nid))
        scored.sort(key=lambda x: (-x[0], -x[1]))
        return [nid for _, _, nid in scored[:top_k]]

    def _recall_sqlite_exact(qtext: str) -> list[str]:
        rows = conn.execute("SELECT id FROM items WHERE text = ?", (qtext,)).fetchall()
        return [r[0] for r in rows]

    methods = [
        ("1_exact_hash_sphere", lambda s, q: [n for n, _ in mem_exact.recall(*_exact_hash_angles(s, q), top_k=5)]),
        ("2_simhash_2d_sphere", lambda s, q: [n for n, sc in mem_sim.recall(*_simhash_2d_angles(s, q), top_k=5, sigma=0.08) if sc >= 0.35]),
        ("3_minhash_sphere", lambda s, q: _recall_minhash(s, q, top_k=5)),
        ("4_hybrid_tok_sphere", lambda s, q: _recall_hybrid_sql_sphere(s, q, top_k=5)),
        ("5_keyword_recency", lambda s, q: _recall_keyword(q, top_k=5)),
        ("6_sqlite_exact", lambda s, q: _recall_sqlite_exact(q)),
    ]

    print(f"{'method':20s} | {'mild%':>5s} | {'para%':>5s} | {'mh_m%':>5s} | {'mh_p%':>5s} | {'abs_ok':>6s} | {'fp%':>5s} | {'q_ms':>5s}")
    print("-" * 78)

    for name, fn in methods:
        mild_ok = para_ok = mhm_ok = mhp_ok = abs_ok = 0
        t0 = time.perf_counter()
        calls = 0
        for idx, (sec, _stored, mild, para, _tool) in enumerate(TEMPLATES):
            is_mh = idx >= 35
            want = target_nid[idx]
            rm = fn(sec, mild)
            rp = fn(sec, para)
            calls += 2
            if not is_mh:
                if want in rm:
                    mild_ok += 1
                if want in rp:
                    para_ok += 1
            else:
                if want in rm:
                    mhm_ok += 1
                if want in rp:
                    mhp_ok += 1
        for sec, neg in NEGATIVES:
            rn = fn(sec, neg)
            calls += 1
            if not any(node_tool.get(n) for n in rn):
                abs_ok += 1
        q_ms = (time.perf_counter() - t0) * 1000.0 / calls
        print(
            f"{name:20s} | {mild_ok/35*100:5.1f} | {para_ok/35*100:5.1f} | "
            f"{mhm_ok/15*100:5.1f} | {mhp_ok/15*100:5.1f} | "
            f"{abs_ok:2d}/10  | {(10-abs_ok)*10:5.1f} | {q_ms:5.3f}"
        )

    assert mem_mh.verify_chain()[0]
    print("chain_ok=True")


if __name__ == "__main__":
    main()
