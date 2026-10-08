# r1_T：TiPToP 的边界，以及我们的任务层怎样借 TAMP 与 BHPN（角色 T，第一轮）

作者：subagent T（Opus 5.5）｜2026-10-08｜全程只读：没改任何仓库，没碰 `pilot/`，没用 GPU，没起服务或容器（docker 只读了镜像元数据）；临时脚本与输出只在 `scratchpad/brainstorm3/work_T/`。

读过：任务书；PROJECT.md §1–§7；10-07 记录 §0–§8；10-08 记录全文与 r1_A、r2_A；agent-b.md B-0011～B-0016；TiPToP 仓库 README、CLAUDE.md、`docs/{limitations,experimental,adding-new-embodiment,evaluation,simulation,index}.md`、博客中英文、`tiptop/` 包的 planning / tiptop_run / execute_plan / gemini 与两份提示词 / utils、`docker/`；用户 9 月台账 `tiptop/research/`（README、soul、AGENTS、CLAIM_EVIDENCE C01–C09、E001/E003/E004/E005、CURRENT_IDEA、MAIN_HYPOTHESIS、IDEA_HISTORY、PAPER_SKELETON、Article Idea 前半）；论文 HTML（三次 WebFetch，含附录）；cuTAMP（tiptop-robot fork）main 的 tamp_domain、cost_function、particle_initialization、rollout、algorithm、motion_solver、task_planning/search、README、CHANGELOG（CHANGELOG 最新条目 0.0.6，即 TiPToP 所钉版本）；我们的 `planner.py`、`predicates.py`、`primitive.py`（节选）、`agent/decide.py`、`agent/routines.py`（plan_state、act）；LIBERO-PRO 的 BDDL 目标；v1.1 分析输出 `outputs/pilot/agent11_report.md`（14:11 生成，B 尚未发"解除"消息）。

标注：**[事实-已核]** 我读文件或跑只读脚本核过；**[事实-已核\*]** WebFetch 摘要式读取网页或远端源码（不是逐字）；**[事实-文档]** 来自项目文档；**[B 报告-未发布]** 来自 B 的分析输出，B 未发布、我未复算；**[推断]**；**[待确认]**；**[建议]**。

新增脚本：`work_T/libero_skill_needs.py`（输出 `libero_skill_needs.json`）、`work_T/libero_task_types.py`、`work_T/libero_in_targets.py`，都只读 BDDL 文件。

---

## ① 一句话结论

TiPToP 的"只能做取放"，是目标语言、符号算子、连续层和执行四层同时只为刚体取放写过。作者说"加技能只要谓词 + 算子 + 参数化控制器"，这只对可行性不交给规划器检查的技能（擦白板）成立；抽屉这类技能要改 cuTAMP 的四个中央分派点和感知。所以我们不搬 cuTAMP，而是把它的"骨架搜索 + 连续采样 + 级联回退"做成按技能插拔的小 TAMP，把 BHPN 的信念谓词与带代价的观察算子放进同一个搜索，概率由我们自己的裁决学出来。这条路要在论文里站住，最先要验证的不是工程，而是任务族里有没有 TAMP 算不出来、只能靠经验沉淀的内容。

## ② 对 P1–P5 逐条表态

**P1（记忆是组织原则；今天只有工具与环境两类有内容；任务记忆与本体能力要等厨房）：部分同意，改一个前提。**
- 同意"组织原则 + 逐类证明"。今天的证据是 [事实-文档]：本体项的放行后残差近乎常数 0.92–0.98（F3）；本体×工具的错拒 27% 有结构（F5）；工具与环境两类有内容。
- 不同意"任务记忆要等厨房"。从 TAMP 看，**任务记忆只在 TAMP 算不出来的地方有内容**。只要后续步骤与它们之间的交互都在同一个规划问题里，组合和顺序都能算出来，cuTAMP 的联合粒子优化干的就是这件事。算不出来的只有三类：
  - (a) 未来任务当时未知：任务按序到达，临时放哪不会挡住下一个任务。这正是用户 9 月 TiPToP 笔记的原例。
  - (b) 隐藏信息：比如抽屉里有什么，打开才知道。
  - (c) 模型之外的副作用：比如拉抽屉时碰倒旁边的东西。
- 其中 (a) 在客厅就能测，不需要抽屉（⑤ T-X2）。
- 厨房里"步骤之间的交互"，多数会表现为"后一步的能力以前一步造成的状态为条件"，比如放进抽屉的成功率以测得的开度为条件。按 10-07 的写入规则，这归能力记忆，不归任务记忆 **[推断]**。M 如果不据此定义任务记忆的独有内容，它在厨房里可能又是 ≈ 0。

**P2（缺口驱动的离线技能生成）：同意，补三点。**
- **机制不新。**
  - PRoC3S（Curtis、Kumar、Cao、Lozano-Pérez、Kaelbling，CoRL 2024）做的是：LLM 写带开放参数的程序，约束满足求出参数，不可行就让 LLM 重写。作者与 TiPToP 重叠。
  - OWL-TAMP 让 VLM 生成代码形式的连续约束，加进 TAMP **[事实-已核\*]**。
  - 我们能多说的只有四点：无标签放行、按条件校准、带戳、会退休。
