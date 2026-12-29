#!/usr/bin/env python3
"""A stand-in for an AOS-CX switch, for the README pictures and for trying CXEdit without hardware.

It answers the handful of AOS-CX REST v10.09 calls that CXEdit makes, with made-up data, and keeps edits in memory.
As on a switch, a collection returns links unless `depth` is given. Nothing here was captured from a real switch.

Usage: example_switch.py <address> <certificate> <key>      (HTTPS on port 443; any login is accepted)
"""
import json
import ssl
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import parse_qs, unquote, urlsplit

BASE = "/rest/v10.09"
VLANS = {
    1: ("DEFAULT_VLAN_1", ""),
    10: ("Staff", "Desks and docks"),
    20: ("Voice", "Phones"),
    30: ("Guests", "Internet only"),
    40: ("Printers", ""),
    99: ("Management", "Switches and access points"),
}
PORTS = {1: ("Access point, reception", 99, [10, 30]), 2: ("Access point, meeting room", 99, [10, 30]),
         3: ("Desk 1", 10, [20]), 4: ("Desk 2", 10, [20]), 5: ("Desk 3", 10, [20]), 6: ("Printer", 40, []),
         8: ("Meeting room screen", 30, []), 25: ("Uplink to core", 99, [10, 20, 30, 40])}
DISABLED = {21, 22, 23, 24}


def link(path):
    return f"{BASE}/system/{path}"


vlans = {i: {"id": i, "name": n, "description": d, "admin": "up", "oper_state": "up", "type": "default" if i == 1 else "static"}
         for i, (n, d) in VLANS.items()}
interfaces = {}
for port in range(1, 29):
    description, untagged, tagged = PORTS.get(port, ("", 1, []))
    interfaces[f"1/1/{port}"] = {
        "name": f"1/1/{port}", "type": "system", "description": description, "mtu": 1500,
        "admin_state": "down" if port in DISABLED else "up", "link_state": "up" if port in PORTS else "down",
        "link_speed": (10_000_000_000 if port > 24 else 1_000_000_000) if port in PORTS else 0,
        "vlan_tag": {str(untagged): link(f"vlans/{untagged}")}, "vlan_trunks": {str(v): link(f"vlans/{v}") for v in tagged}}
chassis = {"poe_power": {"available_power": 370, "drawn_power": 41, "reserved_power": 60}}
supplies = {"1/1": {"status": "ok", "input_status": "ok"}, "1/2": {"status": "ok", "input_status": "ok"}}
fans = {"1/1/1": {"status": "ok"}, "1/2/1": {"status": "ok"}}


class Switch(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"

    def reply(self, status, body=None, cookie=False):
        data = b"" if body is None else json.dumps(body).encode()
        self.send_response(status)
        if cookie:
            self.send_header("Set-Cookie", "id=example; Path=/; Secure; HttpOnly")
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def body(self):
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        return json.loads(raw) if raw else {}

    def find(self, collection, path, prefix):
        key = unquote(path.removeprefix(prefix))
        return collection.get(int(key) if collection is vlans and key.isdigit() else key)

    def do_GET(self):
        url = urlsplit(self.path)
        path, deep = url.path.removeprefix(BASE), "depth" in parse_qs(url.query)
        chassis_path = "/system/subsystems/chassis,1"
        if path == "/system":
            return self.reply(200, {"platform_name": "6300", "applied_hostname": "example-switch", "hostname": "example-switch",
                                    "software_version": "Example", "firmware_version": "Example", "boot_time": 1700000000,
                                    "mgmt_intf_status": {"ip": self.server.server_address[0], "link_state": "up"}})
        if path == chassis_path:
            return self.reply(200, chassis)
        for name, items, prefix in (("vlans", vlans, "/system/vlans"), ("interfaces", interfaces, "/system/interfaces"),
                                    ("supplies", supplies, chassis_path + "/power_supplies"), ("fans", fans, chassis_path + "/fans")):
            if path == prefix:
                return self.reply(200, {str(k): v if deep else f"{BASE}{prefix}/{str(k).replace('/', '%2F')}" for k, v in items.items()})
            if path.startswith(prefix + "/"):
                item = self.find(items, path, prefix + "/")
                return self.reply(200, item) if item else self.reply(404)
        self.reply(404)

    def do_POST(self):
        path, body = urlsplit(self.path).path.removeprefix(BASE), None
        if path not in ("/login", "/logout"):
            body = self.body()
        if path == "/system/vlans" and 1 <= body.get("id", 0) <= 4094:
            vlans[body["id"]] = {"description": "", "oper_state": "up", **body}
            return self.reply(201)
        self.reply(400 if body is not None else 200, cookie=path == "/login")

    def do_PATCH(self):
        path, body = urlsplit(self.path).path.removeprefix(BASE), self.body()
        for items, prefix in ((vlans, "/system/vlans/"), (interfaces, "/system/interfaces/")):
            item = self.find(items, path, prefix) if path.startswith(prefix) else None
            if item:
                item.update(body)
                return self.reply(204)
        self.reply(404)

    def log_message(self, *args):  # the login call carries its password in the address, so nothing is logged
        pass


if __name__ == "__main__":
    address, certificate, key = sys.argv[1:4]
    server = ThreadingHTTPServer((address, 443), Switch)
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.load_cert_chain(certificate, key)
    server.socket = context.wrap_socket(server.socket, server_side=True)
    server.serve_forever()
