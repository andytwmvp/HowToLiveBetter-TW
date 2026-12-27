"""Reader-copy hash helpers for additive, independently tested navigation links."""
import hashlib


ADDITIVE_CHAPTER_CATALOG_LINKS = (
    "[第4章：時間安排與工作決策](book/ch04/README.md) · ".encode("utf-8"),
    "[第10章：人際關係與家庭生活](book/ch10/README.md) · ".encode("utf-8"),
    "[第11章：工作交接與資訊安全](book/ch11/README.md) · ".encode("utf-8"),
    "[第9章：生活中的法律與財產風險](book/ch09/README.md) · ".encode("utf-8"),
    "[第6章：健康資訊與不必要的醫療支出](book/ch06/README.md) · ".encode("utf-8"),
    "[第3章：保留精神與注意力](book/ch03/README.md) · ".encode("utf-8"),
    "[第8章：交通事故、防詐與法律求助](book/ch08/README.md) · ".encode("utf-8"),
    "[第2章：建立能持續的健康生活](book/ch02/README.md) · ".encode("utf-8"),
    "[第5章：省下不必要支出，保護財務選擇](book/ch05/README.md) · ".encode("utf-8"),
    "[第12章：食品營業與安全](book/ch12/README.md) · ".encode("utf-8"),
    "[第18章：生育與育兒規劃](book/ch18/README.md) · ".encode("utf-8"),
    "[第31章：成年後的工作與生活選擇](book/ch31/README.md) · ".encode("utf-8"),
    "[第32章：海外就學與簽證](book/ch32/README.md) · ".encode("utf-8"),
    "[第20章：新生兒與嬰兒照護](book/ch20/README.md) · ".encode("utf-8"),
    "[第22章：休閒與紓壓](book/ch22/README.md) · ".encode("utf-8"),
    "[第27章：懷孕與生產](book/ch27/README.md) · ".encode("utf-8"),
    "[第28章：體重管理與美容醫學](book/ch28/README.md) · ".encode("utf-8"),
    "[第29章：重大變故後的身心支持](book/ch29/README.md) · ".encode("utf-8"),
    "[第30章：孩子上學後的健康與安全](book/ch30/README.md) · ".encode("utf-8"),
    "[第31章：成年後的工作與生活選擇](book/ch31/README.md) · ".encode("utf-8"),
    "[第32章：海外就學與簽證](book/ch32/README.md) · ".encode("utf-8"),
    "[第33章：脊髓損傷後的生活與照護](book/ch33/README.md) · ".encode("utf-8"),
)
TERMINAL_ADDITIVE_CHAPTER_LINK = (
    "[第34章：家庭用藥安全](book/ch34/README.md)".encode("utf-8")
)
ADDITIVE_GUIDE_LINKS = {
    "README.md": (
        " · [行動電源安全](locales/zh-TW/guides/行動電源安全.md)".encode("utf-8"),
        " · [市區淹水與地下空間安全](locales/zh-TW/guides/市區淹水與地下空間安全.md)".encode("utf-8"),
        " · [搭機亂流與緊急撤離安全](locales/zh-TW/guides/搭機亂流與緊急撤離安全.md)".encode("utf-8"),
    ),
    "locales/zh-TW/README.md": (
        " · [行動電源安全](guides/行動電源安全.md)".encode("utf-8"),
        " · [市區淹水與地下空間安全](guides/市區淹水與地下空間安全.md)".encode("utf-8"),
        " · [搭機亂流與緊急撤離安全](guides/搭機亂流與緊急撤離安全.md)".encode("utf-8"),
    ),
}


def historical_reader_copy_sha256(path, content):
    """Hash a reader document after removing links added after its snapshot.

    Old cleanup records predate later additive chapter links. When validating
    those immutable records, normalize only the exact known links; any other
    catalog or wording change remains part of the digest.
    """
    for additive_guide_link in ADDITIVE_GUIDE_LINKS.get(path, ()):
        if content.count(additive_guide_link) == 1:
            content = content.replace(additive_guide_link, b"", 1)
    if path == "locales/zh-TW/README.md":
        for link in ADDITIVE_CHAPTER_CATALOG_LINKS:
            if content.count(link) == 1:
                content = content.replace(link, b"", 1)
        if content.count(TERMINAL_ADDITIVE_CHAPTER_LINK) == 1:
            content = content.replace(
                " · ".encode("utf-8") + TERMINAL_ADDITIVE_CHAPTER_LINK,
                b"",
                1,
            )
    return hashlib.sha256(content).hexdigest()
