# 02 · CZN → STS2 通用引擎技术架构与避坑蓝图（v2.3 · 终版职业无关）

> 2026-12-16 · [可复制任务模板](prompt.txt)。首版执行完整验收，既有工程按变更范围回归。历史批次仅供对照。

本蓝图沉淀自《杀戮尖塔 2》（v0.115.0 / 皮肤切换器 `Gurio.SkinChanger` 1.0.44–1.0.46）**DahliaDefect**、**DianaSilent** 与 **AdelheidNecrobinder** 完整实机交付，覆盖全部已验证的底层引擎 Hook、共享原生「皮肤」设置页协议、PMA 反预乘与 Alpha 感知乘法材质、Spine 3.8 非标准骨骼/IK/遮罩烘焙、Godot 4.5 `GST2` `.ctex` 生成、去阶梯 30fps 背身与结束回合锁止、单张牌总伤 UG 估值、独立 Harmony ID 音频崩溃防护及全部避坑细节，供后续新角色直接复用零返工。

---

## 00 本地参考 DLL 只读借鉴协议（先鸟瞰缓存，再按子系统横向择优）

`shared/references/` 中的 **`Chaos_XC_defect07`**（泰妮）与 **`CznNineCharacter.dll`** 以及工作区已完成源码的 **`characters/dahlia/src/`**、**`characters/adelheid/src/`** 与 **`characters/DianaSilent/src/`** 构成完整技术参考库：
1. **先鸟瞰建档**：先读 `shared/references/ref_arch_notes.md`，禁止每开新角色全量盲读反编译代码。
2. **按子系统横向择优**：
   - **标准起步模板（推荐新角色直接复用）**：以 `characters/dahlia/src/`（`DahliaDefect`）或 `characters/adelheid/src/`（`AdelheidNecrobinder`，含随从双锚点隔离、单张牌总伤 UG 估值、结束回合背身锁止与独立 Harmony ID 音频守护）作为标准 C# 单一真相底座模板，直接复制骨架改命名空间与资源路径，后续仅专注新角色的专属特效与映射；
   - **轻量迁移与 `GST2` `.ctex` 范例**：对照 `characters/DianaSilent/src/`（`Actor.cs`、`DianaPortraitHooks.cs`、`DianaShieldVfx.cs`、`DianaNativeSettingsTab.cs`）；
   - **通用自动化脚本**：`shared/tools/czn_mod_kit/`（`destep_backview_json.py`、`build_ui_trio.py`、`make_godot_ctex.py`、`build_video_review.py`）直接一键执行；
   - **大招运镜与特殊房过滤**：横向对照 `Chaos_XC_defect07` 与 `CznNineCharacter.dll` 并逐条核验《皮肤切换器兼容指南》第 9 节。
3. **零依赖红线**：成品包 `dist/` 必须 100% 独立运行，严禁运行时引用或打包任何参考 DLL。

---

## 01 角色挂载、UI 三件套 Hook、共享原生设置页与切换器避坑

### 1. 已验证的 STS2 公共引擎入口速查表
| 职责 | 精确 Hook / 引擎入口（注意命名空间大小写！） | 通用实现与避坑要点 |
|---|---|---|
| 视觉创建与归属标记 | `CharacterModel.CreateVisuals` (Postfix)<br>`Creature.CreateVisuals` (Postfix) | 筛选目标职业；写入 `<mod>_visual` 与 `<mod>_owner` 元数据（供结算屏定位本地玩家） |
| 战斗演员挂载 | `NCreature._Ready` | 取 `Entity.Player` 与 `Visuals`，用 `<mod>_watching` 防重入；**挂载瞬间先隐藏自定义小人直至 `TriggerCombatEntry()` 启动**，根治入场 1 帧闪现；**本体与随从挂件一律严守 `ZIndex = 0`**（严禁 `>0` 穿透设置/地图菜单，严禁 `<0` 掉入战斗背景后方），完全通过子节点顺序分层（`光环 → 后排随从 → 主角本体 → 前排随从`） |
| 皮肤切换器判定 | 反射查 `STS2SkinChanger.Core` & `SkinService` | 优先级：多人玩家运行时提供者 → 回放控制者 → 本地选择；无切换器回落独立启用；支持热切 `__base__` 彻底清理 |
| **局内左上角头像** | `MegaCrit.sts2.Core.Nodes.TopBar.NTopBarPortrait.Initialize(Player)`<br>⚠️ 注意 `sts2` 为**小写**！ | 替换子节点 `TextureRect`/`Sprite2D` 为 `res://<Mod>/images/face_icon.png`；缓存原纹理以便切回 `__base__` 时无损还原；在 `NCreature._Ready` 同步刷新一次 |
| **选人竖版卡片** | `NCharacterSelectButton.Init` (`[HarmonyPriority(Priority.Last)]` + `CallDeferred`) | 替换 `%Icon` 为 `300×450` `char_select_card.png`，`ExpandMode = IgnoreSize`、`StretchMode = KeepAspectCovered`。<br>⚠️ **严禁在 PCK 保留旧 `124×124` `images/packed/character_select/char_select_<class>.png/.ctex`**，否则皮肤切换器会将其覆盖回方形小图 |
| **百科历史记录徽章** | `MegaCrit.Sts2.Core.Nodes.Screens.RunHistoryScreen.NRunHistoryPlayerIcon.LoadRun` (`[HarmonyPriority(Priority.Last)]` + `CallDeferred`) | 用 `SaveUtil.CharacterOrDeprecated(player.Character)` 判断职业，替换 `%Icon` 为 `96×96` 透明小人头像 `run_history_icon.png` + `KeepAspectCentered`（**不要设 `ExpandMode = IgnoreSize`**，否则会缩成 `44px` 芝麻点！）。<br>⚠️ **皮肤切换器主菜单坑**：见下文第 01.4 节 `.ctex` 兜底方案 |
| **共享原生「皮肤」设置页** | `NSettingsTabManager._Ready` (Postfix) | 见下文第 01.3 节完整跨 Mod 零耦合节点协议 |
| 出牌与大招决策 | `Hook.BeforeCardPlayed` / `Hook.AfterCardPlayed` | 在 `BeforeCardPlayed` 读取本次出牌资源（含 X 费与实付能量）路由常规/UG/UX；目标受击特效按事件分离 |
| 伤害同步与物理受击 | `CreatureCmd.Damage` (单人精准延迟)<br>`Hook.AfterDamageReceived` | 见下文第 03.4 节；玩家 `HP > 0 && UnblockedDamage > 0` 才播 `hit`（完全格挡不播动作） |
| 状态、手牌与充能球 | `Hook.AfterPowerAmountChanged` / `PowerModel.Flash`<br>`Hook.AfterCardGeneratedForCombat` / `Discarded` / `Exhausted`<br>`OrbCmd.Channel` / `OrbCmd.Evoke` / `OrbModel.Passive` | 按真实事件拆发；充能球激发严格按真实调用计数 1:1 映射，绝不同时钩外层与内层导致翻倍 |
| 非战斗房间 | `NMerchantRoom._Ready` / `NRestSiteCharacter._Ready` / `NCharacterSelectScreen.SelectCharacter` | 商店 `idle` 按屏高校准 脚底对齐；篝火 `camping`；选人 `liveevent` 动态背景 + `idle` 预览 |
| 死亡与放弃搬迁 | `Hook.AfterDeath`<br>`NGameOverScreen.MoveCreaturesToDifferentLayerAndDisableUi` (Postfix) | 见第 05 节（严禁战斗外访问 `NCombatRoom` / `CombatState`） |
| 建筑师特殊房 | `EventRoom.CanonicalEvent is TheArchitect` / `TheArchitectEventEncounter`<br>`CreatureCmd.TriggerAnim` (Prefix) | 见第 06 节 |

