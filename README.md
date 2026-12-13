# Twilight Struggle 智能体环境

[English](README.en.md) | 简体中文

一个《冷战热斗》(*Twilight Struggle*，GMT Games，豪华版) 的规则引擎，专门用于**测试和训练
智能体**——强化学习策略、大模型智能体，以及在这个游戏上做后训练的大模型。

棋盘和卡牌数据（`twilight/data/*.json`）是公开游戏事实的结构化记录：国家稳定值、战场国标记、
所属地区、邻接关系，以及每张卡的编号、Ops、阵营、时代等属性；每个事件另附一句本项目自写的
简述，不含卡面原文。这些事实与另一独立实现的数据逐项比对过，见文末「游戏数据与授权」。

```
python -m pytest tests -q       # 965 个测试
python tools/random_play.py --games 200
python tools/demo_views.py      # 查看同一局面下两种智能体视图
```

## 设计

### 一份状态，三种视图

智能体看到的一切都是 `GameState` 的纯函数。信息隐藏只在一个地方发生——`observe(state, player)`
——所以强化学习用的数值视图和大模型用的文本视图**不可能**对事实产生分歧，也不可能泄露不同
数量的信息。

```
GameState  ──►  observe(state, player)  ──►  Observation
                (隐藏对手手牌，                  │
                 隐藏牌堆顺序)                   ├──►  encode(obs)  → numpy 字典 + 动作掩码
                                                └──►  render(obs)  → 文本 + 编号菜单
```

### 因子化的动作空间

这是**最重要的一个设计决策**。冷战热斗的一个回合本质上是一棵微决策的树：打出一张牌 → 选择
用法 → 逐个选择目标。如果一次 `step()` 等于一整个回合，动作空间会组合爆炸（把 4 点行动力
分配到 84 个国家上有数百万种可能）。

引擎改为产出一个**原子决策流**，每个决策的合法集合都很小——通常 5 到 200 项。一个原子动作
≈ 真实游戏里点一下鼠标。

```python
game = Game(seed=0)
while game.decision is not None:
    d = game.decision          # d.player, d.type, d.prompt, d.options
    game.step(pick(d))         # 可以传 Action、它的规范 key，或词表下标
```

动作词表是**封闭且有序的**（237 项），所以下标 *i* 在任何一局里含义都一样：

| 类别 | key 示例 | 数量 |
|---|---|---|
| 选一张牌 | `card:Duck and Cover` | 110 |
| 选择用法 | `use:coup` | 6 |
| 选一个国家 | `country:West Germany` | 84 |
| 选一个地区 | `region:Middle East` | 9 |
| 选一个数量 | `number:3` | 13 |
| 事件专属选项 | `option:1` | 12 |
| `yes` / `no` / `pass` | `pass` | 3 |

这一个设计同时服务三条路线：强化学习拿到固定的输出头加布尔掩码；大模型拿到一份能读得懂的
短菜单，以及一套可用于约束解码的稳定语法。

### 卡牌事件写成生成器

整局游戏就是一个 Python 生成器。卡牌效果 `yield` 出决策、再接收选择结果，所以嵌套很深的
事件也不需要显式状态机：

```python
@register("Socialist Governments", playable_if=_not_while_iron_lady)
def socialist_governments(game, ctx):
    """从西欧移除 3 点美国影响力，每国最多 2 点。"""
    yield from game.remove_influence(
        Side.USA, 3,
        allowed=in_region(Region.WESTERN_EUROPE),
        max_per_country=2,
        chooser=ctx.player,
    )
```

这个选择的代价：运行中的对局持有活跃的生成器栈帧，无法深拷贝。所以 `Game.clone()` 用同一个
随机种子**重放动作历史**——结果精确，但复杂度是 O(对局长度)。如果要在长对局上做树搜索，
需要自己另做快照机制。

## 使用方式

### 大模型智能体

```python
from twilight import TwilightStruggleEnv

env = TwilightStruggleEnv(seed=0, encode_observations=False)
while env.decision is not None:
    prompt = env.text()                    # 棋盘 + 推导事实 + 编号菜单
    key = llm(prompt)                      # 例如 "country:Iran"
    env.step(key)
```

文本视图**特意预先算好了模型容易算错的东西**：各地区的控制等级、每个地区**此刻**结算能得
多少分、每个国家还差几点才能控制、政变成功的概率，以及 DEFCON 目前封锁了哪些地区。

```
=== You are USSR | Turn 1/10, action round 5 | action_round ===
VP +7 (you lead, +20 wins) | DEFCON 3 | space race you 1 vs 0 (attempts left 0)
military ops you 5 vs 0, need 3 by end of turn or opponent scores the shortfall
DEFCON 3 forbids coups and realignment in: Asia, Europe

BOARD (only countries with influence; ctrl = who controls)
  Europe -- you presence (1c/1bg), opponent presence (1c/0bg), 5 bg total; scoring now: +1 VP to you
    East Germany           BG stab3  USSR  4 / US  0  ctrl USSR
    UK                        stab5  USSR  0 / US  5  ctrl US
    ...

IF SCORED NOW (net VP to you)
    Europe                 +1   (you presence)
    Central America        +2   (you presence)
```