- **缺口要由任务层分型。** 三型：缺算子（没有算子能达成某个流）、缺采样（有算子但采样找不到参数）、缺可靠性（有可行计划但成功率太低）。只有前两型该提议新程序；第三型该学、问人或弃权。
- **新程序必须带三件套才进得了搜索：**
  - 声明的符号接口：角色、前提、效果；
  - 自由参数的采样器；
  - 用共享干跑 API（IK + 碰撞 + 直线路径）写的 check。

  没有 check 的程序结论只能是 unknown，只能靠执行结果学，只能在低代价状态里探索。

**P3（借搜索与采样，不借符号前提；V = P − λT；叶子是能力查询；观察动作一等公民）：同意后半，反对"不借符号前提"的措辞。**
- **要借符号前提与效果。** 没有它们，搜索不可控（开抽屉在先，手空才能抓）。BHPN 自己就把概率阈值写进前提（BLoc(o, ε)）。该借的是"前提与效果作为搜索结构"；不借的是"前提成立就等于能做成"。可行性 = check（算）+ 可靠性（学）。
- **再借 cuTAMP 两样工程形状：**
  - 级联：骨架 → 批量采样 → 排序 → 逐个细化 → 失败换下一个粒子或骨架；
  - 按层报告失败原因。
- **不借三样：**
  - 按算子名的中央分派（每加一个算子要改四个文件）；
  - 无代价、无深度上限的 BFS；
  - "每个物体只能抓一次"这类简化（HasNotPickedUp）。

**P4（风险最大的三项）：同意第一项；第二、三项也同意，但排序不同。** 我会把"厨房技能自身的可行区间"放进前三：已知几何下开抽屉要么几乎必成，要么做不出来，两种情况都没有可学内容。它决定厨房里有没有任何东西可学，而且最便宜可测。完整排序见 ⑤。

**P5（v1.2 不变；厨房与记忆 spec 并行；程序型技能在厨房出首例）：同意前两项，改第三项，并插入一步。**
- **插入一步：任务层原型先在客厅做离线回放版。** 把 `predicates.diagnose` 的深度 2 推广为骨架搜索。门槛是复现 v1.2 的决策，或在 v1.1 记录上复现反应式 Clear / oracle 选邻居的决策；零 GPU。过门后再进厨房。
- **程序型技能首例不建议是开抽屉本身。** 开抽屉最适合做规划器原语 + 计算型 check，学它的可靠性样本效率最高。首例应是厨房里真正"缺算子"的技能，而且能干跑检查、能盲裁决。候选有两个，由缺口普查（T-X5）定：
  - "推 / 滑"：libero_goal 里有 push the plate；
  - "旋钮"：LIBERO-90 里有 6 个 turnon/turnoff 任务，但 agent 能否看出炉灶已开 **[待确认]**。

## ③ 主体

### 3.1 TiPToP 到底声称能做什么、不能做什么

**核实结果。** 用户记得的"只能做 pick and place，拓展要构建更多"，是作者的原意：cuTAMP 主要在取放原语上运作；加一个新技能要手写四件东西——符号谓词、算子、采样器、参数化控制器——外加 VLM 的目标提示词。还要分清一点：TiPToP 的**计划**是推理时搜出来的，预先由人写好的是它的**技能集合**。用户说的"所有 skill 需要预先规划"，准确说法是"预先定义"。

逐项核对如下（论文条目是 **[事实-已核\*]**，§I、§V、§VIII、§IX、附录 D/E/F；博客与仓库文档是 **[事实-已核]**）：

| 主题 | 作者原话或事实（节选） | 读法 |
|---|---|---|
| 范围 | "cuTAMP operates primarily over pick-and-place primitives"（§V）。MolmoSpaces 的 Open/Close 任务 "does not currently support"，按 0 计 | 取放（含 packing、sorting、place-next-to）就是全部 |
| 加新技能 | "a new skill requires only symbolic predicates, an operator, and a parameterized controller"（§I）；博客 FAQ 2："defining symbolic predicates, operators, and samplers" | 用户忘了的就是这四件 |
| 已做的扩展 | 擦白板：谓词 IsEraser、IsCleaned，加提示词扩展；Wipe 算子（前提：握着板擦、目标是表面；效果：已清洁）；控制器再调一次 VLM 取区域框，反投影，用 IK 笛卡尔往复擦；"took under a day"；只有定性图 | 只证明了"符号层接一个控制器"很快 |
| 抽屉与门 | 博客说 "a week's worth of work"，是预期，没做；§IX 建议让 VLA 当反应式技能开抽屉，TiPToP 装东西，VLA 再关上 | 作者自己倾向把关节物体交给学习策略 |
| 不变的部分 | "11 predicates and 5 operators… do not need to be changed"；换 UR5e 约 2–3 h（附录 D） | 本体轴宽，任务族轴窄 |
| 局限 | 开环是 "the single most impactful limitation"；单腕部视角；凸包（凹物体被高估；"放在里面"和"放在上面"分不开）；只认一张桌面（RANSAC）；不能叠放；M2T2 失败时退回 4-DoF 启发式抓取；belief-space cuTAMP 列为未来工作 | 与我们 v1 测到的两类偏差、"规划判可行却执行失败"同型 |
| 数字 | 28 个场景 165 次：98/165，对 π0.5-DROID 55/165；173 次里 55 次失败：抓取 31、场景补全 13、VLM 6、cuTAMP 5；MolmoSpaces 46.1%，其中 25.1% 是"找到计划但开环执行失败" | 失败的主体在执行，不在规划 |

