# 从角色素材到六职业皮肤

这套工作流来自丽塔、戴安娜、达莉安、阿黛海特、罗丝薇瑟和艾瑟娅六个项目。只想安装皮肤，请直接前往 [Releases](https://github.com/qwq13243/STS2-CZN-Skins/releases/latest)。

## 从任务选入口

| 任务 | 先读 | 产出 |
|---|---|---|
| 新角色立项 | [01 制作流程与美术规范](shared/01_CZN-STS2-Workflow-and-Art-Guide.md) | 资产清单、动作分镜、[逐牌映射表](templates/05_mapping_draft.csv) |
| 确认设计后制作 | [02 技术蓝图](shared/02_STS2-CZN-Tech-Blueprint.md) | 角色工程、材质、动作和触发逻辑 |
| 旧角色修订与多包联调 | [03 职业机制与实机验收](shared/03_STS2-Class-Modules-and-SingleSession-QA.md) | 可复现的测试批次、视频与截图 |
| 用 AI 协助制作 | [五套 Prompt](shared/prompt.txt) | 分别用于设计、施工、联调、交付、清理 |
| 构建与发布 | [验收记录模板](templates/checklist.md) · [剪辑与发布](publishing.md) | 安装包、哈希、带时间码的审片稿 |

## 准备工作区

把本目录作为工作区根目录，或将 `shared/` 复制到自己的工程根目录。替换模板里的安装目录和角色 ID。文档中的 `characters/<role_id>/` 是本地工程约定，历史批次和个别角色的路径用于说明实现。分工章节可按单人或团队情况选用。

```text
shared/                         规范、Prompt 和通用工具
characters/<role_id>/
  inputs/                       最新设计稿与修订
  raw/                          只读素材
  src/                          角色源码，所有修改从这里开始
  work/pck_src/                 打包暂存
  evidence/<run_id>/            每次验收使用新目录
  dist/                         发布目录和 ZIP
```

公开版提供制作方法、模板和 Python 工具。请自备有权使用的素材、解包工具、角色源码、Spine 网格烘焙器、游戏依赖和实机测试驱动。角色工程和第三方 DLL 未随工作流发布。实际项目使用 .NET 9，游戏 API 和纹理导入路径需要按版本复核。

## 跑通工具

建议 Python 3.11 或 3.12，Pillow 需支持 WebP。下面用 PowerShell 在本目录执行。自检在临时目录合成测试输入，无需启动游戏。

```powershell
python -m pip install -r requirements.txt
python -B smoke_test.py
```

以下演示路径以 `characters/demo` 为例。先准备对应文件，所有输出写入自己的工作区。

```powershell
$kit = 'shared/tools/czn_mod_kit'
$role = 'characters/demo'
$images = "$role/work/pck_src/Demo/images"
python "$kit/build_ui_trio.py" "$role/raw/portrait.png" $images --headroom 10
python shared/tools/build_chibi_icons.py "$role/raw/map_head.png" $images
python "$kit/make_godot_ctex.py" encode "$images/run_history_icon.png" "$role/work/history.ctex"
```

先生成 300×450 竖卡，再用带透明边的预乘 Alpha 地图小人覆盖旧头像及描边。顶栏 124×124，历史 96×96。`encode` 只生成纹理，还需按游戏实际 `.png.import` 指向的路径打包。`patch-pck` 会改写指定文件，只对自己的暂存副本使用。

```powershell
python "$kit/destep_backview_json.py" destep "$role/raw/battle_ready.json" "$role/work/smooth.json"
# 用自己的烘焙器从 smooth.json 导出 30fps CZNM 网格后再检查
python "$kit/destep_backview_json.py" verify "$role/work/b_idle.bin" "$role/work/card_attack.bin" "$role/work/card_casting.bin" --strict
python "$kit/build_video_review.py" "$role/evidence/run01" --fps 30
```

`verify` 比较相邻帧相同顶点数的网格，无法替代肉眼复核。审片工具读取 `vid_attack_000.png` 等三位编号 PNG、静态 PNG 和可选的 `qa_report.json`，在批次上级生成 `review.html` 与 `results.csv`。每批先归档上一次的网页，保留网页引用的原始帧。播放器帧率不能证明实机采集稳定，需单独记录时间戳。

## 哪些规则通用

- 新建角色先核对素材和职业牌池，设计确认后再施工。12 条路由、90 张牌是丽塔项目的数据。
- 联机把身体动作与本机特效分开。按观察端选择显示队友皮肤，同职业也逐席位解析。单独记录模拟与真实多端测试。
- 背身默认 150%，戴安娜单独放大 20%。用同画幅比较脚点、头高、背身底边，不按光环外沿缩放人物。
- 每个角色分别核实 UG 和 UX 的牌型、伤害/格挡汇总方式与冷却。铁甲、愚者两路独立计时，储君现有版本使用共享冷却。不要把演示用阈值写回发行版。
- PMA 图集反预乘时仅对 `A >= 8` 反预乘，并对 `A < 8` 执行 3 轮 8 邻域 RGB 边缘扩张（不置纯黑），消除双线性过滤在眼睛/下睫毛等贴肤边缘产生的灰线。
- 跨 Mod 共享设置页与 1:1 实时屏幕预览严禁在多 DLL 中定义同名自定义 Godot 节点子类，关闭预览须用 `Hide + try/catch + finally QueueFree`。