### 2. Debug 开关与节点清理规范
- 仅 Debug 构建读取 `debug_flags.json`（7 开关：`enable_animator / enable_backview / enable_vfx / enable_prewarm / enable_camera / enable_switcher_hook / enable_audio`），Release 构建忽略且 `dist/` 严禁包含。
- 所有动态创建的 Godot 节点统一加入 Group `czn_skin_owned`，便于泄漏审计与切回原版一键释放。
- 第三方动作 Mod 残影压制：`ProcessFrame` 持续锁隐藏原 `Body` + 监听同级 `child_entered_tree` 隐藏含职业名 + `dash / afterimage / ghost` 的残影节点。

### 3. 共享原生 STS2 顶栏「皮肤」设置页协议（跨 Mod 零耦合、已淘汰 `F8`）
所有 CZN 皮肤 Mod 严禁再注册 `Key.F8` 快捷键或在右上角创建悬浮小按钮（若迁移基于 `Round2.gd` 的旧包，在 C# 子类脚本中直接覆写 `func diana_ui_build() -> void: pass` 即可无痛关闭旧 UI 与 F8，同时保留配置读写与实时生效）。

全部配置统一挂载到游戏原生设置顶栏的 **「皮肤」** 标签页，任何两个或多个 Mod 无论加载顺序如何，均通过以下**固定节点契约**自动合体：
1. **Tab 与 Panel 节点命名**：
   - 在 `NSettingsTabManager._Ready` Postfix 中，检查 `%GeneralSettings` 父节点下是否已存在 `CznSkinSettingsPanel`。
   - 若不存在：复制原生 `General` `NSettingsTab`（直接继承原版贴图、字体、悬停光效与音效），命名为 `CznSkinSettingsTab`，插在 `RightTabIcon` 之前，`SetLabel("皮肤")`；新建 `NSettingsPanel` 命名为 `CznSkinSettingsPanel`，写入 `NSettingsTabManager._tabs` 字典并连接 `Released → SwitchTabTo`。
2. **像素级对齐坐标（防与左侧返回键及右侧滚动条重叠，实机 1920×1080 实测验证）**：
   - **切忌**同时拷贝 `generalPanel` 和 `generalVBox` 的中心锚点导致二次向右偏移穿出滚动条！
   - `panelParent` 原点即视口 `X = 0`；顶部 5 个原生 Tab 覆盖 `X = 318..1603`，右侧金色滚动条位于 `X = 1612`，左侧红色返回键位于 `X = 0..155`。
   - **唯一标准锁定尺寸**：
     - `CznSkinSettingsPanel`：`Anchor* = 0`，`Position = (318, 0)`，`OffsetLeft = 318`，`OffsetRight = 1588`，`CustomMinimumSize = (1270, 0)`，`Theme = generalPanel.Theme`；
     - 子节点 `VBoxContainer`（`NSettingsPanel._Ready` 强制要求此名）：`Anchor* = 0`，`Position = (0, 18)`，`OffsetRight = 1270`，`CustomMinimumSize = (1270, 0)`。
3. **头像切换栏与角色子页路径契约**：
   - 头像栏容器：`VBoxContainer/CznAvatarHeader/HeaderInner/AvatarRow`（每个角色注册 `Button` 命名 `AvatarCard_<CharKey>`，带 `Meta("czn_char_key", charKey)`）；
   - 页面宿主：`VBoxContainer/CznCharacterPages`（每个角色注册 `VBoxContainer` 命名 `Page_<CharKey>`）；
   - 自动选中逻辑：战斗/局内打开设置时自动高亮当前局所选角色页，主菜单记忆上次选中项（`Meta("czn_selected_char")`）或默认首项；点击任一头像卡即刻切换可见性并调用 `NSettingsPanel.RefreshSize()` 重算滚动高度。
4. **原生视觉配色标准**：标题金 `#F3D382`、正文米白 `#FFF7E6`、次要提示 `#C7D0D8`、行卡片深青灰 `rgba(18, 33, 46, 0.84)` + 金线细框 `rgba(230, 199, 128, 0.22)`、滑条填充青绿 `rgba(61, 158, 153, 0.95)`。

### 4. Godot 4.5 `GST2` `.ctex` 原生打包方案（专治皮肤切换器主菜单挂起补丁）
- **踩坑实录**：当用户在主菜单打开「百科 → 过去战斗」时，若上一刻在选人界面聚焦了角色 A，皮肤切换器会临时停用角色 B 的 Harmony 行为补丁；此时 `NRunHistoryPlayerIcon.LoadRun` 直接读取 `characterModel.IconTexture`（即 `res://images/ui/top_panel/character_icon_<class>.png`）。且 Godot 4.5 的 `GD.Load` 强制走 `.import → .godot/imported/<name>-<hash>.ctex`，若只替换裸 `.png` 或删掉 `.ctex`，引擎会直接回退显示原版骷髅/皇冠图标！
- **标准解法（10 行 Python 构造原生 Godot 4.5 `GST2` 无损 WebP `.ctex`）**：
  - `GST2` `.ctex` 头部固定 `56` 字节，紧跟原始无损 WebP 字节流（`RIFF...WEBP`）；
  - 复用原 `.ctex` 56 字节头并更新 4 个 `uint32`：`off 8 = width`、`off 12 = height`、`off 40 = (w & 0xFFFF) | ((h & 0xFFFF) << 16)`、`off 52 = len(webp_bytes)`，再拼上 `webp_bytes`，连同原 `.import` 与新 `.png` 一起写入 Godot PCK v3（全部条目 MD5 往返校验通过）。
  - 可直接调用现成脚本完成编码与 MD5 校验打包：
    `python shared/tools/czn_mod_kit/make_godot_ctex.py encode <medallion_96.png> <out.ctex>`
    `python shared/tools/czn_mod_kit/make_godot_ctex.py patch-pck <Mod.pck> --put .godot/imported/...=<out.ctex> --put images/ui/top_panel/...=<medallion_96.png>`
  - 适用于任何需在主菜单/未激活补丁期也保持生效的图标替换（如 `DianaSilent` 的 `96×96` 透明小人头像）。

