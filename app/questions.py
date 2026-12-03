import re

MAX_BLOCKERS = 12
MAX_TEXT = 600


def doc_confirmations(text: str) -> list[dict]:
    """从产出文档的「待确认项」表解析未解决问题（阻塞点形状，复用中断/模态页/答复通道）。

    表行：`| # | 问题 | 是否阻塞开工 | 建议默认处理 |`；无章节/写「（无）」→ 空列表。
    映射：title=问题，why=是否阻塞，options=[建议默认处理]（供人一键选）。
    只在「待确认项」章节内找（到下一个二级标题为止），不误收后面的改动清单表。"""
    text = str(text or "")
    i = text.find("待确认项")
    if i < 0:
        return []
    j = text.find("\n## ", i)
    seg = text[i:j if j > 0 else i + 8000]
    out: list[dict] = []
    for n, m in enumerate(re.finditer(
            r"^\|\s*(\d+)\s*\|([^|\n]*)\|([^|\n]*)\|([^|\n]*)\|", seg, re.MULTILINE), 1):
        q = m.group(2).strip().strip("*`")
        blocking = m.group(3).strip()
        if not q or q == "问题" or q.startswith("-"):
            continue
        if "已确认" in blocking or "人的答复" in blocking:
            continue              # 已写回人的答复 → 已解决，不再列给人
        suggestion = m.group(4).strip().strip("*`")
        opts = [suggestion] if suggestion and suggestion != "建议默认处理" else []
        out.append({"id": f"C{n}", "title": q[:MAX_TEXT],
                    "why": blocking[:MAX_TEXT], "options": opts})
        if len(out) >= MAX_BLOCKERS:
            break
    return out