### 强化学习

```python
env = TwilightStruggleEnv(seed=0, reward_mode="sparse")
obs, info = env.reset()
while True:
    logits = policy(obs["countries"], obs["global"], obs["hand"])
    action = sample(logits, mask=obs["action_mask"])
    obs, reward, terminated, truncated, info = env.step(action)
    if terminated:
        break
```

棋盘以 `(84, 27)` 矩阵给出——每个国家一行，顺序固定——这样网络可以在国家之间共享权重、
对它们做注意力，而不是被塞一个扁平向量。需要 MLP 基线时用 `flatten()` 拼成 3081 维。

| 组成部分 | 形状 |
|---|---|
| `countries` | `(84, 27)` |
| `global` | `(153,)` |
| `hand` / `discard` / `removed` / `effects` / `unseen` / `unseen_mask` / `opponent_hand` | 各 `(110,)` |
| `action_mask` | `(237,)` |

`unseen`（尚未见到的牌，按仍在牌堆中的概率加权）、`unseen_mask`（同一集合的 0/1 版本）和 `opponent_hand`（被事件揭示的对手手牌）是刻意提供的：真实游戏里弃牌堆和移除堆都是公开信息，所以牌堆构成是可以推断
的。**数牌是这个游戏里真实存在的技巧**，观测直接把这个推断结果交给智能体，而不是让它自己
重新推导。

**双人对局约定。** 决策交替是不规则的，同一方经常连续行动多次，所以这里采用 PettingZoo 的
回合制约定，而不是假装自己是单智能体环境：`info["to_move"]` 指出该谁行动，`step()` 返回
**站在该方视角**的奖励，`info["rewards"]` 两方相加为零。

**奖励模式。** `sparse` 是终局 ±1、其余为 0——这是诚实的目标函数。`vp_delta` 额外加上每步
胜利点数变化（除以 20 缩放）。注意这里的 VP 塑形**不是策略不变的**：控制欧洲、DEFCON 降到 1、
以及回合结束时手里还捏着计分牌，这三种结局都会在 VP 没有相应变动的情况下直接结束游戏，所以
只用 `vp_delta` 训出来的策略会系统性地处理不好这些情况。

### 大模型后训练

用 `encode_observations=False` 配合 `render()`。文本是确定性的——规范排序、用整数而非浮点、
表头稳定——所以同一个局面每次的 token 化结果完全一致。动作是简短的规范字符串，因此可以把
解码约束到一套语法上，并在 token 级别分配信用。`Decision.resolve()` 接受动作 key、`Action`
对象或词表下标，非法时抛出 `IllegalAction` 并在消息里带上合法集合——可以直接当作环境反馈
喂回给模型。

## 交互与可视化

**在终端里亲手玩**（也是最好用的调试工具）：

```bash
python tools/play.py                             # 你执苏联，greedy 执美国
python tools/play.py --side both                 # 双人轮流（hotseat）
python tools/play.py --side none --pause         # 观战两个智能体，逐步暂停
python tools/play.py --record game.json          # 记录整局，供可视化使用
```

任何提示符下可输入菜单编号、动作 key，或：`b` 重印棋盘、`l` 查看完整日志、
`c <卡名>` 查卡（支持部分匹配）、`u` 撤销、`?` 帮助、`q` 退出。撤销通过重放动作历史实现，
结果精确，但代价与当前进度成正比。

**决策注释（诊断智能体的关键）**

只看动作序列，你能知道智能体**做了什么**，但看不出**为什么**——对大模型尤其如此，它的推理只
存在于回复的那一刻，事后无法复原。所以智能体可以给自己每一步附一句理由，理由会和动作一起存
进录像，并在回放里显示在**当时的棋盘旁边**。

智能体三种写法都支持，不想用的完全不用改：

```python
def act(self, game, decision):
    return action                      # 原样，不带理由
    return action, "守住东德"           # 返回二元组
    self.rationale = "守住东德"          # 或者设属性，act 里随时写
    return action
```

注释通道**刻意放在引擎之外**（`twilight/record.py`）：规则不关心一步棋为什么走，理由也绝不
允许影响对局。测试里有一条断言：同样的选择、带与不带注释，必须产生**完全相同**的对局轨迹。

自己手打时用 `#` 注释：

```
country:Iran # 抢在他控制之前打掉这个战场国
```

这样可以攒出一份带讲解的对局记录，回头自己看，或者拿去做 SFT 数据。`greedy` 基线也会解释
自己（"scored 1.2, next best 0.6, 7 tied so picked at random"），调试基线时很有用。

