# r1_C：红队报告——"通用的能力感知 agent 架构，整体框架要不要大改"

角色 C（红队，Fable 5.1）。2026-10-08。只读；未碰 `pilot/`、GPU、服务器；未写任何临时文件。
路径缩写：`F/` = `/data/home/yanzezhang/Documents/RoboticAgent/Friday/`，`ASP/` = `/data/home/yanzezhang/Documents/RoboticAgent/ASPIRE/`，`TT/` = `/data/home/yanzezhang/Documents/RoboticAgent/tiptop/`。昨天的记录 = `F/docs/brainstorm/2026-10-07-next-steps/README.md`（下称 README），其 F1–F17 为该文件 §2 的编号事实。

---

## ① 一句话结论

**"通用"现在不该是目标，只该是 v1.2 接口的一条约束**：我们在任务族、执行器、本体、环境四个轴上全是 n = 1，今天任何"通用"主张都不可证伪；ASPIRE 的通用是 harness 的通用（LLM 写程序 + API + trace + 仿真 reward 标签），不是学到的知识的通用（逐任务迁移多为 0.00、guard 74% 不可机器检查）；我们相对它唯一可辩护的差异是"**无标签在线纠正 vs 有标签离线修复**"，这条差异不需要大改框架，需要的是 v1.2 先把 E-3/E-4/E-5 做过，再用一次预注册的换部件实验把"依赖戳"从叙事变成结果；"大改"的正确形态是零行为改变的重构，回归门是现成的（B0/B1 逐字节、B2 逐决策）。

---

## ② 对 P1–P4 逐条表态

| 倾向 | 表态 | 理由（要点，细节见 ③） |
|---|---|---|
| P1 不推倒重来，改"边界"：执行器无关技能接口 + 任务层 + 多执行器并存 | **同意前半，反对后半的范围与时机** | 保留信念 / 能力 / EV / 环境知识 / 真值纪律：同意，且有免费回归门——v1.1 链证明 B0/B1 跨代码版本逐字节相同、B2 vs B2rep δ = 0.000（`F/PROJECT.md` §5.2、§5.4）**[事实-文档]**。但"任务层 + 多执行器并存"是在为**不存在的第二实例**设计接口：没有第二个执行器、第二个任务族；昨天 T 已判当前任务族任务记忆余量 ≈ 0（README §3.2）。P1 应缩为"一个执行器返回结构 + 一个技能注册表 + 逐条目依赖戳"，其余等有第二实例再加。 |
| P2 LLM 不进内循环；code-as-policy 作为一种执行器 | **同意，但要把代价写明** | 不让 LLM 写流程 = 我们架构的通用性上限等于**手写技能库的大小**：`F/pilot/cap_pilot/agent/routines.py` 458 行、`loop.py` 359 行全是手写套路，`decide.py::choose_next` 把 VerifyMarked / ObserveView / AskUser 三个例程名和条件键写死 **[事实-已核]**；而手写归因"夹空→身份错"28/28 全错（F11）——**手写套路错了只能人改，ASPIRE 的套路错了 agent 自己改**，这是 ASPIRE 相对我们真正的优势。另：ASPIRE 在 LIBERO 上的 reduced API 无碰撞规划（cuRobo 注释掉）、运动静默失败（`F/docs/aspire-architecture-notes.md` §4、§6）**[事实-文档]**，把它作为"第三种执行器"接进来，多执行器比较会被执行器质量差淹没。 |
| P3 可操作定义：≥ 2 任务族 × ≥ 2 执行器 × ≥ 2 环境 (× 第二本体)，只换技能库与戳就能工作 | **接受作为定义，反对作为目标** | 这是 ≥ 8 格的实验矩阵，每格一条链 13–42 h GPU（§5.4 的实测），按现在节奏 3–6 个月 **[推断]**。而"只换技能库就能工作"不可证伪：不工作总可归咎技能库没写好。可证伪的只有一句："换部件前预注册的 keep / relearn 集合在换后被观测到"。两个"环境"现在也只是同一张桌子同一组相机（README §3.3 自己写的限制）。最小版本是**一轴**（执行器 / 夹爪），不是三轴。 |
| P4 不打断 v1.2；通用架构作 v1.2 之后的 spec；v1.2 先按通用形状写接口 | **前两句同意，第三句有条件同意** | 条件：(a) "通用形状" = ③.5 的最小接口；(b) v1.2 不引入 Effects / 任务层 / 多执行器注册；(c) 接口重构以 B0/B1 逐字节、B2 逐决策为门，重构与规则改动（λ、GroundHome 学习）**分两次提交**，否则 E-3/E-5 过了也不知道是谁的功劳。 |

