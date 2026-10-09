# 角色 E 第一轮报告：代码与工程可行性

日期 2026-10-08（CDT）。全程只读：未改 Friday，未运行 `pilot/`，未用 GPU，未访问 8114/8122 端口。只读脚本放在 `work_E/`：`reuse_estimate.py` 按行人工分类后求和，并断言各类行数之和与文件实际行数一致；`ckpt_keys.py` 不导入 torch，只列出 HAB 权重里的参数名。下文行号指 `pilot/cap_pilot/` 当前版本（即 v1.1 冻结快照）。

## ① 一句话结论

不需要推倒重来，但也不是"只改边界"。约六成代码可以原样复用，约四分之一是取放专用。另有两处假设藏在"核心"里，到了厨房抽屉一定会出问题：一是物体只按平面 xy 判断是不是同一个，二是世界状态里只有带自由关节的刚体。工程上的建议分三步：
1. 在 v1.2 里先做一次**行为不变的接缝重构**，4–6 个工作日，用等价门验证行为没变。
2. 然后按"抽屉技能（3–4 周）→ LIBERO 内的 VLA 执行器（1.5–2 周）→ CaP 执行器（约 2 周）"逐步扩展。
3. 旧阶段的 HAB RL 技能不适合当"第二种执行器"，因为它同时换了仿真器、本体和环境。

## ② 对 P1–P4 的表态

**P1：部分同意。** 保留清单在概念上对，代码上也大体能落地 [事实-已核]：
- 下列部分与执行器无关：
  - `capability.py`、`planner.py` 两个文件整体，以及 `persist.py` 的版本戳与真值字段名守卫；
  - `belief.py` 的投票与状态规则（70–147）；
  - `verify.py` 不看决策理由的证据-裁决结构（1–58）；
  - `loop.py` 把 agent 记录与评测记录分两路写（338–357）。
- 按行粗分 [推断，`work_E/reuse_estimate.py`]：16 个模块共 3062 行，通用 61%，需在接缝处修改 12%，任务或执行器专用 27%；只看 `agent/` 是 67% / 18% / 15%。

但"核心都通用、只改边界"不成立，有三处在核心里：
- **身份只按平面判断。** `AGREE_M = 0.03` 的注释写的就是 "two planar centres"（`observe.py:12`）。它用在三个地方：候选去重（`belief.py:89–90`），重复声称 D（`belief.py:170`），oracle 和评测共用的 `landing`（`grounding.py:63–72`、`oracle_user.py:19–20`）。上、中、下三层抽屉的把手 xy 相同，会被并成一个物体 [事实-已核]。
- **世界里只有自由关节刚体。** `Scene` 只认带 `{name}_joint0` 的物体（`scene.py:144–162, 212–213`）。碰撞世界用的私有 `MjData` 是新建的（`collision.py:39`），`_pose_world` 只写机械臂、手指和自由关节物体（119–136）。结果是抽屉在规划世界里永远停在 `qpos0`，实际开着也会被当成关着 [事实-已核]。
- **信念里没有关系事实层，决策层也不是通用期望值。**
  - 信念里没有 open(d)、in(x, d)、holding(x) 这类带来源的事实。抽屉关上后里面的东西看不见，只能靠自己动作的 Effects 记账。
  - 决策层：`Act` 根本不打分（`decide.py:81–82`），只有身份解析用的单步 (p_r − p0)/cost（91、97、101），没有时间汇率 λ [事实-已核]。

所以要改的是"边界 + 世界模型两处 + 决策层"。

**P2：同意**，补三条工程约束 [建议]：
- CaP 执行器的程序要冻结，程序哈希就是执行器版本，评测期间不重新生成。ASPIRE 的 held-out 评测也是回放冻结代码。
- 程序自报的"成功"只算一类证据，它的可靠度要学，不能直接当裁决。
- 沙箱只暴露 agent 可见的 API。ASPIRE 的执行命名空间里拿得到 `env` 句柄（见 `docs/aspire-architecture-notes.md` 的 Gaps 一节）。

另外，如果用 LLM 做目标 grounding，仿真里 BDDL 的 `(:goal)` 正好可以当评估它的参照答案。

