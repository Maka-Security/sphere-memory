"""Public MITRE ATT&CK tactic/technique coordinates (stdlib-only, offline)."""

from __future__ import annotations

from dataclasses import dataclass

from sphere_memory.core import PHI_MAX_URAD, THETA_MAX_URAD

# Enterprise ATT&CK tactics in kill-chain order (public IDs/names).
TACTICS: tuple[tuple[str, str], ...] = (
    ("TA0043", "Reconnaissance"),
    ("TA0042", "Resource Development"),
    ("TA0001", "Initial Access"),
    ("TA0002", "Execution"),
    ("TA0003", "Persistence"),
    ("TA0004", "Privilege Escalation"),
    ("TA0005", "Defense Evasion"),
    ("TA0006", "Credential Access"),
    ("TA0007", "Discovery"),
    ("TA0008", "Lateral Movement"),
    ("TA0009", "Collection"),
    ("TA0011", "Command and Control"),
    ("TA0010", "Exfiltration"),
    ("TA0040", "Impact"),
)

# Small public technique table used by Experiment 007. Reverse-only phrases stay unmapped.
TECHNIQUES: dict[str, str] = {
    "T1595.001": "TA0043",
    "T1595.002": "TA0043",
    "T1590": "TA0043",
    "T1592": "TA0043",
    "T1190": "TA0001",
    "T1133": "TA0001",
    "T1078": "TA0001",
    "T1110": "TA0006",
    "T1552": "TA0006",
    "T1046": "TA0007",
    "T1087": "TA0007",
    "T1021": "TA0008",
    "T1071": "TA0011",
}

# More specific phrases first. A hit on any phrase maps the whole string.
_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("T1595.001", ("syn sweep", "/16", "wide ip range", "subnet tcp", "ip block scanning")),
    ("T1190", ("syntax error", "sql injection", "path traversal", "script console", "cgi-bin")),
    ("T1110", ("password auth", "password login", "brute", "hydra", "weak lockout", "default admin")),
    ("T1078", ("anonymous", "null session", "guest share", "trust auth", "anonymous bind")),
    ("T1552", ("community string", "no requirepass", "no password", "hardcoded")),
    ("T1087", ("user enum", "vrfy", "expn", "user enumeration")),
    ("T1590", ("axfr", "zone transfer", "asn announces", "crt.sh", "wildcard cert")),
    ("T1133", ("nla disabled", "rdp", "winrm", "ikev1", "vpn gateway")),
    ("T1021", ("openssh", "ssh port", "remote desktop", "smb port")),
    ("T1071", ("mqtt", "rtsp", "websocket api")),
    ("T1595.002", ("xmlrpc", "introspection", "manager html", "debug header", "vulnerability")),
    ("T1592", ("nginx", "apache", "httpd", "iis", "tomcat", "wordpress", "drupal", "grafana", "jenkins")),
    ("T1046", ("port discovery", "tcp syn", "open tcp", "service discovery", "port 80", "port 22")),
)

_TACTIC_INDEX = {tid: i for i, (tid, _name) in enumerate(TACTICS)}
_TACTIC_SLOTS = len(TACTICS) + 1  # leave a gap so Impact does not sit next to Recon


def _theta_for_tactic(tactic_id: str) -> int:
    idx = _TACTIC_INDEX[tactic_id]
    return int(round(idx * THETA_MAX_URAD / _TACTIC_SLOTS)) % THETA_MAX_URAD


def _phi_for_technique(technique_id: str) -> int:
    tactic_id = TECHNIQUES[technique_id]
    siblings = [tid for tid, tac in TECHNIQUES.items() if tac == tactic_id]
    idx = siblings.index(technique_id)
    lo, hi = 400_000, PHI_MAX_URAD - 400_000
    if len(siblings) == 1:
        return (lo + hi) // 2
    return lo + int(round(idx * (hi - lo) / (len(siblings) - 1)))


@dataclass(frozen=True, slots=True)
class AttackHit:
    technique_id: str
    tactic_id: str
    theta_urad: int
    phi_urad: int


def coords_for(technique_id: str) -> tuple[int, int]:
    tactic_id = TECHNIQUES[technique_id]
    return _theta_for_tactic(tactic_id), _phi_for_technique(technique_id)


def map_text(text: str) -> AttackHit | None:
    hay = f" {text.lower()} "
    if not text.strip():
        return None
    for technique_id, phrases in _RULES:
        if any(p in hay for p in phrases):
            theta, phi = coords_for(technique_id)
            return AttackHit(technique_id, TECHNIQUES[technique_id], theta, phi)
    return None