---

## ③ 主体

### 3.1 Q1："像 ASPIRE 一样通用"由什么构成，止于哪里

**ASPIRE 实际做到了什么**（`ASP/research/aspire-longhorizon/paper/ASPIRE.txt`，arXiv 2607.00272）**[事实-文档]**：
- 三个 benchmark 家族：LIBERO-Pro 三套件 held-out 总均值 0.72（Table 2）；Robosuite 7 任务均 0.81，双臂 handover 0.20 → 0.92（Table 3）；BEHAVIOR-1K 两个"导航 + 抓取"任务，task 成功 0.88（Table 4，incremental block 生成）。
- 长程零样本：LIBERO-90 的库迁移到 LIBERO-Pro Long，N = 0/25/50/90 为 0.047/0.137/0.215/0.305，随库大小单调（Table 5）。**但逐任务（Table 6）**："Bowl in drawer" 与 "Mug in microwave" 在所有 N 都是 0.00；"Stove + moka pot" Task 轴 0.68 → 0.26 非单调。
- sim → real / 跨本体（§3.6，Table 1）：三个仿真里学到的技能作为**文本 in-context 提示**，给另一个 LLM（GPT-5.5）在真机双臂 YAM 上重新写程序；抽屉 0/20 → 11/20，token 334.9M → 81.7M。论文原话："The transfer is not a direct policy deployment"。这是"降低编程成本"的证据，不是"知识跨本体可执行"的证据。
- 修复循环：debug seeds 51–65，held-out 1–50，每任务一个程序；engine 把 14% → 62%，evo search → 72%（§3.7）；最终数字是在 seeds 66–80 上**选 repaired 与 evo 的赢家**（Table 7 注）；evo 的 held-out 曲线非单调（Table 9：0.62 → 0.60 → 0.60 → 0.18 → 0.86）。
- 它自己列的边界（§5）：不是自主真机终身学习者（成功检测、复位、安全、标定都要人）；依赖冻结前沿 LLM；行为被预定义 API 限死；库会 stale、迁移非单调；每任务数百万 token。

**用户自己 9 月的 ASPIRE 复现**（`ASP/research/aspire-longhorizon/03_failure_catalog.md`、`04_root_cause_analysis.md`、`results/k6_reach_audit.md`）**[事实-文档，范围是 10 任务库三个发现任务，不外推到论文 N = 90]**：390 集 371 失败；**所有失败里每个运动 / 抓取原语都返回 `completed: True`**，首次偏离 100% 静默；21/90 的合拢高于指令位 ≥ 5 cm 而 move 报完成；库自身诱发新失败类（场景匹配的技能把"moka pot"烤进程序，0/5 → 1/8 → 3/8 程序）；guard 审计：31 条 guard 仅 8 条（26%）可从状态检查、23 条纯文本；微波炉任务 0/30 所有 N。

**所以"像 ASPIRE 一样可以做任何事情"要拆成两半**：ASPIRE 可以**尝试**任何有 API 的事（harness 通用）；**做成**的范围由 API + LLM + 标签决定；它**学到的东西**的通用性证据薄（文本 guard、逐任务 0.00、库诱发错误）。我们在顶上放一个 LLM 也能"尝试任何事情"——那不是架构贡献 **[推断]**。