**P3：方向同意，判据要改得可检验。** 第一次进厨房时，"只换技能库与依赖戳就能工作"不会成立（原因见 P1 的三处）。可检验的说法是：**核心扩展一次之后，再加任务族、执行器或环境时，核心模块的哈希不变。** 我们已有 `PINNED` 哈希机制（`scripts/run_agent.py:34–37, 82, 106`），可以直接拿来当判据。另外，执行器轴必须在同一仿真、同一本体里做（LIBERO 内的 VLA），否则会和本体、环境的变化混在一起。

**P4：同意这个顺序，做法要细化。** v1.2 分两次提交：
1. 先做行为不变的接缝重构：技能注册表、能力条目 v2、后置条件注册表。用等价门证明 B0/B1/B2-frozen 在小样本上的决策逐条相同。
2. 再上 v1.2 的行为改动。

理由：v1.2 本来要做的几件事——把 Act.success 拆成"检查 + 残差"、加依赖戳、反应式 Clear、补日志——正好落在同一批代码行上（`routines.act` 387–436、`loop.py` 270–332、`capability.py` 56–81）。现在不按通用形状写，以后还得再改一遍 [建议]。

降低重构成本的写法：注册表里的默认条目先包住现有的 `R.*` 函数。这样测试里 73 处 `monkeypatch.setattr(R, …)`（其中 15 处打在 `R.act` 上）都不用改 [事实-已核]。

## ③ 主体

### 3.1 逐文件看：哪些通用，哪些绑死（行号级）

| 模块（行数） | 可原样复用 | 绑死在任务或执行器上的地方 | 改法 |
|---|---|---|---|
| `agent/capability.py`（91） | 全部：例程 + 条件键 → Beta 计数、取最具体的先验、版本锁 | 代价是先验常数（39–40）；版本只记在整表一级（29–31） | 条目加执行器、检查结论、依赖戳、代价分量、删失计数 |
| `agent/persist.py`（101） | 版本戳、真值字段名守卫、按环境分文件 | 存哪些文件是写死的，其中校正器是取放专用（36–37） | 按技能注册存储 |
| `agent/belief.py`（228） | 候选、一张图一票、状态规则（70–147） | 夹爪开口 0.08 m（12、224）；客厅的尺寸阈值（18）；`clearance_bin` 借用 `layouts.band_of`（177–193）；按 xy 判同（90、170） | 改为 3D 判同；加关系事实和可动部件状态 |
| `agent/verify.py`（77） | 证据、裁决、`identity_weight`（1–58） | 后置条件只有 placed / identity（59–77）；证据权重写死（6） | 后置条件注册表；权重按证据类别学 |
| `agent/knowledge.py`（89） | 名字绑定、"两个名字是两个东西"的事实 | 绑定靠形状桶（72–89）；初值取自客厅（9） | 绑定特征做成可插拔 |
| `agent/decide.py`（119） | Budget / Action 数据结构 | 动作是固定菜单（74–108）；Act 不打分（81–82）；没有 λ | 对技能和短计划算 success − λ·time |
| `agent/loop.py`（359） | 一步的骨架；agent / eval 两路记录（338–357） | 按例程名字符串分派（220–331）；`DESTS`（22）；Act 的条件键（303）；"夹空就否定领先者"（321–328） | 用注册表分派；失败处理交给技能自己的阶段签名 |
| `agent/routines.py`（458） | 感知类例程对刚体通用（93–347） | `Context` 什么都装（26–35）；`plan_state` 的 z 和倾斜取自真值（350–367）；`act`（387–436）、`learn_from_contact`（439–448）、`physical_evidence`（451–458）是取放专用 | 把 `act` 包成 PickPlaceSkill |
| `primitive.py`（586） | 阶段日志的写法、rollout 的思路、执行辅助函数（355–390） | 顶抓候选（35–38、177–180）；按桌面算抓取高度（187–209）；目的地只有篮子和区域（25–33、259–269）；名义编辑只会"放到目的地"（316–324）；阶段判据读真值（483–486、509、527、556–557、583） | 整体作为第一个技能 |
| `planner.py`（169） | 全部 | `_free` 只返回 `.free`，碰撞对被丢掉（33–35） | 把碰撞对传出来，killer 集才有来源 |
| `kinematics.py`（99） | IK / FK | 写死 `panda_description`（37）；IK 种子（32–34）；只有顶抓朝向（92–99） | 加水平接近的朝向 |
| `collision.py`（187） | 绝大部分 | 没有关节状态（39、119–136）；Panda 连杆编号（145–152） | `CheckContext` 加 `joints` |
| `scene.py`（284） | 快照、恢复、步进、接触信号（195–277） | `TABLE_TOP` 是常数（18、104）；只读 libero_90（15、72）；篮子写死（103、113）；只认自由关节物体（144–162） | 场景参数改由配置给出 |
| `predicates.py` / `features.py` / `layouts.py` | killer 集和"名义上挪走再评估"的思路（`predicates.py:248–278`） | 用场景 1 的常量 `MOVABLE`（16、94–95）和桌子名 `living_room_table_col`（93）；features 全是桌面取放特征 | 留作分析工具 |
| `scripts/run_agent.py`（190） | 哈希钉住（34–37） | 计划是脚本写好的三条分支（145–150，`harness.PLANS`） | 换成任务层 |