### 3.2 代码层面"只会取放"：四层加一个绕路

本地仓库内容是 **[事实-已核]**；cuTAMP 部分是 **[事实-已核\*]**。

1. **目标层。**
   - Gemini 提示词只列 `on`、`holding` 两个谓词（`perception/prompts/detect_and_translate.txt` 第 18–20 行）；`near` 要打开实验开关才有。
   - `create_tamp_environment` 对其他谓词只打警告然后丢弃（`tiptop_run.py:289`）。
   - 凡是做 on 第二个参数的物体，一律变成静止的 Surface（第 255、297 行），所以容器不能被搬动；叠放也不支持（`limitations.md` 说是 cuTAMP 的实现所限）。
2. **符号层。**
   - cuTAMP 0.0.6 共有 16 个流（fluent）、7 个算子。TiPToP 用到的是 5 个算子（MoveFree、MoveHolding、Pick、Place、PlaceNear）和 11 个谓词（At、HandEmpty、CanMove、JustMoved、Holding、HoldingWithGrasp、IsMovable、IsSurface、HasNotPickedUp、On、Near），与作者说的"11 个谓词 5 个算子"恰好吻合 **[推断]**。另两个算子 Push、PushStick 属于按钮 demo。
   - Pick 的前提含 `HasNotPickedUp(obj)`，执行后删除。所以**每个物体在一个计划里最多抓一次**。
   - 任务规划是先进先出的 BFS，没有动作代价，也没有深度上限。0.0.5 版才加了"目标里有未知物体就报错"，避免死循环；TiPToP 自己在 `tiptop_run.py:241` 也防了一次。
3. **连续层。**
   - 粒子初始化、rollout、代价函数、运动求解四处，都按算子名用 if/elif 分派；遇到未知算子就抛 `NotImplementedError`。main 上 Push/PushStick 在代价函数与 `solve_curobo` 里都没有实现。
   - rollout 只跟踪刚体的 4×4 位姿和机器人构型，没有关节状态，也没有其他非位姿状态。放置只有 4 个自由度（位置加偏航）。
   - 代价项只有五类：运动学、关节限位与自碰、球体碰撞、稳定放置（OBB 包含 + 高度）、near。
   - 运动求解只给 Pick/Place 生成三段（后退 5 cm、接近、到位）。没有约束路径 API（拉抽屉要沿轴走直线），也没有"控制器"这种步类型。
4. **执行层。**
   - 计划只有两种步：关节轨迹和夹爪开合，开环回放（`execute_plan.py` 第 65 行的注释）。
   - 成功与否由人在终端输入 y/n（`tiptop_run.py:196`）。
   - 仿真客户端每步都取观测，只读关节和夹爪（9 月台账 E005）。
5. **绕路。** 擦白板之所以"不到一天"，是因为 Wipe 在运动求解阶段 "hands off to a low-level wiping skill"。cuTAMP 只排符号顺序，不检查擦拭够不够得着、会不会碰撞。凡是改变非位姿状态、又需要规划器检查可行性的技能（抽屉、旋钮、推），都要动第 3 层的四个分派点，再加世界模型和感知。

### 3.3 拓展到非取放任务要构建什么

**LIBERO 里需要什么。** 按 BDDL `:goal` 粗分（`work_T/libero_skill_needs.py`）**[事实-已核]**：

| 套件 | 纯取放 | 涉及关节物体 | 关节任务的构成 |
|---|---|---|---|
| LIBERO-90 | 65/90 | 25/90 | 抽屉或微波炉的开、关、放进内部 19 个；炉灶 turnon/turnoff 6 个 |
| LIBERO-10 | 6/10 | 4/10 | — |
| libero_goal | 7/10 | 3/10 | — |
| libero_object、libero_spatial | 10/10 | 0/10 | — |

所以在 LIBERO 内"换任务族"，基本等于"加一族关节技能"。

**以"开 / 关抽屉 + 放进抽屉"为例，逐项要构建的东西：**