---

## 02 逐帧网格渲染、PMA 反预乘、Spine 约束、去阶梯 30fps 与彻底去黑框

### 1. Spine 导出：PMA 反预乘、非标准骨骼/IK/遮罩与去阶梯 30fps 管线
- **Premultiplied Alpha (PMA) → Straight Alpha 无损转换 + RGB 边缘扩张（必做！根治发灰脏边与双线性灰线）**：
  - CZN 解包的 Spine 图集（`liveevent_*` 大厅、`body`、`backview`、`cfx` 及 `collapse_*.png`）默认多为 PMA，直接送给 Godot 4 `BlendModeEnum.Mix` 会发生双倍预乘，导致角色面部腮红发灰发黑、描边脏暗；若反预乘后直接把 `A == 0` 置纯黑 `(0,0,0)`，GPU `Linear` 双线性过滤会在贴肤半透明边界（如 `r_underlash`/`l_underlash` 下睫毛贴片）拉出肉眼可见的灰黑色细线。
  - **统一检测与转换配方**：离线遍历全部待打包 `.png`，统计 `5 < A < 240` 半透明像素中 `max(R,G,B) > A + 2` 的占比——若 `< 5%`（且半透明像素 ≥ 20）即判定为 PMA，仅对 `A >= 8` 按 `RGB = clamp(round(RGB * 255 / A), 0, 255)` 无损反预乘（避免 `A=1..7` 量化归黑），再对 `A < 8`（含 `A == 0`）执行 **3 轮 8 邻域 RGB 边缘扩张**（保持原 `Alpha` 通道不变），兼顾零暗缝与不跨图集孤岛串色。
- **Spine 3.8 非标准骨骼变换与单骨 IK 解算（防大厅头发/饰品拧折）**：
  - 部分 `liveevent_*` 亲密度大厅（如阿黛尔海特 `liveevent_1055.json` 的 7 根刘海骨与 `target2` IK）使用 `transform: "noRotationOrReflection"` 或 `onlyTranslation` 与 1-bone IK。
  - 离线烘焙器**不得**只做普通仿射矩阵连乘，必须按 Spine 3.8 规范完整实现：
    - `noRotationOrReflection`：继承父骨骼平移，但旋转/缩放基于世界基底重新正交化（剥离父骨骼旋转与翻转，再乘本地缩放/旋转）；
    - `onlyTranslation`：仅继承父世界坐标 `(parent.worldX, parent.worldY)`；
    - 1-bone IK：在每帧骨骼更新后按 `mix` 与 `compress`/`stretch` 将目标骨骼旋转指向 `target` 世界坐标。
- **Spine `clipping` 遮罩时轴裁零**：
  - 凡 `.cfx` / 大招 Spine 含 `type: "clipping"` 遮罩（如 `1580X720_guide`），若遮罩在部分时间段缩为 `0×0` 面积或未开启，必须在离线烘焙该帧时直接输出空网格（0 顶点），避免被遮罩物在无效帧溢出或挡死后续图层。
- **背身去阶梯 30fps 重烘（彻底告别“卡末帧/锯齿跳帧”）**：
  - **根因**：CZN `*_battle_ready.json` 中大量骨骼与网格变形关键帧带 `"curve": "stepped"`（约 15fps 双帧步进）；若直接按 24fps 烘焙，会出现隔帧 `0.00px` 重复帧，肉眼明显卡顿。
  - **标准离线脚本处理**：
    ```python
    for aname in ('b_idle', 'card_attack', 'card_casting'):
        anim = data['animations'][aname]
        for tracks in anim.get('bones', {}).values():
            for keys in tracks.values():
                for k in keys:
                    if k.get('curve') == 'stepped':
                        del k['curve']
        for skin_map in anim.get('deform', {}).values():
            for slot_map in skin_map.values():
                for keys in slot_map.values():
                    for k in keys:
                        if k.get('curve') == 'stepped':
                            del k['curve']
    ```
    保留 `slots` 附件切换的阶梯特性，以 **`fps = 30`** 导出 `CZNM`，可直接调用 `shared/tools/czn_mod_kit/destep_backview_json.py` 一键去阶梯并在构建期用 `--strict` 断言 `card_attack.bin` 与 `card_casting.bin` 连续重复帧数为 **`0`**。

### 2. UV 姿态平滑混合与安全门禁
- 仅在单 Surface、目标动作非 `death`、且新旧帧拓扑/UV 匹配且顶点位移平方 `< 22500` 时执行 `SmoothStep` 顶点混合（快攻 `0.09s`，常规 `0.18s`）；若切动作发生附件顶点数变化（例如背身 `card_attack` 3809 顶点 → `b_idle` 3839 顶点），立即干净停止混合防拉丝。

### 3. 特效黑框根治（多 Surface 拆分 + Alpha 感知 `Multiply` + 黑底灰度图离线清零）
- 离线导出每个 Surface 的混合模式（`0 = Normal, 1 = Additive, 2 = Multiply`）；运行时按 Surface 拆分子 `MeshInstance2D` 分别挂对应材质；严禁靠亮度阈值暴力抠图正常彩色立绘。
- **⚠️ 黑底灰度发光图误标 `bm=0` 致命坑**：CZN 部分通用发光特效（如 `vfx/debuff_b`、`vfx/debuff_f1`）为无 Alpha 通道的黑底灰度图且导出后含 `bm=0 (Normal)` 表面，会在怪物身上罩出巨大黑块。L1 离线检查须扫描 `bm=0` 且不透明纯黑像素占比 `>15%` 的特效贴图（排除实心金属武器与黑白冲击帧），将纯灰度发光图转为 `RGB=255, A=max(R,G,B)` 并将对应 `.bin` 全表面改为 `bm=1 (Additive)`。
- **⚠️ Godot 4 `Multiply` 透明角黑框致命坑**：内置 `CanvasItemMaterial { BlendMode = Mul }` 会把贴图 `alpha == 0` 的透明像素直接按 RGB 乘法染成纯黑方块！所有 `BlendMode == 2 (Multiply)` **必须改用 Alpha 感知 `ShaderMaterial`**：
  ```glsl
  shader_type canvas_item;
  render_mode blend_mul;
  void fragment() {
      vec4 tex = texture(TEXTURE, UV) * COLOR;
      COLOR = vec4(mix(vec3(1.0), tex.rgb, tex.a), 1.0);
  }
  ```

