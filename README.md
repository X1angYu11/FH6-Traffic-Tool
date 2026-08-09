# 极限竞速：地平线6 交通密度 XML 修改器

一键修改 / 一键还原《极限竞速：地平线6》交通密度的图形工具。改的是游戏 `media` 目录下的 **XML 配置文件**，不碰游戏进程，比内存修改器安全得多。

> ⚠ 修改**只对单人自由漫游生效**；在线模式的车流由服务器决定，本地改了无效。
> 修改前会自动备份原始文件，任何时刻可一键还原。

## 使用方法

1. 双击运行 `FH6交通修改器.py`（需已安装 Python 3，[python.org](https://www.python.org)）。
   不想看到黑色控制台窗口的话，用 `pythonw FH6交通修改器.py` 启动。
2. 选择游戏目录：
   - 点 **自动检测**（已内置本机路径 `D:\Game\steam\steamapps\common\ForzaHorizon6`，以及 Steam / XGP 其它常见路径），或
   - 点 **浏览…** 手动选择游戏根目录（即**包含 `media` 子文件夹**的那一层）。
3. 选一种修改方式：

   **方式1 · 文件替换（推荐，兼容社区 mod）**
   把下载的社区 mod 解压出的文件放进本工具目录下的 `mod\` 文件夹
   （若 mod 里自带 `media` 子文件夹会自动识别，比如放成 `mod\media\...`），
   然后点 **一键修改**。

   **方式2 · 规则直接改值（无需下载 mod）**
   按 `rules.json` 里的预设规则改写**真实的密度文件**
   `media\OpenWorld\Brio\AIDensities\DensityValues_*.xml`，
   把 `<DensityList cartype="traffic">` 里各道路类型的 `min/max` 密度改成目标值：
   - 预设 `traffic_off`（关闭/极少车流）：全部置 0；
   - 预设 `traffic_custom`（自定义车流量）：改成界面里填的数值
     （**0=关闭，1.0≈满密度，可填 1.5、2.0 等更大值**）。
   想加规则就点 **编辑 rules.json**，规则可自定义（见下方说明）。

4. 想恢复原样：点 **一键还原**。

## 备份在哪

原始文件备份在 `%LOCALAPPDATA%\FH6TrafficTool\backup\<游戏目录哈希>\`，
界面里点 **打开备份目录** 可查看。

## 自定义规则（rules.json）

每个预设可带：
- `files`：**只改这几个文件**（`media\` 下的相对路径），防止 `min/max` 这类通用属性误伤全游戏；
- `rules`：一组 `find` / `replace` 正则，按顺序执行；
- 界面上的“数值”会替换 `replace` 里的 `{V}`。

内置规则（已按 FH6 真实文件校准）：

```json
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
    "OpenWorld/Brio/AIDensities/DensityValues_Sim.xml"
  ],
  "rules": [
    {
      "find": "(<Density id=\"[0-9]+\" name=\"[^\"]*\" color=\"[^\"]*\" min=\")[^\"]*(\" max=\")[^\"]*(\")",
      "replace": "\\g<1>{V}\\g<2>{V}\\g<3>"
    }
  ]
}
```

- `find` 用三组括号包住 `min="` 前的部分、中间数值、收尾 `" max="` 结构
- `replace` 用 `\\g<1>{V}\\g<2>{V}\\g<3>` 保留结构、把 `min/max` 都换成 `{V}`

> 说明：这是 FH6 真实的交通密度控制方式（`DensityValues_*.xml` 中
> `<DensityList cartype="traffic">` 各道路类型的 `min/max`）。想改更多细节
> （如停车密度 `ParkingDensity`、`maxtrafficperplayer`），照着这个结构加规则即可。

## 常见问题

- **提示“写入失败（文件被占用）”** → 先关闭游戏再改。
- **改完进游戏没变化** → 确认处于单人自由漫游（非在线）模式；某些关卡/活动可能强制车流。
- **平台又帮我恢复了文件** → Steam / Xbox 偶发校验文件完整性，若被还原重新执行一键修改即可。
- **游戏没装 / 找不到目录** → 此工具也支持把整个目录复制到别的电脑用，只要游戏在就行。

## 免责声明

本工具仅用于个人单机娱乐场景下的配置修改，不涉及游戏进程与内存。
使用第三方工具修改游戏文件可能违反游戏服务条款，账号/硬件风险请自行评估。