| 构件 | TiPToP / cuTAMP 要写的 | 我们已有 | 我们还缺 |
|---|---|---|---|
| 谓词 | Open、Closed、In（与 On 区分）、IsDrawer、HandleOf；VLM 提示词加 open/in | 信念：候选、见证、状态规则 | 带来源与过期标记的关系事实；BHPN 式信念谓词 Known(o, ε)、OpenKnown(d, ε)（E 核出的必坏假设之二、三） |
| 算子 | OpenDrawer、CloseDrawer、PlaceIn（前提含 Open） | 只有一个 PickPlace(o, 篮子或 P 区)；Clear = 放到固定的 P 区 | 技能注册表；按角色声明前提和效果，不写物体名 |
| 采样器 | 把手抓取、拉出距离、抽屉内放置（cuTAMP 只有 4-DoF 平面放置） | 手写抓取候选（盒 3 个、罐 4 个）；P 区是固定中心 | 统一采样器接口；区域放置采样；把手抓取采样 |
| 约束与世界模型 | rollout 加关节状态；抽屉几何随开度变；抽屉扫过区域的碰撞；包含约束；四个分派点各加一支 | `predicates.py` 的精确几何余量与 killers；MuJoCo 原生支持滑动关节 | `KinematicWorld` 写入柜体关节位置（现在只写臂、手指和自由物体）；3D 判同（三层把手的 xy 相同） |
| 控制器 | 沿轴拉或推的约束路径，加柔顺；新的步类型 | `planner.cartesian_path`：固定姿态的 TCP 直线，逐点 IK 并查碰撞，拉抽屉正好能用 | 阻尼 50 下位置控制可能跟不上（E 列的风险）；把阶段记录映射到五个公共阶段类 |
| 感知 | 检测柜体和把手；凸包会把抽屉内部填实，不能用；要支持多个支撑面 | SAM3 + 深度 + 盒拟合 | 开度估计：已知柜体配准深度，再用握把手时手的轴向位移交叉核对（E 的建议，精度 ≤ 1 cm）；声明新特权 |
| 评估 | 人输入 y/n，或基准自带判据 | 盲裁决（成功 / 失败 / 不明），与评测真值分开 | **后置条件注册**：Open(d) 的 agent 可见判据；**裁决与真值的一致率**（BDDL 的 Open 判据 q < −0.14 只用于评测） |
| 能力条目与戳 | 不需要，因为不学 | (例程, 条件) → Beta 计数 | 事件定义 = 后置条件 × 阶段类；依赖戳里写入"柜体当 fixture"这项特权 |

最后两行是 TiPToP 不需要、我们必须有的成本，也是"学出来"的前提。E 估抽屉基础设施加原语共 7–10 个工作日；TiPToP 作者对自己系统的估计约 1 周 **[事实-文档]**。

### 3.4 任务层：借 TAMP 与 BHPN，同时让技能能生长

**先说人话。**
- TAMP 的本事：先用符号想清楚做哪几步、按什么顺序；再给每一步采样具体位姿，用几何检查淘汰不可行的；失败就换。
- BHPN 的本事：把"我有多确定"也写成可以规划的状态，把"看一眼""问一句"当成有代价的动作，做一步就按新信念重新规划。
- 两者的短板相同：模型写死、不学，技能集合封闭。ASPIRE 式 harness 恰好相反：技能能长，但没有检查和校准。

**五层结构 [建议]：**
1. **符号接口（借 TAMP）。**
   - 每个技能声明角色、前提和效果。
   - 流分两种：世界流（On、In、Open、Holding，带来源），以及 BHPN 式带阈值的信念流（Known(role, ε)、PoseOK(o, δ, ε)、OpenKnown(d, ε)）。
   - 搜索用带代价的 best-first，深度 ≤ 4，用 V 的乐观上界剪枝。不用无代价的 BFS。
2. **连续层（借 TAMP 的采样，但放进各技能内部）。**
   - 每个技能自带 `samplers()` 和 `check()`，共用三种干跑服务：IK、碰撞、直线路径。
   - 任务层"先搜后采"：沿骨架依次采样，用 `effects()` 改出名义状态，再检查下一步。
   - killers（碰撞对）作为冲突，用来提议插入 Clear(killer)。这就是 Srivastava 等 2014 的做法：把运动失败写成符号事实，再重新规划 **[事实-已核\* 摘要]**。我们的 `predicates.diagnose` 已经在做它的深度 2 特例。
3. **价值层（我们的）。**
   - V(π) = Π P_i × (1 + 计划级修正) − λ·Σ E[T_i]。
   - P_i 来自能力条目，键是（技能, 执行器版本, check 结论, 阶段类, 条件）。
   - 观察算子的成功率也是学出来的，不是 BHPN 那样手设漏报率和误报率。
   - 候选里始终有弃权和问人。
4. **执行层（借 BHPN 与 Garrett 等 ICRA 2020）。**
   - 只细化并执行第一步，然后盲裁决、更新、重新规划。这是 HPN 的"plan in the now"：前瞻的步骤只用领先者，只对马上要执行的那一步跑全部假设（r2_A 已提出）。
   - 复用上一个计划未执行的尾巴作暖启动，让决策稳定、省计算。这是 Garrett 等的做法；他们在混合信念状态上做确定化的、代价敏感的规划，演示场景正是厨房抽屉 **[事实-已核\*]**。
5. **生长层（借 harness）。**
   - 缺口分型后，只对缺算子、缺采样两型，由 LLM 离线写一个程序型技能，按 ② P2 的三件套包装。
   - 新技能以 tentative 入库，用我们的裁决学它的条目，过了噪声底门才变 solid。
   - 换部件时按戳降级；长期低于阈值就退休。

**两边的短板我们怎样不继承：**

| 短板 | 出自 | 我们的处理 | 依据 |
|---|---|---|---|
| 开环；规划判可行就当能成 | TiPToP | 执行一步就裁决、重规划；可行性 = check + 学到的残差与错拒率 | MolmoSpaces 25.1% 是计划后执行失败；我们的 F3、F5 |
| 技能集合封闭；加一个算子要改四个中央分派点 | cuTAMP | 技能插件契约；核心代码不出现技能名（可用 grep 检查） | §3.2 |
| 观察模型由人手设 | BHPN | 观察算子的成功率按条件学 | v1 先验 ObserveView.resolves 0.86，闭环实测 0/109（F7）：手设模型在我们自己的数据上错得离谱 |
| 每个任务一段程序；守卫不可检查；原语静默失败 | ASPIRE | 每个技能一段程序，按信念角色绑定，过干跑 check；阶段记录 + 盲裁决 | 用户 9 月复现：守卫只有 26% 可检查；首次偏离 100% 静默 |
| 放行靠仿真成功标签 | ASPIRE | 用自己的裁决放行；真值只用来审计裁决器 | D1 |