### 4. 官方 `.cfx` 多层复合特效、`.srmd` 大招对齐与迷你角色重影剔除
- 按官方 `.cfx` 元数据（`cfx_manifest.json`）统一还原每个子层的 `(x, -y)` 偏移（Cocos2d Y-up → Godot Y-down）、`scale`、`rotate`、`opacity`、`delayMs` 与 `z` 排序；解包时须核查 `.cfx` 是否引用跨目录共享重定向图集（避免缺页/缺光/缺烟花）。
- **剔除迷你角色叠影**：`*_play_glow1`、`*_ready_glow`、`*_play_shadow` 等 1:1 贴合角色轮廓的发光剪影层在缩放后会产生难看的“胸口/脚底迷你小人重影”，必须在 `cfx_manifest.json` 中显式剔除。
- **大厅与大招原生 `1580×720` Cover 铺满与 `.srmd` 复刻**：离线核查 `liveevent_*` 与大招 `.bin` 的实际包围盒——多数 CZN 画布为 `1580×720`，运行时按 `MathF.Max(vp.X / 1580f, vp.Y / 720f)` 等比铺满并加满屏深色衬底（防底部留缝/右侧黑边）；大招多段时序、角色与动物前后夹心缩放（如按 `model_data/<id>.srmd` 还原）及收尾同步淡出必须锁同一主时钟，**严禁背景/动物消散后在画面中央残留孤立角色与战场本体形成双影**。
- 通过 `CfxContainerMode.SplitByZ` 将 `z < 0` 层挂载到 `NCombatRoom.BackCombatVfxContainer`、`z >= 0` 层挂载到 `CombatVfxContainer`，实现真正的角色前后 3D 夹心穿插（护盾、法阵、双翼光环）；每个子层在 `ClipFinished` 时自动 `Visible = false`，彻底杜绝短图层僵死在末帧。
- **地面受击面统一锚定怪物脚底（`NCreature.GlobalPosition`）**：CZN 含地面冲击环/裂纹的目标特效（如黑球轰炸、群攻弹幕地面裂纹、减益地环）自带 `local Y ≈ 0` 的透视地面受击面；STS2 的 `VfxSpawnPosition` 会随小怪/大 Boss 身高差剧烈漂移（`-30px` vs `-160px`），**严禁用 `VfxSpawnPosition` + 固定像素硬补**，必须直取怪物脚底 `NCreature.GlobalPosition` 对齐特效受击面，仅纯空中命中火花使用 `VfxSpawnPosition`。

---

## 03 战斗状态机、丝滑入场、大招估值与出伤-特效同步

### 1. 零闪烁丝滑入场与精准脚点居中
- **精准脚点**：离线扫描 `b_idle.bin` 底部约 `18px` 靴底顶点范围，求得 `(CanonicalFootX, CanonicalFootY)`，渲染时按 `Position = (-CanonicalFootX * sc, -CanonicalFootY * sc)` 归零，确保角色 100% 居中踩在血条正中。
- **零闪烁入场**：`NCreature._Ready` 挂载后先将自定义网格 `Visible = false`，待 `BeforeCombatStart` / `TriggerCombatEntry()` 触发时显形并直接播放 `enter_play → enter_end`（**跳过常含右上反跳的 `enter_ready`**）；仅在空中前 `220ms` 施加 `-80px → 0px` 水平缓入，双脚触地前偏移已为 `0.00`，零地面滑步；入场期间屏蔽开局遗物生成充能球带来的身侧杂乱特效。

### 2. 手牌悬停本体姿态联动与高频连打
- 若角色提供 `idle_to_b_idle` / `b_idle_to_idle`，挂接 `NHandCardHolder.DoCardHoverEffects` / `OnFocus` / `OnUnfocus` / 拖拽取消，实现未悬停 `idle` ↔ 悬停 `b_idle` 平滑切换，且追踪 `WeakReference<Node>` 防止手牌消耗/弃牌后悬停锁死。
- 高频连打（间隔 `≤500ms`）：交替 `attack_play1/2`、跳过 `*_end`、加速 `1.25×→2.2×`、缩短混合 `0.09s`、抑背身、语音限频 `≥3000ms`。

### 3. 大招「单张牌总伤」精准估值与常见陷阱（全职业通用）
- **⚠️ 严禁把 `DynamicVars["CalculationBase"]` 当作单段伤害**：对 `PULL_FROM_BELOW`（亡魂牵引）等动态多段牌，`CalculationBase` 是基础段数而非伤害值！
- **单段伤精准优先级**：严格按 `CalculatedDamage → OstyDamage → Damage → 其他含 Damage 的 Var` 顺序取值，若为 `CalculatedVar` 先调用 `Calculate(play.Target)` 再读 `PreviewValue` / `IntValue`。
- **多段段数精准求值**：依次读取 `CalculatedHits / CalculatedRepeat / HitCount / Repeat / Hits` 及非伤非盾的动态 `CalculatedVar`（对 X 费牌结合 `max(Resources.EnergyValue, Resources.EnergySpent)`，对特殊计数牌如虚无牌数提供兜底）；
- **单张牌总伤汇总**：
  - 单体多段 = `单段伤 × 段数`；
  - 群体攻击 = `Σ(对每个 !IsDead 存活敌人的单段伤) × 段数`（大招目标列表过滤已死亡单位）；
  - 随机多段 = `存活敌人平均单段伤 × 段数`；
- **单人同步 & 跳过幂等**：到达命中点、右键跳过或退树统一调用幂等 `Release()`（先清引用再 `TrySetResult`），零二次结算、零软锁。

### 4. 单人出伤-特效精准同步 + 多球/多段逻辑零阻塞（核心手感升级）
- **攻击牌与充能球出伤同步（单人模式）**：
  - 问题：STS2 原版伤害结算极快，往往炮塔/激光才刚起手，敌人头上已经冒出伤害数字与掉血。
  - 解法：在 `CreatureCmd.Damage`（或对应出牌/充能球触发钩子）中，仅当单人模式（`CombatState.Players.Count == 1`）且本次伤害归属当前已启动的攻击/充能球演出时，对返回 `Task` 包一层精准前导等待（如普攻炮击 `~240ms`、充能球激发/回合末被动弹幕 `~280–340ms`），使伤害数字与扣血**严格落在炮口开火/弹道命中的同一帧**；多人联机直接零等待放行原 `Task`。