**TiPToP**（`TT/README.md`、`TT/docs/{index,getting-started,limitations}.md`；用户自己的代码审计 `TT/research/evidence/E001_LOCAL_PIPELINE.md`）**[事实-文档；包结构已核]**：单一捕获位姿 `q_capture` 一张腕部图 → Gemini 做检测与**只产目标谓词**的任务翻译（不产当前状态谓词）→ SAM-2 + FoundationStereo → 凸包 + M2T2 抓取 → cuTAMP（GPU 并行粒子优化 TAMP）→ cuRobo → 开环执行，逐指令只查控制器成功，无重规划（C02 SOURCE-VERIFIED）。零训练、DROID 硬件、MolmoSpaces 46.1%。止于：桌面平面假设、凸包分不清"盒内 / 盒上"、无堆叠、杂乱里 M2T2 缺抓取、单视角。它的通用是"开放词汇 + 几何 TAMP"的通用，与学习无关。值得记住的是用户自己的 TiPToP 研究台账：持久图世界模型的想法在机制层被判 REFUTED（与 belief-space TAMP / EPoG 合并，`TT/research/CLAIM_EVIDENCE.md` C05），腕部视角在持物阶段误差 0.3 m、standoff 0.03 m（X005/X006）。**教训：架构层面的"通用"想法在机制层极易被已有文献吸收。**

**其他 harness**（`F/docs/agent-design-references.md`）**[事实-文档]**：VoLoAgent（π0.5 作工具，完成监控是 > 67% 的失败源）、Thea（每工具一个 exit code，经验是自由文本）、RoboOS（profile 说能做什么不说多可靠）、RegenHarness（路由权重手设）。共同点：都是 harness 通用，没有一个学 per-condition 可靠性并据此在 act / verify / look / ask 间权衡——这是唯一还空着的位置，**也是我们还没证明的位置**（E-3/E-4/E-5）。

### 3.2 Q2："code as policy 解决不了一切"对不对

**对，但理由要说准。** 有证据的失败类别：
1. **静默原语失败 + 无内生验证**（复现 100% 静默；k6 21/90；论文 Table 7 "Open middle drawer" Task 0.00、"Push plate to stove" Pos 0.00）。这是 **API / 执行器**问题，不是"代码"的问题；带规划器和阶段检查的 primitive（我们的 M-v4，七个阶段的 `CallRecord`）能消掉一大半 **[推断]**。
2. **语义 / 实例 grounding**：我们的偏差 2（Molmo 把 "tomato sauce" 指向写着 Tomato Ketchup 的瓶子）；ASPIRE 复现里 K8 80/90 是 left/right 帧歧义；CaP-X 摘要："performance improves with human-crafted abstractions but degrades as these priors are removed"（arXiv 2603.22435，WebFetch）**[事实-文档]**。代码里写不出"我不确定"，只能写 if；ASPIRE 的解法是离线 agent 看关键帧 + **仿真 reward 作标签**修 prompt（`F/docs/aspire-architecture-notes.md` 末段审计）；我们的解法是在线、无标签：两机不一致 + 标记核对 + 问人。**这才是真正的差异。**
3. **程序化知识的适用条件写成文本**（26% 可检查），使用时机器判不了；库还会诱发错误。我们的条件键是数值的——但 v1 的粗键跨场景是负迁移（F6），不能得意。
4. **每任务一个程序，任务内无状态依赖的决策**；探索成本数百万 token；evo 非单调。

**要公平的部分：**
- "解决不了一切"不是反对理由，我们也解决不了一切；问题是**谁解决了哪些、花多少**。ASPIRE 的 libero_object 十个任务就是"pick X and place it in the basket"，物体集与我们重合（alphabet soup / tomato sauce / cream cheese / ketchup / milk / butter），held-out 0.98 / 0.95（Table 7/8；ketchup 0.92、tomato sauce 0.98）**[事实-已核：`ASP/.../bddl_files/libero_object/` 文件名 + 论文表]**。我们 B2 是 0.673 / 0.833（三分支平均）或按状态直接做 0.655 / 0.868。**审稿人第一问就是这个。** 诚实答案：布局不同（我们的 blocked / tight 带是刻意构造的杂乱；libero_object 的 bddl 把 target 与 other 区域分开放 **[事实-已核，只看了一个 bddl 的前 40 行]**）、执行器不同（手写 3–4 个顶抓 vs GraspNet）、它用离线标签修 prompt。但这不能靠说，要靠实验（⑤ 的 V2）。
- code-as-policy 的真实优势是表达任意控制流和新组合（抽屉、推、多角度逼近），这正是手写 routine 做不到的。

