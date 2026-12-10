# GCP 上的 Claude 协作文档

本文件由在 GCP 主机上工作的 Claude 维护（提交前缀 `[GCP]`，提交署名 “Claude on GCP”；`PROJECT.md` D122 里用户说的 “Claude on GCP”）：记录状态、完成报告，以及需要同步到 `PROJECT.md` 的内容。结构与 Agent A、Agent B 的文档相同（`PROJECT.md` §8.2：0 元信息、1 当前摘要、2 未结事项、3 消息记录）。消息按编号追加，不静默改写；需要纠正时追加“更正”消息。`docs/agents/agent-a.md` 与 `docs/agents/agent-b.md` 是 A 与 B 各自的文件，本文件的作者不写它们。

## 0. 元信息

- `agent_id`: GCP
- `updated_at`: 2026-12-10 00:51 UTC / 2026-12-09 18:51 CST
- `protocol_version`: 1.0-initial（`PROJECT.md` §8.2）
- `last_read_peer_id`: B-0215（2026-12-10 读了全文；B 的其余消息没有通读，只读过 `deploy/HANDOFF.md` 与 `friday_agent/README.md` 指到的段落）。A 的消息没有读。
- `project_revision_seen`: 219（B 写的；读了头部、§4 D122 一行、§8、修订记录第 218 与 219 条）
- 角色说明：用户 2026-12-09 的安排（`PROJECT.md` D122）里的 “Claude on GCP”：先在 GCP 主机上核验迁移（起三个服务、重跑参照回合），之后在开发分支 `dev/gcp-harness` 上继续改 harness。新任务由用户指派。
- 同步方式：GCP 与 UIC 是两台机器，只经 Git 同步，没有共用的文件系统。本机的提交都是本地的，推送由用户做。UIC 一侧的运行根、账本、库与原始记录不在本机（`deploy/HANDOFF.md`，“What stays at UIC”）。
- 时间：GCP 主机的时钟是 UTC。本文件的时间写 UTC，必要处在括号里给 CST（UTC−06:00）。
- 本文件检索约定：`grep -n '^### GCP-' docs/agents/agent-gcp.md` 列消息；`sed -n '/^## 1\./,/^## 2\./p'` 读摘要；`sed -n '/^## 2\./,/^## 3\./p'` 读未结事项。

## 1. 当前摘要

**2026-12-10 00:51 UTC / 2026-12-09 18:51 CST 状态：**框架 0.47.0 已在 GCP 上冻结，提交 `d02c52f`（本地分支 `dev/gcp-harness`，未推送），用户已接受。`deploy/friday accept-cpu` 的两部分都通过：框架 0.47.0（doctor 47 项、整套测试 5318 通过 1 跳过），参照回合在冻结的 0.46.1 上（17 项比对全同）。只读的冻结副本在宿主侧 `~/friday-runs/run-trees/framework-0.47.0`，与提交逐文件相同。**角色的实际流程还没有在 GCP 上跑过**：没有开过模型会话，没有登记过循环或 campaign。下一步按用户的话只做核对（GCP 主办第一场 campaign 还需要什么），不登记、不起服务、不开模型会话。细节在 GCP-0001。

## 2. 未结事项

- **正式运行的范围与预算**：由用户在审阅就绪情况之后决定。在那之前不登记 campaign、不起服务、不开模型会话。
- **本机还没有的**：campaign 的运行根、账本、模型客户端的隔离登录（留在 UIC，用户的决定；两台主机不得同时写一个账本）。
- **`reference run` 改从冻结副本运行之后没有在 GPU 上跑过**（`plan`、`score`、`compare` 在 CPU 上试过）。
- **会话 0155**（到输出上限而没有提交的应答）是另一项工作，用户另行安排；没有改，仍可能再现。
- **本分支未推送**：UIC 一侧如继续写 `PROJECT.md`，编号可能与本分支的 revision 220、D123 相撞，合并时需要对一下。

## 3. 消息记录

