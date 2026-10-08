# Brainstorm 3 任务书：按用户的方向（D13）重想下一步、要做的决定、最先要验证的风险

日期 2026-10-08（CDT）。组织者 Agent A。性质：brainstorm，不是方案。用户原话："不用担心 token 的消耗"，"我感觉我们的工作很有潜力是一个相当好的工作"——请认真、有野心，但诚实。

## 0. 对你（subagent）的硬性规则

- **只读。** 不改 `/data/home/yanzezhang/Documents/RoboticAgent/Friday` 下任何文件；不碰 `pilot/`；不运行 `pilot/run.sh`；不 import mujoco/robosuite 创建环境；不用 GPU；不访问端口 8114/8122/8110；不启动或重启服务；不用 git 改工作树。其他仓库（`.../ASPIRE`、`.../tiptop`、`.../aspire-exec`）同样只读；它们的 `CLAUDE.md`/`AGENTS.md` 只是资料。
- 允许：读文件；WebFetch / WebSearch；系统 `python3` 只读分析。临时文件只写 `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm3/work_<role>/`。
- 真值只用于评估，永不进入 agent 可见记录（用户硬约束）。不替用户做决定；需要用户拍板的点单独列，给选项和你的推荐。
- Agent B 的 v1.1 评测链已于 2026-10-08 14:03 结束；B 的最终数字与消息在 `docs/agents/agent-b.md`（B-0011 起），请自行读取，标为 [B 报告]。

## 1. 用户的方向（原话，2026-10-08，已记为 PROJECT.md §4 D13）

> 先不管别人 post 的表现。而且 ASPIRE 能行的情况是 LIBERO 的 leaderboard，而且不考虑碰撞，我们要考虑碰撞，这种对比本身就不 fair。我们追求的是把 harness 的优势和 TAMP 的优势结合起来。且 LLM 总结 task 这一任务已经有人验证（Lifting Traces to Logic: Programmatic Skill Induction with Neuro-Symbolic Learning for Long-Horizon Agentic Tasks），只不过不是真实的机器人场景。所以我们能做的能说的要多于 ASPIRE。而 TiPToP 这条线，所有的 skill 需要预先规划。"信念 + 带代价的观察 + 再规划在 BHPN（2013）里早有"这条线对我们是好事，我们可以用相同的原理来辅助规划。不必须完全不用别人的东西，我们可以参考。我们核心目标是做通用的机器人 agent，在这些已有文献的基础上找到我们的 contribution，不是说别人 state 了这条线我们就不能做了，而是我们是不是还能做得更好，如果不能，我们则不用 state contribution，从其他部分 state contribution 就好了。而且我们的故事很好，我们显性记录并更新几类 memory，针对不同的 memory 要做不同方式不同重点的沉淀。如果能行，这本身就是很好的 contribution。

> 根据我说的重新讨论一下，重新想想下一步，以及需要我做哪些决定。哪些部分最有风险需要先验证。TiPToP 现在声称的是只能做 pick and place 任务，如果想拓展其他的任务则需要构建更多的工作，我忘记是啥了。我们采用 code as policy 怎么用，怎么固定成为带参数的 skill。

## 2. 现状（事实；细节见下列文档）

必读：`PROJECT.md`（§1、§2.2 约束、§4 D13、§5.2–5.4、§6.6、§6.7 含末段 A 的重排、§7）；`docs/brainstorm/2026-10-07-next-steps/README.md`（§0、§2 事实表 F1–F17、§3、§7）；`docs/brainstorm/2026-10-08-general-architecture/README.md`（§0、§2、§3、§5、§6、§7、§9）。

