# 观爻 · 增删卜易

**Guanyao 0.5.0** 是依据《增删卜易》整理的本机六爻工具：引导记录三枚硬币的六次结果，自动排盘，检索有出处的正文规则和卦例，再通过使用者自己的兼容 Chat Completions API 综合解释。软件默认仅供本机访问。

没有配置API时，可以完整使用起卦记录、排盘、知识检索和原文回查；综合解释会明确提示配置状态。程序计算事实、原书资料与模型判断分别展示，保留引用和历史，支持Markdown及JSON导出。

![观爻起卦引导预览](docs/screenshots/home-0.5.0.jpg)

[查看模型设置页预览](docs/screenshots/settings-0.5.0.jpg)。界面使用本地资源与系统字体，没有外部字体或运行时Node依赖。背景制作方式见[视觉素材说明](docs/visual-assets.md)。

[下载 Mac 独立程序（Apple Silicon）](https://github.com/totorog/guanyao/releases/download/v0.5.0/guanyao-0.5.0-macos-arm64.zip)　·　[下载完整源码包](https://github.com/totorog/guanyao/releases/download/v0.5.0/guanyao-0.5.0-source.zip)　·　[0.5.0 更新说明](docs/release-0.5.0.md)

## 界面与交互

起卦区以水墨夜山、金色流光与水面涟漪构成互动舞台，表单与解读使用宣纸色阅读面板。移动指针会带来轻微层次变化，点击山水空白处产生涟漪；八卦展示盘支持拖动旋转，也可先聚焦后使用左右方向键每次转动15度，按Home或“归位”恢复。展示盘的角度只影响视觉，不改变实际六爻。

录入步骤提供三枚可以点选的铜钱：对照实际投掷朝上的结果，每枚首次点选为正面，再点切换反面。三枚都选好后仍需点击“记录本次”；录满六次后才继续核对卦象。也可直接输入“正正反”等文字。**页面不会随机生成硬币面，也不会把装饰动画当作起卦结果。**

起卦山水区右下角“暂停背景”可切换静观模式，偏好保存在当前浏览器。系统开启“减少动态效果”时默认静观；关闭背景后仍可手动转盘和录入。装饰画布不遮挡表单，页面切至后台会暂停绘制，移动端减少粒子数量。

桌面使用侧栏导航，手机使用底部五项导航。六次录入显示进度、当前爻和可返回的步骤；结果页提供综合解读、六爻排盘、原书与卦例的快捷跳转。典藏提供常用检索入口，卦录支持按问题、卦名和日期筛选最近 200 条记录。

六次录入后会并排显示本卦和变卦，朱色标记动爻。切换录入方式时，各自的草稿保留在当前页面内，刷新或开始新卦会清空草稿。点击解读中的引用可查看原书对应页。分享包内置逐页文字。源码版导入匹配的 PDF 后还可切换原图。

![合成投掷示例与动爻预览](docs/screenshots/cast-0.5.0.jpg)

## 独立程序与 API 配置入口

提供包含Python和依赖的Mac Apple Silicon独立程序，下载后解压运行`Guanyao.app`；使用者无需安装开发环境。模型配置可通过`http://127.0.0.1:8765/settings`直接打开，端口以实际启动地址为准。你可以填写自己的接口地址、模型和密钥，可以点击“保存并测试连接”。

桌面程序把数据保存在当前使用者的应用数据目录，源码版继续使用项目`data/`。各人的密钥和历史独立，发布文件不携带构建者的数据。[独立程序、数据位置与构建说明](docs/desktop.md)。当前桌面包尚未使用 Developer ID 签名或进行 Apple 公证，其他系统可按下方源码方式运行。

## 快速开始

推荐使用 **Python 3.12**。启动器接受3.12及以上版本；目前实际安装与验收使用macOS上的3.12；Windows脚本与Docker配置已提供，但本轮没有Windows实机或Docker运行验收。不需要Node服务、前端构建工具或单独的数据库服务。

解压源码包，进入包含本README的目录。macOS / Linux：

```sh
python3.12 -m venv .venv
.venv/bin/python -m pip install -r requirements.txt
./start.sh
```

Windows PowerShell / 命令提示符：

```powershell
py -3.12 -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.\start.bat
```

macOS安装依赖后也可双击`启动.command`。启动器从8765开始选择空闲端口，并尝试打开浏览器；若浏览器未自动打开，复制终端显示的地址，例如`http://127.0.0.1:8765/`。保持终端打开，按`Control+C`停止。

同一安装目录再次启动会复用已有服务；不同目录的实例通过不暴露路径的安装标识区分，防止误打开另一目录的历史。可指定端口或不自动打开浏览器：

```sh
.venv/bin/python scripts/launch.py --no-browser --port 8765
# 直接打开模型配置页面，可按需改端口
.venv/bin/python scripts/launch.py --port 8766 --settings
```

命令中的`.venv/bin/python`在Windows替换成`.venv\Scripts\python.exe`。

## 配置自己的模型服务

点击导航中的“配置我的 API”、进入“模型设置”，或直接打开本机`/settings`页面，填写服务地址、该服务提供的模型名称和API密钥。例如，服务地址可为`https://api.openai.com/v1`；也接受兼容服务的完整`/chat/completions`接口地址。接口需要支持文本Chat Completions及本工具要求的JSON输出。

可以单独保存，或点击“保存并测试连接”验证当前填写的配置。连接测试成功只说明接口可用；还应使用一个合成问题完整解卦，核对卦盘、取用、条件与例外、引用、历史与导出。模型返回不符合约定时会显示具体状态并保留程序卦盘，可修改配置或重试。

请求会向配置的服务发送本次问题、必要背景、计算卦盘和相关书摘。**软件没有内置共享密钥；每个人使用自己的模型账户与额度。** 分享包没有个人配置、历史、待解请求或模型返回。

源码版密钥保存在本机`data/settings.json`，独立程序保存于当前用户的应用数据目录（见[位置说明](docs/desktop.md)），页面不回显；仅同一 Chat Completions 接口可以留空沿用原密钥。更换接口时，请填写新密钥或勾选清除后保存，否则原配置不会变动。Unix系统将该文件设为600权限，Windows的实际保护取决于用户目录权限。它是本机文件保护，不是加密保险库。请阅读[安全与隐私](SECURITY.md)。

## 起卦、排盘与解读

1. 准备三枚两面容易分辨的硬币。先明确一件具体事情，说明对象、人物关系与所问范围。
2. 在三步引导中固定“正/反”面向约定。默认以“反”作为原书的“背”；六次保持同一约定。
3. 每次三枚一起抛，记录朝上的三面，例如“正正反”，共六次。第1次为初爻，第6次为上爻；可以修改或撤销误录。
4. 确认实际起卦时间、问题与占事类别。学业等类别要进一步选择具体目的；涉及人物、病占近久或取用歧义时先补齐背景。
5. “先看卦盘”允许背景未齐；“开始AI解卦”通过缺项检查后才请求模型。结果保留主用与辅助观察、日月旺衰条件、动变与应期依据、实际原书引用。
6. 历史保存输入、原始投掷约定、计算卦盘、模型名称、知识库版本、引用与结果；可恢复输入或导出。

也支持已有的六个数值、六次背数，或本卦加动爻。内部一律按初爻到上爻存储，网页上爻在上：

| 原书背数 | 数值 | 含义 |
|---|---|---|
| 0 | 6 | 老阴，发动 |
| 1 | 7 | 少阳，静爻 |
| 2 | 8 | 少阴，静爻 |
| 3 | 9 | 老阳，发动 |

公历换算采用上海时区、节气换月、零点换日；已有排盘可直接填写月建与日干支，手工值优先。这些是程序设置。变爻六亲按**本卦所属宫**确定，动变、空破、暗动、墓绝等保留原书条件，程序不以简单分数替代综合判断。

开发者工具还保留可选的Codex资料转交兼容路径。它只保存待解资料，需要独立的Codex对话读取并导入真实解释；网页服务器不会因此自行运行Codex。普通使用默认配置API即可。

## 知识库与纯文本原文

知识库依据一份205页《增删卜易》PDF整理，书内页码与PDF页码分别标示。当前知识版本见[entries.json](knowledge/entries.json)，与软件版本独立。正文规则、作者反驳的旧说、分歧和附录分别标记。

| 成果 | 入口 |
|---|---|
| 起卦与解卦精简手册 | [阅读](knowledge/起卦与解卦精简手册.md) |
| 205页逐页阅读记录 | [阅读](notes/逐页阅读记录.md) |
| 逐章摘要 | [阅读](notes/逐章摘要.md) |
| 章节覆盖与自动化清单 | [阅读](notes/章节覆盖与自动化清单.md) |
| 校读疑点与分歧 | [阅读](notes/校读疑点与分歧.md) |
| 规则、出处、条件与例外 | [JSON](knowledge/entries.json) |
| 64卦原印与校读对照 | [JSON](knowledge/64卦原图对照.json) |
| 全部正文印刷卦盘 | [JSON](knowledge/secondary_cases.json) |
| 中文检索索引 | `knowledge/knowledge.sqlite3` |
| 逐页原文转录 | `source/text/page-001.txt`至`page-205.txt` |

知识库含394个原文日期语境及452个独立正文印刷卦盘，另有64卦全图；教学假设、复占、日期承接与缺项保留各自来源说明。图形核对不等于全部OCR文字均已人工逐字审定，原印与校读有差异时两者保留。

默认源码包保留知识库、阅读纪要和纯文本转录，**不带PDF或渲染页面图像**。原页窗口可显示纯文本；未提供图像时不显示失效图片。原始整理时的本机审计输出不随分享包发布。

如有权使用同版PDF，可自行添加：

```sh
.venv/bin/python scripts/prepare_pdf.py path/to/book.pdf
```

原PDF会复制到`source/增删卜易.pdf`，输入文件保留；脚本校验是否与知识库基准文件一致，不覆盖纯文本和知识库。需要页面图片时，先自行安装Poppler，再添加`--render`。不同版本不能默认与本知识库一致，当前分享版直接拒绝与基准SHA不同的文件。

## Docker（可选）

```sh
docker build -t guanyao:0.5.0 .
docker volume create guanyao-data
docker run --rm --name guanyao \
  -p 127.0.0.1:8765:8765 \
  -v guanyao-data:/app/data \
  guanyao:0.5.0
```

浏览器打开`http://127.0.0.1:8765/`。容器内监听所有容器网卡是端口映射所需；上面的**宿主映射限定127.0.0.1**。本软件没有公网认证或多人隔离，不要改成公网发布并将其视为有认证的服务。Docker构建上下文采用白名单，排除本机数据、PDF、扫描页和虚拟环境；包含运行所需的原创界面背景。

## 测试与开发

运行应用无需 Node.js。完整测试会使用 Node.js 验证网页的卦象换算与原书跳转，请提前安装。

```sh
.venv/bin/python -m pip install -r requirements-dev.txt
.venv/bin/python -m pytest tests -q
.venv/bin/python scripts/validate_charts.py
```

分享包保留可独立运行的测试，以及明确标记为合成的最小随机样本fixture；不包含原本机历史、AI解释和私人审计输出。云端测试使用临时存储或明确mock，不会证明真实模型已经运行。64卦对照、4096种六爻状态、原书已知项与专项规则用于验证文本一致性，传统卜筮解释不构成对未来事实的验证。

如需修改规则，保留原字、出处、条件、例外与采用/反驳角色，并更新知识库版本。`scripts/sync_knowledge.py`只同步已整理数据到索引，不授予阅读信用。[贡献说明](CONTRIBUTING.md)包含数据与测试要求。

## 生成可分享的源码包

```sh
.venv/bin/python scripts/make_release.py
```

输出到`dist/`：

- `guanyao-0.5.0-source.zip`：可解压运行的源码与知识数据。
- `guanyao-0.5.0-source.manifest.json`：逐文件路径、大小与SHA-256。
- `SHA256SUMS`：ZIP及外部清单的SHA-256。

ZIP内部另有`RELEASE-MANIFEST.json`和`CHECKSUMS.sha256`。静态交互脚本、样式、SVG与背景位图由白名单显式包含。打包器只收明确白名单文件，检查私人绝对路径、疑似密钥、缺失运行资料和代码语法。它不打包`data/`、`output/`、`.venv/`、`.git/`、PDF和扫描页，不读取浏览器或模型账户。相同内容在固定打包时间参数下生成可复现ZIP；可用`SOURCE_DATE_EPOCH`设置时间。

`python scripts/verify_release.py dist/guanyao-0.5.0-source.zip`可在临时目录解压、校验所有文件与清单。使用`--install --smoke`会联网安装依赖并实际启动独立本机实例验收，测试数据留在临时目录。不要把整个工作目录直接压缩分享。

## 接口与数据位置

运行后访问`/api/docs`查看本机接口说明和`/openapi.json`接口定义。主要入口包括排盘`/api/chart`、完整解卦`/api/interpret`、知识检索`/api/knowledge`、模型设置`/api/settings`、连接测试`/api/settings/test`及历史导出。写入请求要求JSON和`X-Local-Client: zsby`，浏览器来源须同源。

首次使用时创建`data/`，保存配置、历史和可选开发者待解资料；这个目录不进入Git或默认发布包。跨平台时间换算的tzdata依赖遵循[Python时区文档](https://docs.python.org/3/library/zoneinfo.html)的建议。

## 许可证与来源

原创代码、文档和本项目原创整理字段采用[MIT](LICENSE)。古籍原文、转录、原印字段、特定数字版PDF和第三方材料的边界见[NOTICE.md](NOTICE.md)。默认不分发扫描版，也不把原扫描版版权擅自授予MIT。第三方依赖遵守各自许可证。

## 构建独立程序

```sh
.venv/bin/python -m pip install -r requirements-build.txt
.venv/bin/python scripts/make_release.py
.venv/bin/python scripts/make_desktop.py
```

脚本从经过隐私检查的源码ZIP构建，输出平台程序ZIP及SHA256清单。Mac实测为arm64；需在各目标操作系统上分别构建，详情见[独立程序说明](docs/desktop.md)。Git仓库保留源代码、文档和知识数据；程序包通过Releases分享。
