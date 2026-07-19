from __future__ import annotations

import sys
import zipfile
from collections import Counter
from pathlib import Path
from xml.etree import ElementTree as ET


NS = {"w": "http://schemas.openxmlformats.org/wordprocessingml/2006/main"}
W = "{%s}" % NS["w"]


def border_signature(parent: ET.Element | None, child_name: str) -> tuple:
    if parent is None:
        return ()
    borders = parent.find(f"w:{child_name}", NS)
    if borders is None:
        return ()
    result = []
    for side in ("top", "left", "bottom", "right", "insideH", "insideV"):
        node = borders.find(f"w:{side}", NS)
        if node is not None:
            result.append(
                (
                    side,
                    node.get(W + "val", ""),
                    node.get(W + "sz", ""),
                    node.get(W + "color", ""),
                )
            )
    return tuple(result)


def cell_signature(cell: ET.Element) -> tuple:
    return border_signature(cell.find("w:tcPr", NS), "tcBorders")


def audit(path: Path) -> int:
    with zipfile.ZipFile(path) as package:
        root = ET.fromstring(package.read("word/document.xml"))
    tables = root.findall(".//w:tbl", NS)
    print(f"FILE={path}")
    print(f"TABLES={len(tables)}")
    patterns = Counter()
    failures = []
    for table_index, table in enumerate(tables, 1):
        rows = table.findall("w:tr", NS)
        cells = [row.findall("w:tc", NS) for row in rows]
        table_sig = border_signature(table.find("w:tblPr", NS), "tblBorders")
        header_sigs = {cell_signature(cell) for cell in cells[0]} if cells else set()
        middle_sigs = {
            cell_signature(cell)
            for row in cells[1:-1]
            for cell in row
        }
        last_sigs = {cell_signature(cell) for cell in cells[-1]} if len(cells) > 1 else header_sigs
        patterns[
            (table_sig, tuple(sorted(header_sigs)), tuple(sorted(middle_sigs)), tuple(sorted(last_sigs)))
        ] += 1

        tbl = {side: (val, size) for side, val, size, _ in table_sig}
        header_ok = all(
            {side: (val, size) for side, val, size, _ in sig}.get(side, ("", ""))[0]
            == "single"
            for sig in header_sigs
            for side in ("top", "bottom")
        )
        last_ok = all(
            {side: (val, size) for side, val, size, _ in sig}.get("bottom", ("", ""))[0]
            == "single"
            for sig in last_sigs
        )
        no_verticals = all(
            {side: val for side, val, _, _ in sig}.get(side, "nil") in {"nil", "none"}
            for sig in header_sigs | middle_sigs | last_sigs
            for side in ("left", "right")
        )
        middle_clear = all(
            {side: val for side, val, _, _ in sig}.get(side, "nil") in {"nil", "none"}
            for sig in middle_sigs
            for side in ("top", "bottom", "left", "right")
        )
        ok = (
            tbl.get("top", ("", ""))[0] == "single"
            and tbl.get("bottom", ("", ""))[0] == "single"
            and header_ok
            and last_ok
            and no_verticals
            and middle_clear
        )
        if not ok:
            failures.append(table_index)
        print(
            f"T{table_index:02d}: rows={len(rows)} cols={len(cells[0]) if cells else 0} "
            f"three_line={'YES' if ok else 'NO'} tbl={table_sig} "
            f"header={sorted(header_sigs)} middle={sorted(middle_sigs)} last={sorted(last_sigs)}"
        )
    print(f"DISTINCT_BORDER_PATTERNS={len(patterns)}")
    print(f"FAILURES={failures}")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(audit(Path(sys.argv[1]).resolve()))
