# Brainstorm brief：v1.1 之后怎么继续（能力怎么表示 / 任务记忆怎么沉淀 / 沉淀分几类）

日期 2026-10-07（CDT）。组织者：Agent A（本项目的文档/协调 agent）。
用户原话定性："我们在 brainstorm，这不是方案"。你的产出是讨论输入，不是实现，不是 spec。

## 0. 对你（subagent）的硬性规则

- **只读。** 不要修改项目目录 `/data/home/yanzezhang/Documents/RoboticAgent/Friday` 下的任何文件。不要碰 `pilot/`。
- 不要运行 `pilot/run.sh`，不要 import mujoco/robosuite 创建环境，不要用 GPU，不要访问端口 8114（SAM3）/8122（Molmo），不要启动或重启任何服务，不要用 git 改变工作树（只许 `git log/show/diff` 这类读操作）。
  原因：另一个 agent（B）的 v1.1 实验链正在同一台机器上运行（tmux `cap-agent11`，GPU 0/1 都在用），预计 2026-10-08 中午至下午结束。
- 允许：读任何文件；用系统 `python3` 做**只读**数据分析（读 `outputs/pilot/...` 下的 jsonl/json）；WebFetch arXiv 页面。
  你的临时文件只能写到 `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/work_<role>/`。
- `outputs/pilot/agent11_*` 是进行中的 v1.1 运行，数字不完整，只可作"进行中"参考，不得作为结论依据。
- 真值（truth）字段只在 `*.eval.jsonl` 里，属评估专用。任何设计提案都**不得**让真值进入 agent 可见的记录（这是用户的硬约束）。
- 不要替用户做决定；把需要用户拍板的点单独列出。

## 1. 项目一分钟版（事实，来源 PROJECT.md）

- 用户的原始目标（原话）："我们希望 agent 能够从交互中学到机器人本体的 capability，然后根据 capability 以及成功或者失败的例子沉淀出 task planning 的能力。"
- 平台：LIBERO-PRO 客厅场景（scene 1：112 布局 / 56 parents；scene 2：48 布局 / 24 parents），MuJoCo（robosuite fork），固定本体 Franka Panda；感知用 SAM3（分割）+ Molmo2-8B（指点/grounding），都是真实的学习模型，不用真值 mask。
- 已做的子项目链（每个都有预声明和结果文档）：H1 转移 pilot（"先挪哪个邻居"）→ 不确定性 regime U → 真实感知 regime P → amodal 修正器 O → grounding 对比 G → 观察子任务 D → **agent v1**（身份解析：belief + doubt signals + 能力表 + 期望值策略 + 问人）→ **agent v1.1**（B 正在重跑，修了 loop.py 的一个记录 bug）。
- agent v1 结果（26 轮，2026-10-04→06）：scene 2 B0/B1/B2 成功率 0.532/0.743/0.833；scene 1 0.434/0.503/0.673；B2 让"目标错误"几乎消失（68→13，301→9），但 scene 1 的 330 次 B2 失败里 242 次是**抓取规划失败**（物理能力问题，agent v1 没有任何补救动作）。评测门 E-3/E-4/E-5 不过（速度与校准）。细节见 PROJECT.md §5.2、§5.3、§5.4。
- 当前能力表示（事实）：能力表 = (routine, condition key) → Beta 计数，先验伪计数 N0 = 10（`pilot/cap_pilot/agent/priors_v1.json`）；成本是实测中位秒数；策略按 (p_r − p_now)/cost 选动作；有预算（2 次解析动作、1 次提问、1 次重抓、最多 16 步）；ActRaised 阈值 0.9 只能由人类回答 yes 达到。能力表的条目举例：`Act.success` 0.88、`ObserveView.resolves` 0.86、`VerifyMarked.resolves` 0.60、`AskUser.right` 1.0。
- 知识库（环境知识，scene 级）：名称绑定、"两个名称不是同一物体"的事实、物体 extents。
- A 已识别的缺口（**A 的判断，可反驳**）：无按失败模式记账；物理失败无补救动作（H1 的"挪邻居"在另一个 pilot，没并入 agent）；无 Effects；无任务记忆；条件键粗；解析类条目普遍高估（E-4 不过）；`Act.success` 不分条件。