**提议一：粒子检查，把"能算的算"推进到不确定性上 [建议]。**
- 现在的 check 对身份已经在做离散粒子：`routines.act` 对候选组合逐一跑 rollout（R-26）。对位姿还是单点。
- 做法：按工具条目里学到的误差分布（接触学到的残差 2.5–3 mm，以及邻居校正后的误差），给目标和邻居的位姿各采 16–32 个样本，每个样本跑一次 rollout，得到"计算出的可行概率"。这就是"信念 × TAMP 采样"，参数来自我们学到的工具能力。
- 代价：rollout 中位 0.03 s（r2_A），32 个粒子约 1 s / 候选计划。
- 它回答：27% 的错拒里多少能算掉、多少只能学（⑤ T-X1）。

**提议二：用"算了多少、学了多少"统一度量四类记忆 [建议，供 M、P]。**
- 对每类记忆、每个条件，报告结果方差里三部分的占比：由计算型检查解释的、由学到的条目解释的、剩下的。
- 预期 **[推断]**：本体能力大头是算的（IK、碰撞）；工具能力大头是学的（误差模型）；环境知识全靠问；任务记忆只在"未来未知、隐藏信息、模型外副作用"处非零。
- 这把用户说的"不同记忆、不同方式、不同重点的沉淀"变成一张可以实测的图。TiPToP、BHPN、ASPIRE 都画不出这张图。

**提议三：用基线层级把先例变成消融，比较天然公平 [建议]。**
- 在同一感知、同一执行器、同一批状态上比三层：
  - ① TiPToP 形：算、开环、不学（v1 的 B1 在结构上就是）；
  - ② BHPN 形：① 加信念、带代价的观察、重规划，但模型固定；
  - ③ 我们：模型学出来、带戳，技能能长。
- ③ − ② 才是我们的主张；② − ① 是先例的贡献，不归我们。这也符合 D13"不和 leaderboard 比"。
- v1.1 里已经有 ② 的雏形：B2-frozen（冻结能力表；校正器、尺寸统计、名字绑定照常学）。分析输出 **[B 报告-未发布]**：
  - B2 − B2-frozen：scene 2 为 +0.042 [−0.007, 0.090]；scene 1 为 +0.054 [0.012, 0.095]（n = 336）；
  - scene 1 每个 episode 的 agent 时间：B2-frozen 10.7 s，B2 30.6 s。
- 所以"学比固定好"是否成立取决于 λ，λ 必须先定。

### 3.5 直接复用 cuTAMP / cuRobo：可行性与代价

- **环境其实就在本机，只是在容器里。** 这更正 10-08 记录里"本机没有 cuTAMP、没有 pixi 环境"的说法，那只对宿主机成立 **[事实-已核]**：
  - 镜像 `tiptop-sim/tiptop:latest`（ID 16264e5b4a27，17.3 GB，约 3 周前构建）的构建历史里有 `pixi install --locked` 和 `pixi run setup-planners`（后者 = install-curobo + install-cutamp），`TORCH_CUDA_ARCH_LIST=8.9`，与本机两张 RTX 5000 Ada 匹配；
  - `docker/data/tiptop_server_outputs/` 里有 119 次服务器运行，日期 09-11 到 09-20；
  - `tiptop/tiptop/__pycache__` 里是 uid 0 所有的 cpython-312 文件。
  - 所以跑通原版 TiPToP 规划器是小时级的事。
- **但它不能和我们在同一个进程里跑。**
  - TiPToP 的环境是 Python 3.12 + CUDA 12 + PyTorch + cuRobo；我们用的是 ASPIRE 的 `.venv-libero`（MuJoCo、robosuite、JAX、pyroki）。只能像 SAM3、Molmo 一样走服务。
  - 容器的 `.env` 把 TiPToP 和 M2T2 都放在 GPU 0，而 Molmo 已占 GPU 0 的 27.7/32.7 GB；GPU 1 上有 SAM3 和他人约 22 GB 的作业 **[事实-已核 + 事实-文档]**。
  - 许可是 NVIDIA Source Code License，只限研究与评估（`docs/index.md`）。
- **能力不匹配。**
  - 厨房要的东西——关节状态、约束路径、非位姿效果、信念——正是 §3.2 第 2、3 层 cuTAMP 全没有的。
  - "每个物体只抓一次"和"容器固定"，也与"挪开再挪回""搬容器"冲突。
  - 在 cuTAMP 里加抽屉，要在批量、可微的 PyTorch 代码里写关节状态存储、扫过区域碰撞、把手采样和约束路径。我估 2–3 周 **[推断]**。在我们这边，MuJoCo 原生有滑动关节，`cartesian_path` 已能走直线，E 估 7–10 天。