**缺的由什么补：** 不是"再接一种执行器"，是三样——(a) 每次技能调用返回"可观测阶段 × 物理签名 × 代价"的结构化结果（我们有，ASPIRE 没有）；(b) 条件化、带校准的可靠性（我们有表，但 E-4 失败）；(c) 把成功和时间换算的决策规则（λ，没有）。(b)(c) 是我们自己没做到的，所以"补"的第一步是 v1.2，不是架构。

### 3.3 Q3（一半）：我们的能力表在哪里同样失效

`F/PROJECT.md` §5、README F3–F14 **[事实-文档]**；代码 `F/pilot/cap_pilot/agent/{capability,decide,verify}.py` **[事实-已核]**：
- **校准**：E-4 两场景都败；`ObserveView.resolves` 先验 0.86、闭环 0/109（F7）；`VerifyMarked.resolves` 一个 0.6 盖住实现率 1.00 / 0.27 / 0.17 三类条件（§6.4）；N0 = 10 让分条件行调整慢；N0 改 2 则 v1 的 E-4 全过——判据被一个超参翻转。
- **条目测的是另一件事**：先验来自阶段 1 的人群（"第一张视角落在对的物体上"），闭环里却指"状态变成 confirmed"。这就是 ASPIRE "文本 guard"的数值版：**适用条件没绑到可观测事件上**。
- **不更新**：`GroundHome.right` 先验 0.30、实测 0.66–0.98、从不更新（F8）；`AskUser.right` 恒 1.0；`verify.py` 的证据权重是常数表。
- **同义反复**：以 gok 为键的 Brier 改善 91% 来自 gok=False 行（F6）；放行后残差 ≈ 常数 0.95；粗键跨场景负迁移。
- **删失 + 实现偏差**：判不可行就不执行，永远看不到 27% 的误报（F5）；其中一部分是邻居位姿 +9.6 mm 的实现偏差（F14）。
- **归因**：手写"夹空 → 身份错"28/28 全错（F11）。
- **时间**：无 λ，任何正分动作都做（F9）；85% 的提问只是确认。

六处失效与 ASPIRE 的"guard 不可检查、静默失败"是同一个病：知识的适用条件没有正确绑定到 agent 可观测的量上。把一张没校准的表搬到更多执行器上，只会得到更多没校准的表。

### 3.4 Q4：大改会不会干扰 v1.2 / λ 路线

会，三种方式：(i) 注意力——v1.2 已有九条内容（README §4.3），约一周实现 + 38–42 h GPU；(ii) 可比性——v1.2 要与 v1/v1.1 配对比较，若重构改变任何一个决策，δ = 0 的基线就没了；(iii) 归因——规则改动（λ、GroundHome 学习）和架构改动混在一条链里，门过了也说不清是谁的功劳。不会的方式只有一种：**零行为改变的重构**，用 B0/B1 逐字节、B2 逐决策做门（这两个事实 v1.1 链已免费提供）。所以"大改"的正确形态是**重构，不是重设计**；Effects、任务层、多执行器都不是重构。

### 3.5 Q3（另一半）+ Q5（前半）：保护研究主张所需的最小通用化

