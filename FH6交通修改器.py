# -*- coding: utf-8 -*-
"""
极限竞速：地平线6（Forza Horizon 6）交通密度 XML 修改器 v1.0
============================================================
功能：
  1. 一键修改 —— 修改游戏 media 目录下的 XML（两种方式：文件替换 / 规则改值）
  2. 一键还原 —— 恢复修改前的原始文件（自动备份在 %LOCALAPPDATA%\\FH6TrafficTool\\backup）
  3. 自动备份、规则可配置、中文界面

注意：
  · 只对【单人自由漫游】生效；在线模式的车流由服务器决定，本地改了没用
  · 修改前自动备份，任何时候可一键还原
  · 改的是配置文件、不碰游戏进程，比内存修改器安全得多
"""
import os
import re
import sys
import json
import shutil
import hashlib
import stat
import subprocess
import datetime
import tkinter as tk
from tkinter import ttk, filedialog, messagebox

APP_NAME = "FH6TrafficTool"

# 打包成 exe 后，外部文件（rules.json / mod）要放在 exe 旁边，而不是 _MEIPASS 临时目录
if getattr(sys, "frozen", False):
    TOOL_DIR = os.path.dirname(os.path.abspath(sys.executable))
else:
    TOOL_DIR = os.path.dirname(os.path.abspath(__file__))
RULES_PATH = os.path.join(TOOL_DIR, "rules.json")
MOD_DIR = os.path.join(TOOL_DIR, "mod")

# 常见安装路径（供“自动检测”使用；找不到就手动浏览）
CANDIDATE_ROOTS = [
    r"C:\Program Files (x86)\Steam\steamapps\common\ForzaHorizon6",
    r"C:\Program Files\Steam\steamapps\common\ForzaHorizon6",
    r"D:\Steam\steamapps\common\ForzaHorizon6",
    r"D:\SteamLibrary\steamapps\common\ForzaHorizon6",
    r"E:\Steam\steamapps\common\ForzaHorizon6",
    r"E:\SteamLibrary\steamapps\common\ForzaHorizon6",
    r"C:\XboxGames\ForzaHorizon6",
    r"C:\XboxGames\Forza Horizon 6",
    r"D:\Game\ForzaHorizon6",
    r"D:\Game\steam\steamapps\common\ForzaHorizon6",
]

# ---------------------------------------------------------------------------
# 工具函数
# ---------------------------------------------------------------------------

def load_json(path, fallback):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return fallback


def appdata_dir():
    base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    d = os.path.join(base, APP_NAME)
    os.makedirs(d, exist_ok=True)
    return d


CONFIG_PATH = os.path.join(appdata_dir(), "config.json")


def load_config():
    return load_json(CONFIG_PATH, {})