- **单独用 cuRobo 也不划算。** 我们的规划不是瓶颈：rollout 中位 0.03 s、p99 0.07 s；v1.1 的 2169 次调用里预算从未触发 **[事实-文档]**。引入 cuRobo 只会换来 GPU 争用。
- **结论 [建议]：**
  - 不把 cuTAMP 当任务层引擎，只借它的形状：采样—排序—细化—回退的级联、约束类型注册表、分层的失败原因、"满足约束的粒子比例"作为鲁棒性特征。
  - 唯一值得用原件的场景，是审稿人要一个"原样 TiPToP"基线。那时用现成镜像写一座桥：从我们的信念建 TAMPEnvironment，跑 `run_planning`，回传关节轨迹。约 2–4 天，加一个 GPU 时段 **[推断]**，按需排在后面。

### 3.6 与我们已有的 predicates.py / planner.py 的关系

我们其实已经有一个"深度 2、精确几何、带归因"的小 TAMP，只是没这么叫 **[事实-已核]**：

| TAMP 概念 | cuTAMP | 我们 | 推广成任务层要做的 |
|---|---|---|---|
| 运动层 | cuRobo MotionGen | `planner.py`：直线、抬高绕行、RRT-Connect、`cartesian_path` | 不动；给 `KinematicWorld` 加关节状态 |
| 采样器 | M2T2 + 4/6-DoF 启发式；4-DoF 放置 | `Primitive.candidates`（手写）；`dest_geometry`、固定 P 区 | 统一采样器接口；区域放置采样 |
| 约束与检查 | 球体碰撞、运动学、稳定放置 | `predicates.py`：mj_geomDistance 余量，killers 分物体、桌面、目标贴合、可达、搬运几类。agent 实际用的是 `Primitive.rollout`（gok）加 R-26 身份假设 | killers 写进 agent 日志（现在 `planner._free` 丢掉了碰撞对，见 r2_A）；check 统一返回结论 + 余量 + killers |
| 效果 | rollout 里的刚体位姿 | `nominal_state`（只会放到 P 区或篮子） | 每个技能一个 `effects()`，含关节状态和关系事实 |
| 骨架搜索 | BFS | `PredicateEvaluator.diagnose`：killer 命中集 → 名义编辑 → 再评估。只在 H1 脚本里用过，agent v1 没用 | best-first ≤ 4，V 上界剪枝，冲突提议下一步 |
| 执行 | 开环回放 | 阶段记录 + 盲裁决 | 每个技能一个 `run()`，五个公共阶段类 |
| 不确定性 | 无 | 身份假设的离散粒子 | 位姿粒子检查（T-X1） |

任务层因此不必新写规划器：推广 `predicates.py` 的 killers 与 `diagnose` 的名义编辑即可，`planner.py` 原样当运动层。

### 3.7 对 Q1–Q3 的简评（T 的视角）

**Q1：一条约 12 周、两个 agent 并行的路线** **[推断]**。原则是先用最便宜的离线实验判断"有没有 TAMP 算不出来的内容"，再投抽屉工程。

| 周 | Agent A | Agent B | 这一段验证什么 |
|---|---|---|---|
| 1 | v1.2 第一次提交（重构 + 等价门） | 零 GPU 审计 + CPU 重规划回放，顺带 T-X1 | R3："算"与"学"的边界 |
| 2–3 | v1.2 第二次提交（λ、提问条目可学、修邻居偏差等） | 厨房关节基础设施；Open/Close 原语 | — |
| 3–4 | v1.2 评测链（GPU）；同时跑 T-X2（CPU） | T-X3 抽屉探针 | R1：任务记忆有没有内容；R2：抽屉的可学区间 |
| 5–6 | 小 TAMP 任务层 + T-X4 等价门（客厅） | 厨房感知 + 后置条件裁决器 + 裁决一致率 | R4：搜索代价；R6：抽屉状态感知 |
| 7–8 | 厨房闭环；记忆系统 spec 定稿（M） | T-X5 缺口普查 → 程序型技能首例（K） | R5：技能生长是不是摆拍 |
| 9–10 | 记忆消融 + 基线层级 ①②③ | 留出级别：白柜厨房 | 主张 ③ − ② |
| 11–12 | 写作、补实验 | 同左 | — |

每一步的产出、成本和 kill 见 ⑤。

**Q2、Q3：** 与 T 相关的决定见 ⑥；风险排序与验证实验见 ⑤。

## ④ 备选方案及取舍