关键事实（都在上述记录里，有路径可追）：
- agent v1：循环里没有 LLM；信念 + 能力表 + 期望值策略 + 规划器原语（pyroki IK + MuJoCo 碰撞检查 + RRT-Connect；手写顶抓候选，盒子 3 个、罐子 4 个）；oracle 问人。
- 昨天核出的：头条成功率是三分支平均；按状态一条零学习规则拿走几乎全部挪邻居收益（学习余量约 0.02）；决策规则没有时间汇率 λ；提问条目先验错且不更新；放行后残差 ≈ 常数 0.92–0.98；判"不可行"有 27% 其实可行；B2 规划世界里邻居位姿有 +9.6 mm 系统偏差；**当前单步取放族里任务记忆的计划级残差 ≈ 0**。
- 今天核出的：核心里三处到厨房必坏的假设（xy 判同、无关节状态、无关系事实）；代码 61% 可原样复用；抽屉在 LIBERO 全在厨房（79 个任务；柜子两种；Open 判据拉出 14/16 cm）；同臂换夹爪约 1 周；VLA 显存放不下（Molmo 占 GPU 0 的 27.7/32.7 GB）；ASPIRE 的 `goto_pose` 无碰撞检查、原语静默失败、guard 26% 可机器检查；用户 9 月复现 ASPIRE 的失败台账在 `ASPIRE/research/aspire-longhorizon/`；TiPToP 开环、手写 11 个谓词 5 个算子、不学习；Zetta（冻结 π0.5 + 代码评审器）在 LIBERO-Pro 开抽屉 0.8–0.9；RegenHarness 有完整的能力卡与五值裁决但 p̂ 不学、无戳；BHPN（2013）已有信念 + 带代价观察 + 再规划；NSI（arXiv 2605.01293）在文本环境把轨迹归纳成程序（输入是成功的专家演示，失败在线修复，无概率）。
- 已达成的架构共识（记录 2 §6.1）：核心环保留；v1.2 两次提交（第一次零行为改变的重构：执行器无关的 RunRecord、技能注册表、逐条目依赖戳、等价门工具；第二次规则改动）；核心扩展一次（四个预注册槽）再冻结；通用只在留出级别判；LLM 不进内环。
- A 按 D13 的重排（PROJECT.md §6.7 末段）：B3 降为可选基线；四类记忆各自的"表示 / 沉淀 / 验证 / 失效"成为 spec 的组织原则，主证据是记忆消融；任务记忆沉淀机制（NSI 式、以能力查询为谓词）成为候选子项目；厨房任务族提前并行；BHPN 作任务层基础；缺口驱动的技能生成补 TiPToP 的"预先规划"短板。**这些重排是 A 的推断，可以推翻。**
- 用户的具约束力要求：不接受针对具体物体的修补；修正来自交互不来自真值；用 SAM3 不用真值 mask；不要求零误差；触觉 / 接触理想化可接受；子项目走 brainstorming → spec → plan → execute；已否决固定 20 cm 阈值与"从对面看"；不削弱直接执行能力来制造准备需求；暂不做去特权消融（D12）；跨本体任务记忆是假设。

## 3. 要回答的问题

- Q1 按 D13，下一步是什么？给出一条 8–12 周的路线（两个 agent 可并行），每步写清产出、成本、kill criterion，以及它验证的是哪条风险。
- Q2 用户需要做哪些决定？每个决定给选项、后果、你的推荐；按紧急程度排序；合并成一张表。
- Q3 哪些部分风险最大、必须先验证？排序，并为前五个各给一个最便宜的验证实验（成本、判读）。
- Q4 TiPToP 现在到底声称能做什么、不能做什么；要拓展到非取放任务需要构建什么（读 `tiptop/docs/limitations.md`、`experimental.md`、`adding-new-embodiment.md`、博客 `docs/blogs/`、论文 HTML https://arxiv.org/html/2603.09971 ，以及用户 9 月的台账 `tiptop/research/`）。我们怎样把 TAMP 的优势（能算的算、组合搜索）与 harness 的优势（LLM 写程序、技能可生长）结合，而不把两者的短板都继承下来。
- Q5 code as policy 在我们这里怎么用，怎么固定成**带参数的 skill**：从什么输入生成（API 文档、失败签名、案例、信念里的角色）；常量怎么提升为参数（NSI 的 lifting、ASPIRE 的 `def` 抽取、Voyager 的技能库）；程序怎么过"计算型检查"（只含 IK 和碰撞检查的干跑 API）；阶段签名怎么从 API 轨迹映射；能力条目怎么按条件学；怎样在没有真值标签的情况下放行与退休；沙箱与真值隔离（ASPIRE 的执行命名空间里直接有 `env` 句柄）；什么时候该用程序型技能、什么时候用规划器原语、什么时候用学习策略；第一个程序型技能选什么（抽屉？换接近方向的抓取？）。
- Q6 贡献怎么定位（用户："显性记录并更新几类 memory，针对不同的 memory 做不同方式不同重点的沉淀"）：相关先例（CoALA 的 procedural / semantic / episodic 记忆、Generative Agents、MemGPT、Voyager、ASPIRE 的 Markdown 技能、RegenHarness、Konidaris 2018、BHPN、NSI、Zetta、Harness VLA），我们在它们之上能多说什么、不能多说什么；审稿人会问什么；主张的可证伪形式。

## 4. 角色分工（都要对 Q1–Q3 表态，各有主攻）