```bash
python examples/llm_agent.py --games 1 --record game.json   # 模型的理由一起存下来
python tools/viz.py game.json                              # 回放里逐步读它怎么想的
```

**图形化棋盘 + 全局回放**：

```bash
python tools/viz.py --open                       # 现场跑一局并在浏览器打开
python tools/viz.py game.json                    # 回放 --record 的记录
python tools/viz.py --seed 7 --agents greedy safe_random
```

输出单个自包含 HTML（无外部依赖）。棋盘是本项目自己的示意布局：84 个国家各占一个网格单元，
按地区分组、大致按地理位置排列（`map.json` 的 `board_cell`）；国家按控制方着色、显示双方影响力、战场国带金色描边；右侧是
VP / DEFCON / 回合 / 军事行动 / 太空竞赛等指示轨、各地区"此刻结算"预览、在场卡牌，以及**双方
完整手牌**（悬停看事件简述）。底部滑块可以逐步拖过整局（支持左右方向键、播放/暂停），并可以
在有注释的步骤之间直接跳转。

每一帧都是重放动作历史得到的完整快照，与 `Game.clone()` 同一机制，因此精确。帧数据做了
增量编码（1048 帧的对局从 1.8MB 降到约 500KB），`tests/test_tools.py` 有一个独立实现的
解码器逐帧比对，防止增量编码悄悄画出一个从未存在过的棋盘。

## 基线

```bash
python -m twilight.baselines --games 40 --ussr greedy --usa safe_random
python examples/baselines.py --games 40 --ussr greedy --usa safe_random   # 同上（薄壳）
python examples/llm_agent.py --show-prompt      # 查看模型会看到什么
python examples/llm_agent.py --games 3          # 用桩模型跑通整个流程
```

三个参考智能体：`random`（下限）、`safe_random`（仍然随机，但拒绝两种立即输棋的动作）、
`greedy`（位置启发式）。它们随包安装：`from twilight.baselines import GreedyAgent, AGENTS`。
`examples/baselines.py` 只是从 `twilight.baselines` 全部 re-export 的薄壳，旧写法（把 `examples/`
加进 `sys.path` 后 `from baselines import GreedyAgent`）照常可用。

每种配对各执 100 局、双边的实测结果（2026-09-30）：`greedy` 对 `random` 胜率 88% / 93%
（执苏联 / 执美国）；`safe_random` 互搏时执苏联赢 58%。`greedy` 对 `safe_random` 在当前引擎
（含 2026-10-08 的重整修复，见"变更说明"）上为 **81.5%**（200 局，种子 7000–7099 双边各一局；
执苏联 79% / 执美国 84%）。修复前的引擎（`515622c`）同一批种子只有 75.5%（2026-10-07 实测）。
差别不在 `greedy`——它从不把 ops 用于重整——而在 `safe_random`：旧引擎的重整不扣 ops，
随机智能体一次重整会掷骰远超预算（这 200 局里共 13,457 次选重整目标，修复后 2,295 次），
白得的掷骰让它更难被打败。
**先手优势真实存在**（对称配对里苏联多赢 8–16 个百分点），请**始终在双方阵营都做评测**。
Qwen3.8-27B 零样本（文本视图，不开 thinking）对 `greedy` 双边 4 局 0 胜、首轮合法率 98.7%
——对大模型而言合法性不是问题，棋力才是。

两个 `safe_random` 对局平均能打到第 7 回合并进入最终结算；只要有一方是纯 `random`，对局
往往在第 1–2 回合就结束，因此它不是个好标尺。

一条曾经写在这里、被标为"真实结论，不是 bug"的结论需要撤回：此前测得 `greedy` 并不能稳定
战胜 `safe_random`（40–55%）。真实原因是 Nuclear Test Ban 事件把 DEFCON 方向写反了——`greedy`
乐于打出自己和中立牌的事件，在 DEFCON 2–3 时被这张本应是"安全牌"的卡直接判负，而只按 DEFCON
标签过滤的 `safe_random` 反而躲过。248 个测试和随机对局不变量检查都没有发现它；发现它的是一个
会解释自己理由的大模型智能体（它说"事件会把 DEFCON 改善到 4"，引擎却判它输，矛盾一眼可见）。
现在 `tests/test_defcon_cards.py` 对全部 110 张卡核对事件处理函数的 DEFCON 方向与卡牌数据
（`defcon_change`）一致。

如果你要自己写大模型循环，有一个解析细节值得记住：**动作 key 里含空格**
（`country:West Germany`）。用空白切分模型回复会把 key 截断，把本来正确的答案变成非法答案
——在修好之前，这**静默拒绝了 27% 的有效回复**。请改成对 `decision.legal_keys` 做匹配，
参见 `examples/llm_agent.py::extract_key`。另一个同类问题：菜单是编号的，模型经常回答
`ACTION: [3]` 而不是 key——不接受编号会把 82% 的首轮回复判成非法（Qwen3.8-27B 实测），接受后
合法率 99%。

## 目录结构

