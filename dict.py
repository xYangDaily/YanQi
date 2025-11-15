import sys
import minilzo
sys.modules["lzo"] = minilzo  # 伪装成 lzo，readmdict 会用它
from readmdict import MDX
from bs4 import BeautifulSoup


def parseResult(result):
    soup = BeautifulSoup(result, "html.parser")

    # 词头
    headword = soup.hw.get_text()
    # 拼音
    pinyin = soup.py.get_text()
    # 部首/笔画等信息
    info = [e.get_text() for e in soup.find_all("e")]

    # 所有义项（<p>标签）
    definitions = []
    for p in soup.find_all("p"):
        label = p.get("n") or p.get("t") or ""
        definitions.append(f"{label} {p.get_text()}")

    output = f"词头: {headword}\n拼音: {pinyin}\n信息: {info}\n释义:\n"
    for d in definitions:
        output += f" - {d}\n"
    return output


def main():
    mdx = MDX("AncientChineseDictV2/AncientChineseDict.mdx", encoding='utf-8')
    print(len(mdx))

    headwords = [*mdx]
    items = [*mdx.items()]

    n = len(headwords)
    m = len(items)
    if n == m:
        print(f'加载成功：共{n}条')
    else:
        print(f'ERROR:加载失败 {n}!={m}')

    raw_target = '好'
    target = raw_target.encode("utf-8")
    result = None

    if target in headwords:
        idx = headwords.index(target)
        result = items[idx][1].decode("utf-8")

    parseResult(result)

if __name__ == "__main__":
    main()