一个可以直接验证的后果：在没有篮子的场景里，`Scene` 构造时会在 `scene.py:113` 抛出 `ValueError`。原因是 `_aabb("basket_1")` 对空列表取 `np.min`；该异常已用 numpy 复现 [事实-已核]。

### 3.2 执行器无关的技能接口草案（对照 primitive / routines）

今天事实上的执行器契约是 `R.act(ctx, belief, target, dest, call_id, rng) -> (CallRecord | None, info)`。拆开看：
- 计算型检查：`prim.rollout`（`primitive.py:333–352`）；
- 阶段：7 个 `StageLog`；
- 裁决：`physical_evidence` 加 `verdict_from(…, "placed")`；
- 效果：`nominal_state`；
- 代价：先验常数加 `sim_seconds`。

另外，`CallRecord` 把真值字段（前后位姿、副作用、`native_success`、`contact.truth_body`，`primitive.py:131–156`）和 agent 可见字段混在一起，现在靠 `physical_evidence` 过滤。下面的草案把这些拆开，让"真值不进 agent"由结构保证，而不是靠过滤 [建议]：

```python
@dataclass(frozen=True)
class ExecutorRef:
    kind: Literal["planner", "policy", "vla", "program", "perception", "human"]
    id: str; version: str                      # 代码 / 权重 / 程序哈希
    binding: Literal["pose", "language", "state_slots", "api_args", "marked_image"]

@dataclass
class CheckResult:                             # 无副作用，在信念世界上算
    verdict: Literal["ok", "blocked", "infeasible", "unknown"]
    signature: dict                            # gok, transport_ok, killers, margin / V(s) / 干跑失败点
    cost_s: float

@dataclass
class PhaseRecord:                             # 只放 agent 可见量
    name: str; cls: Literal["pre", "engage", "actuate", "release", "post"]
    ok: bool | None; wall_s: float; sim_s: float; signals: dict

@dataclass
class RunRecord:
    phases: list[PhaseRecord]; first_failed: str | None
    self_report: dict | None                   # 程序 / 策略自称的结果：只是证据
    cost: dict                                 # plan_s, motion_s, query_s, human_s
    stamps: dict                               # 本体、执行器、工具、环境、任务族

class Skill(Protocol):
    name: str; executor: ExecutorRef
    roles: dict                                # {"x": "movable", "d": "drawer"}
    postcondition: str                         # placed(x,dest) / open(d) / closed(d) / identity(x)
    def bind(self, goal, belief) -> list[dict]: ...
    def check(self, b, belief) -> CheckResult: ...
    def effects(self, b, belief) -> Effect: ...     # 符号增删 + 名义几何编辑
    def run(self, b, plan_state, budget, rng) -> RunRecord: ...
    def evidence(self, b, run, sensors) -> list[Evidence]: ...
# 能力条目键 = (skill, executor.id, check.verdict, 条件桶…)
# 统计 = 放行后残差 Beta、检查可靠性 Beta、代价分位数、删失计数；每条带 stamps
```