```
twilight/
  data.py         不可变的 Country / Card 记录与索引，从 data/*.json 加载
  state.py        GameState：唯一的事实来源
  rules.py        控制判定、地区计分、政变、重整、influence 放置合法性
  spacerace.py    8 格太空竞赛轨道（豪华版数值）及其四项能力
  decisions.py    封闭动作词表与 Decision 对象
  engine.py       整局游戏作为一个生成器；卡牌事件所依赖的 API
  events/         每张卡一个处理函数，按卡名注册
  observe.py      state -> 单个玩家可以知道的信息（含记牌信息）
  encode.py       Observation -> 供学习型策略使用的 numpy 数组
  render.py       Observation -> 供大模型使用的文本
  record.py       对局记录 + 智能体决策理由通道
  baselines.py    random / safe_random / greedy 智能体与对局运行器（`python -m twilight.baselines`）
  env.py          reset/step 封装与奖励模式
tools/
  random_play.py  带不变量检查的随机对局压力测试
  demo_views.py   并排展示两种视图
  play.py         终端交互对局（人类 / 观战 / 记录）
  viz.py          导出自包含 HTML 棋盘与整局回放
examples/
  baselines.py    薄壳：从 twilight.baselines re-export，兼容旧的 `from baselines import ...`
  llm_agent.py    提示词循环、非法输出重试、key 提取
tests/            965 个测试（tests/cards：逐卡测试）
docs/
  known_gaps.md   哪些地方**没有**忠实实现，以及原因
```

## 规则忠实度

全部 110 张卡都实现了事件。各项常量都对照 **2015 版 GMT 豪华版规则书**和**官方 FAQ v5**
做了核对，并与四个独立的开源实现做了交叉验证；2026-12 又与开源引擎 DeepStruggle 逐决策对照了四轮（见「变更说明」）。以下这些细节是实现中常见的错误点，这里是
正确的：

- **太空竞赛**用的是豪华版数值，不是一/二版（一二版把 6–8 格的名称和能力调换了，且
  Lunar Orbit 给 4/2 分）。能力只归**第一个**到达该格的玩家，对手到达同格时立即取消。
- **DEFCON 限制同时适用于重整，不只是政变**，并且东南亚计入亚洲。旧版棋盘上印的轨道漏掉了
  重整，那是错的。
- **军事行动是取净差**：双方都未达标时只结算差额，而不是各自的缺口分别结算。
- **优势 (Domination) 需要国家数**和**战场国数都多于对手**，还必须至少控制一个战场国和一个
  非战场国。棋盘附带的计分速查卡印得不完整。
- **influence 放置的可达范围是快照**，在行动轮开始时确定，所以本轮放下的 influence 不能
  向外接力去够到更远的国家。
- **重整失败会让进攻方自己损失** influence——骰子对抗是对称的。
- **每次重整掷骰消耗 1 点 ops**：4 点牌最多掷 4 次（可重复选同一国，也可随时 pass）；中国牌只有在每次都选亚洲国家时才多给第 5 次。
- **卡面指定区域的免费政变**（Junta、Ortega、Tear Down This Wall）不受 DEFCON 地理限制、也不计入
  军事行动要求，但在战场国仍然会降低 DEFCON（Nuclear Subs 生效时美国的免费政变不降）。Che 的政变不算免费政变，计入军事行动。「视同打出 N 点牌」类事件是常规行动：计入军事行动，受 DEFCON
  地理限制。
- **最终结算**结算所有地区，排除东南亚（已包含在亚洲内），并且控制欧洲依然直接获胜。
- **对方事件先结算时，Ops 用法在事件之后才选**：打出带对方事件的牌用于 Ops，由 phasing player 决定先后
  （R 5.2）；选事件先，就在事件结算之后、看着它留下的 DEFCON、版图和手牌，再选放影响力 / 政变 / 调整。
- 美国初始布置是 25 点 influence，**包含加拿大 2 点**——这一点很容易漏。

### 已知缺口

剩余的简化、书面来源缺失或有两种读法处采用的裁定（用户 2026-11-25 与 2026-12-03 至 12-10 的裁定）以及尚未覆盖的内容（太空竞赛逐格
数值已按 GMT 20 周年版规则书的轨道图核对），都列在 `docs/known_gaps.md` 里。**没有任何东西是被静默近似掉的**——`Game(strict_events=True)` 会对任何没有
处理函数的卡直接抛异常，测试套件也断言了完整覆盖。

卡面写着"在对手的下一个行动轮……"的条款走的是通用**延迟触发**机制
（`GameState.defer` / `Game._fire_deferred`），而不是逐卡打补丁；We Will Bury You 可被取消的
胜利点数、以及 Missile Envy 的强制出牌都用的这套机制。

## 变更说明

**2026-12-10：规则对齐合并进 main（合并提交 `1ff530e`）——先读这一条。** 下面 2026-12-03 至 12-10
的四个条目（原在分支 `rules/ops-after-event`，37 个 commit，每条裁定一个 commit）现已全部在 main 上。