def save_config(cfg):
    try:
        with open(CONFIG_PATH, "w", encoding="utf-8") as f:
            json.dump(cfg, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print("保存配置失败：", e)


def ensure_rules():
    """确保 exe 旁存在可编辑的 rules.json（打包时内置一份，首次运行复制出来）。"""
    if os.path.isfile(RULES_PATH):
        return
    src = None
    if getattr(sys, "_MEIPASS", None):
        cand = os.path.join(sys._MEIPASS, "rules.json")
        if os.path.isfile(cand):
            src = cand
    try:
        if src:
            os.makedirs(os.path.dirname(RULES_PATH), exist_ok=True)
            shutil.copy2(src, RULES_PATH)
        else:
            # 兜底：内置默认规则（和 rules.json 保持一致）
            default = {
                "file_filters": [".xml"],
                "presets": [
                    {
                        "id": "traffic_off",
                        "label": "关闭/极少车流（单人）",
                        "replace_value": "0",
                        "files": [
                            "OpenWorld/Brio/AIDensities/DensityValues_Default.xml",
                            "OpenWorld/Brio/AIDensities/DensityValues_CityTour.xml",
                            "OpenWorld/Brio/AIDensities/DensityValues_Race.xml",
                            "OpenWorld/Brio/AIDensities/DensityValues_IE.xml",
                            "OpenWorld/Brio/AIDensities/DensityValues_HideSeek.xml",
                            "OpenWorld/Brio/AIDensities/DensityValues_Sim.xml",
                        ],
                        "rules": [
                            {
                                "find": "(<Density id=\"[0-9]+\" name=\"[^\"]*\" color=\"[^\"]*\" min=\")[^\"]*(\" max=\")[^\"]*(\")",
                                "replace": "\\g<1>{V}\\g<2>{V}\\g<3>",
                            }
                        ],
                    }
                ],
            }
            with open(RULES_PATH, "w", encoding="utf-8") as f:
                json.dump(default, f, ensure_ascii=False, indent=2)
        print("已生成可编辑的规则文件：", RULES_PATH)
    except Exception as e:
        print("生成 rules.json 失败：", e)


def backup_root(game_root):
    h = hashlib.md5(game_root.encode("utf-8")).hexdigest()[:12]
    return os.path.join(appdata_dir(), "backup", h)


def state_path(game_root):
    return os.path.join(backup_root(game_root), "state.json")


def load_state(game_root):
    return load_json(state_path(game_root), {})


def write_state(game_root, data):
    try:
        with open(state_path(game_root), "w", encoding="utf-8") as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    except Exception:
        pass


def make_writable(p):
    try:
        os.chmod(p, stat.S_IWRITE | stat.S_IREAD)
    except OSError:
        pass


def rel_paths_under(root):
    out = []
    for dirpath, _dirs, files in os.walk(root):
        for fn in files:
            rel = os.path.relpath(os.path.join(dirpath, fn), root)
            out.append(rel.replace("\\", "/"))
    return out


def read_text(p):
    """读取文本，自动识别 UTF-8 / UTF-8 BOM / UTF-16，返回 (内容, 编码)。"""
    with open(p, "rb") as f:
        raw = f.read()
    if raw[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return raw.decode("utf-16"), "utf-16"
    return raw.decode("utf-8-sig", errors="replace"), "utf-8-sig"


def game_is_running():
    try:
        out = subprocess.run(
            ["tasklist", "/FO", "CSV", "/NH"],
            capture_output=True, text=True, timeout=8,
            creationflags=0x08000000,  # CREATE_NO_WINDOW：不弹黑框
        ).stdout.lower()
        return "forzahorizon" in out
    except Exception:
        return False


def now():
    return datetime.datetime.now().strftime("%H:%M:%S")


# ---------------------------------------------------------------------------
# 核心逻辑：备份 / 修改 / 还原
# ---------------------------------------------------------------------------

def ensure_backup(game_root, media_root, affected, log):
    """把即将被覆盖的原始文件备份到 backup 目录，已有备份则跳过。返回新增备份数。"""
    bd = backup_root(game_root)
    man_path = os.path.join(bd, "manifest.json")
    manifest = set(load_json(man_path, []))
    new_count = 0
    for rel in affected:
        src = os.path.join(media_root, rel.replace("/", os.sep))
        if not os.path.isfile(src):
            continue
        if rel in manifest:
            continue
        dst = os.path.join(bd, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        shutil.copy2(src, dst)
        make_writable(dst)
        manifest.add(rel)
        new_count += 1
    with open(man_path, "w", encoding="utf-8") as f:
        json.dump(sorted(manifest), f, ensure_ascii=False, indent=2)
    return new_count


def apply_copy_mode(game_root, media_root, log):
    """方式1：把 mod\\ 目录里的文件覆盖到 media（兼容社区 mod 的“拷贝替换”安装法）。"""
    src_root = MOD_DIR
    if os.path.isdir(os.path.join(MOD_DIR, "media")):
        src_root = os.path.join(MOD_DIR, "media")
    if not os.path.isdir(src_root):
        log(f"[{now()}] ❌ mod 文件夹为空：请把 mod 解压出的文件放进 {MOD_DIR}")
        return False

    files = rel_paths_under(src_root)
    if not files:
        log(f"[{now()}] ❌ mod 文件夹里没有任何文件：{src_root}")
        return False

    # 先备份即将被覆盖的原始文件
    to_overwrite = [r for r in files if os.path.isfile(os.path.join(media_root, r.replace("/", os.sep)))]
    n = ensure_backup(game_root, media_root, to_overwrite, log)
    log(f"[{now()}] ✔ 已备份 {n} 个将被覆盖的原始文件")

    copied = []
    for rel in files:
        src = os.path.join(src_root, rel.replace("/", os.sep))
        dst = os.path.join(media_root, rel.replace("/", os.sep))
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        try:
            shutil.copy2(src, dst)
            make_writable(dst)
            copied.append(rel)
        except PermissionError as e:
            log(f"[{now()}]   ⚠ 写入失败（文件被占用？请先关闭游戏）：{rel} —— {e}")

    write_state(game_root, {"mode": "copy", "installed": sorted(copied), "time": now()})
    log(f"[{now()}] ✔ 已安装 {len(copied)} 个文件（来自 {src_root}）")
    log(f"[{now()}]   （仅对单人自由漫游生效；在线模式车流由服务器决定）")
    return True


def apply_rules_mode(game_root, media_root, preset_id, value, log):
    """方式2：按 rules.json 里的正则规则就地改写 XML 数值。"""
    ruleset = load_json(RULES_PATH, {})
    presets = ruleset.get("presets", [])
    preset = next((p for p in presets if p.get("id") == preset_id), None)
    if preset is None:
        log(f"[{now()}] ❌ 找不到预设：{preset_id}")
        return False

    rules = preset.get("rules", [])
    filters = ruleset.get("file_filters", [".xml"])
    exts = tuple(f if f.startswith(".") else "." + f for f in filters)
    preset_files = preset.get("files")

    # 收集要处理的文件：优先用预设里指定的相对路径，否则遍历全部 XML
    affected = []
    if preset_files:
        for rel in preset_files:
            rel = rel.replace("\\", "/")
            p = os.path.join(media_root, rel.replace("/", os.sep))
            if os.path.isfile(p):
                affected.append(rel)
            else:
                log(f"[{now()}]   ⚠ 预设指定文件不存在（游戏版本不同？），已跳过：{rel}")
    else:
        for dirpath, _dirs, files in os.walk(media_root):
            for fn in files:
                if fn.lower().endswith(exts):
                    rel = os.path.relpath(os.path.join(dirpath, fn), media_root).replace("\\", "/")
                    affected.append(rel)
    if not affected:
        log(f"[{now()}] ⚠ 没有找到可处理的文件：{media_root}")
        return False

    n = ensure_backup(game_root, media_root, affected, log)
    log(f"[{now()}] ✔ 已备份 {n} 个新原始文件（本次共扫描到 {len(affected)} 个 XML）")

    changed = 0
    for rel in affected:
        p = os.path.join(media_root, rel.replace("/", os.sep))
        try:
            text, enc = read_text(p)
        except Exception as e:
            log(f"[{now()}]   ⚠ 读取失败，跳过：{rel} —— {e}")
            continue
        orig = text
        for r in rules:
            try:
                rep = r.get("replace", "").replace("{V}", value)
                text = re.sub(r["find"], rep, text)
            except re.error as e:
                log(f"[{now()}]   ⚠ 规则正则错误：{e}")
        if text != orig:
            try:
                with open(p, "w", encoding=enc, newline="") as f:
                    f.write(text)
                make_writable(p)
                changed += 1
            except PermissionError as e:
                log(f"[{now()}]   ⚠ 写入失败（文件被占用？请先关闭游戏）：{rel} —— {e}")

    write_state(game_root, {"mode": "rules", "preset": preset_id, "value": value, "changed": changed, "time": now()})
    log(f"[{now()}] ✔ 完成：共改写 {changed} 个文件（预设：{preset.get('label', preset_id)}，数值：{value}）")
    log(f"[{now()}]   （仅对单人自由漫游生效；在线模式车流由服务器决定）")
    return True


def restore(game_root, media_root, log):
    """一键还原：把备份的原始文件拷回，并清理 mod 新增的文件。"""
    bd = backup_root(game_root)
    man_path = os.path.join(bd, "manifest.json")
    if not os.path.isfile(man_path):
        log(f"[{now()}] ❌ 没有找到备份，无法还原（还没有执行过“一键修改”？）")
        return False

    manifest = set(load_json(man_path, []))
    restored = missing = 0
    for rel in sorted(manifest):
        src = os.path.join(bd, rel.replace("/", os.sep))
        dst = os.path.join(media_root, rel.replace("/", os.sep))
        if os.path.isfile(src):
            os.makedirs(os.path.dirname(dst), exist_ok=True)
            try:
                shutil.copy2(src, dst)
                make_writable(dst)
                restored += 1
            except PermissionError as e:
                log(f"[{now()}]   ⚠ 写入失败（文件被占用？请先关闭游戏）：{rel} —— {e}")
        else:
            missing += 1

    # 清理 mod 新增、但备份里不存在的文件（方式1 安装时记录）
    for rel in load_state(game_root).get("installed", []):
        if rel in manifest:
            continue
        fp = os.path.join(media_root, rel.replace("/", os.sep))
        if os.path.isfile(fp):
            try:
                os.remove(fp)
                log(f"[{now()}]   · 已移除 mod 新增文件：{rel}")
            except PermissionError:
                log(f"[{now()}]   ⚠ 移除失败（文件被占用？）：{rel}")

    write_state(game_root, {"restored": True, "time": now()})
    log(f"[{now()}] ✔ 还原完成：恢复 {restored} 个原始文件（缺失 {missing} 个）")
    return True


# ---------------------------------------------------------------------------
# 图形界面
# ---------------------------------------------------------------------------

class App:
    def __init__(self, root):
        self.root = root
        self.cfg = load_config()
        root.title("极限竞速：地平线6 交通密度 XML 修改器")
        root.geometry("780x600")
        root.minsize(700, 520)
        self._build()
        self.on_mode_change()
        self.refresh_status()

    # ---- 界面 ----
    def _build(self):
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill="both", expand=True)

        ttk.Label(main, text="⚠ 修改只对【单人自由漫游】生效；在线模式车流由服务器决定。",
                  foreground="#b26a00").pack(anchor="w")

        # 游戏目录
        r1 = ttk.Frame(main)
        r1.pack(fill="x", pady=(10, 2))
        ttk.Label(r1, text="游戏目录：").pack(side="left")
        self.var_root = tk.StringVar(value=self.cfg.get("game_root", ""))
        ttk.Entry(r1, textvariable=self.var_root).pack(side="left", fill="x", expand=True)
        ttk.Button(r1, text="浏览…", command=self.browse_root).pack(side="left", padx=4)
        ttk.Button(r1, text="自动检测", command=self.auto_detect).pack(side="left")

        self.var_media = tk.StringVar(value="")
        ttk.Label(main, textvariable=self.var_media, foreground="#666").pack(anchor="w")

        # 修改方式
        rb = ttk.Frame(main)
        rb.pack(fill="x", pady=(10, 4))
        ttk.Label(rb, text="修改方式：").pack(side="left")
        self.var_mode = tk.StringVar(value=self.cfg.get("mode", "copy"))
        ttk.Radiobutton(rb, text="文件替换（推荐，兼容社区mod）", value="copy",
                        variable=self.var_mode, command=self.on_mode_change).pack(side="left")
        ttk.Radiobutton(rb, text="规则直接改值", value="rules",
                        variable=self.var_mode, command=self.on_mode_change).pack(side="left", padx=10)

        # 方式1：文件替换
        self.panel_copy = ttk.LabelFrame(main, text="方式1 · 文件替换", padding=8)
        self.panel_copy.pack(fill="x", pady=4)
        ttk.Label(self.panel_copy,
                  text=f"把 mod 解压出的文件放进：\n{MOD_DIR}\n"
                       "（若里面有 media 子文件夹会自动识别；“媒体”目录若不同，保持相对路径即可）",
                  justify="left").pack(anchor="w")
        ttk.Button(self.panel_copy, text="打开 mod 文件夹", command=self.open_mod_dir).pack(anchor="w", pady=(4, 0))

        # 方式2：规则改值
        self.panel_rules = ttk.LabelFrame(main, text="方式2 · 规则直接改值", padding=8)
        self.panel_rules.pack(fill="x", pady=4)
        ttk.Label(self.panel_rules,
                  text="按 rules.json 里的预设正则规则改写 XML 数值（无需下载 mod）。",
                  justify="left").pack(anchor="w")
        fr = ttk.Frame(self.panel_rules)
        fr.pack(anchor="w", pady=4)
        ttk.Label(fr, text="预设：").pack(side="left")
        self.var_preset = tk.StringVar(value=self.cfg.get("preset", "traffic_off"))
        presets = load_json(RULES_PATH, {}).get("presets", [])
        self.preset_box = ttk.Combobox(fr, textvariable=self.var_preset, state="readonly",
                                       values=[p.get("id") for p in presets], width=16)
        self.preset_box.pack(side="left")
        ttk.Label(fr, text="  数值：").pack(side="left")
        self.var_value = tk.StringVar(value=self.cfg.get("custom_value", "150"))
        ttk.Entry(fr, textvariable=self.var_value, width=8).pack(side="left")
        ttk.Label(fr, text="  （0=关闭，1.0≈满密度，可>1）", foreground="#666").pack(side="left")
        ttk.Button(self.panel_rules, text="编辑 rules.json", command=self.open_rules).pack(anchor="w")

        # 操作按钮
        btns = ttk.Frame(main)
        btns.pack(fill="x", pady=10)
        ttk.Button(btns, text="一键修改", command=self.do_modify).pack(side="left", padx=4)
        ttk.Button(btns, text="一键还原", command=self.do_restore).pack(side="left", padx=4)
        ttk.Button(btns, text="打开备份目录", command=self.open_backup_dir).pack(side="left", padx=4)

        self.var_status = tk.StringVar(value="")
        ttk.Label(main, textvariable=self.var_status, foreground="#0a7a3d").pack(anchor="w")

        # 日志
        ttk.Label(main, text="运行日志：").pack(anchor="w")
        self.log_txt = tk.Text(main, height=13, state="disabled", wrap="word")
        self.log_txt.pack(fill="both", expand=True, pady=(2, 0))

    # ---- 日志 ----
    def log(self, msg):
        self.log_txt.configure(state="normal")
        self.log_txt.insert("end", msg + "\n")
        self.log_txt.see("end")
        self.log_txt.configure(state="disabled")

    # ---- 目录 ----
    def media_root(self):
        r = self.var_root.get().strip().strip('"')
        if not r or not os.path.isdir(r):
            return None
        media = os.path.join(r, "media")
        return media if os.path.isdir(media) else None

    def refresh_status(self):
        media = self.media_root()
        if media:
            self.var_media.set(f"media 目录：{media}　（找到 ✓）")
            state = load_state(self.var_root.get().strip().strip('"'))
            if state.get("time"):
                self.var_status.set(f"上次操作：{state.get('time')}　模式：{state.get('mode')}　"
                                    f"预设：{state.get('preset', '—')}　数值：{state.get('value', '—')}")
            else:
                self.var_status.set("尚未执行过修改。")
        else:
            self.var_media.set("media 目录：未找到（请选择游戏根目录，即包含 media 子文件夹的目录）")
            self.var_status.set("")

    def browse_root(self):
        r = filedialog.askdirectory(title="选择 Forza Horizon 6 游戏根目录（含 media 子文件夹）")
        if r:
            self.var_root.set(r)
            self.refresh_status()

    def auto_detect(self):
        for cand in CANDIDATE_ROOTS:
            if os.path.isdir(os.path.join(cand, "media")):
                self.var_root.set(cand)
                self.log(f"[{now()}] ✔ 自动检测到：{cand}")
                self.refresh_status()
                return
        self.log(f"[{now()}] ✗ 常见路径中未找到游戏。请点“浏览…”手动选择游戏根目录。")

    def open_mod_dir(self):
        os.makedirs(MOD_DIR, exist_ok=True)
        os.startfile(MOD_DIR)

    def open_rules(self):
        if not os.path.isfile(RULES_PATH):
            self.log(f"[{now()}] ⚠ rules.json 不存在：{RULES_PATH}")
            return
        os.startfile(RULES_PATH)

    def open_backup_dir(self):
        r = self.var_root.get().strip().strip('"')
        if not r:
            messagebox.showwarning("提示", "请先选择游戏目录。")
            return
        bd = backup_root(r)
        os.makedirs(bd, exist_ok=True)
        os.startfile(bd)

    def on_mode_change(self):
        mode = self.var_mode.get()
        self.panel_copy.pack_forget()
        self.panel_rules.pack_forget()
        if mode == "copy":
            self.panel_copy.pack(fill="x", pady=4, after=None)
        else:
            self.panel_rules.pack(fill="x", pady=4, after=None)

    # ---- 操作 ----
    def do_modify(self):
        r = self.var_root.get().strip().strip('"')
        if not os.path.isdir(r):
            messagebox.showwarning("提示", "请先选择正确的游戏目录（游戏根目录，含 media 子文件夹）。")
            return
        media = os.path.join(r, "media")
        if not os.path.isdir(media):
            messagebox.showwarning("提示", f"该目录下没有找到 media 子文件夹：\n{media}")
            return
        if game_is_running():
            if not messagebox.askyesno(
                    "游戏正在运行",
                    "检测到地平线游戏正在运行！\n\n文件可能被占用导致修改失败，或下次启动时被覆盖。\n\n是否仍然继续？"):
                return

        self.cfg["game_root"] = r
        self.cfg["mode"] = self.var_mode.get()
        save_config(self.cfg)

        if self.var_mode.get() == "copy":
            self.log("—" * 40)
            self.log(f"[{now()}] 开始【一键修改】（方式：文件替换）")
            apply_copy_mode(r, media, self.log)
        else:
            preset = self.var_preset.get().strip()
            value = self.var_value.get().strip() or "0"
            self.cfg["preset"] = preset
            self.cfg["custom_value"] = value
            save_config(self.cfg)
            self.log("—" * 40)
            self.log(f"[{now()}] 开始【一键修改】（方式：规则改值，预设={preset}，数值={value}）")
            apply_rules_mode(r, media, preset, value, self.log)
        self.refresh_status()

    def do_restore(self):
        r = self.var_root.get().strip().strip('"')
        if not os.path.isdir(r):
            messagebox.showwarning("提示", "请先选择正确的游戏目录。")
            return
        media = os.path.join(r, "media")
        if not os.path.isdir(media):
            messagebox.showwarning("提示", f"该目录下没有找到 media 子文件夹：\n{media}")
            return
        if not messagebox.askyesno("确认还原", "确定要把 media 目录恢复成修改前的原始文件吗？\n（会覆盖当前的修改）"):
            return
        self.log("—" * 40)
        self.log(f"[{now()}] 开始【一键还原】")
        restore(r, media, self.log)
        self.refresh_status()


# ---------------------------------------------------------------------------

def main():
    os.makedirs(MOD_DIR, exist_ok=True)
    ensure_rules()
    root = tk.Tk()
    App(root)
    if "--selftest-gui" in sys.argv:
        root.after(900, root.destroy)
    root.mainloop()


if __name__ == "__main__":
    main()
