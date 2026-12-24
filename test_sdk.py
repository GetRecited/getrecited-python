import unittest
from unittest.mock import patch, MagicMock
from getrecited import GetRecited, GetRecitedError


class ClientTests(unittest.TestCase):
    def test_request_and_auth(self):
        response = MagicMock()
        response.read.return_value = b'{"data": []}'
        response.__enter__.return_value = response
        with patch("getrecited.build_opener") as opener:
            opener.return_value.open.return_value = response
            client = GetRecited("ctx_test")
            self.assertEqual(client.brands(), {"data": []})
            request = opener.return_value.open.call_args.args[0]
            self.assertEqual(request.full_url, "https://getrecited.com/api/v1/brands")
            self.assertEqual(request.get_header("Authorization"), "Bearer ctx_test")
            self.assertEqual(request.get_header("User-agent"), "getrecited-python")

    def test_every_read_uses_its_fixed_path(self):
        response = MagicMock()
        response.read.return_value = b'{"ok": true}'
        response.__enter__.return_value = response
        brand = "00000000-0000-0000-0000-000000000001"
        with patch("getrecited.build_opener") as opener:
            opener.return_value.open.return_value = response
            client = GetRecited("ctx_test")
            client.sources(brand, days=7, limit=5)
            client.reports()
            client.report(brand)
            client.ai_crawlers(brand, purpose="search", source="cloudflare")
            client.crawler_trends(brand, weeks=4)
            client.robots_audit(brand)
            client.agent_readiness(brand)
            client.run_agent_readiness(brand)
            client.verify_signature("https://shop.example/", {"Signature": "sig1=:x:"}, method="get")
            urls = [call.args[0].full_url.removeprefix("https://getrecited.com/api/v1") for call in opener.return_value.open.call_args_list]
            self.assertEqual(urls, [
                f"/brands/{brand}/sources?days=7&limit=5",
                "/reports?limit=20",
                f"/reports/{brand}",
                f"/brands/{brand}/agents/crawlers?days=30&purpose=search&source=cloudflare",
                f"/brands/{brand}/agents/trends?weeks=4",
                f"/brands/{brand}/agents/robots",
                f"/brands/{brand}/agents/readiness",
                f"/brands/{brand}/agents/readiness",
                "/agents/verify",
            ])
            verify = opener.return_value.open.call_args.args[0]
            self.assertEqual(verify.get_method(), "POST")
        with self.assertRaises(ValueError):
            client.ai_crawlers(brand, bot="a&b=c")
        with self.assertRaises(ValueError):
            client.crawler_trends(brand, weeks=1)

    def test_invalid_parameters_do_not_fetch(self):
        client = GetRecited("ctx_test")
        with self.assertRaises(ValueError):
            client.visibility("../../private")
        with self.assertRaises(ValueError):
            client.scans(limit=101)
        with self.assertRaises(ValueError):
            GetRecited("key", base_url="http://remote.example")

    def test_connection_failure_redacts_key(self):
        with patch("getrecited.build_opener") as opener:
            opener.return_value.open.side_effect = OSError("ctx_secret")
            with self.assertRaises(GetRecitedError) as err:
                GetRecited("ctx_secret").brands()
            self.assertNotIn("ctx_secret", str(err.exception))