- **变了什么**：① 对方事件先结算时，Ops 用法（放影响力 / 政变 / 调整）在事件结算之后才选（R 5.2）；
  ② 规则书、FAQ 与印刷牌面可以有两种读法处的另外 23 项规则改动，由用户逐条裁定（另有若干裁定维持原做法，以测试钉住），涉及免费政变与 Nuclear Subs、Che、
  Red Scare/Purge 与 Latin American Death Squads 立即进弃牌堆、Ops 修正的合并顺序、对方事件的先后与条件判定、
  此刻不能发生的事件、无目标的调整、Puppet Governments / Latin American Debt Crisis 可提前停止、Star Wars、
  Flower Power、Grain Sales 与 UN Intervention、Missile Envy、区域加成、洗牌时刻与手牌公开、Defectors、
  陷阱与额外行动轮。逐条见下面各条目与 `docs/known_gaps.md`。
- **依据**：先看规则书（R）、FAQ v5 与印刷牌面；书面来源有两种读法时按用户裁定，并选与开源引擎 DeepStruggle
  相同的读法，使两个引擎能在同一套规则下互为对手。两引擎在同一局面逐个决策对照了四轮（每轮千局到万局级），
  第四轮后对照找到的规则分歧全部一致，只剩两处已知差别：Star Wars 本身何时可当事件打出（本引擎要求弃牌堆里有
  此刻能发生的事件），以及古巴导弹危机「取消」的询问时点（结果等价）。
- **接口**：动作词表（237 个 key）与扁平观测（3,081 维）不变；决策里多了一些选项（`use:event`、`pass` 等），
  观测新增 `opponent_known_cards`；新 API 见 2026-12-09 条目。测试 961 通过、4 跳过。
- **与旧对局记录的兼容性**：在 `544e59a` 及更早版本上录下的 `(seed, history)` 在本版本上几乎都会分叉：
  第一项改动后原样重放的只有 0.3%（6,200 局抽样）；即使用转换器把旧决策映射成新决策，第二轮裁定后也只有约 53%
  能精确重放，之后两轮还会更低。**重放旧历史请检出 `544e59a`**；在旧引擎上生成的数据和训练的模型，
  需要时应在新引擎上重新生成。

**2026-12-10：与 DeepStruggle 引擎剩下的三条分歧裁定（行为变化，分支 `rules/ops-after-event`）。**
第二次两引擎万局对照剩下三条规则分歧，由用户逐条裁定，测试见 `tests/cards/test_mech_rule_alignment_3.py`。

- **Quagmire / Bear Trap** 遇上额外的行动轮（太空第 8 格、North Sea Oil）：这一轮可以放弃，与不在陷阱中时相同——不弃牌、不掷骰、陷阱仍在。
  欠着 Missile Envy 的额外行动轮也可以放弃，Missile Envy 继续欠着。
- **Defectors** 只在美方头条它时先于对方头条结算（用来取消苏联头条）。苏联头条它时按 Ops 正常排序，
  因此美方头条的 SALT Negotiations / Star Wars 先结算，取不回它。
- **维持现状并以测试钉住**：美方用 Missile Envy 换来苏联的战争牌、用于 Ops 时，Flower Power 给苏联 2 VP（对照所用的 DeepStruggle 副本改成了同样做法）。

- **决策**：额外行动轮里陷阱的问题多一个 `pass`；欠着 Missile Envy 的额外行动轮多一个选牌问题（Missile Envy 或 `pass`，原来不问直接打出）；头条顺序如上。**动作词表与编码**：不变（237 个 key，3,081 维）。
- **历史记录**：被陷阱困住或欠着 Missile Envy 的一方走到额外行动轮、或苏联头条 Defectors 而美方头条 Ops ≥ 2 时，此前录下的历史在此分叉。

**2026-12-09：第二轮规则裁定与 DeepStruggle 引擎对齐（行为变化，分支 `rules/ops-after-event`）。**
把两个引擎放进同一局面逐个决策比较，又找出一批分歧，由用户逐条裁定。每条一个 commit，测试见
`tests/cards/test_mech_rule_alignment_2.py`（维持现状的裁定也有测试钉住），`docs/known_gaps.md` 逐条列出。

- **Red Scare/Purge、Latin American Death Squads** 打出后立即进弃牌堆（标题无下划线，R 2.2.5 / 7.3），效果持续到回合末；
  因此同回合可被 SALT Negotiations / Star Wars 取回，回合中途洗牌会洗进去。双方同回合都打出时两次都生效。
- **Ops 修正**先合并再保底 1（R 7.4）：Red Scare/Purge + Vietnam Revolts 下 1 点牌全用在东南亚 = 1；
  Containment + Red Scare/Purge 下「视为 4 Ops」= 4。