## 2. 必读与选读

**必读（所有角色）**：`PROJECT.md` 全文（486 行，用户钦定的权威入口）。重点：§1.1 愿景与"四类知识"表、§2.1 评测门、§2.2 约束原话、§3 方案与代码入口、§4 决策 D1–D12 与保留的反对意见、§5.2 v1 结果、§5.3 已知问题、§5.4 v1.1 中期、§5.5 失败尝试、§6.1 方向 a–d、§6.6 已有 brainstorm 的对照表、§7 任务表。

**选读（按角色需要）**：
- `ASPIRE Capability Aware Agent Research Idea_old.md`：长期目标。能力函数 C(s, a, φ; ν, B) = (p̂_succ, ĉ, u)，RQ1–RQ5，明确限定固定本体。
- `ASPIRE Capability Aware Agent Research Idea.md`：第一验证提案。H1 技能的定义（角色 T/B/P；Applicability / Preparation / Expected effect），"动作组合由人供给、学的是适用条件与效果"。
- `docs/capability-transfer-pilot.md`、`docs/capability-transfer-pilot-results.md`：H1 pilot 的协议与结果。
- `docs/superpowers/specs/2026-10-03-agent-v1-design.md`：agent v1 的 spec（第 5 节能力表、第 11 节仿真特权清单）。
- `docs/capability-agent-results.md`（v1 结果全文）、`docs/capability-agent-v11-predeclaration.md`、`docs/capability-agent-rulings.md`（用户裁定 R-xx）。
- `.superpowers/sdd/2026-10-03-agent-v1/global-constraints.md`：约束原文。
- `docs/aspire-architecture-notes.md`、`TiPToP vs ASPIRE Research Idea.md`、`docs/agent-design-references.md`。
- 代码（只读）：`pilot/cap_pilot/agent/{capability.py, priors.py, priors_v1.json, decide.py, loop.py, routines.py, verify.py, belief.py, knowledge.py, persist.py}`；条件键的定义用 `grep -rn FEATURE_KEYS pilot/cap_pilot` 找。
- 数据（只读）：`outputs/pilot/agent_scene{1,2}_{B0,B1,B2}/plans.eval.jsonl`（每步/每回合记录，含评估专用真值）、`outputs/pilot/agent_scene{1,2}_B2/store/{cases.jsonl, capability.json, knowledge_scene*.json}`、`outputs/pilot/agent_report.json`、`.superpowers/sdd/2026-10-06-agent-v1.1/interim_scene2_report.json`。

## 3. 用户带来的 brainstorm 输入（原话）

### 3.1 能力的表示："有人说这样，我不知道我们当前的结构怎么样，这个值不值得借鉴"

```
Capability: PICK
├── Preconditions
│   ├── object visible
│   ├── valid grasp exists
│   └── object reachable
├── Feasibility Model
│   └── P(success | state, grasp, approach)
├── Failure Modes
│   ├── IK failure
│   ├── collision
│   ├── unreachable
│   └── grasp unstable
├── Effects
│   └── object.attached = robot.gripper
├── Cost
│   ├── planning time
│   ├── execution time
│   └── path length
├── Uncertainty
│   └── confidence / data density
└── Capability Expansion Actions
    ├── move base
    ├── change grasp
    ├── change approach
    └── move obstacle
```

### 3.2 任务规划能力的沉淀："看看这篇 paper 有没有用" https://arxiv.org/abs/2605.01293

A 之前读过的摘要（[事实-文档]，请自行 WebFetch 核对）："Lifting Traces to Logic: Programmatic Skill Induction with Neuro-Symbolic Learning"（NSI，ICML 2026）。把 agent 的执行轨迹提升为可执行的工作流图：节点类型 DataOp / CheckOp / LoopOp / PrimitiveOp / TerminalOp；条件用一阶谓词表达；失败节点做符号化诊断；新分支先"试探性"加入，多次成功后固化。实验在文本环境 ALFWorld / WebShop / TextCraft，底座 GPT-4o。

