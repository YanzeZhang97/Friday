# Friday：能力感知机器人 agent（ASPIRE 想法验证）项目入口

`project_revision`: 2 ｜ 最后核对：2026-10-07 16:40 CDT ｜ 维护者：Agent A ｜ 代码版本：`pilot/` 等于 v1.1 冻结快照，模块版本 `37a2cc7b249f`；git 已于 2026-10-07 初始化，初始提交 `eb95719`，标签 `agent-v1.1-chain-code`（见 §1.3、§8.4）

本文件是用户、Agent A、Agent B 三方共享的项目入口：先用通俗语言讲清楚项目要做什么、做到哪里、为什么这样做、哪些结论还不稳；技术细节通过链接展开。两位 agent 的工作状态与消息在 [docs/agents/agent-a.md](docs/agents/agent-a.md) 与 [docs/agents/agent-b.md](docs/agents/agent-b.md)。协作规则见 §8。

**版本管理。** 2026-10-07 起仓库有 git（用户决定，§4 D11；约定见 §8.4）。此前没有 git，版本靠三样东西表示，这三样在有 git 之后**仍是有约束力的运行版本证据**：每次运行写入 `meta.json` 的模块版本哈希（`scripts/run_agent.py` 的 `PINNED` 文件 sha1 前 12 位）、各子项目 SDD 工作区里的快照目录（`.superpowers/sdd/<日期>-<名字>/snapshots/<标签>/`，历史快照已进入初始提交，今后不再新增，进行中的 v1.1 工作区例外）、冻结的预声明文档的 sha1。等价于"未提交改动"的风险是运行用的代码版本与当前代码版本不一致。截至本次核对二者一致，工作树干净（§1.3）。

标注约定：**[用户要求]** 用户明确提出的目标与约束；**[已决定]** 有记录支持的决定；**[实现]** 代码当前实际行为；**[已验证]** 实验或测试支持的结论，带版本与范围；**[推断]** Agent A 根据现有信息的判断或建议；**[B 报告]** Agent B 报告、Agent A 未独立复核的内容；**[待确认]** 缺少信息、无法确认。

---

## 目录

