import json
import socket
import unittest
from unittest.mock import patch, Mock
from scripts import fetch_feeds as f, transport

SOURCES = {s["source_id"]:s for s in json.loads((f.ROOT / "sources.json").read_text())}


class Collectors(unittest.TestCase):
    def test_mapping_and_retry(self):
        source = SOURCES["met"]
        sample = b'<main><a href="/en/perspectives/demo">Demo</a><a href="javascript:alert(1)">bad</a></main>'
        with patch.object(f,"download_feed",side_effect=[TimeoutError(),(sample,source["url"])]), patch.object(f.time,"sleep"):
            items = f.fetch_source(source)
        self.assertEqual(len(items),1)
        self.assertEqual(items[0]["timeline"],"unknown")
        self.assertEqual(items[0]["link"],"https://www.metmuseum.org/en/perspectives/demo")
        data = b'{"hits":[{"title":"Sample","url":"https://example.org/a","created_at":"2020-01-01T00:00:00Z"}]}'
        old = f.parse_items(SOURCES["hn"],data,SOURCES["hn"]["url"])[0]
        self.assertEqual(old["timeline"],"backfill")
        self.assertEqual(old["published_raw"],"2020-01-01T00:00:00Z")
        for method, bad in [("json_list","a.__class__"),("web_list","script:has(x)"),("json_list","eval()")]:
            with self.assertRaises(ValueError):
                f.listings.validate_mapping(method,{"items":bad,"title":"title","link":"link"})

    def test_permission(self):
        for source in SOURCES.values():
            if source["method"] != "manual":
                f.listings.validate_mapping(source["method"], source.get("mapping"))
        self.assertEqual(len(SOURCES),50)
        with self.assertRaises(ValueError):
            f.enabled_feeds([dict(SOURCES["devto"],enabled=True)])

        candidate = dict(SOURCES["devto"],enabled=True,legacy=True,approved=True)
        with self.assertRaises(ValueError):
            f.enabled_feeds([candidate])
        approved = dict(candidate,legacy=False,license_reference="fixture")
        self.assertEqual(f.enabled_feeds([approved]),[approved])
        with self.assertRaises(ValueError):
            f.enabled_feeds([dict(approved,fallback="https://dev.to/")])

    def test_dns_pin(self):
        for ip in ["127.0.0.1","10.1.1.1","169.254.169.254","100.100.100.200","168.63.129.16","::1","::ffff:127.0.0.1","fe80::1","fd00::12","224.0.0.1"]:
            with self.assertRaises(ValueError):
                transport.public_ip(ip)
        conn=transport.PinnedHTTPS("dev.to")
        addr=(socket.AF_INET,socket.SOCK_STREAM,6,"",("1.1.1.1",443))
        with patch.object(socket,"getaddrinfo",return_value=[addr,(*addr[:4],("192.168.1.1",443))]), self.assertRaises(ValueError):
            conn.connect()
        with patch.object(socket,"getaddrinfo",return_value=[addr]) as resolve, patch.object(socket,"socket") as factory:
            factory.return_value.getpeername.return_value=("8.8.8.8",443)
            with self.assertRaises(ValueError):
                conn.connect()
            factory.return_value.connect.assert_called_once_with(("1.1.1.1",443))
            resolve.assert_called_once()

    def test_redirect_size(self):
        response=Mock(status=302)
        response.getheader.return_value="https://169.254.169.254/"
        with patch.object(transport,"PinnedHTTPS") as conn:
            conn.return_value.getresponse.return_value=response
            with self.assertRaises(ValueError):
                f.download_feed("https://dev.to/api/articles")
            self.assertEqual(conn.call_count,1)
            response.status=200
            response.getheader.side_effect=["identity",str(transport.LIMIT+1)]
            with self.assertRaises(ValueError):
                f.download_feed("https://dev.to/api/articles")