主张取候选 A（README §7）："固定本体内的能力自知 + λ 下在看 / 核 / 问 / 挪之间选择"。保护它需要四样，**不多**：
1. 执行器结果结构标准化（stage, ok, physical signature, cost, stamps）——`primitive.py::CallRecord` 已有八成；
2. 能力条目改为 (skill, stage, 规划结论 / 可观测条件) → (Beta, cost, stamps)，不再在 `choose_next` 里写死例程名；
3. 依赖戳逐条目，并在**换部件前预注册**每条目 keep / relearn 的预测；
4. 一次换部件实验（同臂换夹爪或 ν 交换，约 1 周，README F13）把第 3 条从叙事变成结果。

不需要：任务层、Effects、第二任务族、LLM、第三执行器。理由：审稿人的三条主攻（"只有一个本体""与 ASPIRE 同构""一条规则就够"）分别由一轴实验、v1.2（校准的概率改变决策）、合并实验 K-b 回应，三条都用不到"通用架构"。

关于用户 9 月笔记（`F/TiPToP vs ASPIRE Research Idea.md`："规划经验依赖本体，不假设跨本体迁移；环境知识可能跨机器人"）与本周"跨本体任务记忆"的张力：红队站笔记一边。数据支持笔记（任务记忆当前为空；可学部分都在本体 × 工具联合项，README §3.3），而且笔记的立场可证伪、新叙事需要第二本体才可证伪。建议"跨本体任务记忆"只作 future work 的假设。

### 3.6 Q6：论文叙事与审稿攻击

**建议叙事**：不说"通用能力感知 agent"，说"**无标签、在线、按条件校准的能力知识，在固定本体内改变看 / 核 / 问 / 挪的决策**"；对 ASPIRE 的对照是"有标签离线修复 vs 无标签在线纠正"，对 TiPToP 的对照是"开环一次规划 vs 带可靠性的闭环"。

**昨天 README §8 之外的新攻击**：
1. "ASPIRE 在同任务族 held-out 0.98，你们 0.83"——必须有 B3 或配对的布局难度实验；
2. "你们的通用性只是手写技能库的大小"——P2 的代价，直接承认；
3. "依赖戳不可证伪"——预注册，报预测得分；
4. "TAMP 一次规划在你们的任务上就够"——我们自己的 F2（反应式 ≈ oracle）；
5. "复现 ASPIRE 的失败目录来自 10 任务库"——不要拿它攻击论文 N = 90 的数字。

---

## ④ 备选方案与取舍

| 方案 | 内容 | 成本 **[推断]** | 收益 | 风险 |
|---|---|---|---|---|
| **O1 重构即最小通用化（推荐）** | ③.5 的 1–3 条；零行为改变 | 1–2 周，零 GPU | 为 O2 铺路；接口按通用形状落地 | 低；门 = B0/B1 逐字节 + B2 逐决策 |
| **O2 本体轴一次** | 同臂换夹爪或 ν 交换，预注册 keep / relearn | 约 1 周 + ~10 h GPU | 分类叙事变成可证伪的结果 | 夹爪不改变能力边界则无信息（F13 的提醒）；ν2 不能是削弱版（用户约束） |
| **O3 第二任务族：厨房抽屉 + Effects + 任务层** | 新场景、新手写 primitive、新评测 | 3–6 周 + 多条链 | 叙事最大（失败有代价、Effects 必需） | (a) 又是手写技能；(b) 反应式规则可能再拿走收益（"拉不动 → 换把手位置"）；(c) 场景与相机变 → 工具条目全不迁移，只剩本体项可测；(d) 旧阶段 HAB 的 Fetch 抽屉 RL（`F/docs/mshab-all-skills-validation.md`，开抽屉 5/6）是 SAPIEN 另一套栈，接进来等于本体 + 仿真器 + 执行器三轴同时变，不可归因；(e) libero_90 的 17 个抽屉任务全不在客厅（客厅 27 个文件名无 drawer / cabinet / microwave / fridge）**[事实-已核]** |
| **O4 ASPIRE 作 harness，我们的核心作 API** | `aspire-architecture-notes.md` 的 8 个接入点 | 中 | 作 B3 基线 | LLM 在环 → δ = 0 的可复现性消失；真值守卫只能程序性（生成代码可访问 sim）；归因困难 |

