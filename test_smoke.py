# -*- coding: utf-8 -*-
"""冒烟测试：用临时目录模拟游戏 media（基于 FH6 真实 schema），验证 修改/还原/文件锁定。"""
import os
import sys
import json
import shutil
import tempfile
import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
spec = importlib.util.spec_from_file_location("fh6tool", os.path.join(HERE, "FH6交通修改器.py"))
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)

LOG = []
def log(msg):
    LOG.append(msg)

fails = []
def check(name, cond):
    print(("  ✔ " if cond else "  ✗ ") + name)
    if not cond:
        fails.append(name)

DENS_DIR = "OpenWorld/Brio/AIDensities"
ORIG_DEFAULT = (
    '<Densities>\n'
    '    <ParkingDensity min="0.1" max="0.1" />\n'
    '\t<DensityList cartype="traffic">\n'
    '\t\t<Density id="2" name="a" color="0xFCFF04" min="0.1" max="0.5" speed="50" />\n'
    '\t\t<Density id="5" name="freeway" color="0x00B2EC" min="0.4" max="1.0" speed="70" />\n'
    '\t</DensityList>\n'
    '\t<DensityList cartype="festival">\n'
    '\t\t<Density id="2" name="a" color="0xFCFF04" min="0.1" max="0.2" />\n'
    '\t</DensityList>\n'
    '</Densities>\n'
)
ORIG_RACE = (
    '<Densities allowedVehicles="13">\n'
    '\t<DensityList cartype="traffic">\n'
    '\t\t<Density id="2" name="a" color="0xFCFF04" min="0.02" max="0.2" speed="50" />\n'
    '\t</DensityList>\n'
    '</Densities>\n'
)
ORIG_UNRELATED = '<config><foo min="100" max="200" /><bar width="50"/></config>'

tmp = tempfile.mkdtemp(prefix="fh6_test_")
try:
    game = os.path.join(tmp, "game")
    media = os.path.join(game, "media")
    dens = os.path.join(media, DENS_DIR)
    os.makedirs(dens)
    with open(os.path.join(dens, "DensityValues_Default.xml"), "w", encoding="utf-8") as f:
        f.write(ORIG_DEFAULT)
    with open(os.path.join(dens, "DensityValues_Race.xml"), "w", encoding="utf-8") as f:
        f.write(ORIG_RACE)
    with open(os.path.join(media, "unrelated.xml"), "w", encoding="utf-8") as f:
        f.write(ORIG_UNRELATED)

    # ---- 方式2：规则改值（traffic_off → 0） ----
    print("== 方式2 · traffic_off（全部置 0） ==")
    ok = mod.apply_rules_mode(game, media, "traffic_off", "0", log)
    check("apply 返回 True", ok is True)
    t = open(os.path.join(dens, "DensityValues_Default.xml"), encoding="utf-8").read()
    r = open(os.path.join(dens, "DensityValues_Race.xml"), encoding="utf-8").read()
    u = open(os.path.join(media, "unrelated.xml"), encoding="utf-8").read()
    check("traffic a → min=0 max=0", 'name="a" color="0xFCFF04" min="0" max="0" speed="50"' in t)
    check("traffic freeway → min=0 max=0", 'name="freeway" color="0x00B2EC" min="0" max="0" speed="70"' in t)
    check("Race 文件也被置 0", 'name="a" color="0xFCFF04" min="0" max="0" speed="50"' in r)
    check("ParkingDensity 不受影响", '<ParkingDensity min="0.1" max="0.1" />' in t)
    check("文件锁定生效：unrelated.xml 未被改动", u == ORIG_UNRELATED)

    # ---- 方式2：还原 ----
    print("== 方式2 · 一键还原 ==")
    ok = mod.restore(game, media, log)
    check("restore 返回 True", ok is True)
    check("Default 恢复原样", open(os.path.join(dens, "DensityValues_Default.xml"), encoding="utf-8").read() == ORIG_DEFAULT)
    check("Race 恢复原样", open(os.path.join(dens, "DensityValues_Race.xml"), encoding="utf-8").read() == ORIG_RACE)

    # ---- 方式2：traffic_custom → 1.0 ----
    print("== 方式2 · traffic_custom（1.0） ==")
    ok = mod.apply_rules_mode(game, media, "traffic_custom", "1.0", log)
    t = open(os.path.join(dens, "DensityValues_Default.xml"), encoding="utf-8").read()
    check("custom：traffic a → min=1.0 max=1.0", 'name="a" color="0xFCFF04" min="1.0" max="1.0" speed="50"' in t)
    check("custom：festival 也变 1.0", '<Density id="2" name="a" color="0xFCFF04" min="1.0" max="1.0" />' in t)

    # ---- 方式1：文件替换 ----
    print("== 方式1 · 文件替换 ==")
    fake_mod = os.path.join(tmp, "fake_mod")
    os.makedirs(os.path.join(fake_mod, DENS_DIR))
    with open(os.path.join(fake_mod, DENS_DIR, "DensityValues_Default.xml"), "w", encoding="utf-8") as f:
        f.write("<Densities><DensityList cartype=\"traffic\"/></Densities>")
    with open(os.path.join(fake_mod, "newfile.xml"), "w", encoding="utf-8") as f:
        f.write("<mod>new</mod>")
    old_mod_dir = mod.MOD_DIR
    mod.MOD_DIR = fake_mod
    try:
        ok = mod.apply_copy_mode(game, media, log)
    finally:
        mod.MOD_DIR = old_mod_dir
    check("apply_copy 返回 True", ok is True)
    check("DensityValues_Default 已被 mod 覆盖", "cartype=\"traffic\"/>" in
          open(os.path.join(dens, "DensityValues_Default.xml"), encoding="utf-8").read())
    check("newfile.xml 已安装", os.path.isfile(os.path.join(media, "newfile.xml")))

    # ---- 方式1：还原 ----
    print("== 方式1 · 一键还原 ==")
    ok = mod.restore(game, media, log)
    check("restore 返回 True", ok is True)
    check("Default 还原为原始内容", open(os.path.join(dens, "DensityValues_Default.xml"), encoding="utf-8").read() == ORIG_DEFAULT)
    check("newfile.xml 已被移除", os.path.exists(os.path.join(media, "newfile.xml")) is False)

    # ---- 备份去重 ----
    print("== 备份去重 ==")
    mod.apply_rules_mode(game, media, "traffic_off", "0", log)
    mod.apply_rules_mode(game, media, "traffic_off", "0", log)
    man = os.path.join(mod.backup_root(game), "manifest.json")
    m = json.load(open(man, encoding="utf-8"))
    check("manifest 去重（2 个文件）", len(m) == 2 and len(set(m)) == 2)

    print()
    if fails:
        print("失败项：", fails)
        sys.exit(1)
    print("全部通过 ✔")
finally:
    shutil.rmtree(tmp, ignore_errors=True)
