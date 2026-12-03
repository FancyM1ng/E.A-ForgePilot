from __future__ import annotations

from app import htmlproto as hp

PAGE = """<!doctype html>
<html><head><title>图书目录</title><style>.a{color:red}</style>
<script>var x = "input name='hacked'";</script></head>
<body>
<h1>图书登记</h1><h2>基础信息</h2>
<form action="/book/save" method="post">
  <label for="binding">装帧类型</label>
  <select name="binding" id="binding" required>
    <option value="paper">标准</option>
    <option value="hard">精装</option>
  </select>
  <label>图书名称 <input name="bookTitle" type="text" maxlength="32" required placeholder="请输入书名"></label>
  <input name="price" type="number" pattern="\\d+(\\.\\d{1,2})?">
  <input type="submit" value="提交">
  <button>保存草稿</button>
</form>
<table><tr><th>编号</th><th>定价</th><th>状态</th></tr>
<tr><td>1</td><td>2</td><td>3</td></tr></table>
<nav><a href="/list">图书列表</a><a href="/list">图书列表</a><a href="/rule">分类</a></nav>
</body></html>"""


def test_parse_html_extracts_fields_and_enums():
    parsed = hp.parse_html(PAGE)
    assert parsed["title"] == "图书目录"
    assert parsed["headings"][:2] == ["图书登记", "基础信息"]
    by_name = {f["name"]: f for f in parsed["fields"]}

    gt = by_name["binding"]
    assert gt["tag"] == "select" and gt["required"] is True
    assert gt["label"] == "装帧类型"                     # for= 关联
    assert gt["options"] == ["paper（标准）", "hard（精装）"]

    cust = by_name["bookTitle"]
    assert cust["label"] == "图书名称" and cust["required"] is True    # 包裹式 label
    assert cust["maxlength"] == "32" and cust["placeholder"] == "请输入书名"

    price = by_name["price"]
    assert price["type"] == "number" and price["pattern"] == "\\d+(\\.\\d{1,2})?"
    assert price["required"] is False

    assert "提交" in parsed["buttons"] and "保存草稿" in parsed["buttons"]
    assert parsed["tables"] == [["编号", "定价", "状态"]]
    assert parsed["links"] == ["图书列表", "分类"]    # 去重
    assert parsed["forms"] == [{"action": "/book/save", "method": "post"}]
    # script/style 内容不得污染字段清单
    assert not any("hacked" in f["name"] for f in parsed["fields"])


def test_render_prototype_md_shape():
    md = hp.render_prototype_md(hp.parse_html(PAGE), "book.html")
    assert "页面原型解析（book.html）" in md
    assert "### 字段清单" in md and "`binding`" in md
    assert "paper（标准）" in md                # 枚举候选值单独成节
    assert "### 表格列头（列表页字段口径）" in md and "定价" in md
    assert "POST /book/save" in md


def test_spa_and_garbage_degrade_to_empty():
    """JS 渲染的 SPA / 非 HTML：静态解析必然拿不到东西 → 渲染为空串（不假装有内容）。"""
    spa = "<html><body><div id='app'></div><script>renderAll()</script></body></html>"
    assert hp.parse_html(spa)["fields"] == []
    assert hp.render_prototype_md(hp.parse_html(spa)) == ""
    assert hp.render_prototype_md(hp.parse_html("not html at all")) == ""


def test_fields_deduped_and_capped():
    many = "".join(f'<input name="f{i}">' for i in range(hp.MAX_FIELDS + 30))
    parsed = hp.parse_html(f"<form>{many}</form>")
    assert len(parsed["fields"]) == hp.MAX_FIELDS
    dup = hp.parse_html('<input name="a"><input name="a" type="text">')
    assert len(dup["fields"]) == 1                       # 同名同类型只留一个


def test_unnamed_controls_ignored():
    """无 name/id 的控件（多数是样式钩子）不入字段清单。"""
    parsed = hp.parse_html('<form><input type="text"><input name="ok"></form>')
    assert [f["name"] for f in parsed["fields"]] == ["ok"]