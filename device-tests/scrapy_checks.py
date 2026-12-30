"""Checks for Scrapy and the packages it needs. They run inside an app, after the ones in device_checks.py.

Each package that had to be ported gets one, and it uses what is most likely to fail on a phone.
"""

import asyncio
import contextlib
import io
import json
import logging
import socket
import tempfile
from concurrent import interpreters
from importlib import metadata
from pathlib import Path
from typing import TYPE_CHECKING, Any

import aiodns
import aiohttp
import brotli
import cffi
import frostwork
import lxml.html
import scrapy.cmdline
from cryptography import x509
from cryptography.fernet import Fernet
from lxml import etree, isoschematron
from OpenSSL import SSL
from scrapy.crawler import AsyncCrawlerRunner, CrawlerProcess
from zope.interface import Interface, implementer
from zope.interface.adapter import LookupBase, LookupBasePy

if TYPE_CHECKING:
    from collections.abc import AsyncIterator, Iterator

SHOP = "https://books.toscrape.com/"  # made for trying out Scrapy


class BookSpider(scrapy.Spider):
    """Reads two pages of a shop, the second one by following a link."""

    name = "books"

    async def start(self) -> AsyncIterator[Any]:
        yield scrapy.Request(SHOP, cb_kwargs={"page": 1})

    def parse(self, response: Any, page: int = 1) -> Iterator[Any]:
        for book in response.css("article.product_pod"):
            yield {
                "title": book.css("h3 a::attr(title)").get(),
                "price": book.xpath(".//p[@class='price_color']/text()").re_first(r"[\d.]+"),
            }
        if page == 1:
            yield response.follow(response.css("li.next a")[0], cb_kwargs={"page": 2})


class _ErrorLog(logging.Handler):
    """Keeps every error that is logged, with its traceback."""

    def __init__(self) -> None:
        super().__init__(logging.ERROR)
        self.setFormatter(logging.Formatter("%(name)s: %(message)s"))
        self.messages: list[str] = []

    def emit(self, record: logging.LogRecord) -> None:
        self.messages.append(self.format(record))


def check_scrapy_crawls_as_often_as_needed() -> str:
    # What the README recommends for apps. It has to come before the next check, whose Twisted reactor stays for good.
    async def crawl() -> int:
        runner = AsyncCrawlerRunner({"TWISTED_REACTOR_ENABLED": False, "LOG_LEVEL": "INFO"})
        crawler = runner.create_crawler(BookSpider)
        await runner.crawl(crawler)
        assert crawler.stats is not None
        return int(crawler.stats.get_value("item_scraped_count", 0))

    counts = [asyncio.run(crawl()) for _ in range(2)]
    assert counts == [40, 40], counts
    return "2 crawls in one process"


def check_scrapy_crawler_process() -> str:
    with tempfile.TemporaryDirectory() as folder:
        feed = Path(folder) / "books.json"
        settings = {
            "FEEDS": {str(feed): {"format": "json", "encoding": "utf-8"}},
            "LOG_LEVEL": "INFO",
            "ROBOTSTXT_OBEY": True,
        }
        process = CrawlerProcess(settings)
        crawler = process.create_crawler(BookSpider)
        errors = _ErrorLog()
        logging.getLogger().addHandler(errors)
        process.crawl(crawler)
        process.start()
        books = json.loads(feed.read_text(encoding="utf-8"))
    assert crawler.stats is not None
    stats = crawler.stats.get_stats()
    assert stats["finish_reason"] == "finished", stats
    assert not errors.messages, errors.messages
    assert len(books) == 40, stats
    assert all(book["title"] and float(book["price"]) > 0 for book in books)
    return f"{len(books)} books from 2 pages in {stats['elapsed_time_seconds']:.1f} s"


def check_scrapy_creates_a_project() -> str:
    # copies templates from its own folder, so it needs that as real files
    with tempfile.TemporaryDirectory() as folder:
        arguments = ["scrapy", "startproject", "example", folder]
        with contextlib.suppress(SystemExit), contextlib.redirect_stdout(io.StringIO()):
            scrapy.cmdline.execute(arguments)
        created = {path.name for path in Path(folder, "example").iterdir()}
    assert {"settings.py", "spiders", "items.py"} <= created, created
    return f"{len(created)} files"


