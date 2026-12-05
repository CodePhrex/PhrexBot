"""Bounded, direct HTTPS acquisition for static approved sources only."""
import http.client
import ipaddress
import socket
import ssl
import time
from html.parser import HTMLParser
from urllib.parse import urlsplit
from source_intake import source_url, intake

MAX_BYTES = 262144
MAX_TEXT = 16000
TIMEOUT = 8
TOTAL = 20

def public_addresses(host):
    addresses = []
    for family, _, _, _, addr in socket.getaddrinfo(host,443,type=socket.SOCK_STREAM):
        ip = ipaddress.ip_address(addr[0])
        if not ip.is_global or ip.is_multicast or ip.is_reserved or ip.is_loopback or ip.is_link_local or getattr(ip,"ipv4_mapped",None) is not None:
            raise ValueError("Non-public research destination")
        if family not in (socket.AF_INET,socket.AF_INET6):
            raise ValueError("Unsupported address family")
        if (family,addr) not in addresses:
            addresses.append((family,addr))
    if not addresses or len(addresses)>32:
        raise ValueError("Invalid DNS response")
    return addresses

class PinnedHTTPS(http.client.HTTPSConnection):
    def __init__(self,host,address,deadline):
        super().__init__(host,443,timeout=TIMEOUT,context=ssl.create_default_context())
        self.address=address
        self.deadline=deadline

    def remaining(self):
        remaining=self.deadline-time.monotonic()
        if remaining<=0:
            raise TimeoutError("Research acquisition deadline")
        return min(TIMEOUT,remaining)

    def connect(self):
        family,addr=self.address
        raw=socket.socket(family,socket.SOCK_STREAM)
        try:
            raw.settimeout(self.remaining())
            raw.connect(addr)
            raw.settimeout(self.remaining())
            self.sock=self._context.wrap_socket(raw,server_hostname=self.host)
        except BaseException:
            raw.close()
            raise

class VisibleText(HTMLParser):
    def __init__(self):
        super().__init__(convert_charrefs=True)
        self.parts=[]
        self.hidden=0

    def handle_starttag(self,tag,attrs):
        if tag in ("script","style","template","noscript"):
            self.hidden+=1

    def handle_endtag(self,tag):
        if tag in ("script","style","template","noscript") and self.hidden:
            self.hidden-=1

    def handle_data(self,data):
        if not self.hidden:
            self.parts.append(data)

def acquire(source_id):
    """Fetch one public endpoint without submitting learning subjects or credentials."""
    url=source_url(source_id)
    parsed=urlsplit(url)
    deadline=time.monotonic()+TOTAL
    addresses=public_addresses(parsed.hostname)
    conn=PinnedHTTPS(parsed.hostname,addresses[0],deadline)
    try:
        conn.request("GET",parsed.path or "/",headers={"User-Agent":"CodePhrex-Research/1.0","Accept":"text/html, text/plain","Accept-Encoding":"identity","Connection":"close"})
        response=conn.getresponse()
        if response.status!=200:
            raise ValueError("Research HTTP status rejected")
        if response.getheader("Content-Encoding","identity").lower()!="identity":
            raise ValueError("Encoded research response rejected")
        mime=response.headers.get_content_type()
        if mime not in ("text/html","text/plain"):
            raise ValueError("Unsupported research media type")
        length=response.getheader("Content-Length")
        if length is not None and (not length.isascii() or not length.isdecimal() or int(length)>MAX_BYTES):
            raise ValueError("Research response too large")
        data=bytearray()
        while True:
            conn.remaining()
            chunk=response.read1(min(8192,MAX_BYTES+1-len(data)))
            if not chunk:
                break
            data.extend(chunk)
            if len(data)>MAX_BYTES:
                raise ValueError("Research response too large")
        conn.remaining()
        text=bytes(data).decode("utf-8","strict")
        if mime=="text/html":
            parser=VisibleText()
            parser.feed(text)
            parser.close()
            text=" ".join(" ".join(parser.parts).split())
        # Reject rather than silently publish truncated evidence.
        if len(text)>MAX_TEXT:
            raise ValueError("Research text requires bounded extraction")
        return intake(source_id,url,parsed.hostname,text)
    finally:
        conn.close()
