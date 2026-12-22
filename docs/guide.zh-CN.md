# Manufacturing Agent 中文指南

[仓库首页](../README.md) · [下载中英双语演示](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/demo.zip) · [分批与排序原理](planning.md) · [匿名 STEP 分析](step.md)

## 100 款水杯的局部修正与排产

打开 [交互模拟器](../index.html)，点右上角「中文」，再点「查看修正对比」。默认选中的 026 号订单可以直接对比接合面。切换「修正前」和「修正后」，查看三维模型、批次、机台排程和订单完工时间。新版[英文视频](../media/100-bottles-en.mp4)在 01:29 开始讲修正，01:57 展示复验和重新归组，03:49 比较两次合批排产。

原始 100 个 STEP 装配体保持不变。本实验在其中 8 个副本上把杯身肩部接合外径缩小 0.8 mm，模拟生成偏差。原先的 9 项待复核差异没有被判定为错误。基于已有零件归族结果，程序量取本杯瓶颈和同平台合格件，仅在允许修改且参考一致时调整局部半径。测试要求外径偏差在 ±0.10 mm 以内，环宽至少 1.90 mm。这些数值只用于本实验。

026 号的肩部外径从 [47.2 mm](../examples/refinement100/before/O026.step) 修到 [48.0 mm](../demo-data/refinement100/cad/after/O026.step)，内径保持 44 mm，接合环宽由 1.6 mm 增到 2.0 mm。系统重新读取导出的 STEP，核实其他零件的几何和位置，重新比较 432 个实体。P108 并入 B002，与 001、038、042、098 号的杯身一起生产。026 号订单从 11:39 提前到 10:23 完工。

| 同一合批策略 | 修正前，假设对照 | 修正后 |
| --- | ---: | ---: |
| 制造作业数 | 97 | 89 |
| 杯身工位换型次数 | 44 | 36 |
| 杯身工位准备时间 | 176 分钟 | 144 分钟 |
| 全部订单完工 | 14:19 | 13:47 |

固定设备和合批规则，仿真总工期缩短 **32 分钟**。修正使分组恢复至原始无偏差样本的水平。因整批同时出站，[逐单结果](../demo-data/refinement100/orders.csv)显示 59 单提前、11 单不变、30 单延后。视频里另一个数值 236 分钟来自修正后逐件与合批生产的比较。修正前的超差方案仅用于仿真，工期不含设计修正和工程复核耗时。

用 Python 3.9 或更高版本执行 `python3 scripts/compare_refinement.py --out runs/comparison` 可以离线复算四套排程。若需从 STEP 开始复现，安装依赖后执行以下命令，用新的输出目录保存结果。

```bash
./scripts/setup.sh
./agent refine100 --out runs/refined
```

打开 `runs/refined/index.html` 查看交互报告。[修正记录](../demo-data/refinement100/cad/report.json)保留每次测量、依据和截面。此命令限于本套合成瓶身模板，使用存档的功能归族和本地几何规则，不调用在线模型。

## 五杯参数化案例

五张订单各要 100 个水杯。C 款旅行杯的杯口实测为 62.7 mm，杯盖、密封圈和订单指定的接口却都是 63 mm。程序会找出可参考的同平台产品，检查客户是否允许修改，重新建模并复核尺寸，最后生成分批计划和逐单物料清单。

## 观看回放

