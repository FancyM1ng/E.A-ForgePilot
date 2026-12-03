"""Extract form fields and navigation from static HTML."""
from __future__ import annotations

from html.parser import HTMLParser

MAX_FIELDS = 200           # 超大原型（自动生成的表格页）只取前 N 个字段
MAX_LINKS = 50
MAX_TABLES = 20
MAX_TEXT = 80              # 单个标签/按钮/列头文字上限

# 需要标注必填/长度等约束的输入类型
_FIELD_TAGS = {"input", "select", "textarea"}


class _ProtoParser(HTMLParser):
    """最小状态机：只抽"需求关心的结构"，忽略样式/脚本细节。"""

    def __init__(self) -> None:
        super().__init__(convert_charrefs=True)
        self.title = ""
        self.headings: list[str] = []
        self.fields: list[dict] = []
        self.buttons: list[str] = []
        self.links: list[str] = []
        self.tables: list[list[str]] = []
        self.forms: list[dict] = []
        self._capture: str | None = None      # 正在收集文字的标签类别
        self._buf: list[str] = []
        self._current_field: dict | None = None
        self._current_select: dict | None = None
        self._label_stack: list[dict] = []
        self._pending_labels: dict[str, str] = {}   # for= → 标签文字（标签可能写在控件之前）
        self._in_table = False
        self._table_headers: list[str] | None = None
        self._skip_depth = 0                  # script/style 内不取文字

    # ---- 工具 ----
    def _take(self) -> str:
        text = "".join(self._buf)
        self._buf = []
        return " ".join(text.split())[:MAX_TEXT]

    def _add_field(self, tag: str, attrs: dict) -> None:
        # 按钮类 input 没有 name（也不该进字段清单）：先认出它们再判 name
        if tag == "input":
            ftype = (attrs.get("type") or "text").lower()
            if ftype in ("submit", "button", "reset"):
                label = (attrs.get("value") or "").strip()[:MAX_TEXT]
                if label:
                    self.buttons.append(label)
                return
        name = (attrs.get("name") or attrs.get("id") or "").strip()
        if not name:
            return                            # 无名控件多是样式钩子，不入清单
        field = {"tag": tag, "name": name, "id": (attrs.get("id") or "").strip(),
                 "type": (attrs.get("type") or ("text" if tag == "input" else tag)).lower(),
                 "label": (self._pending_labels.get((attrs.get("id") or "").strip())
                           or self._pending_labels.get(name) or ""),
                 "placeholder": (attrs.get("placeholder") or "").strip()[:MAX_TEXT],
                 "required": "required" in attrs,
                 "maxlength": (attrs.get("maxlength") or "").strip(),
                 "pattern": (attrs.get("pattern") or "").strip()[:MAX_TEXT],
                 "options": []}
        self.fields.append(field)
        if self._label_stack:
            self._label_stack[-1]["fields"].append(field)
        self._current_field = field
        if tag == "select":
            self._current_select = field

    # ---- HTMLParser 回调 ----
    def handle_starttag(self, tag: str, attrs_list) -> None:
        attrs = {k.lower(): (v or "") for k, v in attrs_list}
        if tag in ("script", "style"):
            self._skip_depth += 1
            return
        if self._skip_depth:
            return
        if tag == "title":
            self._capture = "title"
        elif tag in ("h1", "h2", "h3"):
            self._capture = "heading"
        elif tag == "form":
            self.forms.append({"action": attrs.get("action", ""),
                               "method": (attrs.get("method") or "get").lower()})
        elif tag == "label":
            self._label_stack.append({"for": (attrs.get("for") or "").strip(),
                                      "text": [], "fields": []})
            self._capture = "label"
        elif tag == "input":
            self._add_field("input", attrs)
        elif tag == "textarea":
            self._add_field("textarea", attrs)
        elif tag == "select":
            self._add_field("select", attrs)
        elif tag == "option":
            if self._current_select is not None:
                value = (attrs.get("value") or "").strip()
                self._current_select["_pending_option"] = value
                self._capture = "option"
        elif tag == "button":
            self.buttons.append((attrs.get("value") or "").strip())
            self._capture = "button"
        elif tag == "a":
            self._capture = "link"
        elif tag == "table":
            self._in_table = True
            self._table_headers = []
        elif tag == "th" and self._in_table:
            self._capture = "th"

    def handle_endtag(self, tag: str) -> None:
        if tag in ("script", "style"):
            self._skip_depth = max(0, self._skip_depth - 1)
            return
        if self._skip_depth:
            return
        if tag == "title" and self._capture == "title":
            self.title = self._take()
            self._capture = None
        elif tag in ("h1", "h2", "h3") and self._capture == "heading":
            text = self._take()
            if text:
                self.headings.append(text)
            self._capture = None
        elif tag == "label":
            text = self._take()
            if self._label_stack:
                entry = self._label_stack.pop()
                trailing = " ".join(entry["text"])
                text = " ".join(x for x in (text, trailing) if x).strip()[:MAX_TEXT]
                entry["text"] = text
                if entry["for"]:
                    self._pending_labels[entry["for"]] = text
                    for f in self.fields:            # 控件写在标签之前的情况
                        if f["id"] == entry["for"] or f["name"] == entry["for"]:
                            f["label"] = f["label"] or text
                for f in entry["fields"]:
                    f["label"] = f["label"] or text
            self._capture = None
        elif tag == "option":
            text = self._take()
            if self._current_select is not None:
                value = self._current_select.pop("_pending_option", "") or text
                if value and text and text != value:
                    # 保留“值（标签）”：业务口径常写在标签里
                    self._current_select["options"].append(f"{value}（{text}）")
                elif value or text:
                    self._current_select["options"].append(value or text)
            self._capture = None
        elif tag == "select":
            self._current_select = None
        elif tag == "button":
            text = self._take()
            if text:
                self.buttons.append(text)
            self._capture = None
        elif tag == "a":
            text = self._take()
            if text and len(self.links) < MAX_LINKS:
                self.links.append(text)
            self._capture = None
        elif tag == "table":
            if self._table_headers and len(self.tables) < MAX_TABLES:
                self.tables.append(self._table_headers)
            self._in_table = False
            self._table_headers = None
        elif tag == "th" and self._capture == "th":
            text = self._take()
            if text and self._table_headers is not None:
                self._table_headers.append(text)
            self._capture = None

    def handle_data(self, data: str) -> None:
        if self._skip_depth:
            return
        text = data.strip()
        if not text:
            return
        if self._capture:
            self._buf.append(text)
        elif self._label_stack:
            self._label_stack[-1]["text"].append(text)   # 包裹式 label 的文字


