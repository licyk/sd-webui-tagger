# SD WebUI Tagger

[English](README.md) | 简体中文

在 Stable Diffusion WebUI（A1111 与 Forge）里直接给图片打标签、写描述，由
[Omokage](https://github.com/licyk/Omokage) 驱动。

**Tagger** 标签页把 Omokage 自己的工作台架在 WebUI 的服务器上：用 WD 系列模型打标签，用 BLIP、
GIT、BLIP-2、视觉对话模型或 sd-scripts 检查点写描述；可以处理单张图、选中的多张图、粘贴的图，
或服务器上的整个文件夹；逐条查看结果，并把它作为描述文件写在图片旁边。

- **同一个服务器，同一个登录。** Omokage 挂在 WebUI 的路由之下（`/sd-tagger/`），不占用第二个端口，
  WebUI 自身的认证会一并覆盖它的接口、socket 和静态文件。已经转发 WebUI 的反向代理无需额外配置。
- **一个 WebUI 进程只有一个 Omokage。** 它的生命周期与 WebUI 合并：任务调度、配置监视和 socket
  随服务器一起启停。
- **整目录处理。** 可以一次性反推服务器上某个文件夹的全部图片，并按需要把描述写到图片旁边
  （覆盖、保留、只补空缺、加在前面或后面）——这正是 WebUI 用户手里现成的训练集目录。

## 安装

需要 Python 3.11 或更新版本，与 WebUI 使用同一个解释器。

```bash
cd stable-diffusion-webui/extensions
git clone https://github.com/licyk/sd-webui-tagger.git sd-webui-tagger
```

重启 WebUI。`install.py` 会在下次启动时把 [Omokage](https://pypi.org/project/omokage/)
装进该解释器，装好后标签页即可使用。

## 使用

打开 **Tagger** 标签页，它就是 Omokage 的工作台，地址是 WebUI 自身地址之下的 `/sd-tagger/`。

- **模型**：打标签需要 `omokage[tags]` 的 ONNX Runtime，写描述需要它的 torch 附加组件。选中模型时
  才开始下载，权重放在扩展目录下的 `data/models/`。
- **图片**：可以上传、粘贴，或直接填写 **WebUI 所在机器**上的文件夹。此时整目录图片都会被处理，
  每张图的描述写在它自己旁边。
- **结果**：处理过程中实时到达；页脚显示当前任务，历史记录保留每次运行及其参数和输出。

本扩展不参与 WebUI 的模型列表：它不会把模型加载进 WebUI，也不会改动它旁边那些 Stable Diffusion 模型。

## 设置

**设置 → Tagger (Omokage)**：

| 设置项 | 作用 |
| --- | --- |
| 模型目录 | Omokage 模型库的位置；留空使用扩展目录下的 `data/models/`。修改后需重启 WebUI。 |
| 反向代理来源 | 允许访问的浏览器来源，用于会改写 `Origin` 的反向代理（例如 `https://example.com`）。修改后需重启 WebUI。 |

在 WebUI 环境里设置的 `OMOKAGE_MODEL_DIR` 优先于该设置的默认值。

## 提供方式

`omokage.host` 把应用挂在 WebUI 的根上（`before=True`，位于任何兜底路由之前），并把 Omokage 的
生命周期与 WebUI 的合并。接口、socket 和工作台都在 `/sd-tagger/` 之下应答；工作台根据自己脚本的
加载地址推导基础 URL，因此 WebUI 的子路径和代理前缀都不需要额外配置。

扩展数据——设置、数据库、下载的模型——都在 `data/`，已由 `.gitignore` 排除。Omokage 自身的设置
在标签页里修改，保存在 `data/settings.toml`，不在 WebUI 的设置页。

## 开发

```bash
uv venv .venv --python 3.11
uv pip install --python .venv/bin/python -e ../Omokage pytest ruff ty
.venv/bin/python -m pytest -q
.venv/bin/python -m ruff check . && .venv/bin/python -m ruff format --check .
.venv/bin/python -m ty check          # 会读取 ../Omokage，见 pyproject.toml
node --check javascript/tagger.js
```

仓库里的测试跑的是真实挂载：真实的工作台、在真实（极小）ONNX 模型上的真实运行，以及一个描述确实
被写到图片旁边的文件夹。

## 许可证

[GPL-3.0-only](LICENSE)。
