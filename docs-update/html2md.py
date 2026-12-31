"""Convert the HTML written by javadoc and rustdoc, which have no Markdown output, to Markdown."""
import html
import os
import re
from pathlib import Path
from urllib.parse import unquote, urlsplit

from bs4 import BeautifulSoup
from markdownify import MarkdownConverter

HEADINGS = ["h1", "h2", "h3", "h4", "h5", "h6"]
# Page furniture, search boxes and the auto-trait/blanket impls rustdoc repeats on every type.
NOISE = ("script, style, nav, button, form, noscript, rustdoc-toolbar, .sub-nav, .out-of-band, a.src, a.anchor, a.doc-anchor, summary.hideme, "
         "a.anchor-link, .copy, .tooltip, #synthetic-implementations, #synthetic-implementations-list, "
         "#blanket-implementations, #blanket-implementations-list")


def tables_from_grids(soup):
    """Turn javadoc's CSS-grid summaries into real tables."""
    for grid in soup.select("div.summary-table"):
        columns = 3 if "three-column-summary" in grid.get("class", []) else 2
        cells = grid.find_all("div", recursive=False)
        table = soup.new_tag("table")
        for start in range(0, len(cells), columns):
            row = soup.new_tag("tr")
            for cell in cells[start:start + columns]:
                cell.name = "th" if "table-header" in cell.get("class", []) else "td"
                row.append(cell.extract())
            table.append(row)
        grid.replace_with(table)


def simplify(soup, language):
    """Reduce tool-specific markup to plain headings, lists, tables and code blocks."""
    for tag in soup.select(NOISE):
        tag.decompose()
    tables_from_grids(soup)
    for signature in soup.select("div.member-signature, div.type-signature, div.package-signature, pre.item-decl"):
        text = re.sub(r"[\u200b\ufeff]", "", signature.get_text()).replace("\xa0", " ").strip()
        signature.clear()
        signature.name = "pre"
        signature["class"] = [f"language-{language}"]
        signature.string = text
    for link in soup.select("a[title]"):
        del link["title"]
    for code in soup.select("pre.rust"):
        code["class"] = ["language-rust"]
    for header in soup.select(".code-header"):
        text = " ".join(header.get_text().split())
        header.clear()
        header.append(soup.new_tag("code", string=text))
    for layout in soup.select("ul.summary-list, ul.member-list, ul.details-list, ul.inheritance"):
        for item in layout.find_all("li", recursive=False):
            item.name = "div"
        layout.name = "div"
    # Markdown code spans cannot hold links, so split <code><a>name</a>(args)</code> around them.
    for code in soup.select("code:has(a)"):
        for link in code.find_all("a"):
            link.string = link.get_text()
            link.string.wrap(soup.new_tag("code"))
        for text in code.find_all(string=True, recursive=False):
            if re.search(r"\w|\(", text):
                text.wrap(soup.new_tag("code"))
        code.unwrap()
    definition_lists(soup)
    for listing in soup.select("dl.item-table"):
        listing.name = "table"
        header = soup.new_tag("tr")
        for title in ("Name", "Description"):
            header.append(soup.new_tag("th", string=title))
        listing.insert(0, header)
        for term in listing.find_all("dt", recursive=False):
            row = soup.new_tag("tr")
            term.insert_before(row)
            description = term.find_next_sibling()
            term.name = "td"
            row.append(term.extract())
            if description is not None and description.name == "dd":
                description.name = "td"
                row.append(description.extract())
            else:
                row.append(soup.new_tag("td"))


def definition_lists(soup):
    """Write <dl class="notes"> (parameters, returns, throws) as bold labels with bullets."""
    title = soup.find("h1")
    is_interface = title is not None and "Interface" in title.get_text()
    for notes in soup.select("dl.notes"):
        bullets = None
        keep = True
        for item in notes.find_all(["dt", "dd"], recursive=False):
            if item.name == "dt":
                # javadoc puts this note on classes whose annotations it cannot resolve.
                keep = is_interface or not item.get_text().startswith("Functional Interface")
                item.name = "p"
                item.string = item.get_text()
                item.string.wrap(soup.new_tag("strong"))
                bullets = soup.new_tag("ul")
                item.insert_after(bullets)
                if not keep:
                    item.decompose()
            elif keep and bullets is not None:
                item.name = "li"
                bullets.append(item.extract())
            else:
                item.decompose()
        notes.name = "div"


def code_language(pre):
    """Return the fence language of a code block."""
    return next((c.removeprefix("language-") for c in pre.get("class", []) if c.startswith("language-")), "")


def convert(html_dir, out_dir, language, skip=lambda name: False):
    """Convert every page under html_dir, rewriting links between pages to the .md files."""
    html_dir, out_dir = Path(html_dir), Path(out_dir)
    pages = {}
    for path in sorted(html_dir.rglob("*.html")):
        name = path.relative_to(html_dir).as_posix()
        if skip(name):
            continue
        soup = BeautifulSoup(path.read_text(encoding="utf-8"), "html.parser")
        body = soup.select_one("#main-content") or soup.find("main")
        if body is None or soup.find("meta", attrs={"http-equiv": re.compile("refresh", re.I)}):
            continue
        simplify(soup, language)
        pages[name] = (soup, body)

    # Resolve links first: anchors are only written where some page links to them.
    targets = set()
    for name, (_, body) in pages.items():
        for link in body.find_all("a", href=True):
            url = urlsplit(link["href"])
            if url.scheme or url.netloc:
                continue
            target = os.path.normpath(os.path.join(os.path.dirname(name), unquote(url.path))) if url.path else name
            if target not in pages:
                link.unwrap()
                continue
            anchor = f"#{url.fragment}" if url.fragment else ""
            link["href"] = (url.path[:-len(".html")] + ".md" if url.path else "") + anchor
            if anchor:
                targets.add((target, unquote(url.fragment)))

    converter = MarkdownConverter(heading_style="ATX", code_language_callback=code_language,
                                  bullets="-", escape_underscores=False, escape_asterisks=False)
    for name, (soup, body) in pages.items():
        for tag in body.find_all(id=True):
            if (name, tag["id"]) in targets:
                heading = tag if tag.name in HEADINGS else tag.find(HEADINGS)
                (heading or tag).insert(0, f"\ue000{tag['id']}\ue001")
        text = converter.convert_soup(body)
        text = re.sub("\ue000(.*?)\ue001", lambda m: f'<a id="{html.escape(m[1].replace(chr(92), ""))}"></a>', text)
        text = re.sub(r"[ \t]+\n", "\n", text.replace("\u200b", "").replace("\xa0", " "))
        text = re.sub(r"\n{3,}", "\n\n", text).strip() + "\n"
        out = out_dir / (name[:-len(".html")] + ".md")
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text, encoding="utf-8")