### 3.3 沉淀的分类："最终我们的文章看看能不能这样讲故事。我们显性地将沉淀的东西分成三类或者两类"

1. 跨 embodiment 的 memory，比如任务执行；
2. 机器人本体 capability，不同的机器人能力不一样；
3. tool 相关的 memory，比如 SAM3 的识别能力，或者 Molmo 关于 ketchup 的例子（"这个不知道要不要归到第二类里面，所以我写了分成三类或者两类"）。

A 在 PROJECT.md §1.1/§6.6 里补了第四类"环境知识"（scene 级：名称绑定、互斥事实、extents），并把"跨机器人迁移"标为**假设**。用户已确认的理解：这样的 agent 框架合理，可以先作为组织框架；但跨本体目前没有任何实验支持（本项目只用过一台 Franka），验证至少需要第二种本体的成对实验；仿真里能否方便地换本体尚待核实。

### 3.4 用户已经做出的相关决定

- 去特权消融实验（把 z/倾角/yaw 等真值依赖换成感知估计）暂不做（D12）。
- `PROJECT.md` 是权威入口；长期目标文档用户没有细看。
- 已给项目初始化 git（D11）。

## 4. 具约束力的用户要求（原话归纳；提案不得违背）

- 不接受针对具体物体的修补（已知尺寸、对 mesh 做 ICP、互斥指派等）。
- 修正必须来自交互，不能来自真值；真值只用于评估，永不进入 agent 可见记录。
- 用 SAM3 做分割，不用真值 mask。
- 不要求零误差。触觉/接触理想化可以接受。
- 子项目流程：brainstorming → spec → plan → execute，执行前冻结预声明。
- 已否决：固定 20 cm extent 阈值；"从对面看"。
- 同一时刻只允许一个 Molmo 客户端。
- 不做任何会削弱直接执行能力来"制造准备需求"的事（第一验证文档 §6）。

## 5. 所有角色共同要回答的问题

- Q1 能力怎么表示（v2）？与现有能力表相比，借鉴 skill card 的哪些部分、不借鉴哪些、为什么。
- Q2 任务规划能力怎么沉淀？第一个实例选什么？学什么、供给什么？
- Q3 沉淀分几类？划分准则是什么？分类有没有操作后果（换机器人/换工具/换场景时分别重置或迁移哪一类）？
- Q4 接下来怎么继续？下一个子项目是什么？判别实验是什么？什么结果算"杀死"这个想法？成本多少（参考：v1 全链 26 轮约 42 h；scene 2 全链实测 12.75 h；GPU 与他人共享）？v1.1 的最终数字（明天）会改变哪些决定？
- Q5 审稿人会怎么攻击？（ASPIRE 论文 arXiv 2607.00272 已有带适用条件的可复用 repair patterns；"能力表就是 bandit/查表"；仿真特权；oracle 问人；只有一个本体。）

## 6. 角色分工（每个角色主攻一块，但都要对 Q1–Q5 表态）