| 方案 | 内容 | 好处 | 代价与风险 | 结论 |
|---|---|---|---|---|
| **A 自写小 TAMP** | 技能插件契约 + best-first（深度 ≤ 4）+ 先搜后采 + 冲突提议 + 位姿粒子检查 | 复用 planner、predicates、primitive；MuJoCo 原生支持关节状态；决策确定、可复现；学习接口自然 | 搜索要自己维护；深度 > 4 或物体很多时要优化 | **推荐** |
| B cuTAMP 容器当引擎 | 现成镜像 + 一座桥；把能力当代价项 | GPU 并行联合优化；"TiPToP + 能力层"的叙事直观 | 只支持刚体；没有关节、信念、约束路径；四处中央分派；GPU 0 争用；可学参数要可微 | 只作可选基线 |
| C PDDLStream 当引擎 | 用 stream 包住我们的采样器和 check；代价 = −log P + λT | 学界标准接口；Garrett 等 2020 的信念版就建在它上面 | GPL-3.0；要编译 Fast Downward；仓库最后推送约在 2023-10（第三方索引 **[事实-已核\*]**）；集成 1–2 周 **[推断]**；决策可复现要另加保证 | 规模上来后再评估；接口先按 stream 的形状设计，留好迁移口 |
| D 不要符号层：LLM 写整任务程序，内嵌我们的 check | ASPIRE 形 | 覆盖面大 | 每个任务一段程序；无法搜索；放行要标签 | 只当基线 |
| E 关节技能交给 VLA（TiPToP 作者的建议） | VLA 当反应式技能 | 开抽屉可能做得好（Zetta 0.8–0.9 **[事实-文档]**） | 显存放不下；可靠性只能整体学；check 只能是 unknown | 执行器轴的后续选项 |

## ⑤ 验证实验与 kill criterion（含成本）

**T 的风险排序：**
1. **R1** 任务族里没有 TAMP 算不出来的内容，任务记忆为空。
2. **R2** 厨房技能在已知几何下要么必成、要么做不出来。
3. **R3** 粒子检查把错拒算掉，"学可靠性"剩不下多少。这对学习叙事是风险，对任务层是利好。
4. **R4** 信念空间搜索在深度 3–4 太慢或太脆。
5. **R5** "技能生长"没有自然触发，沦为摆拍。
6. **R6** 抽屉状态感知去不掉特权。

| 编号 | 实验 | 成本 | 判读 / kill | 风险 |
|---|---|---|---|---|
| T-X1 粒子检查回放 | 在 v1.1 记录的信念上（邻居与目标同样校正），对每个行动前状态，按学到的误差分布采 16–32 个位姿样本跑 rollout，得"计算可行概率"；与单点余量（AUC 0.72–0.73）比，预测"真可行"和"执行成功" | 1–2 天，搭在已计划的 CPU 重规划回放上；约 1 CPU-h | AUC 提升 < 0.03 且 Brier 改善 < 0.005 → 不进任务层，保留"学可靠性"；提升 ≥ 0.05 → 错拒主要可算，"学可靠性"降为校准残差 | R3 |
| T-X2 顺序到达的任务对（客厅） | 已知几何；两个任务先后揭示，第一个需要 Clear。三臂：M 近视（不知任务 2，任选可行的临时位置）；J 联合（知道任务 2，是上界）；L 用学到的临时放置先验。只用规划 rollout + 名义编辑，不跑物理 | 3–5 天（区域放置采样器 + 双任务驱动）+ 数 CPU-h | M 与 J 的"任务 2 被挡"率之差 < 0.03，且时间差 < 1 s → 客厅里"未来未知"没有可沉淀的内容；任务记忆要更密的布局，或厨房的抽屉扫过区域 | R1 |
| T-X3 抽屉探针（加三项） | 10-08 的 X2：已知几何 + 5/10 mm 噪声。加三项：(i) check 的残差和错拒；(ii) 开—放—关的计划级残差，后一步条目分"以测得开度为条件 / 不以其为条件"两种；(iii) 副作用率 | 基础设施 7–10 天 + 约 1 天 CPU/EGL | 开抽屉成功 ≥ 0.97、残差近常数、条件化后计划级残差 < 0.03 → 厨房只增加通用性，不增加可学内容；成功 < 0.6 → 换执行器 | R2、R1 |
| T-X4 任务层等价门 | 小 TAMP 在客厅限深度 ≤ 2，复现 v1.2 的决策（或 v1.1 记录上反应式 Clear / oracle 选邻居的决策）；记录每个决策的计算时间 | 4–6 天，零 GPU | 一致率 < 0.99 且解释不了，或 p99 > 5 s → 先改搜索（缓存、上界剪枝），再进厨房 | R4 |
| T-X5 缺口普查 | 把 LIBERO-90 的 25 个关节任务目标译成我们的流，用现有注册表只规划、不执行；把失败分成缺算子、缺采样、P 太低三类 | 0.5–1 天（在 T-X4 之后） | "缺算子"为 0 → 这一族没有生成新技能的自然触发；生长主张改为"低可靠条件下的变体技能"，或把推、旋钮纳入任务族 | R5 |
| T-X6（可选）原版 cuTAMP 对照 | 用现成镜像写桥，在同一批客厅状态上比较 cuTAMP 与我们 check 的可行性结论和耗时 | 2–4 天 + 一个 GPU 时段（要与 Molmo 协调） | 一致率 ≥ 0.9 且没有独有价值 → 不集成，只在论文里报一致率 | 审稿风险 |

## ⑥ 给用户的决定