- **多球/多段并发“真·并排 `N` 门编队 + 单人同帧出伤 + 联机零阻塞”**：
  - **严禁**对连续多球激发使用 `Task.WhenAll` 串联阻塞游戏逻辑或改写原版 RNG/伤害结算；
  - **并排 `N` 门波次编排（以 `OrbBatchSize = N` 为例）**：将同批连续伤害球按每波最多 `N` 个拆分（如 5 颗闪电球 @ `N=3` → 第一波 **3 门并排浮游炮**，第二波 **2 门并排浮游炮**；同时调用 `Hook.ModifyOrbPassiveTriggerCount` 兼容循环/遗物多次触发，并跳过 0 伤玻璃球）；波首（`memberIdx == 0`）一次性按斜列编队生成 `waveSize` 门不重叠浮游炮并等待激光命中峰值（如 `0.34s`），同波后续成员（`memberIdx > 0`）返回 `0s` 等待；
  - **单人同波同帧出伤核心机理**：STS2 原版在单球间存在两处纯视觉串行等待——`CreatureCmd.Damage` 尾部的 `Cmd.CustomScaledWait(0.10f, 0.20f)` 与 `OrbModel.TriggerPassive` 的 `Cmd.CustomScaledWait(0.10f, 0.25f)`。通过精准 Prefix 拦截 `Cmd.CustomScaledWait`，**仅在单人模式且处于同波前 `N-1` 个成员时**跳过这两处精确匹配参数的等待（同波末位成员保留原版停顿作为波间呼吸），即可在 **0 RNG 污染、0 数值改写** 的前提下实现同波多炮 **`≤25ms` 同一视频帧同步出伤**；联机模式全程 0 等待。
  - **通用多段并发与死亡缓存**：提前缓存目标脚底（`NCreature.GlobalPosition`）与躯干（`VfxSpawnPosition`）世界坐标，防止敌人提前死亡导致后续波次失焦。

---

## 04 背身 HUD 终极状态机、非战斗对齐与音频基础设施

### 1. 屏幕空间背身 HUD（零冻帧、零硬切、免疫缩小甲虫）
- 挂独立 `CanvasLayer(1)`，视口基准 `b = min(W/1920, H/1080)`，缩放 `0.70 * b * opt(背身大小%)/100`（完全独立于战斗本体 `Scale`），坐标 `ShownX = 0.17*W + offX*b`，`HiddenX = ShownX - 420*b`，`Y = H - 235*b + offY*b`。
- **完整状态机**：
  1. 进战停靠 `HiddenX` 且 `Visible = false`；
  2. 悬停/聚焦手牌取消 `0.30s` 退场防抖，平滑滑入 `ShownX` 并循环 `b_idle`；
  3. 移开手牌等 `0.30s` 防抖后平滑滑出隐藏；
  4. **真实出牌（`BeforeCardPlayed`）**：清空当前旧悬停标记，以 `1.0×` 播放去阶梯 `30fps` `card_attack` / `card_casting`（`0.467s`）；
  5. **动作播完瞬间（`CompleteCardUseAction`）**：
     - 若玩家此时已悬停下一张牌（`IsFocused`）：平滑回到 `b_idle`；
     - 若未悬停（绝大多数出牌场景）：**`PostPlayHoldSeconds = 0.0f`（零静态冻帧！）且不切回 `b_idle`**，立即以即刻响应退场曲线（`posT = Pow(slideProgress, 1.4f)`，`alphaT = slideProgress`，摒弃 `smoothstep` 在 `t=1.0` 处斜率为 0 的起手滞涩感！）在 `~210ms` 内滑出并淡出；直到 `slideProgress <= 0.001f` 完全隐藏后再静默复位 `b_idle`！
  6. **结束回合当帧锁止（根治点击结束回合背身突闪）**：
     - 丢弃手牌时 Godot 焦点会短暂跳回残留手牌触发 `OnFocus`/`DoCardHoverEffects`。在悬停钩子与 `BackviewHudLayer.Tick` 中必须实时校验 `CombatManager.Instance` 的 `!PlayerActionsDisabled && !EndingPlayerTurnPhaseOne && !EndingPlayerTurnPhaseTwo && !IsEnemyTurnStarted`；一旦离开玩家可操作阶段，当帧调用 `ParkHiddenImmediate()` 彻底清零悬停状态并隐藏背身。

### 2. 非战斗房间统一标尺与 AABB 脚底对齐
- 单人商店 idle 脚底 (29%,71.5%)、站高约屏高 39%，篝火 camping 左木桩 (34.4%,67.3%)、坐高约 19%。按可见人体逐人校正，排除光环和随从，多人保留各自原生锚点。
- 终局战斗奖励右侧加 face/portrait/<id> 动态立绘，参考 shared/references/Chaos_XC_defect07，锚点约 (78.54%,63.98%)。touch 一次接 idle 循环，奖励与跳过按钮在上层，立绘不拦输入。隐藏停更、复显复用、退树清理、换装刷新。同画幅并排比较头宽和眼高，允许裁光环。储君默认装 1.45× 仅作个案。
- **选人预览**：统一以网格 AABB 底边中心回补 `origin`，消除浮空与偏移。

### 3. 原子设置持久化与独立限幅音频总线
- `user://<Mod>Config.bin` 严格走 `.tmp → Flush → Close → 原子重命名`；语言槽位固定 `0 = ja（日语默认）、1 = zh（中文）`。
- 角色专属 AudioBus 挂 `AudioEffectLimiter`，支持 `0–300%` 音量，退树释放总线；普通动作语音 `<3000ms` 限频，大招跳过立即静音中止当前语音。

---

## 05 战斗死亡、战斗外放弃与第三方原生崩溃防护

1. **战斗死亡与战斗外放弃统一汇合**：
   - `AfterDeath` 置 `dead = true`（复活 `wasRemovalPrevented == true` 不触发）；
   - `Detach` 时若 `dead && 皮肤启用` 跳过恢复原 `Body.Visible = true`；
   - **唯一结算汇总点**：Hook `NGameOverScreen.MoveCreaturesToDifferentLayerAndDisableUi` (Postfix)，**严禁访问 `NCombatRoom` 或 `CombatState`**，用 `final_once` 去重，替换居中/战斗尸体并持续隐藏同宿主原版 `Node2D`/骨骼，于独立 `CanvasLayer(~92)` 播放透明底高清崩溃 CG（独立 RNG，绝不消耗游戏 RNG）。
2. **第三方原生崩溃防护（`0xC0000005`）——独立 Harmony ID 音频守护**：
   - 如 `RainieLove` 等第三方 Mod 在玩家战败（**含战斗内致死瞬间，此时 `CombatManager.IsInProgress` 尚未变 false！**）与 `RunEndedEvent` 回调 `StopLowHpBgm` / `ResetLowHpBgm` → `NRunMusicController.UpdateTrack()` 时访问已释放原生音频对象导致 `coreclr.dll` 瞬间闪退。
   - **标准根治方案（必须使用独立于皮肤主 ID 的 Harmony 实例，如 `com.<mod>.runend.audio`，防止被 `Gurio.SkinChanger` 切换/隔离时连带卸载！）**：
     - Prefix 无条件拦截 `NRunMusicController` 的 `UpdateTrack()`、`UpdateTrack(RoomType)`、`UpdateMusic`、`StopCustomMusic`、`UpdateAmbience`：当实例非 `GodotObject.IsInstanceValid`、未进树、或 `Environment.StackTrace` 命中 `RainieLove.Entry.StopLowHpBgm` / `ResetLowHpBgm` 时直接返回 `false` 跳过；
     - 所有 `catch` 带 `[ModName]` 完整落盘，严禁静默吞错。

