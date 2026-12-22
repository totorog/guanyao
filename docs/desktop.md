# 独立程序与模型接口配置

从项目 Releases 下载与你的操作系统和芯片匹配的程序包。当前实测的独立程序是 macOS Apple Silicon（arm64）版；其他平台可以运行源码，或在对应系统上使用下方脚本构建。不要在 Intel Mac 上直接使用 arm64 版。

## Mac 使用

解压 `guanyao-0.5.0-macos-arm64.zip`，将 `Guanyao.app` 放到你自己的应用目录，打开后会启动本机服务并打开浏览器。独立程序内含 Python 和项目依赖，不需要另外安装 Python、Node 或数据库。

侧栏或顶栏中的“配置我的 API”和导航中的“模型设置”均可打开配置页。也可以在程序显示的本机地址后加 `/settings`，例如 `http://127.0.0.1:8765/settings`。填写兼容 Chat Completions 的服务地址、模型 ID 和你自己的 API Key，点击“保存并测试连接”；可接受根地址或完整的 `/chat/completions` 地址。

已保存的密钥只会在同一接口沿用。更换接口地址时，请重新填写密钥，或选择清除本机密钥后保存。

默认从8765开始选择空闲端口。程序运行后关闭网页不会关闭后台服务；可在系统活动监视器中结束 `Guanyao`。源码启动器在终端中按 Control+C 停止。桌面包尚未使用开发者证书签名或进行Apple公证，系统可能阻止运行；正式广泛分发前应由维护者完成签名和公证。

命令行可指定端口并直接打开模型设置页：

```sh
./Guanyao.app/Contents/MacOS/Guanyao --port 8766 --settings
```

设置页与网页共享同一个本机端口。API Key只由后端发送至你填写的服务商；不会出现在网页GET响应、分享包或默认日志中。连接测试只发送一条固定短消息，可能消耗服务商额度。

## 每位使用者的独立数据

独立程序首次启动没有个人密钥和历史，不会加载构建者的源码工作目录。

| 运行方式 | 密钥与历史保存位置 |
|---|---|
| macOS独立程序 | `~/Library/Application Support/Guanyao/` |
| Windows独立程序 | `%LOCALAPPDATA%/Guanyao/` |
| Linux独立程序 | `$XDG_DATA_HOME/guanyao/`，默认 `~/.local/share/guanyao/` |
| 源码 | 项目下的 `data/` |

可用 `GUANYAO_DATA_DIR` 环境变量指定自己的数据目录。文件保护不等于加密；不要上传数据目录。发布包排除个人卦录、待解请求、API配置、源PDF与扫描页，保留知识库和纯文本原文。

## 维护者构建

构建脚本只接收通过隐私检查的源码ZIP，再在临时目录内构建程序，不会把当前工作目录直接交给PyInstaller。它包含页面资源、知识数据和必要依赖，并逐文件检查产物中的私人路径与常见密钥形态。符号链接仅可指向程序包内部。

公开依赖的预编译二进制可能保留其上游CI的通用`runner`构建路径，构建器仅对第三方`.so`/`.dylib`中的这类通用路径作窄范围例外；不允许构建者的个人目录。不会修改第三方已签名二进制来删除调试字符串。

```sh
python -m pip install -r requirements-build.txt
python scripts/make_release.py
python scripts/make_desktop.py
```

必须在目标平台上构建。生成目录为 `dist/`，程序包旁的manifest记录平台、芯片、SHA256以及构建所用源码ZIP的SHA256。公开发布前，仍应实际启动解压后的程序，用临时数据目录验证配置、测试连接、排盘、原文、历史和导出。

打包方式遵循[PyInstaller运行时资源说明](https://www.pyinstaller.org/en/stable/runtime-information.html)。构建依赖从公开PyPI安装，未附带任何服务商凭证。