def parse_html(source: str) -> dict:
    """解析 HTML 文本 → {title, headings, forms, fields, buttons, links, tables}。

    容错优先：非法/不完整 HTML 也能解析（HTMLParser 本身宽容），异常一律降级为空结构。"""
    p = _ProtoParser()
    try:
        p.feed(source)
        p.close()
    except Exception as e:  # noqa: BLE001 —— 解析失败不能弄丢整个需求
        print(f"[htmlproto] 解析异常（降级为空结构）: {type(e).__name__}: {e}", flush=True)
    # 去重（同一字段在多个表单/多个区块重复出现）
    seen: set[tuple] = set()
    fields: list[dict] = []
    for f in p.fields:
        key = (f["name"], f["type"])
        if key in seen:
            continue
        seen.add(key)
        fields.append(f)
        if len(fields) >= MAX_FIELDS:
            break
    return {"title": p.title, "headings": p.headings[:20], "forms": p.forms[:10],
            "fields": fields, "buttons": _uniq(p.buttons)[:30],
            "links": _uniq(p.links)[:MAX_LINKS], "tables": p.tables[:MAX_TABLES]}


def _uniq(items: list[str]) -> list[str]:
    out: list[str] = []
    for it in items:
        if it and it not in out:
            out.append(it)
    return out


def render_prototype_md(parsed: dict, source_name: str = "") -> str:
    """渲染为 Markdown（拼进需求正文，供 decomposer / architect 使用）。

    没有任何可用结构时返回 ""（调用方按"无实质内容"处理，例如 JS 渲染的 SPA）。"""
    fields = parsed.get("fields") or []
    if not (fields or parsed.get("headings") or parsed.get("title")
            or parsed.get("tables") or parsed.get("links")):
        return ""
    out: list[str] = [f"\n\n---\n\n## 页面原型解析（{source_name or 'HTML'}）\n",
                      "> 从静态 HTML 提取。\n"]

    head = [t for t in (parsed.get("title"), *parsed.get("headings", [])) if t]
    if head:
        out.append("- 页面标题/层级：" + " › ".join(head[:6]))
    if parsed.get("links"):
        out.append("- 导航/链接（页面清单）：" + "、".join(parsed["links"][:15]))
    if parsed.get("buttons"):
        out.append("- 按钮文案：" + "、".join(parsed["buttons"][:15]))
    if fields:
        out.append("\n### 字段清单\n")
        out.append("| 字段名 | 类型 | 标签 | 必填 | 长度 | 校验 | 提示 |")
        out.append("|---|---|---|---|---|---|---|")
        for f in fields:
            out.append("| `{}` | {} | {} | {} | {} | {} | {} |".format(
                f["name"], f["type"], f["label"] or "-", "是" if f["required"] else "-",
                f["maxlength"] or "-", f["pattern"] or "-", f["placeholder"] or "-"))
        enums = [f for f in fields if f.get("options")]
        if enums:
            out.append("\n### 下拉/枚举候选值（业务取值范围）\n")
            for f in enums:
                label = f"（{f['label']}）" if f.get("label") else ""
                out.append(f"- `{f['name']}`{label}：{'、'.join(f['options'][:40])}")
    if parsed.get("tables"):
        out.append("\n### 表格列头（列表页字段口径）\n")
        for i, cols in enumerate(parsed["tables"], 1):
            out.append(f"- 表格 {i}：" + "、".join(cols))
    if parsed.get("forms"):
        forms = [fm for fm in parsed["forms"] if fm.get("action")]
        if forms:
            out.append("\n### 表单提交目标\n")
            for fm in forms:
                out.append(f"- {fm['method'].upper()} {fm['action']}")
    return "\n".join(out) + "\n"