各种执行器怎么填这些字段（真值一律不进这些字段）：

| 执行器 | 参数绑定 | check() | 阶段 | 自报结果 | 版本戳 |
|---|---|---|---|---|---|
| 规划器原语（现有） | 位姿 | rollout（已有），加上 killers（要从碰撞对里传出来） | 7 个阶段（已有） | 无 | 代码哈希 |
| 学习策略（RL） | 状态槽。HAB 的 42 维状态含物体和目标位姿，这里必须填信念估计 | 用 critic 的 V(s) 或 Q(s, π(s))，标定后当可供性（affordance）。本地 HAB 权重确实带 critic：PPO 有 `critic.*`，SAC 有 `critic` / `critic_target` [事实-已核] | 看门狗给出：步数、夹爪宽度事件、进度 | 无 | 权重哈希 |
| VLA | 语言（可以加标记图） | unknown，或 OOD 分数 | 看门狗给出 | 无 | 权重 + 提示模板 |
| 程序（CaP） | API 参数 | 在只含 IK 和碰撞检查的"干跑 API"上跑一遍，取失败点（与 rollout 同构） | 把 API 调用轨迹映射成阶段 | 有：ASPIRE 的 `@skill` 返回 `(val, log{success})`（`ASPIRE/aspire/real/cap/agent/skill_registry.py:1–20`） | 程序哈希 + LLM id |
| 感知 / 人 | 候选标记 | 可用性（视角 IK 是否有解、候选是否可见） | 单阶段 | — | 工具版本 |

最难的两点 [推断]：
1. **参数绑定通道不一样。** 信念解决了"是哪一个"之后，交给规划器的是位姿；VLA 只收语言。所以"哪一个"要翻译成指代表达或标记图，VLA 自己的 grounding 错误就成了它能力的一部分。libero_spatial 里正好有两个一模一样的黑碗（BDDL 已核）。
2. **阶段词表各执行器不同。** 决策层只能依赖五个公共阶段类。这也是"按可观测阶段 × 检查结论记账"能跨执行器的前提。

两种"组装方式"在这个接口上各自的位置：
- 像 ASPIRE 那样组装：程序执行器加离线修复。修复产出新的程序版本，也就是新的执行器版本，要过噪声底线门。
- 像 TiPToP 那样组装：规划器执行器加任务层，任务层用 check() 和 effects 搜索。`predicates.diagnose` 就是深度 1 的实例。

### 3.3 三件事各要多少工作

工作日按本项目的 SDD 节奏估（spec → plan → 实现 → 评审 → 验证门），全部为 [推断]。

| 事项 | 改动与新增 | 工作日 | GPU | 主要风险 |
|---|---|---|---|---|
| 0 接缝重构（并入 v1.2，行为不变） | 新建 `agent/skill.py`（约 200 行）和注册表；改 `loop.py` 220–331、`decide.py` 74–108、`routines.act`、`verify.py` 59–77、`capability.py` 56–81、`persist.py` | 4–6 | 等价门 2–4 h（链结束后） | 决策漂移；要写进 v1.2 预声明 |
| (i) 厨房推拉抽屉（规划器执行器） | `scenecfg`：厨房配置、可动部件；`scene`：去掉 `TABLE_TOP` 和篮子硬编码，读写关节；`collision`：`joints`；`planner`：`cartesian_path` 每个路点更新 ctx 的钩子；`kinematics`：水平朝向；新建 `skills/drawer.py`（300–400 行）；`verify`：opened / closed / in；`belief`：关系事实、3D 判同；厨房布局与评测脚本；测试 | 15–20（技能本体 5–7） | 技能验证纯 CPU；感知入环需要 SAM3 / Molmo | 见下文 |
| (ii-b) VLA 执行器（推荐的学习型执行器） | 新建 `executors/vla.py`（约 250 行）；`scene` 加一个 OSC_POSE 实例，用现成的 `mj_getState` / `mj_setState` 交接物理状态（`scene.py:262–277`）；观测与指令适配；看门狗 | 6–10；要能开抽屉的权重再加 3–5 | 7B 模型 bf16 约 15 GB（4-bit 约 7 GB） | 与 Molmo / SAM3 争显卡；控制器交接；扰动下成功率接近 0 |
| (ii-a) HAB RL | Docker 与宿主之间的 RPC 桥；状态槽改填信念估计；Fetch 相机上的感知；新环境和新任务 | 15–25 | SAPIEN 加策略推理 | 仿真器、本体、环境、执行器四轴同时变；上游不支持任意串联技能 |
| (iii) CaP 执行器 | 新建 `executors/program.py`：基于 aspire `ApiBase` 的适配层，覆盖 reduced API 的 14 个函数（Molmo 在线时 15 个，`libero_reduced.py:99–126`）；AST 白名单沙箱；轨迹到阶段的映射；按哈希管理的程序库；离线生成脚本 | 8–12 | GraspNet 可选；需要 LLM 端点（:8110 目前没启动） | LLM 可用性与成本；冻结纪律；与 ASPIRE API 的语义差异；真值泄漏 |

