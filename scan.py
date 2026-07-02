#!/usr/bin/env python3
"""
扫描 images/ 目录下所有 PNG 图片，分析文件名规律，自动分组生成 data.js。
用法：python3 scan.py
"""
import os, re, json
from collections import OrderedDict

IMG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "images")
OUT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data.js")

# ── 文件名分析：提取分组键 ──────────────────────────────────
# 去掉扩展名，然后反复剥离末尾的 序号/分辨率/修饰词，剩余部分即为分组键

# 剥离顺序很重要：先剥分辨率(_数字x数字)，再剥修饰词(_final/_crop/_2x)，最后剥序号(_数字_或_数字)
STRIP_PATTERNS = [
    re.compile(r"_\d+x\d+$"),           # _1368x1536 分辨率
    re.compile(r"_\d+x\d+_$"),          # _2x_  （变体）
    re.compile(r"_(final|crop|2x|x2)$"),# 修饰词
    re.compile(r"_\d{3,}_$"),           # _00001_ 序号（末尾带下划线）
    re.compile(r"_\d{3,}$"),            # _00001  序号（末尾无下划线）
    re.compile(r"_\d{2}_$"),            # _01_ 短序号
    re.compile(r"_\d{2}$"),             # _01  短序号
    re.compile(r"_\d{5,}$"),            # 长数字
    re.compile(r"[\s_]\d{2}\.\d{2}\.\d{2}$"),  # _12.35.40 时间戳
]

def extract_group_key(rel_path):
    """从相对路径提取分组键，如 'jidi_3d_00001_.png' → 'jidi_3d'"""
    name, _ = os.path.splitext(rel_path)

    # 若带子目录（如 old/xxx.png），子目录作为前缀保留供分类
    parts = name.split("/")
    if len(parts) > 1:
        prefix = parts[0] + "/"
        stem = parts[-1]
    else:
        prefix = ""
        stem = name

    # 反复剥离末尾匹配的模式
    changed = True
    while changed:
        changed = False
        for pat in STRIP_PATTERNS:
            m = pat.search(stem)
            if m:
                stem = stem[:m.start()]
                changed = True
                break  # 剥掉一个后重新从第一个模式开始

    return prefix + stem if stem else prefix + stem  # stem 不会空


def natural_key(s):
    """自然排序：'abc10' > 'abc2'"""
    return [int(t) if t.isdigit() else t.lower() for t in re.split(r"(\d+)", s)]


def scan():
    groups = OrderedDict()  # key → [file_info, ...]

    for root, dirs, files in os.walk(IMG_DIR):
        # 跳过隐藏目录
        dirs[:] = [d for d in dirs if not d.startswith(".")]
        for f in files:
            if f.startswith(".") or not f.lower().endswith(".png"):
                continue
            full = os.path.join(root, f)
            rel = os.path.relpath(full, IMG_DIR)

            # 获取图片尺寸
            try:
                import subprocess
                info = subprocess.check_output(
                    ["sips", "-g", "pixelWidth", "-g", "pixelHeight", full],
                    stderr=subprocess.DEVNULL
                ).decode()
                w = int(re.search(r"pixelWidth: (\d+)", info).group(1))
                h = int(re.search(r"pixelHeight: (\d+)", info).group(1))
            except:
                w, h = 0, 0

            key = extract_group_key(rel)
            groups.setdefault(key, []).append({"file": rel, "w": w, "h": h})

    # 组内按文件名自然排序
    for g in groups.values():
        g.sort(key=lambda x: natural_key(x["file"]))

    # 组间排序：old/ 放最后，其余按组键自然排序
    def group_order(item):
        k, _ = item
        is_old = k.startswith("old/")
        return (is_old, natural_key(k))
    groups = OrderedDict(sorted(groups.items(), key=group_order))

    return groups


def category_label(key):
    """把分组键转成人类可读的分类名"""
    # 去除子目录前缀
    name = key.replace("old/", "").replace("/", " ")
    # 下划线转空格
    name = name.replace("_", " ").strip()
    # 首字母大写
    return " ".join(w.capitalize() if w.islower() else w for w in name.split())


def generate(groups):
    images = []
    cats = []  # [{key, label, count}]

    all_idx = 0
    for key, files in groups.items():
        label = category_label(key)
        start = all_idx
        for f in files:
            images.append(f)
        count = len(files)
        cats.append({"key": key, "label": label, "count": count, "start": start})
        all_idx += count

    # 生成 data.js
    lines = [
        "// 由 scan.py 自动生成，请勿手动编辑",
        "// 重新扫描：python3 scan.py",
        "const IMAGES = " + json.dumps(images, ensure_ascii=False, indent=2) + ";",
        "",
        "const CATEGORIES = " + json.dumps(cats, ensure_ascii=False, indent=2) + ";",
    ]
    with open(OUT_FILE, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + "\n")

    print(f"✅ 扫描完成：{len(images)} 张图片 → {len(cats)} 个分类 → {OUT_FILE}")
    for c in cats:
        print(f"   📁 {c['label']} ({c['count']}张)")


if __name__ == "__main__":
    os.chdir(os.path.dirname(os.path.abspath(__file__)))
    groups = scan()
    generate(groups)