- **对方事件**：只要前提满足就让出牌方选先后，事件自身条件在结算时判定（R 5.2）：先做 Ops 可能使它发生或不发生；
  不满足时星标牌进弃牌堆、不移出。
- **己方 / 中立事件此刻不能发生**时也可以当事件打出（无效果，R 7.1、FAQ #100），星标牌进弃牌堆。
  手里没有别的牌时 Ask Not 照样发生。
- **调整**：没有合法目标时也可作为出牌用法（选了等于放弃点数）。
- **Puppet Governments** 可以在任意一点后停止。
- **Latin American Debt Crisis**：苏联可以只翻倍一国，也可以一国不翻（至多两个不同的国家）。
- **Star Wars** 可以取此刻事件不能发生的牌（无效果）。
- **Flower Power** 对经 Missile Envy / Star Wars 发生的战争牌事件也给 2 VP，并且这 2 VP 与战争牌自己给的 VP
  合并为一次净值结算，再判 20 VP。
- **Grain Sales to Soviets** 在头条阶段抽到 UN Intervention 必须退回（FAQ #32）。
- **维持现状并以测试钉住**：先结算的事件改变本方修正时之后的 Ops 按新值；
  事件给的政变之前先问是否取消古巴导弹危机；被 Grain Sales 拿走又退回的 Missile Envy 仍强制；
  经 Grain Sales 打出的 SALT 不能取回 Grain Sales。

- **决策**：只在已有决策里增加选项——更多出牌用法问题里有 `use:event`、无目标的 `use:realign`、Puppet Governments
  与 Latin American Debt Crisis 翻倍中的 `pass`、Star Wars 可选的牌更多——并少一个问题（头条 Grain Sales 抽到 UN Intervention）。新结果写进日志。
- **动作词表与编码**：不变（237 个 key，扁平编码 3,081 维）。Red Scare/Purge、Latin American Death Squads 现在同时出现在
  `effects` 通道和弃牌堆（或之后所在的位置）；这类牌回到抽牌堆或对方手中时 `unseen` 把它算作未知。
- **API**：`Game.raw_ops`、`card_raw_ops`、`ops_with_bonus`；各 Ops 辅助函数的 `raw_ops=`；`register(condition=...)` 与
  `events.can_trigger`（与 `playable_if` / `is_playable` 并列）；`Game.add_influence(allow_pass=...)`；`GameState.flower_power_due`。
- **历史记录**：此前录下的动作历史，在出现上述任一情形处分叉；立即进弃牌堆的牌会改变之后的洗牌。

**2026-12-03：十条规则裁定与 DeepStruggle 引擎对齐（行为变化，分支 `rules/ops-after-event`）。**
规则书、FAQ 与印刷牌面可以有两种读法的十处，用户裁定按开源引擎 DeepStruggle 的做法，便于两个引擎在同一规则下
互为对手、统一训练。每条一个 commit，测试见 `tests/cards/test_mech_rule_alignment.py`，`docs/known_gaps.md`
的裁定一节逐条列出。

- **Nuclear Subs** 也豁免免费政变（Tear Down This Wall）。
- **Che** 的政变计入军事行动（不算免费政变）。
- **Latin American Death Squads** 同一回合双方都打出时两次效果都生效。
- **Defectors**：只要事件在苏联行动轮发生，美方 +1 VP，不论由谁的牌触发（含 Five-Year Plan、Grain Sales、Star Wars）。
- **Missile Envy** 无牌可拿时照样交给对方并强制下一轮用 Ops 打出；换到的己方 / 中立事件此刻不能发生时无效果（不再改用 Ops）。
- **区域加成**（China Card、Vietnam Revolts）从一开始计入预算：最后一个基础点可与加成点合付一次 2 点的放置。
- **Grain Sales to Soviets** 抽到的苏联牌可以配合美方手中的 UN Intervention 打出。
- **洗牌**在抽牌堆抽空的当下进行，并且此刻双方手牌对对方公开（Our Man in Tehran 抽空时只公开苏联手牌）。

- **决策**：新增一个是/否问题「Play UN Intervention from your hand with <card>?」，在 Grain Sales 的「play it?」
  之后、且只在可行时出现。放影响力与调整的 `remaining` 从一开始就包含区域加成。
- **词表与编码**：不变（237 个 key，扁平编码 3,081 维）。观测新增 `opponent_known_cards`；已有的 `opponent_hand`
  通道除了「在场的牌整手公开」之外，也放这些牌。
- **历史记录**：此前记录的动作序列在出现这十种情形的地方会分叉；洗牌时刻不同会改变之后所有的抽牌。

**2026-12-03：对方事件先结算时，Ops 用法在事件之后选择（行为变化，分支 `rules/ops-after-event`）。**
R 5.2 规定：打出带对方事件的牌用于 Ops 时，由 phasing player 决定事件在 Ops 之前还是之后发生。此前引擎先定
Ops 用法（放影响力 / 政变 / 调整），再问先后；于是事件降低 DEFCON 之后，玩家仍可能被事件前定下的政变绑住。
现在选「事件先」时，用法在事件结算之后才选（用户裁定，2026-12-03）。测试见
`tests/cards/test_mech_ops_after_event.py`。