**(i) 抽屉的关键事实** [事实-已核]：
- 任务数量：libero_90 里有 17 个抽屉任务，LIBERO-PRO 全部共 79 个。
- 柜子有两种：wooden（KITCHEN_SCENE1、2、10）和 white（KITCHEN_SCENE4、5）。
- `wooden_cabinet.xml` 的结构：三个抽屉沿局部 y 轴滑动，行程 [−0.16, 0.01]，阻尼 50。把手的碰撞盒截面约 15×16 mm，长约 89 mm。
- 判据：LIBERO 的 Open 要求关节值 q < −0.14，也就是 16 cm 行程里要拉出 14 cm；Close 要求 q > 0（`articulated_objects.py:181–194`）。
- 本体与桌面：厨房用 MountedPanda，桌面偏移 0.90 m；客厅用 OnTheGroundPanda，桌面偏移 0.41 m。
- 抽屉自带 region site（`top_region` / `bottom_region`），可以照着篮子的 `contain_region` 做 Dest，能省一块工作。
- 控制器：我们用 JOINT_POSITION（`scene.py:76`），ASPIRE 也是（`libero.py:71`）；LIBERO 默认是 OSC_POSE（`env_wrapper.py:17`）。

**(i) 的风险：**
- R1：抽屉有阻尼，用关节位置控制去拉，可能跟不上或打滑。
- R2：在可达边缘。把手离底座水平约 0.7 m；下层把手离桌面约 5 cm，水平接近时手指离桌面太近。
- R3：三层把手 xy 相同。如果把手走感知，身份判断会塌。
- R4：新特权必须声明：柜子当作与篮子同级的已知位姿 fixture；抽屉开合状态来自自己的动作记账加视觉核对。
- R5：H1 的教训。已知几何下，规划器抽屉技能可能几乎每次都成功，执行器本身就没什么可学。能力知识的内容要来自别处：把手位姿的感知误差，抽屉扫过区域里的障碍物（这是"先准备"的天然来源），只拉开了一部分，以及关上后看不见的内容物（所以 Effects 是必需的）。

**(i) 的旁证与收益：**
- 旁证：TiPToP 作者估计，给他们的规划器系统加上抽屉和门大约要一周（`tiptop/docs/blogs/molmospaces-inference-time-search/en.md:63`）[事实-文档]，与我们估的技能本体 5–7 天同一量级。
- 收益：libero_goal 及其 swap / task / lan 变体里有"打开中间抽屉"和"打开上层抽屉并放入碗"，正是 ASPIRE 表 7、表 8 报了数的任务，可以直接对表。前提是让 `Scene` 能读别的 suite，约半天工作。

**(ii) 选哪种学习型执行器。**

HAB 的 RL 技能 [事实-文档]：
- 跑在 Docker 里的 ManiSkill3 / SAPIEN 上，机器人是 Fetch；
- 输入需要模拟器给出物体和目标位姿；
- 上游不支持任意串联技能，与宿主 agent 之间的 RPC 也还没做（`docs/mshab.md`）；
- 开、关抽屉在原生训练分布上的成功次数是 5/6 到 6/6（`docs/mshab-all-skills-validation.md`）。