| 决定 | 选项 | 后果 | 我的推荐 | 何时要定 |
|---|---|---|---|---|
| 技能是否声明符号接口（前提与效果，含信念阈值） | 是 / 否（纯价值搜索） | 是：能搜索、能给缺口分型，程序要多写一层；否：只能浅层枚举，生长时判断不了缺什么 | 是 | 写任务层 spec 之前 |
| cuTAMP / cuRobo | 不用 / 只作可选原样基线 / 当引擎 | 当引擎：抽屉要在 cuTAMP 里重写关节和约束路径，还有 GPU 0 争用；不用：审稿人可能要求"原版 TiPToP"对照 | 只作可选基线（T-X6 按需） | 不急 |
| 第一个抽屉技能谁写 | 手写规划器原语 / LLM 生成 | 手写：最快拿到可学的可靠性，但"生长"要靠第二个缺口来证明；LLM 生成：故事更强，但"技能做不出来"和"程序写得不好"混在一起分不开 | 手写；程序型技能首例按 T-X5 选（推或旋钮） | 厨房 spec 之前 |
| 主比较是否用基线层级 ①②③ | 用 / 继续以 B0/B1/B2 为主 | 用：先例变成消融，比较天然公平，与 D13 一致；但当前任务族里 ③ − ② 可能很小 | 用，并先定 λ | 记忆 spec 之前 |
| 任务族是否必须包含"未来未知 / 隐藏信息 / 副作用" | 包含 / 只做开—放—关 | 不包含：任务记忆大概率 ≈ 0，因为 TAMP 都算掉了；包含：要说明它不是为我们量身定做的（它就是用户 9 月笔记里的原例） | 包含，先在客厅做 T-X2 | T-X2 之前 |
| 厨房的两项新特权 | 接受 / 不接受 | 同 10-08 记录 | 接受，并写进依赖戳 | 抽屉探针之前 |

## ⑦ 需要其他角色回答的问题

- **M：**
  - 在"能算的算"之下，任务记忆的独有内容只剩三样：(a) 对未来任务的先验，(b) 骨架排序先验，(c) 模型外副作用的统计。你同意这个划分吗？
  - 厨房里"以前一步状态为条件的能力"，归哪一类？
  - "算了多少、学了多少"能否作为四类记忆的统一度量？
- **K：**
  - 程序型技能能否强制带"符号接口 + 采样器 + 干跑 check"三件套？
  - 你的管线与 PRoC3S（LLM 程序 + 连续约束满足）差在哪里？
  - 首例在"推 / 滑"和"旋钮"之间，哪个的后置条件我们能盲裁决？
- **R：**
  - R1（任务族里没有算不出来的内容）是否应排第一？
  - 如果基线层级的 ③ − ② 在当前任务族里小于噪声底，算不算 kill？
- **P：**
  - 有了这些先例，我们还剩什么：Garrett 等 2020（信念空间 TAMP + 厨房抽屉 + 重规划）、PRoC3S、OWL-TAMP、pix2pred 与 SkillWrapper（学谓词和算子）、Noseworthy 等 RSS 2021（约 400 次真机交互主动学习抽象计划的可行性）？我认为只剩"无标签、按条件、带戳的参数学习"和"不靠标签的技能放行"，请核。
  - TiPToP 作者自己把 belief-space cuTAMP 和闭环列为未来工作，我们被抢先的风险有多大？

## 来源

- TiPToP 论文 HTML：[arXiv 2603.09971](https://arxiv.org/html/2603.09971)；仓库文档与博客：`/data/home/yanzezhang/Documents/RoboticAgent/tiptop/docs/`
- cuTAMP（tiptop-robot fork）：[tamp_domain.py](https://raw.githubusercontent.com/tiptop-robot/cuTAMP/main/cutamp/tamp_domain.py)、[cost_function.py](https://raw.githubusercontent.com/tiptop-robot/cuTAMP/main/cutamp/cost_function.py)、[particle_initialization.py](https://raw.githubusercontent.com/tiptop-robot/cuTAMP/main/cutamp/particle_initialization.py)、[rollout.py](https://raw.githubusercontent.com/tiptop-robot/cuTAMP/main/cutamp/rollout.py)、[motion_solver.py](https://raw.githubusercontent.com/tiptop-robot/cuTAMP/main/cutamp/motion_solver.py)、[search.py](https://raw.githubusercontent.com/tiptop-robot/cuTAMP/main/cutamp/task_planning/search.py)、[CHANGELOG](https://raw.githubusercontent.com/tiptop-robot/cuTAMP/main/CHANGELOG.md)
- Garrett 等，[Online Replanning in Belief Space for Partially Observable Task and Motion Problems](https://arxiv.org/abs/1911.04577)（ICRA 2020）
- Curtis 等，[Trust the PRoC3S](https://arxiv.org/abs/2406.05572)（CoRL 2024）
- Kumar 等，[OWL-TAMP](https://arxiv.org/abs/2411.08253)
- Athalye、Kumar 等，[From Pixels to Predicates](https://arxiv.org/abs/2501.00296)；Yang 等，[SkillWrapper](https://arxiv.org/abs/2511.18203)
- Srivastava 等，[Combined TAMP Through an Extensible Planner-Independent Interface Layer](https://aima.eecs.berkeley.edu/~russell/papers/icra14-planrob.pdf)（ICRA 2014）
- Noseworthy 等，[Active Learning of Abstract Plan Feasibility](https://arxiv.org/abs/2107.00683)（RSS 2021）
- Garrett 等，[PDDLStream](https://arxiv.org/abs/1802.08705)
- 用户 9 月台账：`/data/home/yanzezhang/Documents/RoboticAgent/tiptop/research/`（C05、E004：BHPN 已完整给出信念 + 带代价的 Look + 再规划）