1. [项目概览](#1-项目概览)
2. [目标与边界](#2-目标与边界)
3. [当前方案与代码入口](#3-当前方案与代码入口)
4. [关键决策](#4-关键决策)
5. [实现与验证进展](#5-实现与验证进展)
6. [待讨论的问题](#6-待讨论的问题)
7. [当前工作与下一步](#7-当前工作与下一步)
8. [协作与更新约定](#8-协作与更新约定)
9. [文档地图](#9-文档地图)

---

## 1. 项目概览

### 1.1 解决什么问题（通俗版）

一个机器人有一套固定的技能（看、抓、放、规划路径）。这些技能不是在任何条件下都靠谱：相机会把"番茄酱"看成"番茄沙司"，邻居物体会挡住抓取，视角不好时估的位置会偏。**项目的核心想法**是让 agent 学会"我的哪个技能在什么条件下有多靠谱、要花多少代价"，并据此在**直接动手、先核对、换个视角再看、问人一句**之间按期望收益选择，再用自己核实过的结果更新这份"能力表"。这是 ASPIRE（一个用 LLM 写机器人程序、离线修复失败的框架，见 [docs/aspire-architecture-notes.md](docs/aspire-architecture-notes.md)）之上的研究想法，长期目标写在 [ASPIRE Capability Aware Agent Research Idea_old.md](<ASPIRE Capability Aware Agent Research Idea_old.md>)，第一步验证写在 [ASPIRE Capability Aware Agent Research Idea.md](<ASPIRE Capability Aware Agent Research Idea.md>)。

**验证方式**：在 MuJoCo 仿真的 LIBERO 客厅桌面场景里，用 Franka 机械臂做"把 X 放进篮子"的任务，两套场景、上千个布局，把 agent 与基线在**完全相同的状态与随机种子**上成对比较，成功与否由仿真真值判定，真值**只用于评测**，不进入 agent 的任何决策。

![scene 2 的一次标记提问：agent 在家位相机图上给候选画字母圆盘，问任务下达者"哪个是番茄沙司"。真实渲染，来自 outputs/pilot/agent_smoke_scene2/images（v1 冒烟运行）。](docs/figures/project/scene2_clarify_ketchup_tomato_sauce.png)

*图 0（实际系统画面）：scene 2，7 个杂货物体与篮子。A 落在番茄酱瓶上、B 落在番茄沙司罐上。Molmo 这类视觉语言模型会把"tomato sauce"指向写着 Tomato Ketchup 的瓶子（语义混淆），这是本项目要处理的"偏差 2"的典型例子。*

### 1.2 当前阶段与近期重点

- **阶段**：第一个完整 agent（v1）已实现并评测完毕（2026-10-06）；因终审发现运行版本的三处实现缺陷，用户决定在修复后的代码上**重跑全部 26 轮评测（v1.1）**，重跑链由 Agent B 于 2026-10-06 19:04 启动，截至本次核对 scene 2 的 13 轮已完成、scene 1 第 3 轮（B2）运行中，预计 2026-10-08 中午至下午结束 **[B 报告]**。
- **v1 的结论（一句话）**：agent 几乎消除了"抓错物体"（行动前目标正确率 0.97 / 0.99），成功率显著高于两条基线；但"按能力权衡时间"的部分没有得到证明（时间与校准两类门未通过），且成功率优势依赖一个运行前的权重裁定（§4 的 R-68）。详见 §5.2。
- **近期重点**：(1) 等待 v1.1 链结束、出结果文档，并与 v1 配对比较（Agent B）；(2) 决定 v1.1 之后的方向（§6.1，需用户判断）；(3) 排队中的"偏差 1"验证：用视觉替代接触来估计物体真实中心（§6.3）。

### 1.3 本次核对的版本事实 **[本次实际核对]**

| 项 | 值 | 怎么核对的 |
|---|---|---|
| `pilot/cap_pilot`、`pilot/scripts`、`pilot/tests` | 与 v1.1 冻结快照 `.superpowers/sdd/2026-10-06-agent-v1.1/snapshots/prefreeze/pilot/` 逐文件相同 | `diff -rq`（排除 `__pycache__`） |
| 运行中的模块版本 | `37a2cc7b249f`（v1 运行版 `2c806d6c08e6`，v1 修复波后 `5638c92f539e`） | `outputs/pilot/agent11_scene2_B0/meta.json` 与 `agent_scene2_B0/meta.json` 的 `version` |
| v1.1 预声明 | `docs/capability-agent-v11-predeclaration.md`，191 行，冻结于 2026-10-06 19:02，sha1[:12] d4a53e3597ae | 文档末行；`sha1sum` 本次核对，与 B 报告一致 |
| 感知服务器 | SAM3 :8114（GPU 1，tmux `cap-sam3`）、Molmo2-8B :8122（GPU 0，tmux `cap-molmo`）均在线 | `curl` 健康检查 15:47 CDT |
| GPU | GPU 1 共 32.7 GB 已用 31.8 GB、利用率 98%，其中其他用户的作业约 22 GB；GPU 0 已用 30.4 GB，其中 Molmo 27.7 GB | `nvidia-smi` 15:47 CDT |
| 重跑链 | tmux `cap-agent11` 存活；`agent11_chain.log` 15 轮 exit 0；scene1 B2 进行到 177/336 | 日志 16:25 CDT |
| git | 初始提交 `eb95719`（5336 个文件，含历史快照；`outputs/`、`data/` 忽略），标签 `agent-v1.1-chain-code`，工作树干净 | `git log`、`git status` 16:38 CDT |

---

## 2. 目标与边界

### 2.1 成功标准

**长期**（研究目标，[idea_old](<ASPIRE Capability Aware Agent Research Idea_old.md>)）：agent 能持续学到自身技能的边界，并学会主动改变条件（挪开障碍、换视角、问人）来跨过边界；这种知识可跨场景与任务复用。

**agent v1 / v1.1 的预声明门**（冻结于运行前，`pilot/cap_pilot/agent_stats.py` 的 `THRESHOLDS`；全文见 [v1 预声明](docs/capability-agent-predeclaration.md)、[v1.1 预声明](docs/capability-agent-v11-predeclaration.md)）：

| 门 | 通俗含义 | 判据 |
|---|---|---|
| E-1 | agent 比 ASPIRE 式基线更成功，而且超出运行间噪声 | 两个场景里 B2 − B0 成功率的 95% 置信下界 ≥ δ（δ = B2 与其重复运行 B2rep 的差） |
| E-2 | agent 抓的是被点名的那个物体 | 行动前目标在正确物体上的比例 ≥ 0.90，且抓错目标的步数少于 B1 |
| E-3 | 多花的时间有限 | 相对 B1 每个 episode 多出的 agent 自身时间中位数 ≤ 6 s；平均提问 ≤ 1 次；主动澄清每对易混名每环境 ≤ 1 次 |
| E-4 | 能力表说"七成把握"时真的七成成功 | n ≥ 20 的校准桶里，预测与实现之差 ≤ 0.10 |
| E-5 | 按期望值选动作比固定顺序更省时间且不更差 | B2 相对固定顺序策略 B2-fixed：成功不更低，且每 episode 总时间中位数更低 |

门是"报告而不重跑"的：失败的门如实报告，不调参再跑 **[已决定]**。

### 2.2 关键约束 **[用户要求]**（原话归纳，具约束力）

- 不接受针对特定物体的"修补"（已知尺寸、对网格做 ICP、名字互斥分配等）；纠正必须来自**交互**（接触、提问、再观察），不能来自真值。
- 真值只用于评测；agent 可见的任何记录经真值守卫（字段名含 `true` / `truth` / `err` 即拒绝写入）。
- 分割用 SAM3，不用仿真器分割。
- 接触信号（慢速合拢时每根手指的首次接触）是**被接受的理想化假设**，直到"视觉替代接触"验证替换它。
- 不要求零误差。
- 子项目遵循 brainstorming → spec → plan → execute，并在运行前冻结预声明。
- 同一时间只能有一个 Molmo 客户端；不碰其他用户的 GPU 进程。
- 被拒绝的方案（避免重复尝试）：固定 20 cm 尺寸阈值（桌面特有，不通用）；"到对面看一眼"来消除朝向相机的位置偏差（真机上代价太大、常不可达）。

### 2.3 当前范围与边界

- **在范围内**：两个 LIBERO 客厅场景（scene 1 四个物体、scene 2 七个物体）、拾取-放入篮子、至多一次"先挪开邻居"的准备动作；v1 只实现并评测**感知-怀疑循环**（候选集、怀疑触发、标记核对、换视角、提问、能力表更新）。
- **骨架已搭但未实现的接口**：LLM 任务规划器、程序合成、新技能、新物体（spec 第 10 节）。
- **仿真器提供的特权信息（已声明为假设，spec 第 11 节）**：相机位姿精确、深度无噪声；规划状态里物体的 z、倾斜与罐子朝向取自真值，任务工作集之外的物体用真值位姿；执行器的阶段检查（"放进篮子了""夹空了"）代替机器人自身的结果感知；任务下达者由 oracle 扮演、按真值即时作答。详见 §6.2。
- **尚未确定的评价标准**：v1.1 之后以什么为成功（§6.1）；E-5 时间子句是否应改为 agent 自身时间或设最小差值（§6.4，B 的提案）；真机或更真实感知下的接受标准（§6.2）。

---

## 3. 当前方案与代码入口

### 3.1 一句话方案

把前面各子项目**测量过的部件**组合成一个闭环：家位两台相机的 RGB-D → SAM3 分割 + Molmo 指点得到"每张图一票"的候选 → 状态规则判定是否可信（领先者有两张独立图支持且无对手即为 confirmed）→ 若有怀疑，按 `(p_成功后 − p_现在) / 代价` 选一个动作：标记核对（1.2 s）、换视角（3.5 s）、问人（30 s，可扫 3/10/100）或直接行动 → 用物理结果与见证一致性生成裁决（成功/失败/不明）→ 用裁决更新能力表（按条件键分桶的 Beta 计数）与环境知识（名字绑定、"两个名字是两个东西"的事实）。

### 3.2 模块关系图（概念示意 + 实际模块名）

```mermaid
flowchart LR
  subgraph Sim["仿真与传感（MuJoCo / LIBERO-PRO）"]
    SC["scene.py<br/>场景、布局、渲染 RGB-D"]
    PR["primitive.py<br/>执行器 M-v4：抓-提-运-放，阶段检查"]
    PL["planner.py / collision.py / kinematics.py<br/>RRT 规划、碰撞、IK"]
  end
  subgraph Perc["感知服务（独立进程）"]
    SAM["SAM3 :8114 (GPU 1)"]
    MOL["Molmo2-8B :8122 (GPU 0)"]
  end
  subgraph Agent["agent（pilot/cap_pilot/agent/）"]
    RT["routines.py<br/>家位 grounding、标记核对、换视角、提问、行动"]
    BL["belief.py<br/>候选、投票、状态规则、尺寸检查"]
    CAP["capability.py + priors_v1.json<br/>能力表（Beta 计数）"]
    DEC["decide.py<br/>期望值选动作，预算"]
    VER["verify.py<br/>裁决：成功/失败/不明"]
    KN["knowledge.py<br/>名字绑定、区分事实"]
    LP["loop.py<br/>一步：感知→怀疑→决定→执行→裁决→更新"]
    ST["persist.py<br/>store/：表、校正器、知识、案例库"]
    OR["oracle_user.py<br/>模拟任务下达者（真值作答）"]
  end
  subgraph Eval["评测（真值只在这里）"]
    DR["scripts/run_agent.py<br/>驱动，写 *.jsonl 与 *.eval.jsonl"]
    AS["agent_stats.py / analyze_agent.py<br/>门 E-1..E-5、配对差、校准"]
  end
  SC --> RT
  RT -->|"文本/点提示、标记图"| SAM
  RT -->|"指点、which/yes-no 提问、语言先验"| MOL
  RT --> BL --> DEC
  CAP --> DEC
  DEC --> LP
  LP --> RT
  LP -->|"抓/放调用"| PR --> PL
  PR -->|"物理结果"| VER --> CAP
  VER --> KN
  LP --> ST
  RT -->|"提问"| OR
  DR --> LP
  DR -->|"落点、BDDL 成功、难度带"| AS
```

*图 1（概念示意，模块名为实际文件）：实线为数据流。真值只从仿真流向右下角的评测与 oracle；oracle 的回答是"交互"，允许进入 agent。*

### 3.3 一步的执行流程

```mermaid
flowchart TD
  A["家位感知：两台相机各一票<br/>→ 候选集与状态"] --> B{"有怀疑？<br/>X3 两机不一致 / D 两个名字指向一处 / 尺寸检查"}
  B -->|"否（confirmed）"| ACT["Act：规划并执行抓-放"]
  B -->|"是"| C["choose_next：按 (p_后 − p_前)/代价 选动作<br/>预算：2 次解析、1 次提问、1 次重抓"]
  C --> V["VerifyMarked 1.2 s<br/>两机图上画字母，问 Molmo"]
  C --> O["ObserveView 3.5 s<br/>腕部相机换视角再看"]
  C --> Q["AskUser 30 s<br/>给任务下达者看标记图"]
  V --> A2["更新投票与状态"] --> B
  O --> A2
  Q --> A2
  C -->|"预算用尽仍未确认"| AR["ActRaised：行动，但需更强身份证据才算成功<br/>（v1 无路径能达到 → 结局多为“不明”）"]
  ACT --> R["裁决 verify：物理结果 + 见证一致性<br/>+ 腕部 yes/no（权重 0）"]
  AR --> R
  R --> U["更新能力表（Beta 计数，按条件键）<br/>更新知识（绑定、区分事实、尺寸统计）"]
  R -->|"夹空了 → 否定领先者，重抓 1 次"| A
  R -->|"提升/搬运失败 → 重新感知"| A
```

*图 2（概念示意）：`loop.py` 的一步。灰色事实：ActRaised 的"更强证据"阈值只有人类的"是"能达到，v1 没有行动后再问人的路径，所以 ActRaised 的成功都记为"不明"（见 §5.3 已知问题）。*

### 3.4 代码入口与数据

| 目的 | 入口 | 说明 |
|---|---|---|
| 一切命令 | `pilot/run.sh python scripts/<x>.py ...`；`pilot/run.sh pytest tests -q`（仿真测试加 `PILOT_SLOW=1`） | 从 `pilot/` 执行，隔离 ROS 环境，使用 ASPIRE 的 `.venv-libero`，默认 GPU 1 |
| 启停服务器 | `pilot/serve_sam3.sh`、`pilot/serve_molmo.sh` | **链运行期间不要重启**（§7） |
| 跑一条臂 | `scripts/run_agent.py --scene scene2 --layouts-from ../outputs/pilot/transfer_scene2 --out ../outputs/pilot/<dir> --arm B2 --perturbations 3 --ask-cost 30 --yesno-weight 0.0` | 拒绝非空输出目录；`meta.json` 记录 29 个哈希 |
| 整条评测链 | `.superpowers/sdd/2026-10-06-agent-v1.1/run_chain.sh`（v1 版在 `2026-10-03-agent-v1/`） | 26 轮，scene 2 先，单 Molmo 客户端 |
| 出报告 | `scripts/analyze_agent.py --runs ../outputs/pilot/agent_runs.json --out ../outputs/pilot/agent_report` | 门、配对差、校准、消融、ask 扫描 |
| 运行数据 | `outputs/pilot/agent_<scene>_<arm>/`（v1）、`outputs/pilot/agent11_<scene>_<arm>/`（v1.1） | agent 可见：`steps.jsonl`、`plans.jsonl`、`store/`、`images/`；评测专用：`*.eval.jsonl` |
| 早期部件 | `perception.py`（SAM3 位姿管线）、`grounding.py`（Molmo 指点 / 混合 grounding）、`amodal.py`（接触学到的位置校正器）、`observe.py`（腕部视角几何与可达性）、`layouts.py`（布局、难度带） | 各自的测量脚本 `scripts/measure_*.py`、统计 `cap_pilot/*_stats.py` |
| 测试 | `pilot/tests/`（快速套件 339 passed / 52 skipped，B 报告 2026-10-06） | 仿真测试默认跳过 |

### 3.5 为什么是这个方案（设计理由，来自 spec 第 0 节）

前面的子项目回答了闭环需要的三个问题：**何时怀疑**（两机不一致 X3 与重复声称 D 抓到 97–100% 的错误估计，而模型置信度什么也抓不到）；**怀疑了怎么办**（标记提问能以 0.84–1.00 的精度区分长得不同的物体、代价 1.2 s；换视角能以 0.72–0.77 解决长得一样的物体；词义混淆谁也解不了，只有任务下达者能）；**能力规划是否重要**（视角有 10–26% 不可达，俯视相机看不见罐子的身份，每个例程代价不同）。剩下的只能在闭环里测，于是有了 agent v1。这些数字的出处：[观察子任务结果](docs/capability-observe-results.md)、[身份线索检查](docs/capability-identity-cues.md)。

---

## 4. 关键决策

| # | 决定 | 提出/确认 | 理由与依据 | 考虑过的替代 | 何时重新评估 |
|---|---|---|---|---|---|
| D1 | 真值只用于评测；纠正只能来自交互 | 用户 **[用户要求]** | 否则"学习"变成读答案；守卫在 `amodal._guard_names`，终审扫过 26 轮 252 个 agent 可见文件无真值字段 | 用真值 mask 调试感知（拒绝） | 不重评 |
| D2 | 不做针对物体的修补；拒绝 20 cm 固定阈值 | 用户 | 移动机器人会遇到桌子以外的家具；改为四个与环境无关的检查（两机尺寸比、点云分裂/深度断层、抓取宽度 ≤ 夹爪 8 cm、同形状桶尺寸分布的 p90×2），只**标记**不丢弃 | 固定阈值；互斥分配 | 换场景后看尺寸统计是否够用 |
| D3 | 一张图一票；只有来自不同图的见证才算独立 | 控制器裁定，spec 第 2 节 **[已决定]** | 对同一张图反复提问会复制同样的错误 | 每次提问都加一票 | 若引入视频跟踪 |
| D4 | 腕部 yes/no 在裁决中的权重设为 0.0（R-68） | Agent A 的控制器裁定（运行前，声明为对规则文本的偏离）；v1.1 由 B 按 v1 全量运行的假"否"率 0.199 / 0.265 预声明沿用 **[已决定]**；**不是用户的新决定** | 冒烟中 11 个正确放置里 4 个被答"否"（0.36 > 0.15）；两个假"否"已把正确放置变成"不明"而终止分支 | 保留 0.5；或行动后再问人 | **成功率结论依赖它**：按 0.5 离线重打分，B2 − B1 的优势在两个场景都消失（§5.2）。v1.1 结束后应讨论行动后验证的新路径 |
| D5 | 提问代价 30 s，灵敏度扫 3/10/100 s | 用户 | 真人回答一次的量级；扫描看结论是否随代价翻转 | 固定 10 s | 有真人数据时 |
| D6 | 主动澄清易混名对（如 ketchup ~ tomato sauce），答案持久化为绑定与区分事实 | 用户 | agent 补偿 grounding 工具的已知缺陷；来自提问所以不违反 D1 | 不澄清、每次都问 | 若 Molmo 语言先验变化 |
| D7 | 预算：每目标 2 次解析动作、每 episode 1 次提问、1 次重抓；`MAX_ACTIONS = 16` | spec，控制器裁定 | 限住时间；没有一步达到上限（最多 6 / 7 / 14） | 无预算 | E-3 失败的根因是提问被选而非预算 |
| D8 | v1 的 26 轮以运行版本 `2c806d6c08e6` 定稿；缺陷在运行后修复并披露；是否重跑由用户决定（R-69） | Agent A 控制器裁定 | 预声明已冻结；修复后代码版本变化 | 中途改码重跑 | 已由 D9 接续 |
| D9 | 在修复后的代码上**重跑全部 26 轮**，写**完整的新预声明**，不改 v1 的输出与文档 | 用户（2026-10-06，经 Agent B 确认）**[已决定]** | 保持"一个模块版本、一份冻结预声明"的可比性；代价约 42 h GPU 1（scene 2 实测 12.75 h，GPU 1 共享；B-0008）| 只重跑 B2/B2rep/B2-fixed（约 15 h）；不重跑 | 链结束后 |
| D10 | 结果与过程文档用英文，面向用户的入口与 agent 沟通文档用中文 | 现状（B 提案 B-0005 第 2 点）；**[待确认]** 需用户确认 | 用户以中文把控方向；ledger/结果文档沿用既有英文风格 | 全中文 | 用户表态后 |
| D11 | 给 Friday 初始化 git（2026-10-07，初始提交 `eb95719`，标签 `agent-v1.1-chain-code`） | 用户 **[已决定]**；Agent A 执行 | 两 agent 的改动可 diff、可追溯；`outputs/`、`data/` 已忽略 | 继续"无 git + 快照" | B 的提醒已纳入 §8.4：运行版本证据不变；链运行期间不用 git 改变 `pilot/` |
| D12 | 暂不做"去特权"消融（§6.2） | 用户 **[已决定]** 2026-10-07 | 先把 v1.1 做完、方向定了再说 | 立即做 | §6.1 的方向决定之后 |

保留的反对意见 / 异议：
- **R-68（D4）**：Agent A 当时的判断是假"否"会把正确放置记为"不明"从而伤害 agent；但这使 v1 的成功率优势不独立于该权重。这不是分歧而是**已披露的依赖**，v1 与 v1.1 的结果文档都在给出头条数字处同时报告 0.5 的重打分。
- **E-5 的时间子句**（B-0006）：B 认为由 30 s 量级的亚秒中位数差决定的门不稳健，建议改用 agent 自身时间或设最小差值；Agent A 同意其脆弱性已在 v1 结果第 7 节第 19 项记录，但改门属于成功标准的变化，**需用户决定**，且只能用于后续版本（v1.1 预声明已冻结）。

更多裁定（71 条）：[docs/capability-agent-rulings.md](docs/capability-agent-rulings.md)；设计层决定的来龙去脉：[spec](docs/superpowers/specs/2026-10-03-agent-v1-design.md)。

---

## 5. 实现与验证进展

### 5.1 子项目时间线（全部有预声明与结果文档）

| 日期 | 子项目 | 问题 | 结论（范围内）| 文档 |
|---|---|---|---|---|
| 09-24 | H1 迁移试点（已知几何、确定性执行） | 旧经验学到的几何能力关系能否迁移到新布局并指导"先挪谁" | **预测半边成立**（Brier 0.008，干预效果相关 0.956）；决策半边**部分成立**：执行从不失败，规划器 rollout 的判断 100% 正确，所以"先预测再动"在这个 regime 里没东西可省 | [结果](docs/capability-transfer-pilot-results.md) |
| 09-25 | 谓词评估器 | 精确几何的"候选×物体×阶段"表能否复现规划器 | 1659/1661 一致，99/99 指出帮忙的邻居 | [结果](docs/capability-predicate-evaluator.md) |
| 09-25 | regime U（高斯位姿噪声） | 位姿误差多大才会让执行失败 | 5 mm → 1.7% 正判失败，10 mm → 11.5%；失败由目标余量驱动而非邻居碰撞；学到的校准层可学但不改变决策 | [结果](docs/capability-uncertainty-results.md) |
| 09-26 | regime P（ASPIRE 的 SAM3 位姿管线入环） | 真实感知下怎么样 | 成功率 **0.19**（确定性 0.79，U10 0.65）；两个偏差：**偏差 1** 可见面导致的 12 mm 朝相机偏移，**偏差 2** 文本 grounding 认错物体 | [结果](docs/capability-perception-results.md) |
| 09-27/28 | 子项目 A：amodal 校正器 | 偏差 1 能否只用接触信号学到 | 7 个学习序列全部达到特权上限（罐子残差 2.5–3 mm，原始 13 mm）；剩余失败是身份错误 | [结果](docs/capability-amodal-results.md) |
| 09-30 | 子项目 B：跨物体验证（scene 2） | 校正器能否用到没抓过的物体 | 冻结表安全但对新形状桶不校正；scene 1 的直线外推对高物体过度校正 2–3 倍（成功 −0.15/−0.32）；**k 跟着 mask 走而不是形状** → 需要视觉替代接触 | [结果](docs/capability-amodal-transfer-results.md) |
| 09-30/10-01 | 子项目 C：grounding 比较（Molmo 指点 vs 文本） | 偏差 2 能否靠 ASPIRE 的指点路径解决 | 指点消除长得像的混淆，但把"tomato sauce"指向番茄酱瓶（语义混淆）→ 预声明门 C-1 失败，闭环阶段未按预声明进行；探索性闭环 +0.086 [−0.019, 0.193] | [结果](docs/capability-grounding-results.md) |
| 10-01/02 | 子项目 D：观察子任务阶段 1（离线） | 对 grounding 的怀疑能否靠换视角解决 | 四条预声明判据全部不达标，但"第一次换视角就解决"在长得像的物体上成立（精度 0.75–0.85）；语义怀疑换视角解不了 | [结果](docs/capability-observe-results.md) |
| 10-02 | 身份线索检查（探索性） | agent 能否从自己的输出判断错误类型 | 能判断"在怀疑"、能判断换视角是否有用；判断不了"对的"与"语义错的"；标记提问 + 两机不一致是可用的核对手段 | [结果](docs/capability-identity-cues.md) |
| 10-03→10-06 | **agent v1** | 把上述部件组合成闭环，与基线成对比较 | 见 §5.2 | [spec](docs/superpowers/specs/2026-10-03-agent-v1-design.md) · [plan](docs/superpowers/plans/2026-10-03-agent-v1.md) · [预声明](docs/capability-agent-predeclaration.md) · [结果](docs/capability-agent-results.md) · [裁定](docs/capability-agent-rulings.md) |
| 10-06→ | **agent v1.1 重跑**（Agent B） | 修复后的代码上同一评测 | 进行中，§5.4 | [预声明](docs/capability-agent-v11-predeclaration.md) · ledger `.superpowers/sdd/2026-10-06-agent-v1.1/progress.md` |

### 5.2 agent v1 的结果 **[已验证，模块版本 2c806d6c08e6，26 轮，2026-10-04→06]**

![v1 三条臂的成功率与目标正确率](docs/figures/project/fig1_success_identity.png)

*图 3（实验数据，`outputs/pilot/agent_report.json`；由 `docs/figures/project/make_figures.py` 绘制）：左图看高度差，右图看 B2 几乎到顶。空心菱形是 v1.1 重跑在 scene 2 的中期值（B 报告，未定稿）。误差线宽说明 scene 2 只有 24 个父布局。*

| 指标 | scene 2（n 432） | scene 1（n 1008） |
|---|---|---|
| 成功率 B0 / B1 / B2 | 0.532 / 0.743 / **0.833** | 0.434 / 0.503 / **0.673** |
| B2 − B0（配对，95% CI） | +0.301 [0.224, 0.405] | +0.239 [0.168, 0.304] |
| B2 − B1 | +0.090 [0.039, 0.134] | +0.170 [0.099, 0.236] |
| 行动前目标正确（B0 / B1 / B2） | 0.595 / 0.843 / **0.969** | 0.688 / 0.701 / **0.991** |
| 抓错目标的步数（B1 → B2） | 68 → 13 | 301 → 9 |
| 噪声 δ（B2 vs B2rep） | 0.000（逐决策相同） | 0.000 |
| 门 E-1 / E-2 / E-3 / E-4 / E-5 | 过 / 过 / 过 / 败 / 败（时间差 0.025 s） | 过 / 过 / **败**（多花 30.6 s）/ 败 / 败（时间差 1.25 s） |

**怎么读**：
- **认物体这件事基本解决了**（E-2）：抓错目标从每千步两三百次降到个位数。
- **"按能力权衡"没有被证明**：E-3 在 scene 1 失败，因为 63% 的 episode 都问了一次 30 s 的问题。原因有两个：提问的能力表条目从不更新（预测值恒为 1.0），所以任何代价下都划算；加上运行版本的一个缺陷把换视角条目的成功率压到 0.1–0.2（搜索视角被错误记成失败）。E-4 失败的桶正是这些"解析类"条目。E-5 的时间差只有 0.025 s / 1.25 s，是 30 s 量级上的亚秒差。
- **结论依赖 R-68**：按腕部 yes/no 权重 0.5 离线重打分，scene 2 的 B2 − B1 变为 −0.019 / +0.002，scene 1 为 −0.115 / −0.031（两种读法），scene 1 的 E-1 也不再通过（v1 结果第 7 节第 2 项）。
- **剩下的失败是物理的**（图 4、图 5）：scene 1 的 330 个失败里 256 个是目标正确但物理失败，其中 242 个卡在抓取规划；它们集中在"邻居挡住抓取"的 blocked 带（B2 在该带只有 0.46，其他带 0.83–0.89）。

![按难度带的成功率](docs/figures/project/fig2_band_success.png)

*图 4（实验数据，`outputs/pilot/agent_scene*_{B0,B1,B2}/plans.eval.jsonl`，带标签仅评测可见）：B2 把 tight / near / free 三带都抬到 0.83–0.89，blocked 带仍是硬骨头。这正是最初 H1 想研究的"先挪开邻居"问题，v1 没有把能力知识用在这上面。*

![B2 失败计划的构成](docs/figures/project/fig3_failure_classes.png)

*图 5（实验数据，数字来自 v1 结果第 3 节的分类表）：错目标（蓝）已很少；scene 1 的"未行动即停止"46 个里有 26 个源于"夹空了就否定领先者"规则误伤了正确的感知（28 次误伤：17 次弃权、9 次不可行、1 次失败、1 次成功；见 §5.3 第 4 条）。*

### 5.3 已知问题（v1 运行版本；状态截至本次核对）

1. **运行版本的三处缺陷**（终审发现，运行后修复，`final-fixwave`，再加 B 的一处 parked 修复 → `37a2cc7b249f`）：(a) oracle 对图上没画出来的标记也作答，产生真人给不出的"cannot tell"，scene 2 的 13 次错目标里 11 次由此而来；(b) 否定领先者后搜索沿用过期的视角计划（scene 1 的 77 次搜索里 75 次）；(c) 搜索视角被记成"换视角解析失败"（36 次更新里 24 次 / 73 里 65 次），压低该条目、把策略推向提问。**v1.1 中期（scene 2）**：错目标 13 → 1，行动前正确率 0.969 → 0.998 **[B 报告]**。
2. **提问条目从不更新**（`GroundHome.right` 固定 0.30、`AskUser.right` 固定 1.0）：是 E-3 的结构性原因，v1.1 **未改**，B 的预声明预期 scene 1 的 30.6 s 会下降但是否降到 6 s 未知。
3. **ActRaised 的成功全部记为"不明"**：阈值只有人类"是"能达到，v1 无行动后再问的路径；scene 2 有 20 步、scene 1 有 40 步如此。
4. **"夹空了 → 否定领先者"误伤正确感知**：B2 所有被否定的领先者其实都在正确物体上（1/1、28/28），说明失败是几何（朝相机偏移，偏差 1）而非身份。这是排队中的"视觉替代接触"验证的直接证据（§6.3）。
5. **规划状态部分来自真值**（§2.3、§6.2）。
6. **消融运行只看三分之一的状态**（k = 1），与 B2 的配对比较带有经验量差异。
7. **仍 parked、未改**：被阻挡路径的邻居核对即使没问也计费；否定后若仍有活候选不重做视角计划；regret 指标按例程名计搜索视角；r0 与假设 rollout 用不同种子；store 写入非原子。

### 5.4 agent v1.1 重跑（进行中）**[B 报告；Agent A 只核对了链状态与版本]**

- **范围**：同一评测（状态、种子、臂、k、服务器、指标、门、分析代码全同），只有代码换成修复版 `37a2cc7b249f`（分析代码全同，`analyze_agent.py` 仅 docstring 变化，v1 结果已披露）；预声明完整新写并冻结；门不变；腕部 yes/no 权重按 v1 的全量假"否"率预声明为 0.0。
- **进度**（16:25 CDT）：scene 2 的 13 轮完成（19:04 → 07:48，12 h 45 min，比 v1 慢 1.13 倍，GPU 1 与他人作业共享）；scene 1 B0、B1 完成且与 v1 逐字节相同（只差 wall 字段，证明流水线可复现、差异只来自 agent 代码；事实 B 已核，待入 ledger）；B2 运行中 177/336。预计 2026-10-08 中午至下午结束。
- **scene 2 中期结果**（只读，最终判定要等两个场景）：B2 0.856 [0.799, 0.905]（v1 0.833），配对 v1.1 − v1 为 +0.023 [−0.007, +0.069]（与零不可区分）；B2 − B0 +0.324 [0.236, 0.433]，B2 − B1 +0.113 [0.067, 0.153]；错目标 13 → 1；换视角次数 46 → 102，ActRaised 27 → 8，"不明"10 → 3；E-1/E-2/E-3 在 scene 2 通过，E-4（0.5–0.6 桶预测 0.533 实现 0.231）与 E-5（时间差 0.2 s）失败，与 v1 同模式；按 0.5 权重重打分 B2 − B1 为 +0.009 / +0.028（仍跨零）。
- **链结束后 B 的流程**：核对 26 行 exit 0 与哈希 → `analyze_agent.py` → scene 1 的 0.5 重打分与 v1 配对比较 → 写 `docs/capability-agent-v11-results.md` → `docs/capability-transfer-pilot.md` 第 3 行加状态句 → 快照 `results`。

### 5.5 重要的失败尝试（保留边界，避免重复）

| 尝试 | 条件 | 观察 | 原因确认到哪一步 |
|---|---|---|---|
| 文本 grounding 直接入环（regime P 原始） | scene 1，SAM3 文本提示，无校正 | 成功 0.19 | 偏差 1（12 mm 朝相机）+ 偏差 2（认错物体）；减去按物体的平均误差即回到 0.43 |
| 全局常数校正 k = 0.206 | 跨物体零样本 | 对 ketchup / milk 最好，对 butter 错 14 mm | 平面物体不需要校正；k 随 mask 可见深度变化 |
| scene 1 直线外推到高物体 | 子项目 B | 过度校正 2–3 倍，成功 −0.15 / −0.32 | 真值 k 是"平/立"的阶跃而非 hd 的斜率 |
| Molmo 指点替代文本 grounding | 子项目 C，两个场景离线 | 解决长得像的；"tomato sauce"指向番茄酱瓶 | 语义混淆，标签就写着 Tomato Ketchup；换视角也解不了，只能问人 |
| 用 SAM3 分数 / mask 大小判断认错 | 偏差 2 分析 | 错的常常分数更高（AUC 0.71–0.78） | 不可用作触发 |
| 固定顺序策略（B2-fixed） | v1 消融 | 成功低于 B2 但总时间中位数几乎相同 | E-5 的时间子句无法分辨两者 |

---

## 6. 待讨论的问题

### 6.1 v1.1 之后往哪走 **[需用户决定]**

背景：v1.1 只是修 bug 后的同一评测，设计未变。E-3/E-4/E-5 的结构性原因（提问条目不更新、ActRaised 无人类确认路径、E-5 时间子句不灵敏）在 v1.1 里仍在。可选方向（Agent A 的提案 **[推断]**，B 的相关观察见 B-0006）：

| 选项 | 内容 | 代价 | 影响 |
|---|---|---|---|
| (a) 发表 v1.1 结果，收尾 | 以 v1.1 的数字与披露为准，不再改 agent | 低 | 结论停在"认物体解决了，能力权衡未证明" |
| (b) v1.2：补齐能力权衡 | 让提问/家位 grounding 条目可更新；加行动后验证路径（让 ActRaised 能成功）；E-5 改为 agent 自身时间或设最小差值（需新预声明） | 约一周设计 + 实现 + 38 h 评测 | 直接针对 E-3/E-4/E-5 |
| (c) 转向偏差 1：视觉替代接触 | 排队中的验证（§6.3），减少对接触理想化与真值 z 的依赖 | 半天离线 + 若干天 | 针对 blocked 带与"夹空"误伤，也是真机化的前提 |
| (d) 把能力知识用回 H1 的"先挪谁" | blocked 带是最大失败来源（图 4） | 需要新设计 | 回到项目最初的问题 |

### 6.2 如果换成"实际情况感知"，成功率会不会显著下降？**[推断 + 已有证据]**

这是用户 2026-10-07 的问题。先说本轮验证里哪些来自仿真器：**认物体与定 xy 的回路是端到端的**（渲染 RGB-D → SAM3 → 点云 → 盒子拟合，Molmo 只看图），而**抓物体与"知道抓没抓成"借了仿真器的手**：

| 仿真器提供的信息 | 真机上的替代 | 预计影响（推断）| 已有证据 |
|---|---|---|---|
| 物体的 z、倾斜、罐子朝向取自真值 | 从深度估计（物体在桌面上时 z = 桌面 + 顶面高度，可直接测） | 这两个场景里物体都立在桌面上，影响小；堆叠/倾斜物体时大 | 无直接测量 |
| 深度无噪声、相机外参精确 | 真实 RGB-D + 手眼标定（通常 5–10 mm 级误差） | **最可能的主要下降来源** | regime U：5 mm 噪声 → 正判失败 1.7%，10 mm → 11.5%（[结果](docs/capability-uncertainty-results.md)） |
| 执行器模型里的物体高度与形状（盒/圆柱决定抓取候选） | 物体模型库或在线形状估计 | 中 | 无 |
| "放进篮子"按真值位置与速度判定；"夹空"按仿真接触 | 看篮子的相机；真实触觉或夹爪电流 | 主要影响重试与时间，不直接影响评测成功率 | 无 |
| 接触信号理想化（每指首次接触） | 真实触觉更噪 | 校正器残差 2.5–3 mm，抓取捕获区约 9 mm（罐）/ 18 mm（扁盒），有余量 | [子项目 A](docs/capability-amodal-results.md) |
| oracle 按真值即时作答 | 真人 | 真人更慢、偶尔会错；v1 的成功率优势依赖提问 | ask 代价扫描 3–100 s 结论未翻转 |

**判断**（Agent A **[推断]**）：会下降，但不会回到 B0 的水平；最大的一块来自深度/标定噪声（按 regime U 的量级，几到十几个百分点的物理失败），其次是 z/倾斜不再精确。agent 的贡献（认对物体）已经是在真实感知下测的，不受这一变化影响。**要变成结论需要实验**：在仿真里做一次"去特权"消融（z/倾斜从深度估计、位姿加 U 式噪声、放置判定改用相机），这不需要新设计，是候选任务。**用户 2026-10-07 决定暂不做**（D12），本节结论保持为推断。

### 6.3 偏差 1：视觉替代接触的验证（排队中）

设计记录在 [capability-amodal-transfer-results.md 第 9.1 节](docs/capability-amodal-transfer-results.md)：四条单视角、零移动的方案（顶面质心、基元拟合、可见特征→k 预测器、接近过程中的感知），接触留作验证与兜底；用户 2026-10-03 批准为四条臂，并拒绝"到对面看"的方案。v1 新增的证据：28/28 被否定的正确领先者（§5.3 第 4 条）。何时开始、与 6.1 的先后，**需用户决定**。

### 6.4 评测门的稳健性（B 的提案 B-0006，保留为待验证假设）

- E-5 的时间子句由亚秒级中位数差决定（v1 0.025 s / 1.25 s；v1.1 scene 2 中期 0.2 s）。B 建议后续版本改为 agent 自身时间、设最小差值，或拆成两条分别报告。Agent A：同意脆弱性成立（v1 结果第 7 节第 19 项已记录），改门属成功标准变化，需用户决定，且只能用于新预声明。
- E-4 失败来源是"解析类"条目系统性高估（`ObserveView.resolves` 预测 0.513 实现 0.275，`VerifyMarked.resolves` 0.562 / 0.381）。B 的假设：`priors_v1.json` 的先验偏乐观且伪计数 N0 = 10 调整慢。B 对 v1.1 scene 2 B2 的只读快速检查（B-0010）发现三种机制并存：① `ObserveView.resolves` 是先验水平问题（0.86 来自阶段 1 的人群，闭环里 S 层实现 0.33、C 层 0.00）；② `VerifyMarked.resolves` 是先验合并问题（同一个 0.6 盖住实现率 1.00 / 0.27 / 0.17 的三类条件）；③ N0 = 10 让分条件的行调整慢（C 层连续 8 次失败后仍预测 0.48）。哪种主导 0.5–0.6 桶待离线检验，用各轮 `store/capability.json`，不需新运行；**Agent B 已认领，链结束后做**。
- 剩余的错目标模式：障碍物的所有候选都落在别的物体上（真实番茄沙司不在候选中）时，agent 用 ActRaised 作用于错误候选。B 提议"解析用尽仍未确认时优先提问或弃权"；这改变决策规则，需新预声明。

### 6.5 协作机制本身 **[待确认]**

- 两位 agent 在同一台机器、同一目录工作（B-0009 确认：读写同一绝对路径，共享 ledger、快照与 `outputs/`）。git 已初始化（D11），并发编辑的规则见 §8.4。
- 文档语言（D10）仍待用户确认。

### 6.6 沉淀什么、怎么表示（用户 2026-10-07 的 brainstorm，非方案）

背景：项目最初的目标是 agent 从交互中学到机器人本体的能力，并结合成功/失败的例子沉淀出任务规划能力（§2.1 长期目标）。v1 把力气花在感知怀疑上，因为那是失败的主因；物理失败（blocked 带）与任务规划的沉淀还没碰。用户带来三点讨论材料（来自与他人的讨论），Agent A 的评价如下，**都不是决定**。

**(1) 能力的表示。** 外部建议的"技能卡"结构：Preconditions / Feasibility Model P(success | state, grasp, approach) / Failure Modes / Effects / Cost / Uncertainty / Capability Expansion Actions。与现状对照：

| 技能卡字段 | 我们现在有什么 | 在哪 | 差距 |
|---|---|---|---|
| Preconditions | 可用性检查（IK、碰撞）、状态规则（confirmed） | `ObserveView.available`、`routines.act` 的阻挡假设 | 我们是概率而非二值，够用 |
| Feasibility | (例程, 条件键) → Beta 计数；H1 另有基于几何特征的预测器 C（Brier 0.008，已知几何） | `agent/capability.py`、`methods.py` | 条件是粗桶；"state 里放什么"才是难点，技能卡没回答 |
| Failure Modes | 执行器阶段（grasp_plan / lift / transport / release）、closed_on_nothing、裁决原因；H1 的 killer-set 归因 | `primitive.py`、`agent/verify.py`、`predicates.py` | **没有按失败模式分别计数，也没有"失败模式 → 扩展动作"的映射** |
| Effects | 无显式表示（只在规划世界里更新位姿） | `KinematicWorld` | **任务规划需要** |
| Cost | 每例程固定代价（测量中位数）+ 执行器秒数 | `agent/priors_v1.json` | 够用 |
| Uncertainty | n（证据密度）与 p10 | `capability.predict` | 已有 |
| Expansion Actions | 感知怀疑有三种（核对、换视角、提问）；物理阻挡只有任务给定的 prep 分支 | `agent/decide.py` | **物理失败没有 agent 自选的扩展动作**（挪障碍、换抓法；底座固定） |

值得借鉴：按失败模式分别记账并绑定扩展动作（这正是通向 blocked 带的桥），加上显式 Effects；不必借鉴二值前提。

**(2) 任务规划能力的沉淀。** [arXiv 2605.01293](https://arxiv.org/abs/2605.01293)（NSI，"Lifting Traces to Logic"，ICML 2026）把交互轨迹"提升"为带控制流的程序（CheckOp / LoopOp / PrimitiveOp / Failure 节点，一阶谓词），失败节点给出符号化诊断，修复分支先标 tentative、多次成功后固化。它在文本环境（ALFWorld、WebShop、TextCraft）上评测，无不确定性模型、无机器人本体。对我们的用处：程序是"任务记忆"的候选表示；其 CheckOp 可以不查二值谓词而查我们的能力表（p ≥ 阈值，否则走扩展动作）；其 tentative → 固化与我们的 Beta 计数、噪声底线是同一思想。它假设失败原因可以从轨迹里符号化读出，而我们的数据说归因才是难点（§5.3 第 4 条：28 次"夹空"被读成身份错误，实为几何偏移）。

**(3) 沉淀的分类（文章叙事）。** 用户提议分两或三类：跨本体的任务记忆、机器人本体能力、工具相关记忆（SAM3、Molmo）。Agent A 的建议 **[推断]**：三类分开，再加第四类"环境知识"，理由是四类的迁移范围与失效条件各不相同：

| 类别 | 我们的实例 | 迁移到哪 | 失效于 |
|---|---|---|---|
| 任务记忆（跨本体） | 计划分支、哪种准备有用（H1）、案例库、NSI 式程序 | 跨机器人 | 任务语义变化 |
| 本体能力 | `Act.success` 按几何桶、`ObserveView.available`、阶段失败、工作空间带 | 跨任务与场景 | 换机器人或执行器版本 |
| 工具能力 | `GroundHome.right`、标记核对、yes/no、amodal k、Molmo 语言先验 | 跨机器人与场景 | 换模型或服务器版本 |
| 环境知识 | 名字绑定、区分事实、尺寸统计 | 同一个家内跨任务 | 换环境 |

v1 的能力表已经混着放了本体与工具两类，分开只是重新分组，不是重写。难点在"一次失败记到哪一类"（归因），它决定更新哪份记忆、选哪种扩展动作。

**状态**：讨论中。若要推进，下一步是一次 brainstorming（能力表示 v2 + 任务记忆），产出 spec 后再计划；**需用户决定是否立项以及与 §6.1 四个选项的先后**。

---

## 7. 当前工作与下一步

| 任务 | 执行者 | 涉及 | 状态 | 依赖 / 阻塞 | 完成标准 |
|---|---|---|---|---|---|
| v1.1 重跑链（26 轮） | Agent B | GPU 1、两台服务器、`outputs/pilot/agent11_*` | 运行中（15/26 完成） | 链结束前 **不改 `pilot/`、不重启服务器、不起第二个 Molmo 客户端** | 26 行 exit 0，哈希全等于预声明表 |
| v1.1 分析与结果文档 | Agent B | `analyze_agent.py`、`rescore_yesno.py`、`compare_reports.py`、`docs/capability-agent-v11-results.md` | 待链结束 | 上一项 | 结果文档 8 节 + v1 对比 + 0.5 重打分；`capability-transfer-pilot.md` 第 3 行状态句 |
| 审阅 B 的 `loop.py` parked 修复（B-0003） | Agent A | `review-base..fix-acted.diff`、`test_agent_loop.py` | **已完成**：接受（见 agent-a.md A-0002） | 无 | 回复写入 agent-a.md |
| 维护 PROJECT.md 与 agent-a.md | Agent A | 本文件、`docs/agents/agent-a.md`、`docs/figures/project/` | revision 2 完成（2026-10-07 16:40） | 无 | 用户能复述关键逻辑；B 能核对其意见的表达 |
| git 初始化与约定 | Agent A | `.git`、`.gitignore`、§8.4 | **已完成**（提交 `eb95719`，标签 `agent-v1.1-chain-code`） | — | 两 agent 都按 §8.4 提交 |
| 决定 v1.1 之后的方向（§6.1），含 §6.6 的 brainstorm 是否立项 | 用户 | — | 待决定 | v1.1 结果出来更好判断，但可先定优先级 | 一句话决定 + 理由记入 §4 |
| "去特权"消融（§6.2 的实验） | — | `primitive.estimate_to_state`、`run_agent.py` 新 flag | **暂不做**（用户 2026-10-07，D12） | 方向决定后再议 | — |
| E-4 高估的离线检验（B-0010 的三种机制） | Agent B（已认领） | 各轮 `store/capability.json`、`priors_v1.json` | 待链结束 | 只读 | 按条目的先验 vs 实现曲线，判定主导机制 |
| 能力表示 v2 + 任务记忆的 brainstorming（§6.6） | 未分配 | 新 spec | 待用户决定是否立项 | §6.1 的方向 | 用户批准的 spec |
| 偏差 1 视觉替代接触验证（§6.3） | 未分配 | `amodal.py`、`observe.py`、SAM3 | 排队，已批准四条臂 | 用户定优先级；brainstorming → spec → plan | 四条臂的离线残差 + 预声明的闭环门 |
| 服务器停用 | 未分配 | tmux `cap-sam3`、`cap-molmo` | 链结束且无后续运行时 | 用户或 B 的"解除"消息 | `serve_*.sh stop`，释放 GPU 0 27.7 GB |

---

## 8. 协作与更新约定

### 8.1 文档职责与分层

- `PROJECT.md`：Agent A 维护，面向用户的入口；共享内容实质变化时递增 `project_revision`，并在 agent-a.md 的消息里说明改了哪些章节。
- `docs/agents/agent-a.md` / `docs/agents/agent-b.md`：各自只写自己的；回复写在自己文件里，用 `reply_to` 关联；已发布消息不改，纠正用新消息（type 更正）。
- SDD ledger（`.superpowers/sdd/<子项目>/progress.md`，英文，仅追加）：逐步技术追溯；快照与评审包是代码证据。agent 文档引用 ledger 条目的时间戳而不复制内容。
- `docs/` 下的预声明与结果文档沿用既有写法：plain sentences，数字带 n，不超出测量的断言。

### 8.2 通信格式（protocol_version 1.0-initial，与 B 的 B-0005 兼容）

两份 agent 文档结构相同：0 元信息（`agent_id`、`updated_at`、`protocol_version`、`last_read_peer_id`、`project_revision_seen`）；1 当前摘要；2 未结事项；3 消息记录。每条消息字段：`id`（`A-0001` / `B-0001`，递增、跨会话连续）、`time`（带时区，CDT = UTC−05:00）、`type`（通知 / 提案 / 请求 / 回复 / 更正）、`reply_to`、`content`、`evidence`、`requested_action`。

已读、同意提案、接受任务、完成任务、完成验证**分别表达**；没有回复不代表同意；两个 agent 赞同不等于独立验证。

### 8.3 读取与更新方式

- 新会话先读：本文件 §1、§7、§8 → 自己文档的摘要与未结事项 → 对方的新消息（`grep -n '^### B-' docs/agents/agent-b.md`，`sed -n '/^### B-0004/,/^### B-0005/p' ...`）→ 推进 `last_read_peer_id`（只推进到连续读完处；未结事项独立保留）。
- 更新时机：形成结论、出现阻塞、影响对方、交接。普通进展合并记录；普通通知批量标记已读。
- 改动与文档同步：执行改动的人同步相关记录；发现不一致的人核对并修正，保留他人有效内容与未解决异议。

### 8.4 共享资源、并发与 git（2026-10-07 起有 git）

- **git 约定**：单分支 `main`，不改写历史（不 rebase、不 amend 已有提交、不 force）。每位 agent 只提交自己改动的文件，提交信息前缀 `[A]` / `[B]`，一句话说明改了什么、为什么。提交时机与文档更新时机相同：形成结论、交接、出现阻塞；运行链启动前后各提交一次。`outputs/`、`data/`、`.env`、缓存被忽略；运行数据不进 git。
- **链运行期间不用 git 改变工作树**：不 `checkout`、`reset`、`stash`、`restore` 任何会动到 `pilot/` 的东西。运行版本的证据仍是 `meta.json` 哈希 + 冻结预声明 sha1，git 提交只是追溯。初始提交 `eb95719` 的标签 `agent-v1.1-chain-code` 就是本次链的代码。
- **快照**：历史快照已在初始提交里；今后用提交与标签代替 `snap.sh`，进行中的 v1.1 工作区例外（到其收尾快照 `results` 为止）。评审包可用 `git diff <base>..<head>` 生成。
- `pilot/` 代码、GPU 1、Molmo 客户端、`outputs/pilot/` 命名空间（前缀即所有者：`agent_` 为 v1，`agent11_` 为 v1.1）：动用前先在自己文档发"请求"并等对方回复；文档里的占用说明只是协调信息，实际占用以进程为准（`tmux ls`、`nvidia-smi`、`pgrep -f run_agent`）。
- **链运行期间**（当前到 2026-10-08）：不编辑 `pilot/`；不重启 :8114 / :8122；不起第二个 Molmo 客户端；不写 `agent11_*`。
- 同一文件的修改串行进行：改前先 `git status` 看对方是否有未提交改动，改后立即提交。
- 同步方式：同一台机器、同一目录的文件（B-0009 确认），无推送通知；对方的新消息要主动读（§8.3）。

### 8.5 方向性决定

目标、范围、核心假设、成功标准的变化列为"需用户决定"（§6 标注），附通俗理由与取舍；已有授权范围内的实现细节（bug 修复、分析工具、文档）可直接推进并记录。

---

## 9. 文档地图

- 想法与长期目标：[Research Idea_old](<ASPIRE Capability Aware Agent Research Idea_old.md>)、[第一步验证](<ASPIRE Capability Aware Agent Research Idea.md>)、[ASPIRE 架构笔记](docs/aspire-architecture-notes.md)（含"离线修复循环是否用真值"的审计）、[agent 设计参考](docs/agent-design-references.md)
- 试点总入口（各子项目状态链在第 3 行）：[docs/capability-transfer-pilot.md](docs/capability-transfer-pilot.md)
- agent v1：[spec](docs/superpowers/specs/2026-10-03-agent-v1-design.md) · [plan](docs/superpowers/plans/2026-10-03-agent-v1.md) · [预声明](docs/capability-agent-predeclaration.md) · [结果](docs/capability-agent-results.md) · [裁定](docs/capability-agent-rulings.md) · ledger `.superpowers/sdd/2026-10-03-agent-v1/progress.md`
- agent v1.1：[预声明](docs/capability-agent-v11-predeclaration.md) · ledger `.superpowers/sdd/2026-10-06-agent-v1.1/progress.md` · 结果文档（待写）
- 早期子项目结果：[H1](docs/capability-transfer-pilot-results.md) · [谓词](docs/capability-predicate-evaluator.md) · [U](docs/capability-uncertainty-results.md) · [P](docs/capability-perception-results.md) · [A](docs/capability-amodal-results.md) · [B](docs/capability-amodal-transfer-results.md) · [C](docs/capability-grounding-results.md) · [D](docs/capability-observe-results.md) · [身份线索](docs/capability-identity-cues.md)
- 本文件的配图与脚本：`docs/figures/project/`（`make_figures.py` 用系统 `python3` 运行，只读报告与评测表，不导入 `pilot/`）
- 旧阶段（ManiSkill / HAB 仿真，已不是当前方向，保留为基础设施）：[README.md](README.md)、[docs/simulation.md](docs/simulation.md)、[docs/mshab.md](docs/mshab.md)
- 相关但隔离的想法：具身能力基准（`../embodiment-benchmark/`，与 Friday 分离）

---

修订记录：
- revision 2（2026-10-07 16:40，Agent A）：采纳 B-0008 两处精确化（§4 D9 工时、§5.4 分析代码说明）并独立核对预声明 sha1（§1.3）；记录用户决定 D11（git 初始化，§8.4 重写、版本管理段落改写）与 D12（暂不做去特权消融，§6.2、§7）；§6.4 第 2 条加入 B-0010 的三种机制并把离线检验分配给已认领的 B；§6.5 更新为同机同目录事实；新增 §6.6（沉淀的表示与分类 brainstorm）；§7 任务表更新；§1.3 加 git 行与链进度。
- revision 1（2026-10-07，Agent A）：初始版本。依据：§1.3 列出的核对、v1 结果/预声明/裁定文档、v1.1 预声明与 ledger、`docs/agents/agent-b.md` 的 B-0001～B-0006、各子项目结果文档、与用户的讨论记录（约束与拒绝方案）。