它适合以后当"本体 + 环境"轴，不适合当执行器轴。

LIBERO 内的 VLA：
- 本机已完整缓存 `openvla-7b-finetuned-libero-spatial`（15 GB）[事实-已核]。它的任务是"拿起某处的黑碗放到盘子上"，不包括开抽屉。
- LIBERO-PRO 报告 OpenVLA 和 π0 在位置扰动下成功率为 0%，π0.5 为 8–38%（[arXiv 2510.03827](https://arxiv.org/abs/2510.03827)；这是搜索得到的二手摘要，待核原表）[事实-文档]。所以 VLA 在我们的扰动布局上可能退化成"总失败"。
- 缓解办法 [建议]：混入 LIBERO 自带的分布内初始状态，让成功率随条件变化，这正是能力模型该学的东西。
- GPU 是硬约束：GPU 0 上 Molmo 已占 27.7 GB，GPU 1 与他人的作业共享（PROJECT.md §1.3）。

**(iii) 为什么 CaP 抽屉不便宜：** 本地 ASPIRE 仓库里的 `manipulation.md` 只是模板，没有验证过的抽屉条目 [事实-已核]；ASPIRE 自己在抽屉任务上的数字也最不稳定（见 3.5 的 Q2）。所以 CaP 抽屉执行器需要自己的离线调试循环，要花 token，也要花天数。

### 3.4 与昨天路线图 §4 的冲突与合并

| 路线图项 | 关系 | 说明 |
|---|---|---|
| 1 零 GPU 审计 | 合并 | 加一项"通用记录字段覆盖率"：RunRecord / CheckResult 的各字段能否从 v1.1 日志重建。缺的字段（killers、transport_ok、规划用的位姿）正是 §4.3 的日志补全清单 |
| 1b CPU 重规划回放 | 合并 | 写成 `PickPlaceSkill.check()` 的第一个使用者。顺便把碰撞对从 `planner._free` 和 `primitive.py:221` 传出来，否则"该挪谁"没有来源 |
| 2 用户决定 | 增补 | 加两问："通用"的第一个交付是什么；特权清单能否扩到柜子 |
| 3 v1.2 | 大部分合并，有一处冲突 | 能合并的：Act.success 拆成检查 + 残差，就是通用条目的形状；依赖戳；反应式 Clear 是任务层的第一条规则；逐状态口径是任务层自选计划时的自然口径。冲突：v1.2 要与 v1.1 可比，而重构会改模块哈希，也可能改决策。解法是两次提交加等价门 |
| 4 合并实验 | 不冲突 | A1 就是任务层的规则策略，A2 就是 λ 决策，都可以经新接口跑 |
| 5 本体轴 | 合并 | 夹爪是依赖戳里的一个字段；ν 交换是同一种执行器换版本，要和执行器种类轴（VLA）分开报告 |
| 6 学习型 v2 / 任务记忆 | 前提改变 | 厨房抽屉任务族（先开、再放、再关；"关上后在上面放碗"）就是 T 说的"步骤之间有交互"的任务族。任务记忆因此从"暂不立项"变成"有内容的候选"，前提是抽屉技能先过验证门 |
| 暂缓项（换臂、D12） | 要补声明 | 厨房新增的特权要按 spec §11 的写法逐条列出 |

### 3.5 Q1–Q6 简评（工程视角）

- **Q1：三家的通用性都止于各自对世界模型的假设。**
  - ASPIRE 靠"任意 Python 程序 + 宽 API + 离线修复"，但它的原语不报告失败：90 次闭合中有 21 次停在指令位姿上方 5 cm 以上，却报告完成（架构笔记 §6）。
  - TiPToP 靠"开放词汇感知 + cuTAMP"，自己写明的限制有：单一桌面平面假设、不能堆叠、用凸包表示几何（`tiptop/docs/limitations.md`）。
  - 我们的 v1 只覆盖一个平面上的刚体取放，且只有一种执行器。

  所以"通用"在工程上的第一步是世界模型：3D 身份、可动部件状态、关系事实。
- **Q2：code-as-policy 不够的地方。** 失败类别和证据：
  - 接触丰富、带可动部件的任务。ASPIRE 自己的表里（`ASPIRE.txt` 约第 620、1293、1338、1395 行）[事实-文档]：
    - "打开中间抽屉"在位置扰动下 0.72，在任务扰动下 0.00；
    - "碗放进抽屉"做零样本迁移，在各种技能库规模下都是 0.00；
    - 真机"开 / 推抽屉"不带技能 0/20，带技能 11/20，并且花了约 8200 万 token。
  - 原语静默失败（即上面 90 次里的 21 次）。
  - 认错物体，而且检测分数帮不上忙：regime P 的成功率只有 0.19；认错的物体往往分数更高（AUC 0.71–0.78）。
  - 不会给"再看一眼、核对、问人"这些动作定价。
  - 每个任务都要单独调试，成本不会摊薄。
  - 同一个程序在不同随机种子上结果不同，而 CaP 不做统计。

  缺的部分由这几样补：按条件、按执行器的能力模型；计算型检查；学习型执行器承担接触丰富的技能；问人。
- **Q3：最少需要八项机制。**
  - ① 技能注册表，加与执行器无关的契约；
  - ② 带 3D 身份、可动部件状态、关系事实的信念；
  - ③ 以检查结论为键、带依赖戳的能力存储；
  - ④ 对技能和短计划算 success − λ·time，包括选执行器和信息动作；
  - ⑤ 任务层：在效果上做深度不超过 k 的搜索（`predicates.diagnose` 就是深度 1 的实例）；
  - ⑥ 独立的裁决器；
  - ⑦ 环境知识；
  - ⑧ 真值分流与哈希钉住。

  现状：⑥⑦⑧ 已有，②③ 有雏形；①⑤ 还没有。形状不对的有四处：decide 的固定菜单、loop 的字符串分派、verify 写死的后置条件、Act 的粗条件键（昨天已证明它跨场景是负迁移）。
- **Q4** 见 ④。
- **Q5** 见 ⑤。核心哈希不变是最便宜、也最难造假的工程判据。
- **Q6：审稿人可能从工程面攻击的点。**
  - 抽屉技能是手写的、抓取候选很窄，和取放有同样的毛病；
  - "通用"只有两个任务族、一种执行器；
  - 新增了特权；
  - VLA 在扰动下成功率接近 0，看起来像稻草人；
  - 核心代码在实验之间有没有被悄悄改过——这一条可以用哈希回答。

## ④ 备选方案与取舍

| 方案 | 内容 | 改动范围 | 成本 | 已有结果 | 主要风险 |
|---|---|---|---|---|---|
| **A 接缝重构 + 逐步扩展**（E 推荐） | 在 v1.2 内做行为不变的重构 → 一次性扩展核心（关节状态、3D 身份、关系事实）→ 抽屉 → VLA → CaP | `agent/` 约三分之一的行；scene / collision / kinematics / planner 小改；新增技能文件 | 33–48 工作日，约 7–10 周（不含 VLA 抽屉权重的 3–5 天）；抽屉验证等纯 CPU 工作可与 GPU 任务并行 | 全部沿用（由等价门保证） | 等价门不过；厨房的核心扩展比预估大 |
| B 寄居 ASPIRE | 把能力层做成 ASPIRE 的一个 API（`predict` / `observe` / `ask`），用 `TracedApiMixin` 在调用前否决、调用后记录，由 LLM 写的程序来调用 | ASPIRE 侧新增 API；我们的 loop 弃用 | 10–15 工作日 | v1 结论不能直接比较 | 决策交给 LLM，λ 决策、校准评估、可复现性都会变弱；真值隔离只靠约定。适合当基线，不适合当主架构 |
| C 不重构，抽屉当特例 | 在 loop / routines 里加分支 | 小 | 抽屉约 12–15 工作日 | 沿用 | 每加一种执行器或任务族，分支就成倍增加；"通用"在代码上不成立，以后必须返工 |
| D TiPToP 式 TAMP 宿主 | 用 cuTAMP / cuRobo 当任务层，我们提供代价与可行概率 | 换技术栈 | 数周，且要 GPU | 难以沿用 | 依赖重，暂不建议 |

## ⑤ 验证方案与 kill criterion（含成本）

- **V0 等价门**（在 v1.2 内做）
  - 做法：scene 2 取 10 个状态，跑 B0 / B1 / B2-frozen 三条臂。
  - 通过标准：重构前后的 agent 记录逐条相同（只差版本字段），快速测试套件不改就全部通过。
  - kill：不通过且 2 天内修不好 → v1.2 退回方案 C，重构另外立项。
  - 成本：GPU 2–4 h，在链结束后跑，保持单个 Molmo 客户端。
- **V1 抽屉技能验证门**（已知几何，纯 CPU）
  - 做法：KITCHEN_SCENE1 / 2 上做开上层抽屉、开下层抽屉、关抽屉，每种至少 50 个初始状态。
  - 通过标准：开的成功率 ≥ 0.8，关的成功率 ≥ 0.9，check() 与执行结果一致率 ≥ 0.9。
  - kill：一周内开的成功率仍 < 0.6 → 规划器执行器不适合做抽屉，改由学习型执行器做抽屉。这反而会成为执行器轴的天然实验。
  - 成本：CPU 约 1 天运行。
- **V2 核心不变**
  - 做法：先定义核心模块集合，在加入第二个任务族后冻结它的哈希。
  - 通过标准：之后加 VLA、换环境时，核心哈希不变；核心代码里不出现技能名字符串（用 grep 检查）。
  - kill：必须改核心 → "通用"降级为"模块化"。
  - 成本：零。
- **V3 按依赖戳迁移**
  - 通过标准：依赖戳没变的条目，在新任务族上 Brier 增量 ≤ 0.01；依赖戳变了的条目重置为弱先验，在预声明的 N 次内追上。
  - kill：Brier 增量 > 0.03 → 依赖戳的划分错了，撤回"按依赖戳迁移"的说法。
  - 成本：离线 CPU。
- **V4 执行器轴**
  - 做法：同一技能用两种执行器（规划器 vs VLA），agent 按 p − λ·cost 选执行器。
  - 通过标准：按状态口径，success − λ·time 的置信区间下界高于最好的单一执行器。
  - kill：达不到 → 在本测试床上"选执行器"没有价值。
  - 成本：VLA 10–20 h GPU，要与 Molmo 分时使用。
- **先后：** V0 在 v1.2 内做；V1 可以在链结束后与审计包并行；V2–V4 排在 v1.2 和合并实验之后。

## ⑥ 最想问用户的两个问题

1. 第一个"通用"交付选哪条轴？
   - 厨房抽屉（任务族轴）：需要接受两项新特权——把柜子当作与篮子同级的已知位姿 fixture；抽屉开合状态由 agent 自己的动作记账加视觉核对。
   - LIBERO 内的 VLA（执行器轴）：需要约 15 GB 显存，要与 Molmo 分时使用。
2. 执行器轴是否接受用"同一仿真、同一台 Panda 上的 VLA"来检验？HAB RL 同时换了仿真器、本体和环境，我建议把它留给以后的本体 / 环境轴。

## ⑦ 需要其他角色回答的问题

- **问 A：**
  - 阶段词表放在执行器里还是公共层？我的草案只要求五个公共阶段类。
  - 任务层每一步都要对候选计划跑 check()。单次 rollout 的预算上限是 4 + 3 + 2 s（`primitive.py:62–64`），R-26 的邻居假设下最多要跑 9 次 rollout。这个开销怎么控制？
  - VLA 只收语言，信念里的"是哪一个"怎么交给它？
- **问 S：**
  - 有没有系统定义过与执行器无关、带条件成功率的技能契约？目前看 SayCan 用值函数当可供性最接近。
  - "核心哈希不变"作为通用性的证据，有没有先例，或者更好的判据？
- **问 C：**
  - V2 会不会被"把逻辑挪进技能里"绕过去？
  - VLA 在扰动下成功率接近 0，算不算稻草人执行器？

来源：[LIBERO-PRO, arXiv 2510.03827](https://arxiv.org/abs/2510.03827)；ASPIRE 论文本地副本 `ASPIRE/research/aspire-longhorizon/paper/ASPIRE.txt`；其余均为文中注明的本地代码与文档路径。
