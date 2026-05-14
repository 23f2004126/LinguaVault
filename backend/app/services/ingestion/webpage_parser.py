from __future__ import annotations

from urllib.request import Request, urlopen

from bs4 import BeautifulSoup


def parse_webpage_url(url: str) -> str:
    request = Request(
        url,
        headers={
            "User-Agent": (
                "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
                "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36"
            )
        },
    )

    with urlopen(request, timeout=10) as response:
        content_type = response.headers.get("Content-Type", "")
        charset = response.headers.get_content_charset() or "utf-8"
        payload = response.read()

    if "text/html" not in content_type:
        return payload.decode(charset, errors="ignore")

    html = payload.decode(charset, errors="ignore")
    soup = BeautifulSoup(html, "html.parser")

    for tag_name in ("script", "style", "noscript", "svg", "form", "header", "footer", "nav", "aside"):
        for tag in soup.find_all(tag_name):
            tag.decompose()

    main = soup.find("main") or soup.find("article") or soup.body or soup
    text = main.get_text("\n", strip=True)
    title = soup.title.get_text(" ", strip=True) if soup.title else ""
    if title and not text.startswith(title):
        return f"{title}\n\n{text}"
    return text
