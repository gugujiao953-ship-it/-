# 影图工厂

影图工厂是一个开源试验性质的本地桌面工具，用来做图片伪装、隐写、还原、GIF/视频小处理和批量素材整理。

它不是商业发行版，目标是：能读懂、能修改、能打包成一个 50-70MB 左右的 Windows 单文件 exe。

## 当前能力

- 图片：可逆混淆/还原、幻影坦克、光棱坦克、隐写文字、RGB 通道、裁剪、镜像、拼图、长图。
- GIF：图片合成 GIF、GIF 拆帧、裁剪、调速、压缩、倒放、合并、改尺寸。
- 视频：裁剪、转 GIF、截图、拆帧、压缩、静音、镜像、改分辨率、提取/替换音频。
- 批量：批量图片处理、批量视频/GIF 处理、视频拆帧后流水线处理。

## 安装依赖

```powershell
python -m pip install -r requirements-dev.txt
```

## 运行 GUI

```powershell
python confuse_image_gui.py
```

设置和历史记录会保存到：

```text
%APPDATA%\影图工厂\state.json
```

默认输出目录为：

```text
%USERPROFILE%\Pictures\影图工厂
```

## 运行测试

```powershell
python -m pytest
```

测试只覆盖核心 smoke case，用来防止基础能力回归。

## 打包单文件 exe

```powershell
.\build.ps1
```

输出：

```text
dist\影图工厂.exe
```

## 已知限制

- 可逆混淆必须使用同一个密钥、分块大小和轮数；PNG 更可靠。
- 隐写图经过平台压缩后可能无法读取。
- 视频/GIF 功能依赖 FFmpeg，打包时通过 `imageio-ffmpeg` 携带。
- 当前 UI 是 Tk/CustomTkinter，适合快速迭代，但自动化测试和无障碍能力有限。

## 下一步优化方向

- 首页继续任务化：伪装图片、藏/读文字、处理 GIF、处理视频、批量处理、万能还原。
- 参数区继续分层：常用参数默认显示，高级参数折叠。
- 批量队列继续增强：逐项状态、失败重试、处理报告。
- 打包继续瘦身：避免把无用平台资源和大型无关依赖打进 exe。