下载 [demo.zip](https://raw.githubusercontent.com/Xia12121/cad-production-sequencing/main/demo.zip)，解压后双击 `demo.html`，可切换中文和英文。页面回放已完成的实验，查看时无需安装 Python、填写密钥或调用模型。要处理新订单或重新计算，请使用下面的命令行工具。

| 样例记录 | 可以核对的内容 |
|---|---|
| [五杯 STEP 实验](../demo-data/step-demo/) | DeepSeek 调用工具 5 轮。C 款杯口由 62.7 mm 修正到 63 mm，500 件产品共涉及 21 个作业批次。 |
| [客户锁定尺寸](../demo-data/lock-check/) | C 款要求保留 62.7 mm，与既定装配规格冲突，整批转人工复核。 |
| [离线规则对照](../demo-data/rules/) | 同一组水杯参数下，规则程序得到相同的修复记录、物料清单和生产顺序。 |
| [匿名 STEP 分析](../demo-data/blind20/) | 20 款水杯共 87 个实体，34 种形状中有 23 种跨款重复。 |
| [接口标准化评估](../demo-data/feedback/) | 对一款允许变更接口的产品估算收益，原设计保持不变。 |

要对照 C 款的模型，可以在 CAD 软件中打开[原始 STEP](../examples/step/C-before.step) 和[修复后的 STEP](../demo-data/step-demo/C-after.step)，并参考[尺寸和修复记录](../demo-data/step-demo/refinement.json)。

## 安装与运行

以下命令使用 Bash。复现实验的环境为 Linux x86_64、Python 3.12、CadQuery 2.6.1。需要 Git 和 uv，或 Git 和具备 venv 支持的 Python 3.12。首次安装需要联网获取 [锁定版本的依赖](../requirements.lock)。如果已经克隆仓库，只需在仓库根目录执行 `./scripts/setup.sh`。

```bash
git clone https://github.com/Xia12121/cad-production-sequencing.git
cd cad-production-sequencing
./scripts/setup.sh
```

### 使用 DeepSeek 运行五杯实验

默认模型为 `deepseek-v4-pro`。调用 DeepSeek API 会产生费用。若当前终端尚未设置 `DEEPSEEK_API_KEY`，可在 Bash 中执行以下命令，按提示输入密钥，输入时屏幕不会显示密钥。

```bash
read -rsp 'DeepSeek API key: ' DEEPSEEK_API_KEY
echo
export DEEPSEEK_API_KEY
```

运行下面的命令，程序会读取 [5 个具名 STEP 及其配方](../examples/from_step.json)，将结果写入新目录 `runs/step-demo`。模型可通过 `--model deepseek-flash` 切换。

```bash
./agent run examples/from_step.json --out runs/step-demo
```

程序按[官方工具调用协议](https://api-docs.deepseek.com/guides/tool_calls/)发送工具定义、款式编号、任务状态、异常款的客户需求、锁定项、尺寸和候选参照。完整 STEP、数据库和项目文件保留在本地。处理真实订单前请确认传输授权并对文本脱敏。不要把密钥写入订单或提交至仓库。

### 离线运行规则对照

安装依赖后，以下命令无需 API 密钥。它以同样的五款参数在本地生成 STEP，依据结构化的修改权限和几何规则处理异常。它不解读客户的自然语言需求。默认模式调用 DeepSeek 失败时也不会自动切换到离线规则。

```bash
./agent run examples/bottles.json --policy rules --out runs/rules
```

若要让两种策略都读取同一份现有 STEP，运行 `./agent run examples/from_step.json --policy rules --out runs/step-rules`。

### 其他案例

| 命令 | 预期现象 |
|---|---|
| `./agent run examples/bottles.json` | 由 DeepSeek 调用本地工具，按参数化模板生成五个装配体并规划生产。 |
| `./agent run examples/locked.json` | 客户锁定 C 款杯口，生成复核报告并暂停整批排产。预期退出码为 2。 |
| `./agent run examples/feedback.json --policy rules` | 模拟将 F 款接口从 64 mm 调整为 63 mm 的净收益，只给出建议。 |
| `./agent scan examples/blind20` | 仅分析几何，不调用模型，不自动修改或排产。详见 [STEP 扫描](step.md)。 |

`--out` 必须指向尚不存在的目录。重复实验时请更换名称，或省略 `--out` 让程序在 `runs/` 下按 UTC 时间新建目录。终端会显示输出路径。退出码 0 表示生成计划或完成扫描，1 表示运行错误，2 可表示业务复核或命令行用法错误。对于 `run` 命令，请查看本次输出目录中的 `status.json`，只有 `status=planned` 时才有完整的生产计划。

## 读懂结果

进入本次 `run` 的输出目录，打开 `report.html` 查看中文离线报告。对照 `refinement.json` 中的参考件和尺寸，查看 `verified/` 中的模型与 `sequence.csv` 中的顺序。

在仓库根目录运行以下离线检查。第一行需要本地生成的完整运行目录。若只做了规则对照，请将 `runs/step-demo` 换成 `runs/rules`。公开的 `demo-data/` 仅保存选定的结果，不包含复检所需的全部文件。第二行运行自动化测试。

```bash
.venv/bin/python scripts/check_run.py runs/step-demo
.venv/bin/python -m unittest discover -s tests -v
```

| 文件 | 用途 |
|---|---|
| `input.json`、`original/` | 原始配方及 STEP 副本。源文件保持不变。 |
| `families_before.json`、`families_after.json` | 平台、功能、家族和具体规格四层分组。覆盖率按款数算，数量按订单件数算。 |
| `refinement.json`、`status.json` | 每个问题的约束证据、变更、复核原因，以及模型轮数和 token 使用量。 |
| `verified/`、`refined.json` | 通过本批几何检查的 STEP 和可再次运行的配方。整批复核时不输出最终配方。 |
| `sequence.csv`、`plan.json`、`bom.json` | 工序批次、三种策略的成本与逐批明细、逐单物料与处理清单。 |
| `trace.jsonl`、`memory.sqlite` | 工具调用事件、前后参数、逐件几何、分组和决策。数据库按次隔离，不会沿用其他批次的设计。 |

`scripts/check_run.py` 会重新读取原始与修复后的 STEP，核对非目标零件、参考证据、家族、数量、批次、BOM 和数据库完整性。成本复算使用同一规划器。运行记录包含订单需求和设计信息，请按项目数据保存。

## Agent 如何做决策

1. `inspect_orders` 生成或读取具名的水杯 STEP，测实体、杯身、杯口、杯盖与密封圈。已有 STEP 还要与参数化模板核对，防止把尺寸相同但结构不同的零件合并。
2. `discover_families` 按材料、尺寸和目标接口分平台。功能和款式用来查找候选，实际合批使用更细的制造规格。杯口和密封圈要满足公差与局部径向间隙。
3. `lookup_evidence` 读取异常款的需求、锁定字段、接口要求以及同平台原始合格件。只有原始批次中通过检查的设计才能充当参考件。
4. DeepSeek 可选 `repair_interface` 或 `request_review`。程序限制一次只能修一个孤立偏差，只允许已授权的杯口或密封圈，修改值必须等于接口标称值。客户锁定、缺少参照、没有授权、多个同时异常均转复核。模型可以根据需求拒绝修正。自然语言不会自动变成可靠的工程约束，重要条件必须另填 `locked`。
5. CAD 工具在临时目录重建装配并读回，检查非目标件的几何和颜色。遇到跨平台积分舍入差异会重载实体做双向布尔差集。验证失败时丢弃临时件，可纠正被拒绝的参数请求，实际几何验证失败则只允许复核。任何未决问题都会阻止整批排产。
6. `plan_production` 由本地算法按工序分批、比较顺序与估算换型费用，额外评估用户明确接受的备选接口。成本建议不直接改 CAD。见[排产模型和假设](planning.md)。

五杯示例中，输入已经声明 63 mm 的目标值。程序检出异常，筛出 A 和 B，模型在修复和人工复核之间选择，并指定 A 为参考件。工具检查参考资格并记录编号，按 C 自身的标称值重建。选 B 也会得到相同的几何。此案例说明工具调用流程能够运行，尚不足以证明模型提升了修复质量。

每轮只向 DeepSeek 提供当前可用的工具。它无法发起 shell 命令、自定输出路径或执行新程序。默认 12 轮，较多异常可调整 `--max-rounds`（1–100）。轮数用尽时保留日志、停止运行。

## 使用自己的数据

复制 [examples/bottles.json](../examples/bottles.json) 并修改 `products`，每个对象代表一款。长度单位为毫米。每批允许 1 至 100 款，几何模板只适用于这类直立圆柱水杯。

| 字段 | 约定 |
|---|---|
| `id`、`qty`、`prompt` | 唯一编号、正整数数量、原始客户需求。编号以英文字母或数字开头，其余字符也可用下划线和连字符。 |
| `material`、`diameter`、`height` | steel 或 plastic，杯身直径 55–110，高 120–300。 |
| `neck`、`gasket`、`target` | 生成的杯口尺寸、密封圈公称规格、要求的杯盖和杯身接口规格。三者至少为 45，至多为杯身直径减 4。 |
| `lid`、`finish`、`accessory` | straw/screw/flip，none/matte/powder/graphic/logo，none/sleeve。图案为研究模板，打印图案与套筒重叠会报错。 |
| `auto_repair`、`locked` | 可自动修正的参数列表，默认空。锁定字段优先，锁定 interface 可禁止两个接口参数的修改。 |
| `alternatives`、`custom_id` | 可评估的备选目标口径列表，默认空。图案或配件定制编号默认等于订单编号。 |
| `source_step` | 可选，指向清单所在目录下的具名 STEP。必须提供匹配的模板参数。只分析不含配方的 STEP 时使用 scan。 |

顶层 `settings` 支持修改公差、换型时间和费率。模板尺寸范围属于初筛，实际几何仍要通过建模与验证。输入仅限可信本地文件，原生 CAD 解析没有针对恶意输入提供完整沙箱。

## 验证范围

- 代码基于同一研究项目已有的 CadQuery 水杯模板、匿名 STEP 几何分析和合成样本。可编辑模板与匿名 20 款为两个不同的样本集。
- 五杯实验按每款 100 件、单条可重配产线比较。默认逐单 348 分钟，分批 162 分钟，组内优化 159 分钟。大部分差异来自设定的跨工序重置成本。这些是模拟换型时间，不代表现场实测。
- 本工具没有验证防漏、保温、运动、实际螺纹或产线产能。其他产品需要相应的工程模板和测量规则。
