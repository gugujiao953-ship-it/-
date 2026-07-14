# 可逆混淆图工具

文件：`confuse_image.py`

功能：
- `encode`：原图 -> 混淆图
- `decode`：混淆图 -> 原图
- `phantom`：白底图 + 黑底图 -> 幻影坦克 PNG（GUI 内使用）

说明：
- 必须使用相同的 `key / block-size / rounds` 才能正确还原。
- 新版由本工具生成的混淆 PNG 会写入 `block-size / rounds` 元数据，解码时可自动读取，`key` 仍必须正确。
- 建议输出为 `.png`（无损），否则有损格式会破坏可逆性。

## 安装依赖

```bash
pip install pillow numpy
```

## 用法

```bash
python confuse_image.py encode -i input.png -o obfuscated.png -k "your-key"
python confuse_image.py decode -i obfuscated.png -o restored.png -k "your-key"
python confuse_image.py decode -i obfuscated.png -o restored.png -k "your-key" --auto
```

可选参数：

```bash
-b, --block-size   分块大小，默认 16
-r, --rounds       混淆轮数，默认 3
```

示例：

```bash
python confuse_image.py encode -i a.png -o a_mix.png -k "abc123" -b 12 -r 4
python confuse_image.py decode -i a_mix.png -o a_back.png -k "abc123" -b 12 -r 4
```

## GUI 版本

```bash
python confuse_image_gui.py
```

GUI 界面为中文，支持选择输入图片、输出文件夹、文件名、转换模式、密钥、分块和轮数。
新版 GUI 会自动生成默认文件名，并在右侧显示最终保存路径。
软件内置“使用说明”按钮，可在界面内直接查看操作步骤和参数说明。

GUI 目前支持三种模式：
- `生成混淆图`：原图转为可逆混淆图。
- `还原原图`：新版 PNG 可自动读取分块、轮数，仍需填写正确密钥；旧图继续支持手动填写参数还原。
- `幻影坦克`：选择白底图和黑底图，生成透明 PNG；白色背景和黑色背景下会看到不同图像。

## 打包 EXE

```bash
pip install pyinstaller customtkinter
pyinstaller --noconfirm --onefile --windowed --name ConfuseImage --collect-all customtkinter confuse_image_gui.py
```

打包完成后，可执行文件在：

```text
dist\ConfuseImage.exe
```
