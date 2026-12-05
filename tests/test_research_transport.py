import socket
import unittest
from unittest.mock import patch, MagicMock
from email.message import Message
from research_transport import public_addresses, acquire, MAX_BYTES

class TransportTests(unittest.TestCase):
    @patch("research_transport.socket.getaddrinfo")
    def test_reject_nonpublic_or_mixed_dns(self,dns):
        for ip in ("127.0.0.1","10.1.2.3","169.254.169.254","224.0.0.1"):
            dns.return_value=[(socket.AF_INET,1,6,"",("8.8.8.8",443)),(socket.AF_INET,1,6,"",(ip,443))]
            with self.assertRaises(ValueError):
                public_addresses("example.test")

    @patch("research_transport.socket.getaddrinfo")
    def test_public_dns(self,dns):
        dns.return_value=[(socket.AF_INET,1,6,"",("8.8.8.8",443))]
        self.assertEqual(public_addresses("example.test"),[(socket.AF_INET,("8.8.8.8",443))])

    @patch("research_transport.PinnedHTTPS")
    @patch("research_transport.public_addresses",return_value=[(socket.AF_INET,("8.8.8.8",443))])
    def test_response_policy(self,dns,connection):
        conn=connection.return_value
        response=conn.getresponse.return_value
        response.headers=Message()
        response.headers["Content-Type"]="text/html"
        response.getheader.side_effect=lambda key,default=None: response.headers.get(key,default)
        response.status=200
        response.read1.side_effect=[b"<p>Public text</p><script>hidden</script>",b""]
        self.assertEqual(acquire("nist-csf").content,"Public text")
        self.assertEqual(connection.call_args.args[1],(socket.AF_INET,("8.8.8.8",443)))
        conn.close.assert_called()
        response.status=302
        with self.assertRaises(ValueError):
            acquire("nist-csf")
        response.status=200
        response.headers["Content-Length"]=str(MAX_BYTES+1)
        with self.assertRaises(ValueError):
            acquire("nist-csf")

    @patch("research_transport.public_addresses")
    def test_unknown_source_never_resolves(self,dns):
        with self.assertRaises(ValueError):
            acquire("unknown")
        dns.assert_not_called()
