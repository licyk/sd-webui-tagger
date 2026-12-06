# SD WebUI Tagger

[English](README.md) | 简体中文

Stable Diffusion WebUI（A1111）与 Forge Neo 的图片打标签、反推描述扩展，由 [Omokage](https://github.com/licyk/Omokage) 驱动。

扩展在 **Tagger** 标签页中嵌入 Omokage 的原生工作台：用任意已安装的 WD tagger、BLIP、GIT、BLIP-2 或视觉对话模型，为单张图片、一批图片、粘贴的图片或服务器上的整个文件夹反推标签与描述；查看结果；把结果作为 caption 写在图片旁边；再用审核过的数据训练自己的 caption 模型。全部在同一个界面里完成，无需另外安装。

## 安装

需要 Python 3.11 或更新版本。

### 方式一：通过 WebUI 安装

1. 打开 WebUI 的 **扩展（Extensions）→ 从网址安装（Install from URL）**。
2. 输入 `https://github.com/licyk/sd-webui-tagger.git`，点击安装。
3. 完整重启 WebUI，依赖会自动安装，随后打开 **Tagger** 标签页。

### 方式二：通过命令行安装

在 WebUI 根目录（包含 `extensions` 文件夹的目录）打开终端，运行：

```bash
git clone https://github.com/licyk/sd-webui-tagger.git extensions/sd-webui-tagger
```

安装后启动或完整重启 WebUI。模型权重在首次使用时下载，默认放在扩展目录下的 `data/models`（可在设置中更改）。

## 使用

1. 打开 **Tagger** 标签页，界面停在 **图片反推（Inspect）**。
2. 拖入图片、粘贴图片、选择文件，或选择服务器上的文件夹；选择模型后开始反推。进度和每张图片的结果会随模型运行实时出现。
3. 处理文件夹时，可以选择图片旁已有 caption 的处理方式：覆盖、保留、仅补空缺，或把新标签放在原内容之前／之后。
4. **模型管理** 可安装、从文件夹导入、校验、删除 tagger 与 caption 模型，并设置每个引擎的设备、精度与注意力实现；**历史记录** 保存每次运行的参数与结果；**训练** 用于审核数据集并训练 caption 模型。

模型首次运行会下载权重，耗时取决于下载速度；之后直接使用已有权重。显存放不下的模型会分块载入，顶栏会显示当前常驻的模型。

## 内嵌部署固定了什么

扩展把 Omokage 挂在 WebUI 自己的服务器上，路径为 `/sd-tagger/`，不会另起 HTTP 服务器。扩展自身的设置在 **设置 → Tagger (Omokage)**：

| 设置项 | 含义 |
| --- | --- |
| 模型目录 | Omokage 保存权重的位置。留空则为扩展目录下的 `data/models`。修改后需完整重启 WebUI。 |
| 反向代理外部地址 | 浏览器实际访问的来源，逗号分隔，例如 `https://example.com/webui`，用于部署在反向代理之后。修改后需完整重启 WebUI。 |

扩展在 Omokage 自身设置中固定的部分：

- **数据目录。** 扩展目录下的 `data/` 保存 `settings.toml`、运行数据库、下载记录与缓存，已由 `.gitignore` 排除。模型不会复制到这里。
- **存储根目录。** 加入 WebUI 自己的输出目录（`outdir_txt2img_samples`、`outdir_img2img_samples`、`outdir_extras_samples` 以及 grid 目录），这样数据集里的图片被移动后，仍能在 WebUI 实际写入的位置找回。不存在的目录和留空的选项不会加入。浏览与反推文件夹本身并不依赖它：标签页接受服务器上的任意路径。

其余内容（模型、预设、引擎、标签页使用的默认参数）都在标签页中编辑，并写入 `data/settings.toml`。

## 登录与部署

标签页与 WebUI 其余部分受同样保护。开启 Gradio 登录后，整个挂载路径（页面、静态资源、API 与 WebSocket）都会校验宿主会话，同时支持 Gradio 3 与 Gradio 4 的 cookie 格式；用 `auth_dependency` 保护页面的部署也按同样方式处理。脚本调用挂载的 API 时使用 `--api-auth` 凭据，无论界面是否另外开启登录都可用。没有开启登录的 WebUI，其标签页也是开放的。

部署在反向代理之后时，需要转发 `/sd-tagger/` 下的 HTTP 与 WebSocket 流量，并把对外地址填入 **反向代理外部地址**。

扩展拥有与本地模型管理相同的文件权限：它能读写 WebUI 进程可访问的任意目录，因为“反推整个文件夹、把 caption 写在图片旁边”本身就是这个含义。请仅在可信的 WebUI 用户环境中使用。

## Forge Neo 与 A1111

Forge Neo 在服务器已经开始处理请求后才调用 `on_app_started`，此时再添加中间件会报错。因此挂载只把一条路由插到 WebUI 兜底路由之前，其他一概不动：让标签页可以内嵌 Omokage 的 CSP 规则随 Omokage 自己的响应一起下发；Omokage 在标签页首次被访问时，构建于已经在运行的事件循环之上。

A1111 锁定 `fastapi==0.94.0`，无法识别 Omokage 使用的 `Annotated[T, Depends(...)]` 参数写法。`compat.py` 会在构建 Omokage 路由期间改写这些参数，构建完成后立即还原，不会影响宿主自身的路由。Forge Neo 锁定 FastAPI 0.127，这个兼容层根本不会启用。

## 开发与校验

`scripts/tagger_setup.py` 注册 WebUI 回调；`sd_webui_tagger/` 负责适配宿主（`host.py` 挂载与状态、`auth.py` 鉴权、`runtime.py` 生命周期、`settings.py` 与 `paths.py` 读取 WebUI 配置）；`javascript/tagger.js` 负责内嵌页面。扩展不会修改宿主或 Omokage 的源码。

```bash
python -m pytest -q
python -m ruff check .
python -m ruff format --check .
node --check javascript/tagger.js
node --test tests/test_panel.mjs
```

Python 测试需要能 import Omokage（已安装，或用 `PYTHONPATH` 指向其源码目录）。覆盖挂载、页面与静态资源、挂载路径下的 socket、用生成的一像素 tagger 真实运行一次、文件夹运行写入 caption、固定下来的设置、两种 Gradio 会话格式、`--api-auth`、宿主启动后再挂载，以及生命周期清理。不会下载真实模型权重。

另有两项检查在 WebUI 实际使用的解释器中运行，因此 Gradio 与 FastAPI 都是被锁定的版本：

```bash
# 用该解释器的 pip 解析扩展自带的 requirements（不会安装任何东西）
E:/Softwares/stable-diffusion-webui-forge-neo/python/python.exe tests/smoke_install_requirements.py

# 除浏览器外的全部检查，使用 Forge Neo 自己的解释器
E:/Softwares/stable-diffusion-webui-forge-neo/python/python.exe tests/smoke_forge_neo.py

# 带标签页的真实 Gradio 宿主；保持运行，再从另一个终端驱动它
E:/Softwares/stable-diffusion-webui-forge-neo/python/python.exe tests/browser_host.py --data-dir /tmp/tagger-browser
python tests/browser_smoke.py --url http://127.0.0.1:17864
```

浏览器夹具只监听 `127.0.0.1:17864`，测试账号为 `smoke` / `smoke`。用 `OMOKAGE_E2E_CHANNEL` 指定已安装的浏览器（例如 `msedge`），用 `TAGGER_SCREENSHOT` 指定截图路径。

`install.py` 先用即将安装依赖的解释器求值每条依赖的环境标记，再把去掉标记的依赖交给 WebUI 的
`run_pip`：WebUI 通过 shell 执行 pip，而 shell 会吃掉标记里必须的引号。

## 许可证

本项目使用 [GNU GPLv3](LICENSE) 许可证。