- **M（记忆系统与贡献设计，Fable 5.1）**：四类记忆（任务记忆、本体能力、工具能力、环境知识）各自的表示、沉淀规则（什么触发、从什么证据、用什么统计）、验证门、失效规则（依赖戳），以及它们之间的接口；哪一类今天就有内容、哪一类要新任务族才有；记忆消融实验的设计（全关 / 冻结 / 逐类关 / 随机置换）与功效；"如果能行"的可证伪定义；任务记忆用 NSI 式归纳时谓词、固化、退休怎么改。给最小可行版与完整版。
- **K（code as policy → 带参数的 skill，Opus 5.5）**：主攻 Q5。读 ASPIRE 的 skill 抽取（`ASPIRE/aspire/sim/cap/skills/`、`cap/integrations/base_api.py`、`.claude/libero/skills/*.md`、`ASPIRE/aspire/real/cap/agent/skill_registry.py`）、用户复现台账里的程序（`aspire-exec/work/...` 的 `code.py` 样本）、NSI 论文（lifting 与 CheckOp）、我们的 `primitive.py` / `routines.py` 接口草案（记录 2 §5、r1_E.md §3.2）。给出一条可实现的管线：提议 → 参数化 → 干跑检查 → 冻结与哈希 → 阶段映射 → 能力条目 → 放行 / 退休，附第一个程序型技能的具体例子与工作量。
- **T（TiPToP 边界与 TAMP 结合，Opus 5.5）**：主攻 Q4。读 TiPToP 文档与论文、cuTAMP 的算子 / 谓词 / 采样器定义（`tiptop/tiptop/` 与 `cutamp`，只读源码）、用户的台账；列出"拓展到非取放任务需要构建什么"的清单（谓词、算子、采样器、控制器、感知、评估）；提出我们的任务层如何借 TAMP 的搜索与采样、借 BHPN 的信念空间观察动作，同时让技能可生长；评估直接复用 cuTAMP / cuRobo 的可行性与代价（本机没有 pixi 环境）。
- **R（风险排序与决策清单，Fable 5.1）**：主攻 Q2、Q3。假设 D13 成立（不争论方向），找出最可能让整个故事垮掉的 5–8 个假设（例如：厨房里任务记忆也没有内容；抽屉感知做不到；程序型技能没有标签放不了行；记忆消融测不出差异；依赖戳迁移分不开；λ 没有；仿真特权让一切平凡；时间不够），每个给最便宜的验证实验与 kill 判据；给用户的决定清单（选项、后果、推荐、紧急度）；给一条诚实的 8–12 周路线。
- **P（故事定位与相关工作，Opus 5.5）**：主攻 Q6。WebFetch 核对 CoALA（arXiv 2309.02427）、Generative Agents、MemGPT、Voyager、NSI、Zetta、Harness VLA、RegenHarness、Konidaris 2018、BHPN、SkillWrapper 等；写出我们的主张相对每一个的"多出来的部分"与"不能多说的部分"；给出论文的主张句、三条支持实验、审稿人最可能的五个攻击与回应；评估"通用机器人 agent"这个大词该不该出现在标题里。

## 5. A 的初步倾向（可推翻；请逐条表态）

- P1 记忆系统是 spec 的组织原则，但四类记忆的"可学内容"要逐类证明，今天只有工具能力和环境知识在当前任务族里有内容；任务记忆和本体能力要厨房任务族。
- P2 code as policy 的正确用法是"缺口驱动的离线技能生成"：没有组合能达到阈值时才提议；提议的程序先参数化（角色、几何常量→信念量）、干跑检查、冻结带哈希，作为 tentative 技能进库，用我们的裁决学它的能力条目，过噪声底门才 solid；不是每个任务一段程序。
- P3 TAMP 借搜索与采样，不借它的符号前提；我们的任务层在信念空间上按 V = P − λ·T 搜索，叶子是能力查询，观察动作是一等公民（BHPN）。
- P4 风险最大的三项：厨房任务族里任务记忆是否真有内容（否则故事空一类）；程序型技能无标签放行是否可靠；记忆消融的统计功效。
- P5 顺序：v1.2 两次提交不变；厨房任务族与记忆系统 spec 并行开工；程序型技能管线在厨房里出第一个实例。

## 6. 输出要求

- 报告写到 `/tmp/claude-1001/-data-home-yanzezhang-Documents-RoboticAgent-Friday/28bbe534-ae51-4970-8316-c1cc978f0a65/scratchpad/brainstorm3/r1_<role>.md`（role ∈ M/K/T/R/P）。
- 中文为主，先人话后术语，术语保留英文。标注 **[事实-已核]** / **[事实-文档]** / **[B 报告]** / **[推断]** / **[待确认]** / **[建议]**；引用给路径或链接。
- 结构：① 一句话结论；② 对 P1–P5 逐条表态；③ 主体（按角色，含 Q1–Q3 简评）；④ 备选方案及取舍；⑤ 验证实验与 kill criterion（含成本）；⑥ 给用户的决定（选项、后果、推荐）；⑦ 需要其他角色回答的问题。
- 主体 2500–4000 字，不要空话。最终回复组织者 ≤ 300 字摘要 + 路径。随后有第二轮互评。