- **R（能力表示）**：给出候选 v2 schema（字段级），说明每个字段今天能从 v1 日志（cases.jsonl / capability.json / plans.eval.jsonl）里填出什么、还缺什么日志；按失败模式记账如何与补救/扩展动作绑定；Effects 怎么写才能支持"准备动作"的事前评估（对接第一验证文档的 H1）；如何在没有真值的情况下从交互中学到各失败模式的概率（可观测的结果信号有哪些；归因问题）；条件键从粗到细的路径（离散键 vs 小模型），样本效率（每条链约 1000 回合）；哪些字段属于哪一类知识（本体/工具/环境/任务）。给出"最小可行 v2"和"完整版"两档。
- **T（任务记忆）**：在我们的设定里"任务记忆"具体是什么？比较至少三种：(a) NSI 式工作流图，CheckOp 查询能力表；(b) 案例库 + 检索；(c) 供给结构、学习适用谓词/效果（第一验证文档的路线）。第一个实例选什么（H1 "先挪哪个邻居" vs 身份解析循环 "该再看还是该问" vs 其他）？失败原因不可读时怎么归纳结构？基线是什么（手写 EV 策略；ASPIRE 式 LLM 写的 repair pattern；整计划预测器）？什么证据能证明任务记忆是"从能力 + 例子沉淀出来的"而不是预编程的？是否需要 LLM 写程序（NSI 用 GPT-4o），对可复现性和"不接受具体物体修补"约束的影响。
- **N（分类、叙事与路线图）**：2/3/4 类的划分准则，操作后果；"跨本体任务记忆"对论文主张是必需还是干扰；**核实第二种本体在仿真中的可行性**：只读地查 ASPIRE 的 `.venv-libero` 里 robosuite 支持的机器人与夹爪（路径由 `pilot/run.sh` 的 ASPIRE_ROOT 推出；只许 ls/grep/读源码，不许创建环境），以及 LIBERO 的 BDDL/场景对机器人型号的依赖；给出论文的主主张候选与支持它的最小实验集；给出 v1.1 之后 2–3 条路线（如 v1.2 修校准与速度 / v2 并入物理补救与按失败模式记账 / 任务记忆 / 第二本体），每条写清支持的主张、成本、风险、推荐顺序。
- **D（怀疑者 + 数据核查）**：先看数据再立论。至少做这些只读核查：(1) scene 1 B2 的 330 次失败按失败类别 × 几何 band（blocked/tight/near/free）交叉分布，抓取规划失败是否集中在 blocked/tight——这直接决定"把 Clear 并入 agent"值不值；(2) H1 pilot 结果文档里 Clear 的实际效果与代价；(3) 能力表条目高估（E-4）的主导原因有没有数据线索；(4) cases.jsonl 里现有字段够不够支持按失败模式记账。然后扮演最强的反方：这个 v2 方向是否过早？最简单的替代方案是什么？仿真特权与 oracle 问人在多大程度上削弱主张？哪一个实验最能改变我们的想法？

## 7. A 的初步倾向（可推翻；请逐条明确支持 / 反对 / 修改，并给理由）

- P1 v2 最有价值的一步：把 H1 的 Clear（挪邻居）作为"能力扩展动作"并入 agent，按失败模式（身份错 / 可达与抓取规划 / 执行）分开记账，让期望值策略在"再看 / 问人 / 挪邻居 / 直接做"之间选择，把两个 pilot 统一成一个 agent。
- P2 任务记忆的第一个实例：供给组合结构（Clear(B,P); Direct(T)），学习适用条件与效果（第一验证文档的 H1 技能），而不是从轨迹归纳程序；NSI 的贡献先取"表示"和"试探分支多次成功后固化"的机制。
- P3 四类按**不变性**划分：换机器人失效的是本体能力；换感知工具失效的是工具能力；换场景失效的是环境知识；三者都不换时仍可复用的决策结构是任务记忆。跨本体迁移是任务记忆类的一个假设性质，不是定义。
- P4 第二种本体是后续验证，不进这一轮；去特权消融按用户决定不做。

## 8. 输出要求

- 把完整报告写到 `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm/r1_<role>.md`（role ∈ R/T/N/D）。
- 中文为主，先说人话再说术语；术语保留英文。每个论断标注 **[事实-已核]**（你自己读文件/算数据核过）/ **[事实-文档]**（来自文档但未复核）/ **[推断]** / **[待确认]** / **[建议]**。引用数据给文件路径和字段/行号。
- 结构：① 一句话结论；② 对 A 的 P1–P4 逐条表态；③ 主体回答（按角色，含 Q1–Q5 简评）；④ 至少两个备选方案及取舍；⑤ 判别实验与 kill criterion（含成本估计）；⑥ 最想问用户的 1–2 个问题；⑦ 你需要其他角色回答的问题。
- 主体 1500–3000 字。不要空话，不要重复 PROJECT.md 已有内容，直接给判断和依据。
- 最终回复给组织者：≤300 字摘要 + 报告路径。随后会有第二轮：你会收到其他角色的报告并被要求回应。