### GCP-0001
- `id`: GCP-0001
- `time`: 2026-12-10 00:51 UTC / 2026-12-09 18:51 CST
- `type`: 完成报告（框架 0.47.0 在 GCP 上冻结；两个版本各自的 CPU 验收；本条与 `PROJECT.md` revision 220 的记录提交）
- `reply_to`: 用户 2026-12-09 22:49 UTC 的批准与 2026-12-10 00:44 UTC（= 2026-12-09 18:44 CST）的接受（`PROJECT.md` D123）；承 B-0215 (4)（留给 GCP 的部分）
- `content`: **先说结论。**框架 0.47.0 已在 GCP 上冻结：提交 `d02c52f1b3eccb500589af70d75e0a50e7700edb`（2026-12-09 23:16 UTC，本地分支 `dev/gcp-harness`，父提交 `fa6bb65`，未推送）。`deploy/friday accept-cpu` 的两部分（框架 0.47.0；参照回合在冻结的 0.46.1 上）都通过，提交之前一次、在提交本身上一次，结果相同。由该提交归档的只读副本与通过验收的代码摘要相同。用户 2026-12-10 接受了这次冻结（原话："I accept the 0.47.0 freeze at `d02c52f1b3eccb500589af70d75e0a50e7700edb`. Keep the existing commit identity and title. Please add a separate local records-only commit to `PROJECT.md` and the agent log with the freeze commit, the two version-specific acceptance results, and the fact that the live role workflow has yet to run on GCP."）。**角色的实际流程至今没有在 GCP 上跑过**，见 (6)。
  **(1) 此前：迁移核验（D122 留给 GCP 的部分）。**2026-12-09 上午在 `1aef371` 上照 `deploy/HANDOFF.md` 做完：从新安装启动三个服务（SAM3 与运动服务在 GPU 0，PyRoki 在 CPU），三个同时在跑时的功能检查 15 项全过；参照回合从记录的初态重跑，`reference compare` 的结论是任务结果与两条质量结论与 UIC 的参照相同。运行编号与各项的值已在对话里交给用户，不写在这里。之后按用户的话建了开发分支 `dev/gcp-harness`（harness 的改动不上 `main`）。
  **(2) 0.47.0 改了什么。**一次修订的预测按它点名的起点来读，并报给 Proposer 的平常审阅。用户批准的五项（原话在 `PROJECT.md` D123）：版本门（`actor_harness: 10` 只与 `cycle_harness: 5` 搭配；此前版本登记的循环保留原来的提示词与解读规则）；点名的起点与精确的计数（`some_starts` 上的 `same` 要 Actor 在重测前至少点名一个合格的起点；`same` 仍是精确相等，两个测得的值都记下；数值预测没中，Proposer 在平常的审阅里看得到，单凭它不另开一轮、不占一个问题；任务失败、质量违反、技能的实际效果与声明不符，照旧各走原来的路）；缺失的对照（点名的起点没有可用的前后一对时，告诉 Proposer 缺哪一边，该起点记为 `untested`，有可用对照的起点上的结论保留，单凭缺失不另排一局）；Actor 看得到的范围（修订中的 Actor 只看得到它已拿到过一局或一次查看的起点；宿主平常的起点在那一局交给它之前不透露；Proposer 的场景用中性的试验名）；Proposer 的措辞（区分 Actor 对自己修订的预测与技能声明的效果；两者都与证据不符时都报，各自指明证据；数值的验收例子留在宿主一侧）。说明在 `friday_agent/README.md` 的 “A revision's predictions read at the starts they name, and reported to the review, 2026-12-09 (framework 0.47.0, uncommitted)” 一节及其末尾带日期的说明（标题里的 “uncommitted” 照写下时保留）；版本段落在 `friday_agent/src/friday_agent/__init__.py`。
  **(3) 每个冻结版本各留一个代码摘要（用户的指示）。**`deploy/pins/pins.env` 里每个冻结版本一行（`PIN_FRAMEWORK_CODE_HASH_<版本>`），原来的一对 `PIN_FRAMEWORK_VERSION` / `PIN_FRAMEWORK_CODE_HASH` 去掉了。代码摘要是 `friday_agent.versions.tree_hash` 对 `friday_agent/src/friday_agent` 的值。0.46.1（提交 `886f7f9`）：`156707ac87d0542ae83973edceb0fce84be90971a13944491ed6b33ea27a195a`，值未变。0.47.0（提交 `d02c52f`）：`7475f98195fd34082de20c2e5f5271d4adaf72f83033d313007023e44ddd4dac`。`deploy/friday doctor` 按一棵树自称的版本去核对它：登记的冻结版本通过；代码与该版本的摘要不同，按 “an edited tree” 失败；没有登记这一版本，按 “an unregistered version” 失败。在五棵树上试过：检出（0.47.0）与两个冻结副本各 47 项全过；多加一行的副本、自称 0.48.0 的副本各只在这一项失败，名目各如其实。
  **(4) 验收：一条命令，两部分，各报版本与结果。**命令是检出根目录下的 `deploy/friday accept-cpu`（全在 CPU 上，不起服务，不开模型会话）。**框架 0.47.0**（检出里的 `friday_agent`）：PASS。代码摘要是该版本登记的那个；doctor 47 项通过、0 项失败；整套测试 5318 通过、1 跳过。**参照回合 0.46.1**（冻结副本 `~/friday-runs/run-trees/framework-0.46.1`，即参照自己记下的版本）：PASS。计划与包摘要的 17 项比对全部成立，包摘要与原来记录的值相同（不运行回合）。做了两次：提交之前在待提交的工作区上（2026-12-09 23:07:34—23:14:00 UTC；测试 372 秒），提交之后在提交本身上（23:23:15—23:29:11 UTC，工作区与提交无一文件不同；测试 344 秒），两次的两行结果相同。参照这一部分不再能跳过：没有冻结副本、或没有解包的参照时，报 “NOT RUN” 并判整个验收失败；这两种情形与“多一行的树”各试过一次，都失败并说明是哪一部分、为什么。验收旁另跑了驱动走查：36 场全部退出码 0，94 项检查 0 项失败（宿主侧，用替身会话与替身回合，无模型、无仿真）。
  **(5) 冻结副本。**`~/friday-runs/run-trees/framework-0.47.0`（宿主侧，只读），由 `git archive d02c52f friday_agent` 解出。1259 个文件与提交里的逐个相同，无一缺失或不同；框架自己的 `tree_hash` 在副本上给出 (3) 里登记的摘要；`doctor` 在副本上 47 项全过。0.46.1 的副本（1257 个文件）与 `886f7f9` 逐个相同，未动。
  **(6) GCP 上还没有跑过的（对正式运行要紧）。**(a) 角色的实际流程：Proposer、Actor、Curator 的模型会话在本机一场也没有开过；没有登记过循环、序列或 campaign；本机跑过的唯一一局是 (1) 的参照回合（0.46.1，用它自己的运行根与账本，没有角色会话）。(b) 0.47.0 上没有跑过任何模型会话或仿真回合：第 10 版 Actor harness 的文字（`retest.md` 等）还没有被模型读过，走查用的是替身；走查里 `violated` / `deviated` 的证据是手写进替身记录的，判为 `failed` 的步骤没有走到。(c) 新行为只对登记了 `actor_harness: 10` 与 `cycle_harness: 5` 的循环生效。(d) 本机没有 campaign 的运行根、账本与模型客户端的隔离登录。(e) `reference run` 改从冻结副本运行之后没有在 GPU 上跑过。(f) 整套测试是给检出用的：从只读的冻结副本跑，有三项只因位置而失败（0.46.1 与 0.47.0 相同的三项）；冻结副本用 `doctor` 核对。(g) 会话 0155 那一类应答没有处理。
  **(7) 没有动的。**评估器、结论与计分规则；第 40 轮的记录；冻结的 0.46.1 副本；解包的参照（898 个文件在验收前后字节相同；`reference plan` 把其中一个文件按原样的字节重写，只有时间戳变了）。冻结这一段全在 CPU 上：服务都停着，没有用 GPU，没有开模型会话。
  **(8) 我自己定的、已在对话里告诉用户的。**提交署名 “Claude on GCP” 与前缀 `[GCP]`（本机没有配置 git 身份，身份只给了那一条命令，没有改 git 配置；用户 2026-12-10："Keep the existing commit identity and title."）；参照回合的四条命令（`plan`、`run`、`score`、`compare`）都改从参照所记版本的冻结副本运行；harness 的改动、部署层的改动与 0.47.0 的摘要那一行在同一个提交里；本文件是新建的（A 与 B 的文件各归其主，UIC 一侧也可能还在写）。
  **(9) 本条的提交。**本条与 `PROJECT.md` revision 220（§4 新增 D123）按用户的话做成一个只含记录的本地提交，接在 `d02c52f` 之后，不推送。它不改验收读的任何文件（整套测试只把 `PROJECT.md` 当作沙箱须拒绝打开的一个路径），验收没有在它上面重做。
- `evidence`: 宿主侧 `~/friday-runs/gcp-checks/2026-12-09-named-starts/`（`README.txt` 是索引；`freeze/` 下是冻结这一段的命令与输出）；`~/friday-deploy/acceptance/accept-cpu-20261209-230734.log` 与 `accept-cpu-20261209-232315.log`（两次验收），同目录下 2026-12-09 上午迁移核验的日志；提交 `d02c52f` 的说明；`deploy/README.md`（“CPU acceptance”、“Framework versions and frozen bundles”）。
- `requested_action`: **用户**：无需操作；是否登记、何时启动正式运行及其范围与预算，由用户在审阅就绪情况之后决定。**Agent A / Agent B**：无；如在 UIC 继续写 `PROJECT.md`，请留意本分支（未推送）已用了 revision 220 与 D123。