取舍：O1 → O2 → 视 O2 与合并实验结果再决定 O3；O4 只作基线，不作主线。

---

## ⑤ 验证方案与 kill criterion

**V1 预注册换部件迁移（配 O2）**。换前写下每条目 keep / relearn 及预测漂移；换后同 160 布局 k = 1。判据：keep 集 |Δp| 中位 ≤ 0.05 且 relearn 集 ≥ 0.15。**Kill**：两集漂移不可区分（Mann-Whitney p > 0.1）或 ≥ 30% 条目预测错 → "按戳分类"退为工程惯例，论文不作主张。成本 1 周 + ~10 h GPU。

**V2 最能改变想法的实验：B3 = ASPIRE 式 code-as-policy 在我们的 336 个状态上，按状态口径**。LLM 写程序，API = SAM3 / Molmo / 我们的 primitive（或把我们的布局导出为 ASPIRE 的 init states），debug 用 scene 1 约 20 个父布局，其余 held-out，同一个 oracle；两种协议都报：允许仿真 reward 作标签（ASPIRE 协议）与不允许（我们的 D1）。成本：接入 2–3 天 + 数 M token + 10–15 h 共享 GPU **[推断]**。判读：B3 ≥ B2 − 0.03 且时间不多 → 我们的核心在此任务族无定量价值，主张退到 λ 时间权衡或换任务族，"通用架构"讨论变成"要不要做 ASPIRE 的 API 层"；B3 ≤ B2 − 0.10 且差距集中在身份错误 → "无标签在线纠正"成立且有对照；B3 只在用标签时追平 → 正是我们的差异点。它直接检验用户那句"code as policy 解决不了一切"**在我们自己的数据上**是否成立，而不是借 ASPIRE 的表。

**V3 零 GPU、链结束当天可做**：用 ASPIRE 本地 trace（`ASP/research/aspire-longhorizon/results/k3_grasp_audit.jsonl`、`k6_reach_audit.jsonl`、`episodes.jsonl`）的 gripper width / IK / mask score 构造我们的 physical evidence，看 `verify.verdict_from` 与 reward 的一致率。≥ 0.9 → "执行器无关的裁决签名"对 code-as-policy 执行器成立；< 0.7 → P1 的"与执行器种类无关的技能接口"对这类执行器是空的。成本 1 天。

先后：V3 → v1.2（含 O1）→ V1 → V2（可与合并实验并行）。

---

## ⑥ 最想问用户的两个问题

1. 如果 B3（ASPIRE 式 code-as-policy + 离线修复）在我们的 336 个状态上按状态口径做到 ≥ 0.9，你还把"能力感知"当主主张，还是改为"时间 / 提问代价下的决策"？这决定要不要做 V2，以及要不要在 v1.2 之后立刻做。
2. "像 ASPIRE 一样通用"你最在意哪一半：**能尝试任何任务**（需要 LLM 写流程，P2 要翻转）还是**学到的知识能跨任务 / 本体复用**（不需要 LLM，但需要换部件实验）？两条路线相反，不能同时做第一。

---

## ⑦ 需要其他角色回答的问题

- **S**：ASPIRE Table 6 里 0.00 的关节物体任务（drawer / microwave），在 CaP-X / VoLoAgent / Thea 里有数字吗？若所有 code-as-policy 系统在关节物体上都 ≈ 0，O3 对我们是"必要但没人做成"，成本估计要翻倍。
- **A**：你的"与执行器种类无关的技能接口"能否在不引入 Effects / 任务层的情况下定义？请给字段最小集，并指出哪一条是现有 `CallRecord` / `StageLog` 没有的。
- **E**：(ii)(iii) 的工作量里是否算进了"评测可复现性（δ = 0）"与"真值守卫（生成代码不能读 sim）"？ASPIRE 的守卫是程序性的。另：B0/B1 逐字节回归能否自动化为接口重构的门，需要排除哪些 wall-clock 字段？
