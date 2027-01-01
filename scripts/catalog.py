"""Check the V1.7 catalog, or initialize missing documents without replacing PRDs."""
import argparse
import posixpath
import re
import sys
import xml.etree.ElementTree as ET
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
DOCS = ROOT / "docs"
PRD = DOCS / "prd"
BOOK = DOCS / "ISCP_DP_功能架构清单_V1.7_自研评审稿_20261231.xlsx"


def read_catalog():
    with ZipFile(BOOK) as book:
        def xml(name):
            return ET.fromstring(book.read(name))

        sheets = xml("xl/workbook.xml").find("{*}sheets")
        sheet = next(s for s in sheets if s.get("name") == "02_三级功能架构")
        sid = next(v for k, v in sheet.attrib.items() if k.endswith("}id"))
        rels = xml("xl/_rels/workbook.xml.rels")
        path = next(r.get("Target") for r in rels if r.get("Id") == sid)
        data = xml(posixpath.normpath(posixpath.join("xl", path)).lstrip("/"))
        strings = []
        if "xl/sharedStrings.xml" in book.namelist():
            strings = ["".join(t.text or "" for t in si.iterfind(".//{*}t"))
                       for si in xml("xl/sharedStrings.xml")]
        for row in data.findall(".//{*}row"):
            if int(row.get("r")) < 4:
                continue
            values = {}
            for cell in row.findall("{*}c"):
                v = cell.findtext("{*}v", "")
                if cell.get("t") == "s":
                    v = strings[int(v)]
                elif cell.get("t") == "inlineStr":
                    v = "".join(t.text or "" for t in cell.iterfind(".//{*}t"))
                values[cell.get("r").rstrip("0123456789")] = v.strip()
            if not any(values.values()):
                continue
            fields = "code name wave module group role source target rule page basis"
            yield dict(zip(fields.split(), (values[k] for k in "ABCEFGHIJKO")))


def safe(value):
    return re.sub(r'[<>:"/\\|?*\s]+', "_", value).strip("._")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--init", action="store_true", help="create missing PRDs and refresh generated index")
    args = parser.parse_args()
    template = (DOCS / "templates/PRD.md").read_text()
    template = template.replace("(../prd/", "(../../../").replace("(../architecture/", "(../../../../architecture/")
    catalog = {}
    tree = {}
    for item in read_catalog():
        code = item["code"]
        if not re.fullmatch(r"DP-\d{2}-\d{3}", code) or code in catalog:
            sys.exit(f"无效或重复编号 {code}")
        module = code[:5] + "_" + safe(item["module"])
        group = safe(item["group"])
        path = PRD / module / group / (code + "_" + safe(item["name"])) / "PRD.md"
        catalog[code] = (path, item)
        tree.setdefault(module, {}).setdefault(group, []).append(code)
    counts = len(tree), sum(map(len, tree.values())), len(catalog)
    if counts != (17, 83, 120):
        sys.exit(f"与 V1.7 数量不符 {counts}")
    expected = {path for path, _ in catalog.values()}
    extra = set(PRD.rglob("PRD.md")) - expected
    if extra:
        sys.exit(f"存在未映射路径，请先核对目录迁移 {extra}")
    lines = ["# DP 三级功能与 PRD 索引", "",
             "[整体架构](../architecture/README.md) · [工程首页](../../README.md)", "",
             "按 V1.7 自动生成，共 17 个一级模块、83 个二级功能、120 个三级功能。点击编号进入唯一的 PRD 正文。", "",
             "目录覆盖率仅表示文件已建。编制状态以各 PRD 正文为准。", ""]
    errors = []
    for module, groups in tree.items():
        lines.extend(["## " + module.replace("_", " ", 1), "",
                      "| 二级功能 | 三级功能 | 建议波次 | 主责角色 |", "|---|---|---|---|"])
        for codes in groups.values():
            for code in codes:
                path, item = catalog[code]
                if args.init and not path.exists():
                    path.parent.mkdir(parents=True, exist_ok=True)
                    with path.open("x", encoding="utf-8") as f:
                        f.write(template.format(**item))
                if not path.exists() or not path.read_text().startswith("# " + code + " "):
                    errors.append(str(path.relative_to(ROOT)))
                link = f"[{code} · {item['name']}]({path.relative_to(PRD)})"
                lines.append(f"| {item['group']} | {link} | {item['wave']} | {item['role']} |")
        lines.append("")
    index = PRD / "README.md"
    content = "\n".join(lines)
    if args.init and not errors:
        index.write_text(content)
    if not index.exists() or index.read_text() != content:
        errors.append("docs/prd/README.md")
    if errors:
        sys.exit("缺失、标题编号不一致或索引过期\n" + "\n".join(errors))
    print("V1.7 校验通过 · 17 个模块 / 83 个二级功能 / 120 个三级功能及 PRD 路径")


if __name__ == "__main__":
    main()