---

## 06 建筑师房间（`EVENT.THE_ARCHITECT`）通用适配

- 空安全识别 `EventRoom.CanonicalEvent is TheArchitect` 或 `TheArchitectEventEncounter`；跳过常规入场与语音，保持 `b_idle`；前置拦截 `CreatureCmd.TriggerAnim(creature, "Attack")` 复用普攻演出，不干涉原版剧情等待。

---

## 07 新角色开坑 22 条零返工技术门禁

1. **PMA → Straight Alpha 全量反预乘**：全部 `liveevent_*`、`body`、`backview`、`cfx` 与 `collapse_*.png` 入包前均完成反预乘检测转换，零发灰脏边。
2. **Spine 3.8 约束与遮罩审核**：完整实现 `noRotationOrReflection`/`onlyTranslation`、单骨 IK 与 `clipping` 零面积帧清零，无刘海拧折、无遮罩死挡。
3. **脚点居中与严格 `ZIndex = 0`**：从 `b_idle.bin` 实测靴底 `(CanonicalFootX, CanonicalFootY)` 严格居中；本体与随从一律 `ZIndex = 0`（子节点顺序分层），绝不穿透设置/地图，绝不掉进背景后方。
4. **零闪烁丝滑入场**：挂树先隐藏直至 `TriggerCombatEntry()`；跳过反跳 `enter_ready`；仅空中 `-80px→0` 缓入，落地零滑步；入场期抑开局遗物杂效。
5. **背身去阶梯 30fps**：清除 `*_battle_ready.json` 骨骼/变形 `stepped` 曲线并 `30fps` 重烘，断言 0 重复帧。
6. **背身零冻帧退场与结束回合锁止**：`1.0×` 播完即刻滑出淡出（`PostPlayHoldSeconds = 0`、非 `smoothstep` 即刻退场曲线、绝不硬切回 `b_idle`）；离开玩家可操作阶段当帧 `ParkHiddenImmediate()` 杜绝结束回合突闪；屏幕空间 `CanvasLayer` 免疫缩小甲虫。
7. **特效零黑框、地面受击面脚底对齐 & 去迷你叠影**：多 Surface 拆分混合，`Multiply` 强制走 Alpha 感知 `ShaderMaterial`；L1 拦截黑底灰度图误标 `bm=0`；剔除迷你角色 `*_glow`/`*_shadow` 重影；**所有带地面受击面的目标特效强制锚定怪物脚底 `NCreature.GlobalPosition`**（绝不误用随身高漂移的 `VfxSpawnPosition`）；护盾按角色身高比例尺统一校准。
8. **出伤同步与并排波次齐射**：单人模式攻击与充能球伤害精准对齐命中帧；多球合并采用「真·并排 `N` 门编队 + 单人同波内精准跳过 `(0.10/0.20)` 与 `(0.10/0.25)` 视觉等待」实现同帧同步出伤（`≤25ms`），联机零阻塞。
9. **UV 姿态插值安全**：`< 22500` 距离门禁、排除 `death`、顶点数变化即时终止混合。
10. **大厅与大招画布原生复刻**：核对 `1580×720` 等原生画布按 `cover` 满铺并加衬底（零底缝/黑边）；对照 `.srmd` 与共享重定向图集复刻夹心缩放，UG 角色全程 `Alpha = 1.0`、UX 零占位底板，收尾角色与动物/背景同步淡出（严禁残留孤立中心角色双影），期间同步隐藏背身与随从。
11. **大招单张牌总伤估值与跳过**：不误读 `CalculationBase` 为伤害；按 `单段×段数` 与存活敌人数合计总伤，X 费取 `max(EnergyValue, EnergySpent)`，跳过幂等零软锁。
12. **取消 `block.full` 动作与持续抖动**：完全格挡与受击只做瞬时反馈并干净复原，纯减益走 `debuff_play` 无火光震屏。
13. **三件套 UI 达标**：`300×450` 满格选人卡片（PCK 绝不残留旧 `124×124` `char_select`）、`124×124` 左上角头像、`96×96` 百科历史透明小人（无 `IgnoreSize` 萎缩，含必要 `.ctex` 兜底）。
14. **统一原生「皮肤」设置页**：彻底去除 `F8` 快捷键与角落悬浮小按钮；遵守 `CznSkinSettingsTab` / `CznSkinSettingsPanel`（`X=318..1588`）跨 Mod 共享契约。
15. **双语音频**：默认日语（`ja`），日/中齐备则双语打包，独立限幅总线 + 3s 限频。
16. **死亡与放弃双路零崩**：汇合于 `MoveCreaturesToDifferentLayerAndDisableUi` 之后，放弃绝不碰 `NCombatRoom`；独立 Harmony ID（`com.<mod>.runend.audio`）无条件守护 `NRunMusicController`（含战斗内致死拦截 `RainieLove.StopLowHpBgm`/`ResetLowHpBgm`）。
17. **建筑师房**：跳过常规入场 + Prefix 响应 `CreatureCmd.TriggerAnim("Attack")`。
18. **全时长视频实机验收**：`review.html` 必含 30fps 内存零卡顿录屏 + 慢放/逐帧拖动播放器，**UG/UX 必须录满全程（按实际时长，示例 150–185 帧）**，另录胜利立绘从 touch 到 idle 和复显，外加战斗中地图与设置页防穿透截图。
19. **随从缩放抵消（含随从职业）**：抵消原版 `NCreatureVisuals.Scale` 随血量缩放，单源平滑插值无突跳。
20. **PCK v3 往返校验**：全部打包资源 100% MD5 与魔数回读通过。
21. **源码单一真相**：严禁脱离 `src/` 打二进制补丁，L0 单测全绿、Release 0 警告 0 错误。
22. 默认四文件为同名 DLL、PCK、JSON 清单与 README.md。已有 DianaSilent 保留第四项 cfg 替代 README.md。逐项比对 dist、ZIP 解压内容和游戏 mods 对应目录的文件名与 SHA-256，排除临时 QA、debug_flags.json、游戏或参考 DLL、个人存档。

## v2.2 附录｜运行时接入与共存边界（2026-12-15）