- **决策**：带对方可触发事件的牌，用法决策里多一个 `use:event`（事件先），与各 Ops 用法（Ops 先、事件后）、
  太空竞赛（不触发事件）并列；原来单独的是/否问题 "Resolve the event before your operations?" 取消。事件结算后
  再出一个用法决策（`context["after_event"] = True`），只列此刻合法的 Ops 用法；只剩一种时不问。在这次选择之前，
  若受古巴导弹危机约束且可以政变，可再次选择取消危机。自己的牌、中立牌、太空竞赛、头条、「Ops 先」路径不变。
- **词表**：不变，无新 key、无新决策类型；`use:event` 在对方牌上有上述新含义。扁平编码不变。
- **基线**：`greedy` 对「对方事件先」的估值等于它最好的 Ops 用法（打平，先后仍随机，与以前相同），事件后重新
  估值选用法；`safe_random` 不再把「对方事件先」视为比「事件后」更危险。
- **历史对局不可重放**：在 `544e59a` 及更早记录的动作历史，只要有一次「对方牌用于 Ops 且事件可触发」，在本版本上
  就会分叉，几乎每局都有。

**2026-11-25：规则审计（行为变化，分支 `rules-fix`）。** 对照豪华版规则书、FAQ v5、卡面原文，
以及书面来源缺失处由用户给出的裁定，修复了下列问题。`tests/test_engine_rules_fix.py`（按条目命名）
和逐卡测试 `tests/cards/`（455 个）固定了这些行为；裁定与剩余简化见 `docs/known_gaps.md`。

- **终局**：VP 达到 ±20 立即结束（以前太空竞赛、Yuri and Samantha 等路径漏判）；游戏结束后不再发出
  任何决策；回合末先做军事行动检查再判持计分牌；第 10 回合末（China Card 的 1 分、终局计分）达到 20
  不算即时胜利，终局计分中途不截断。
- **DEFCON 1**：政变导致时由 phasing player 判负（以前判政变方），古巴导弹危机除外。
- **行动**：「视同打出 N 点牌」类事件按常规行动处理（吃 ops 修正、受 DEFCON 地理限制、计入军事行动）；
  卡面指定区域的免费政变/调整无视 DEFCON 地理限制（实际影响 Tear Down This Wall）；调整目标国必须有对方
  影响力；实现了 Vietnam Revolts 的东南亚 +1；放置可达范围取行动轮开始时的快照。
- **太空竞赛**：实现第 6 格回合末弃持牌；Man in Earth Orbit 让持有者看到对方头条；Space Station /
  North Sea Oil 合计 8 个行动轮（不会变成 9）、回合中途生效、额外的第 8 轮可以放弃。
- **卡牌**：Warsaw Pact 不再提供保护；Shuttle Diplomacy 只作用于亚洲/中东计分卡、整个剔除被扣战场国（由美方选择）、
  终局计分和 Summit 不受影响；Formosan Resolution 只在计分时生效；Quagmire / Bear Trap 用修正后 ops、
  无合格牌时不解除且可打计分牌；NATO 防 Brush War、TDTW 后恢复对西德的保护；战争牌邻接修正计超级大国；
  De-Stalinization 可提前停止、可移入苏控国；Five-Year Plan 只触发可打的美方事件；East European Unrest
  只打三个国家；古巴导弹危机须从一国移除 2 点、每次政变前都可取消；Missile Envy 用修正值、按常规行动、
  打出后立即进弃牌堆、强制出牌让位于计分牌；We Will Bury You 的 3 VP 先于美方任何 VP；Flower Power
  计入美方头条的战争牌、不计被禁的战争牌；China Card 不被强制打出（9.8）、不得挤掉必须打的计分牌（9.5）；
  Junta 的调整限一个地区；Che 是免费政变；Nuclear Subs 只豁免用 ops 的政变；Wargames 提供「may」的选择；
  The Reformer 为 4 或 6；NORAD 在本轮 DEFCON 曾到 2 时触发；Grain Sales 抽到 Defectors 可取消尚未结算的
  苏联头条。

- **词表**：不变（扁平编码仍为 3,081 维）。现有 key 的新用法：PLAY_CARD 上的 `pass`（只剩 China Card、
  可放弃的额外行动轮）、REMOVE_INFLUENCE 上的 `pass`（De-Stalinization）、回合末的 DISCARD_CARD（第 6 格）、
  Wargames 与 The Reformer 的 CHOOSE_OPTION、亚洲/中东计分卡中由美方回答的 CHOOSE_COUNTRY（Shuttle Diplomacy 剔除哪个战场国，多于一个时才问）。观测新增 `own_headline` / `opponent_headline`（文本视图多一个
  HEADLINES 段），部分特征语义有细微变化（`can_realign`、`can_place`、`unseen` 通道、Shuttle Diplomacy /
  Formosan Resolution 生效时的地区预览）。