def check_lxml_reads_other_encodings() -> str:
    # Android's own iconv knows neither of them
    for encoding, text in {"gb18030": "中文网页", "shift_jis": "日本語"}.items():
        page = f"<html><meta charset={encoding}><p>{text}</p></html>".encode(encoding)
        assert lxml.html.document_fromstring(page).findtext(".//p") == text, encoding
    schema = etree.XML(  # its stylesheets are files next to lxml's code
        '<schema xmlns="http://purl.oclc.org/dsdl/schematron"><pattern><rule context="a">'
        '<assert test="b">no b</assert></rule></pattern></schema>'
    )
    assert isoschematron.Schematron(schema).validate(etree.XML("<a><b/></a>"))
    return f"libxml2 {'.'.join(map(str, etree.LIBXML_VERSION))}"


def check_cffi_callback() -> str:
    # iOS forbids writing code at run time, so this shows that libffi uses its ready-made callbacks
    ffi = cffi.FFI()
    ffi.cdef("void qsort(void *, size_t, size_t, int (*)(const void *, const void *));")

    @ffi.callback("int(const void *, const void *)")  # type: ignore[untyped-decorator]
    def compare(left: Any, right: Any) -> int:
        return int(ffi.cast("int *", left)[0] - ffi.cast("int *", right)[0])

    numbers = ffi.new("int[]", [3, 1, 2])
    ffi.dlopen(None).qsort(numbers, 3, ffi.sizeof("int"), compare)
    assert list(numbers) == [1, 2, 3], list(numbers)
    return f"cffi {cffi.__version__}"


def check_cryptography_and_openssl() -> str:
    cipher = Fernet(Fernet.generate_key())
    assert cipher.decrypt(cipher.encrypt(b"secret")) == b"secret"
    context = SSL.Context(SSL.TLS_CLIENT_METHOD)
    with socket.create_connection(("books.toscrape.com", 443), timeout=20) as connection:
        connection.settimeout(None)
        tls = SSL.Connection(context, connection)
        tls.set_tlsext_host_name(b"books.toscrape.com")
        tls.set_connect_state()
        tls.do_handshake()
        certificate = tls.get_peer_certificate(as_cryptography=True)
    assert isinstance(certificate, x509.Certificate)
    return f"{tls.get_protocol_version_name()} with {SSL.SSLeay_version(0).decode()}"


def check_c_ares_finds_the_dns_servers() -> str:
    async def main() -> tuple[list[str], int]:
        async with aiodns.DNSResolver() as resolver:
            result = await resolver.query_dns("pypi.org", "A")
            return resolver.nameservers, len(result.answer)

    servers, answers = asyncio.run(main())
    assert not any(server.startswith("127.") for server in servers), servers
    assert answers > 0
    return f"{len(servers)} servers gave {answers} answers"


def check_aiohttp_over_https() -> str:
    async def main() -> tuple[int, str]:
        async with aiohttp.ClientSession() as session, session.get(SHOP) as response:
            return response.status, await response.text()

    status, text = asyncio.run(main())
    assert status == 200
    assert "Books to Scrape" in text
    return f"{len(text)} characters"


def check_brotli_and_frostwork() -> str:
    data = b"python-mobile " * 1000
    assert brotli.decompress(brotli.compress(data)) == data
    page = b"<html><head><base href='https://example.com/a/'><meta http-equiv=refresh content='0; url=b'>"
    found = frostwork.navigation(page, "https://example.com/")
    assert "https://example.com/a/" in repr(found), found
    return f"brotli {brotli.__version__}"


def check_zope_interface_is_compiled() -> str:
    class Shape(Interface):
        """Something to look up."""

    @implementer(Shape)
    class Circle:
        pass

    assert Shape.providedBy(Circle())
    assert LookupBase is not LookupBasePy, "uses the slow version written in Python"
    return str(LookupBase.__module__)


def check_package_versions() -> str:
    names = {item.metadata["Name"].lower() for item in metadata.distributions()}
    assert {"scrapy", "twisted", "lxml", "cryptography", "pyopenssl"} <= names, names
    assert metadata.entry_points(group="console_scripts", name="scrapy")
    return f"{len(names)} packages, Scrapy {metadata.version('scrapy')}"


def check_packages_in_a_subinterpreter() -> str:
    # only packages written in Python: lxml and others refuse subinterpreters on every platform
    interpreter = interpreters.create()
    try:
        interpreter.exec("import device_checks, itemadapter, jmespath, w3lib.url")
    finally:
        interpreter.close()
    return "finds the app's modules and the packages"