以下规则优先于 `01、`03.4 与 `07 中针对早期样板的泛化建议。充能球同波演出不适用于普通多段攻击；新皮肤不要复用共享伤害前缀。

### 1. 所有权、热切与设置

- 联机按观察端每位玩家的职业和席位解析皮肤，尊重队友手选、快照和原版选择。队友显示模型和入场、待机、攻击、施法、防御、受击、死亡、复活与胜利动作。仅本机播放额外特效、背身、光环、语音、UG/UX 和奖励立绘。联机不等待、不改结算。
- `LiveStyle` 先准备新纹理、当前剪辑、同相位姿态和两套 UI 三件套映射。全部就绪后释放旧舞台与未决等待，再统一提交，清空旧 UV 缓存，重算脚点并刷新 HUD。准备失败保留旧款；切回原版须解除跟踪并恢复原生节点。
- 只注册一个共享顶栏「皮肤」页。整数 `HSlider.Step = 1`；紧凑 `LineEdit` 拖动时同步显示，回车或失焦时解析、Clamp 后回写滑块，用同一 ValueChanged 回调保存。非法文本还原当前值；负偏移按显示域限幅再加 1000 写入，不能先转 `ushort`。单位放标题或提示，Core 不按 5 取整。检查 X=318..1588 和多列最小宽度。

### 2. 姿态与几何

- 快速换卡时仅当前 holder 能撤销焦点，迟到的旧卡退出事件不得关闭新姿态。开合动画不是反向拷贝：罗丝薇瑟开 19 帧、合 23 帧，双套中途都换附件和顶点数；`1-phase` 跳到另一剪辑再按 UV 混合会把不同姿态拼在一起。反向时保留当前剪辑和时间，改变播放方向，退到起点才回原待机。起始混合在兼容端点完成，不把残存姿态带入换拓扑帧。
- 仅在表面、索引、UV 对应关系可靠时混合。切换、换装或中断后清旧缓存，禁止同 UV 多义匹配。脚底用实际绘制顶点而非原始帧；投到同一坐标系后取 `bar.GlobalTransform * (bar.Size/2)` 的 X 和宿主地面 Y。足样不足回退最近稳定值。水波/星环减去可见几何中心，再应用设计偏移与缩放；G、V 不能互换。

### 3. 粒子、揭幕和首击

- 发射时钟扣除 CFX 层延迟并应用 `timeScale`。支持 `startDelay`、有限 `duration`（发射区间左闭右开，负数才可无限）、`sourcePositionVariance` 各轴散布、`emitterType=1` 半径与角速度、`colorBlends` 时间排序及 RGBA 分段插值；无色标才退回起止色。使用独立随机源。停发和清空存量是两个时点：本例 UG 3.10 s 停发，3.45 s 清空；UX 按镜头切换清旧组，跳过/退场立即回收。黑场漏线先按图层差集查末帧 UV、三角形、透明边与纹理，不要误删背景。
- 用真实目标集合挂终结层：G 取目标落地点，V 取 `VfxSpawnPosition`。`MainAt + 4733 ms` 起黑幕渐退 100 ms，`MainAt + 4833 ms` 放行单人手动首击。完整模式 3518.7 + 4833 = 8351.7 ms，快速模式 5609.7 ms。右键、退场、换装、异常均幂等释放；恢复前检查战斗及施放者仍有效。
- 第 2..N 段原样转交，不压缩 `TriggerAnim`、`BeforeHit`、`AfterHit`，不拦截或合并 `NDamageNumVfx`。若七星首击需避让 `RegentFX` 的额外等待，只对匹配命令的首击暂时隔离上下文并在 `finally` 恢复。不要按集合引用判断归属：重定向与快照都会重建集合。

### 4. Harmony 共存硬约束

- 禁止与兄弟 Mod 争用 `CreatureCmd.Damage` 前缀。`Gurio.SkinChanger` 停用另一提供者后，本 Mod 的同步必须仍然有效。攻击入口定位 `AttackCommand.ExecuteInternal` 异步状态机 `MoveNext`，Transpiler 指定 `Priority.Last` 和 RitsuLib 后置顺序，兼容原始调用及 `DamageWithAttackHitHooks`，精确命中一处，透传命中序号、总段数、目标和任务。
- `ModEntry.Initialize()` 禁止一把 `PatchAll`。逐类 `try/catch` 注册，记录补丁类、完整异常及 `InnerException` 链，统计成功目标和失败类。失败隔离不代表允许漏装；测两种加载顺序，并单独核对独立音频守卫。

## 五角色联调实现（2026-12-16）

- 头像按 01 的顺序构建。build_chibi_icons.imports 从游戏 PCK v3 读取真实 remap，在 images/ui/top_panel 同时提供 character_icon_<职业>[_outline].png（后缀直接拼接）、原 .png.import 与对应 .godot/imported 下 GST2 无损 ctex。仅换 ctex 在切皮器接管时曾回落到 85×85。补丁按职业及当前提供者过滤，LoadRun 后与 NodeAdded / VisibilityChanged 延迟读取 icon.Player。禁止跨职业覆盖。切回 __base__ 要复核原图恢复。
- 五个 DLL 各自将选人 AudioStreamPlayer 挂本次大厅节点，加入 czn_selection_voice。SelectCharacter 前置只停止当前选人页下该组播放器，再由选中者播放。大厅销毁自动回收。检查延迟挂载仍指向当前按钮。不要停战斗语音、音效或音乐。戴安娜选人读 DianaSilentR2.bin 第 13 槽（从零计数），按局内线性百分比转 dB，0 静音，独立限幅，当前选人补偿 +6 dB，局内不改。
- 原生「皮肤」页 X=318..1588。基础项含语音语言与音量、技能音量、战斗小人大小与 X/Y、背身开关/大小/透明度/X/Y、特效、跳过、角色适用的阈值与独立冷却、死亡模式和恢复默认。尾迹间隔、震幅、普通语音间隔留在代码。禁用 F8 和悬浮入口。滑块与数字框双向更新，原子保存。缓存页重开需回读。丽塔在大小行用 b_idle 静态预览，战斗 CanvasLayer(1) 独立缩放，原速 30fps、无末帧等待，攻击和施法结束直接左滑淡出。
- 丽塔 UG 仅看总伤，基础牌也计入。UX 仅本职业实付至少 2 费的 Rare / Ancient 能力，保留全知大门与 30097.webp。两路各自计时。力量按 2→3→6→9→0 复核。单人本地手动首击按 AttackCommand 归属对齐，联机不等待。死亡与放弃汇合 collapse_30097_01，复活拦截、死亡隔离与音乐控制器保护同时保留。

### 五包共存时的首击兼容

丽塔 Impact 与储君 UxBurst 都修改 AttackCommand.ExecuteInternal。若首个补丁已替换原始 Damage，后一个按原调用点搜索会报 Expected one attack damage site, found 0。丽塔的 HarmonyAfter 同时排在 RitsuLib 和储君之后。发现已包装的 Deal 或 DealWithHooks 时保留签名、攻击归属和段数，并转调原委托一次。单独装丽塔保留原始与 RitsuLib 两条入口。严禁用吞异常或打包兄弟 DLL 解决。验证时同时查加载日志和真实出牌血量变化。

### 胜利立绘与房间位置
shared/src/Presentation.cs 编译到每个提供者，角色 src 下 VictoryPortrait.cs 负责归属与尺寸。按本职业选中态、本机玩家、CombatRoom、终局奖励四项过滤。AfterOverlayShown 时挂到 Rewards 下层，隐藏时停更，重新显示复用，同屏只允许一份，离树断开回调。使用各角色 face/portrait 的 normal 皮肤，Spine 3.8 原约束按 30fps 烘焙 touch 一次接 idle 循环。流式读取 CZNM。原图和参考 DLL 不随产品分发。五包重建后执行 shared/tools/patch_five_art.py 补齐声明的资产，再同步并运行 verify_five_skins.py。变更源图或重跑旧 UI 工具后必须重新执行 five_art.py 再补包。

## 既有工程移植检查

原生顶栏共享「皮肤」X=318..1588，头像切角色。逐项核对语音语言与音量、技能音量、战斗小人大小与 XY、背身开关/大小/透明度/XY 与实时预览、特效、跳过、双大招阈值与独立冷却、死亡模式、恢复默认。滑块与输入框联动，实时生效、原子保存、重开回读。尾迹间隔、震幅、普通语音间隔留作代码常量。禁 F8 和悬浮按钮。

选人语音跟随局内音量与限幅，戴安娜选人单独补 +6 dB。切到其他角色当帧停旧声，取消延迟重播，快速往返也不串音。只停选人组 czn_selection_voice，保留战斗音频。
 
地图小人先裁透明边，在预乘 RGBa 空间做 Lanczos 缩放，仅一次转回直通 Alpha。比对 Alpha 及非透明 RGB，避免重复反预乘。原生覆盖同时保留规范 PNG、原 .png.import 与实际 remap 指向的 GST2 无损 .ctex。核查延迟回调、缓存与 __base__ 还原。

脚底与身体中心分别换算到目标层坐标。地环取脚点，命中、附着和角色中心效果取可见躯干中心。用小怪、大型目标和不同角色倍率截图验证。按 Surface 分 Normal、Additive 和 Alpha 感知 Multiply，对照阿黛海特的颜色修订与原图检查暗边、泛白和黑框。

共享逻辑从 shared/src/Presentation.cs 通过 Compile Include 编入各包。five_art.py、patch_five_art.py 和 verify_five_skins.py 绑定原五包，新角色先核对目标和输出路径，按需移植。

## 2026-12-18 · 联机队友外观与演出分离

联机按观察端每位玩家的职业和席位解析皮肤，尊重队友手选、快照和原版选择。队友显示模型和入场、待机、攻击、施法、防御、受击、死亡、复活与胜利动作。仅本机播放额外特效、背身、光环、语音、UG/UX 和奖励立绘。联机不等待、不改结算。

五包编入 shared/src/TeammateBody.cs。BodySelected 按具体 Player 调用 TryGetPlayerSelectedRuntimeProvider，成功且返回空表示原版。CanPresent 只限制本机演出。队友动作按 CardPlay.Player 分发，独立节点随宿主退树注销。

## 统一战斗构图默认值

统一以达莉安正式配置为基准。战斗小人 100%，背身 150%，小人与背身 X/Y 偏移均为 0。保留各角色脚点、站高校准及设置页调节能力。首次启动和恢复默认使用同一组值，已有个人设置优先。1920×1080 逻辑画布背身缩放 1.05（戴安娜的背身基础倍率由 0.70 调至 0.84，150% 档实际缩放 1.26），锚点 (326.4, 845)。同画幅核对悬停和攻击时背身贴底。

## 2026-12-23 · 六包统一设置页、实时预览防卡死、UG 收招与音频防双响（v2.4）

- **跨 Mod 共享源码禁止同名自定义 Godot 节点子类**：通过 `<Compile Include>` 编入多个 DLL 的共享代码（如 `shared/src/CznSettingsShared.cs`）严禁定义 `class X : CanvasLayer` / `class Y : Node` 自定义 Godot 子类，避免 Godot 4 `ScriptManagerBridge` 跨程序集脚本映射冲突导致 `_Input`/信号失效。实时预览层与小人隐藏监视器一律使用原生 `new CanvasLayer()` / `new Node()` 挂载 `SceneTree.ProcessFrame` 回调，并在回调中边沿轮询 `Input.IsKeyPressed(Key.Escape)`（输入框获焦时亦可退出）、锚点面板隐藏或离树自动回收。
- **实时预览关闭必须 `Hide + try/catch + finally QueueFree`**：`ClosePreview()` 先隐藏遮罩，再 `try { OnSaveAndSync(); } catch { ... } finally { overlay.QueueFree(); }`，杜绝因上一局残留演员节点异常而将 Layer 110 `MouseFilter = Stop` 全屏遮罩永久锁死；各角色的 `ApplyAllTransformsFromConfig()` 须检查 `IsInsideTree() && !_detached` 并跳过失效实例。
- **大招剪辑末帧姿态离线审计（防 UG 结束重播待机）**：施工前须离线计算每个本体 `.bin` 末帧与 `idle_f0`/`b_idle_f0` 的顶点 RMS；凡自身已收招回到 `idle` 姿态的剪辑（如艾瑟娅 `ug_defense.bin` 末帧距 `idle_f0` 仅 `0.46px`），必须排除在 `needsTransitionToIdle` 之外，直接无缝衔接 `idle`，严禁硬切 `b_idle` 重播 `b_idle_to_idle`。
- **多段格挡 UG 防叠盾与零逐帧 GC 抖动**：UG 揭幕保护窗口（`_ugRevealShieldUntil`）须覆盖完整 `ug_defense` 播片及多段牌（如 4 段「和声之盾」）尾段结算（建议 `≥ 2.35s`）；非 UG 主动盾增设 `~0.55s` 防抖防止同张多段牌瞬间叠出 4 组完整复合网穹；`MeshPlayerNode.RenderCurrentFrame()` 复用成员变量 `_reusableSurfaceArrays`，避免每帧重复分配 `Godot.Collections.Array` 触发 GC 卡顿。
- **大招音效防双响 & 戴安娜音频/死亡统一**：接入大招 `.ogg` 前核查总时长，已包含全程音轨的文件（如 `ux_cure_1/2.ogg` 为 7 秒整轨）仅在起手播放一次，严禁尾段二次补播导致动画结束后重响；戴安娜选人语音取消额外 `+6 dB` 增益，统一采用 `0 dB + AudioEffectHardLimiter` 与兄弟 Mod 对齐，死亡/放弃统一对齐 Layer 92 崩溃 CG 过场。
- **CFX 异常字段兼容与防守型 UG 原型**：解析 `.cfx` 数值前须做 `unicodedata.normalize("NFKC", ...)`（兼容全角 `z=１` 等字段），并在烘焙白名单跳过空 AABB 图层；防守型 UG 支持「手动打出带格挡牌且跨过累计格挡阈值（`B_before < T && B_before + predictedBlock >= T`）」，`predictedBlock` 纳入多段盾与敏捷/脆弱/拉伸修正并排除被动加盾、自动连锁子牌与 `NoBlockPower`。