- **历史对局不可重放**：在 `6791b34` 及更早 commit 上记录的动作历史在本版本上会分叉。要从
  `(seed, history)` 重建局面，请保留 `6791b34` 的 worktree 作为 legacy 参照。

**2026-10-08：重整掷骰计入 ops 预算（行为变化）。** 此前 `Game._realign_operation` 从不扣减剩余
次数，一次重整操作可以无限掷骰，直到玩家主动 pass（提示里一直写着"4 roll(s) left"）；中国牌
"全在亚洲 +1"的分支也因此永远走不到。现在每掷一次消耗 1 点 ops，掷满 ops 次后操作自动结束
（可重复选同一国，也可提前 pass），中国牌只有每次都选亚洲国家时才多给第 5 次。卡牌打出、中国牌、
以及给予 ops 的事件（free_operations、Grain Sales 等）都经过这条路径；`events/` 里限定地区的
事件重整原本就计数正确，未改动。新增 `tests/test_realign_ops.py`。

- **谁受影响**：凡是重整中没有及时 pass 的智能体都会超出预算地掷骰。`greedy` 从不选择用 ops 重整，自身走法
  不受影响；但对手（如 `safe_random`、价值网络贪心、部分语言模型）在旧引擎下多得了掷骰，
  涉及这类对手的对局结果会变（例如上面 `greedy` 对 `safe_random` 75.5% → 81.5%）。
- **历史对局不可重放**：在更早 commit 上记录的动作历史，若某次重整掷骰超过预算（或恰好掷满
  ops 次后又跟了一个 `pass`），在本版本上重放会走到不同的决策或非法动作。要重放这些记录或从
  `(seed, history)` 重建局面，请使用修复前的 commit **`515622c`** 作为 legacy 版本，例如
  `git worktree add ../ts-env-legacy 515622c`。
- **基线智能体移入包内**：`examples/baselines.py` 的内容移到 `twilight/baselines.py`，pip 安装后
  即可 `from twilight.baselines import GreedyAgent`；`examples/baselines.py` 保留为 re-export 薄壳。

## 游戏数据与授权

代码采用 MIT 许可（见 `LICENSE`）。

**数据是什么。** `twilight/data/map.json` 与 `twilight/data/cards.json` 是《冷战热斗》豪华版
公开游戏事实的结构化记录，也就是印刷版牌面和规则书上的信息：84 个国家的稳定值、是否战场国、
所属地区（含东欧、西欧、东南亚）和邻接关系；110 张卡的编号、名称、Ops、阵营、时代、是否在
事件后移出游戏（星号）、计分地区、能否作头条、能否留在手中，以及事件固定造成的 DEFCON 变化。
另有两处是本项目自己的内容：`summary` 是为每张卡的事件写的一句简述，供文本视图和工具显示，
不是卡面原文，也不替代卡面，规则以引擎和 `tests/cards/` 的逐卡测试为准；`board_cell` 是可视化
用的示意布局，不是棋盘美术的复制。

**核对到什么程度。**

| 核对 | 范围 | 结果 |
|---|---|---|
| 与 DeepStruggle（另一独立的 Twilight Struggle 实现，MIT 许可）的卡牌与地图数据逐项程序化比对 | 110 张卡的编号、名称（忽略大小写与标点）、Ops、阵营、时代、是否移出、是否计分牌；84 个国家的稳定值、战场国、所属地区、邻接，及两个超级大国的邻接；共 1,108 项 | 0 处不一致；邻接表对称，共 84 国、29 个战场国、121 条邻接 |
| 两个引擎逐决策差分（同一串决策在两边重放） | 10,000 局、约 250 万个决策点 | 合法动作集合 99.94% 一致，结算后局面 100.00% 一致；余下差异都归因到规则读法或表示方式，已逐条裁定（一条按裁定保留为已知差别），没有一处来自卡牌或地图数据 |
| 逐卡行为测试 | 110 张卡，`tests/cards/` | 期望值依据豪华版规则书（条目号）、FAQ v5 和卡牌事件；规则书与 FAQ 没有明说的地方是项目裁定，记在 `docs/known_gaps.md` |

上表之外的字段（能否作头条、能否留在手中、头条先结算、可选牌标记、事件固定的 DEFCON 变化）
没有独立数据源可比，由逐卡测试和差分测试间接覆盖。我们没有拿实体牌逐张核对。

**授权。** 《冷战热斗》（*Twilight Struggle*）及其卡牌文字、棋盘和美术的版权与商标归
GMT Games 及设计者所有。本项目与 GMT Games 没有隶属关系，也未获其认可。本仓库不包含卡牌
文字与美术；MIT 许可只适用于本仓库的代码和自写内容，不涉及游戏本身的任何权利。
