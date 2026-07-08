#!/usr/bin/env python3
"""Desktop GUI for the image toolkit."""

from __future__ import annotations

import os
import re
import sys
import subprocess
import tempfile
import threading
import tkinter as tk
from datetime import datetime
import json
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image, ImageDraw, ImageSequence, ImageTk
try:
    from tkinterdnd2 import DND_FILES, TkinterDnD
    DND_READY = True
except ImportError:
    DND_FILES = None
    TkinterDnD = None
    DND_READY = False


# ---- 启动期崩溃可视化：任何失败都弹系统红叉 + 写桌面日志，避免“双击没反应” ----
def _crash_box(etype, exc, tb) -> None:
    import traceback as _tb
    try:
        if tb is not None:
            text = _tb.format_exception(etype, exc, tb)
            if isinstance(text, (list, tuple)):
                text = "".join(text)
        else:
            text = f"{etype}: {exc}"
    except Exception:
        text = str(exc)
    import ctypes as _ct
    candidates = []
    try:
        buf = _ct.create_unicode_buffer(260)
        _ct.windll.shell32.SHGetFolderPathW(0, 0x0005, 0, 0, buf)  # CSIDL_DESKTOP
        if buf.value:
            candidates.append(buf.value)
    except Exception:
        pass
    try:
        candidates.append(os.path.dirname(os.path.abspath(sys.executable)))
    except Exception:
        pass
    candidates.append(tempfile.gettempdir())
    log_path = None
    for base in candidates:
        try:
            p = os.path.join(base, "影图工厂_error.log")
            with open(p, "w", encoding="utf-8") as f:
                f.write(text)
            log_path = p
            break
        except Exception:
            continue
    msg = (
        "影图工厂启动失败：\n"
        f"{str(exc)}\n\n"
        f"详细日志已保存：\n{log_path or '（无法写入日志文件）'}"
    )
    try:
        _ct.windll.user32.MessageBoxW(0, msg, "影图工厂 - 启动失败", 0x10)
    except Exception:
        pass


sys.excepthook = _crash_box


from confuse_image import (
    add_text_watermark,
    batch_change_suffix,
    batch_process_images,
    batch_rename_files,
    change_gif_speed,
    collage_images,
    compress_image,
    compress_gif,
    compress_video,
    concat_videos,
    probe_video_meta,
    analyze_concat_compatibility,
    convert_image_format,
    create_gif_from_images,
    create_phantom_image,
    create_prism_tank_image,
    create_video_from_images,
    crop_image,
    extract_audio,
    extract_gif_first_frame,
    extract_gif_frame,
    extract_gif_frames,
    extract_text_from_image,
    extract_video_frames,
    extract_video_thumbnail,
    gif_to_video,
    hide_text_in_image,
    estimate_stego_capacity,
    preview_stego_perturbation,
    merge_gifs,
    merge_rgb_channels,
    mirror_image_file,
    mirror_video,
    mute_video,
    process_image,
    estimate_confuse_strength,
    verify_confuse_reversible,
    diagnose_restore,
    process_video_pipeline,
    replace_audio,
    resize_gif,
    resize_image,
    resize_video,
    restore_embedded_images,
    reverse_gif,
    rotate_image,
    rotate_video,
    split_nine_grid,
    split_rgb_channels,
    stitch_images,
    trim_gif_duration,
    trim_video,
    video_to_gif,
)

# === 视觉系统统一：色彩 / 间距 / 字号 / 圆角 ===
COLOR_LIGHT = {
    "primary": "#0F766E",
    "primary_hover": "#0B5F59",
    "bg": "#EEF3ED",
    "card": "#FFFFFF",
    "card_alt": "#F6FAF6",
    "card_highlight": "#E7F0E8",
    "card_success": "#EAF3DE",
    "card_danger": "#FCEBEB",
    "border": "#DCE6DC",
    "border_light": "#E8EFE8",
    "border_strong": "#D5E1D6",
    "sidebar_bg": "#16261F",
    "sidebar_hover": "#243A30",
    "sidebar_text": "#A9BBB2",
    "sidebar_group": "#D4E0DA",
    "text": "#17211C",
    "text_muted": "#5B6D64",
    "text_hint": "#78867E",
    "text_success": "#27500A",
    "text_warning": "#854F0B",
    "text_danger": "#A32D2D",
    "text_on_primary": "#FFFFFF",
    "success_border": "#C0DD97",
    "danger_border": "#F7C1C1",
    "info_bg": "#F1F6F1",
    "card_soft": "#F4F7F4",
    "btn_secondary": "#EEF3EE",
    "btn_secondary_hover": "#E3ECE4",
    "btn_dark_hover": "#1B2822",
    "sidebar_text_active": "#F2F7F4",
    "sidebar_hover_strong": "#22342C",
    "sidebar_button_active": "#F3F8F3",
    "estimate_bg": "#F1F6F1",
    "text_heading": "#0E1813",
    "text_subheading": "#223129",
}
COLOR_DARK = {
    **COLOR_LIGHT,
    "bg": "#0D1B14",
    "card": "#16261F",
    "card_alt": "#13221B",
    "card_highlight": "#183127",
    "card_success": "#1D3323",
    "card_danger": "#3A1F1F",
    "border": "#294036",
    "border_light": "#20352B",
    "border_strong": "#355247",
    "sidebar_bg": "#09110D",
    "sidebar_hover": "#1F342B",
    "sidebar_text": "#8AA397",
    "sidebar_group": "#A4BBB0",
    "text": "#E8F1EC",
    "text_muted": "#B3C4BB",
    "text_hint": "#8DA096",
    "text_success": "#B9E48A",
    "text_warning": "#F1C36A",
    "text_danger": "#F5A4A4",
    "info_bg": "#13231C",
    "card_soft": "#20352B",
    "btn_secondary": "#21362C",
    "btn_secondary_hover": "#2B4639",
    "btn_dark_hover": "#355247",
    "sidebar_text_active": "#F2F7F4",
    "sidebar_hover_strong": "#2A4137",
    "sidebar_button_active": "#274136",
    "estimate_bg": "#14261E",
    "text_heading": "#F4F8F6",
    "text_subheading": "#C6D4CD",
}
COLOR = COLOR_LIGHT.copy()
SP = {"xs": 4, "sm": 8, "md": 12, "lg": 16, "xl": 20, "xxl": 24}
RADIUS = {"sm": 6, "md": 8, "lg": 12, "xl": 16}
FONT = ("Microsoft YaHei UI",)
FONT_SIZES = {"hint": 11, "body": 13, "title": 16, "hero": 24}
FONT_WEIGHTS = {"normal": "normal", "bold": "bold"}

IMAGE_TYPES = [
    ("Images", "*.png *.bmp *.tif *.tiff *.webp *.jpg *.jpeg *.gif"),
    ("PNG", "*.png"),
    ("All Files", "*.*"),
]

GIF_TYPES = [("GIF", "*.gif"), ("All Files", "*.*")]
VIDEO_TYPES = [
    ("Videos", "*.mp4 *.mov *.avi *.mkv *.webm *.m4v"),
    ("All Files", "*.*"),
]
BATCH_ACTIONS = {
    "encode": "Batch Encode",
    "resize": "Batch Resize",
    "compress": "Batch Compress",
    "convert": "Batch Convert",
    "watermark_text": "Batch Text Watermark",
    "hide_text": "Batch Hide Text",
    "split_channels": "Batch Split Channels",
    "video_to_images": "Batch Video Frames",
    "video_to_gif": "Batch Video To GIF",
    "gif_to_video": "Batch GIF To Video",
    "trim_video": "Batch Trim Video",
    "batch_compress_video": "批量视频压缩",
    "batch_mute_video": "批量视频静音",
    "batch_extract_audio": "批量提取音频",
    "batch_gif_speed": "批量GIF调速",
    "batch_gif_compress": "批量GIF压缩",
}
PIPELINE_ACTIONS = {
    "encode": "Frames To Encode",
    "hide_text": "Frames To Hide Text",
    "split_channels": "Frames To Split Channels",
    "watermark_text": "拆帧后加水印",
    "resize": "拆帧后统一尺寸",
    "compress": "拆帧后批量压缩",
    "convert": "拆帧后格式转换",
}
PIPELINE_EXPORTS = {
    "none": "No Final Export",
    "gif": "Export GIF",
    "video": "Export MP4",
}

INVALID_FILENAME_CHARS = set('<>:"/\\|?*')
APP_STATE_PATH = Path(__file__).with_name("影图工厂_state.json")

MODE_META = {
    "home": {
        "label": "首页",
        "title": "影图工厂",
        "description": "把图片伪装、藏字、还原和通道实验放到一个更顺手的桌面工具里。",
        "action_text": "",
        "scenario": "从首页开始，先试一张示例图或直接进入对应分类功能。",
        "caution": "",
        "input_label": "",
        "second_label": "",
        "output_suffix": "",
        "needs_second": False,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": False,
    },
    "templates": {
        "label": "模板中心",
        "title": "模板中心",
        "description": "从常见玩法开始，不用先研究参数，先跑通一遍流程。",
        "action_text": "",
        "scenario": "先选一个模板，再根据提示替换素材和参数。",
        "caution": "",
        "input_label": "",
        "second_label": "",
        "output_suffix": "",
        "needs_second": False,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": False,
    },
    "settings": {
        "label": "设置",
        "title": "设置",
        "description": "管理默认导出行为、历史记录和处理完成后的动作。",
        "action_text": "",
        "scenario": "先把默认行为设好，后面每次处理都会更顺手。",
        "caution": "",
        "input_label": "",
        "second_label": "",
        "output_suffix": "",
        "needs_second": False,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": False,
    },
    "encode": {
        "label": "生成混淆图",
        "title": "可逆混淆",
        "description": "把普通图像转成混淆图，再用相同参数还原。",
        "action_text": "生成混淆图",
        "scenario": "适合分享伪装图、遮挡图片细节、做可逆玩法图。",
        "caution": "建议导出为 PNG，方便后续按相同参数恢复。",
        "input_label": "输入图片",
        "second_label": "",
        "output_suffix": "_混淆图",
        "needs_second": False,
        "needs_key": True,
        "needs_params": True,
        "needs_text": False,
        "supports_output": True,
    },
    "decode": {
        "label": "还原原图",
        "title": "还原原图",
        "description": "使用与生成时一致的密钥、分块和轮数还原。",
        "action_text": "还原这张图",
        "scenario": "适合已经拿到混淆图，并且知道对应参数的场景。",
        "caution": "密钥、分块数和轮数必须和生成时完全一致。",
        "input_label": "混淆图",
        "second_label": "",
        "output_suffix": "_还原图",
        "needs_second": False,
        "needs_key": True,
        "needs_params": True,
        "needs_text": False,
        "supports_output": True,
    },
    "phantom": {
        "label": "幻影坦克",
        "title": "幻影坦克",
        "description": "两张图合成一张透明 PNG，在黑白背景显示不同内容。",
        "action_text": "生成幻影效果",
        "scenario": "适合做双图伪装、视觉彩蛋和趣味玩法图。",
        "caution": "建议准备对比明显的两张素材，最终输出使用 PNG。",
        "input_label": "白底图",
        "second_label": "黑底图",
        "output_suffix": "_幻影坦克",
        "needs_second": True,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": True,
    },
    "prism": {
        "label": "光棱坦克",
        "title": "光棱坦克",
        "description": "合成一张 RGB 图，日常观看保留底图，红色滤镜强化隐藏图。",
        "action_text": "生成光棱效果",
        "scenario": "适合做高反差隐藏图和滤镜查看玩法。",
        "caution": "建议先用示例图理解效果，再替换成自己的素材。",
        "input_label": "可见底图",
        "second_label": "隐藏图",
        "output_suffix": "_光棱坦克",
        "needs_second": True,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": True,
    },
    "hide_text": {
        "label": "隐藏文字",
        "title": "隐藏文字",
        "description": "将文字写入图片像素最低位，不影响肉眼观感。",
        "action_text": "写入隐藏文字",
        "scenario": "适合彩蛋图、私密信息图和轻量隐写。",
        "caution": "请尽量使用 PNG，平台压缩会降低读取成功率。",
        "input_label": "载体图片",
        "second_label": "",
        "output_suffix": "_隐藏文字",
        "needs_second": False,
        "needs_key": True,
        "needs_params": False,
        "needs_text": True,
        "supports_output": True,
    },
    "read_text": {
        "label": "读取隐藏文字",
        "title": "读取隐藏文字",
        "description": "从隐藏文字图片读取文本，使用相同密钥解码。",
        "action_text": "读取隐藏内容",
        "scenario": "适合你已经拿到一张藏字图，需要提取里面的文本。",
        "caution": "错误密钥或被压缩过的图片都可能导致读取失败。",
        "input_label": "隐藏文字图",
        "second_label": "",
        "output_suffix": "_读取结果",
        "needs_second": False,
        "needs_key": True,
        "needs_params": False,
        "needs_text": False,
        "supports_output": False,
    },
    "split_channels": {
        "label": "通道拆分",
        "title": "RGB 通道拆分",
        "description": "将输入图拆成 R/G/B 三张灰度图。",
        "action_text": "拆分图片通道",
        "scenario": "适合做图像分析、教学展示和通道实验。",
        "caution": "输出会生成 3 张通道图，建议单独存放到新目录。",
        "input_label": "输入图片",
        "second_label": "",
        "output_suffix": "_通道",
        "needs_second": False,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": True,
    },
    "restore_bundle": {
        "label": "全类型还原",
        "title": "全类型还原",
        "description": "从光棱/幻影/隐藏文字输出图中一键还原原图。",
        "action_text": "开始自动还原",
        "scenario": "适合你不确定这张图属于哪种玩法，想先自动试一轮。",
        "caution": "只有本工具新版生成并写入还原数据的图片才能完整恢复。",
        "input_label": "待还原图片",
        "second_label": "",
        "output_suffix": "_还原包",
        "needs_second": False,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": True,
    },
    "merge_channels": {
        "label": "通道合并还原",
        "title": "通道合并还原",
        "description": "输入 R 通道图，并补充 G/B 通道图后重建彩色图。",
        "action_text": "合并并还原",
        "scenario": "适合已经拆出通道图，想重新组合成完整图片。",
        "caution": "R / G / B 三张图尺寸必须一致。",
        "input_label": "R 通道图",
        "second_label": "G 通道图",
        "output_suffix": "_通道还原",
        "needs_second": True,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": True,
    },
    "images_to_gif": {
        "label": "图片转 GIF",
        "title": "图片转 GIF",
        "description": "把多张图片按顺序合成一张 GIF，适合展示玩法过程和前后对比。",
        "action_text": "生成 GIF",
        "scenario": "适合把多张结果图做成动图，方便展示和传播。",
        "caution": "建议至少选择 2 张图片；尺寸不同会自动按第一张图缩放。",
        "input_label": "输入图片（支持多选）",
        "second_label": "",
        "output_suffix": "_图片转GIF",
        "needs_second": False,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": True,
    },
    "gif_to_images": {
        "label": "GIF 转图片",
        "title": "GIF 转图片",
        "description": "把 GIF 拆成逐帧 PNG，方便继续做混淆、藏字和通道处理。",
        "action_text": "拆分 GIF 帧",
        "scenario": "适合把动图拆成图片序列，再继续做本地处理。",
        "caution": "输出会自动保存到一个同名文件夹里。",
        "input_label": "输入 GIF",
        "second_label": "",
        "output_suffix": "_GIF拆帧",
        "needs_second": False,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": True,
    },
}

HELP_TEXT = """影图工厂 使用说明（当前版本）

一、先理解现在的界面
1. 左侧功能栏：按“图片类 / GIF 类 / 视频类 / 批量与流水线 / 管理”分类切换功能。
2. 顶部按钮：`首页` 看推荐入口，`设置` 管默认输出和主题，`帮助` 打开本说明。
3. 中间主区域：当前功能的工作台。部分功能是专属工作台，不再只是一个通用表单。
4. 底部抽屉：`预览 / 摘要 / 结果` 三块信息，可随时展开查看当前输入、输出计划和处理结果。

二、建议的使用顺序
1. 第一次用：先从 `首页` 的快捷入口进常用功能。
2. 做图片伪装：优先看 `生成混淆图 / 幻影坦克 / 光棱坦克 / 隐藏文字`。
3. 做恢复：优先看 `还原原图 / 读取隐藏文字 / 全类型还原`。
4. 做动图：优先看 `图片转 GIF / GIF 调速 / GIF 裁剪 / GIF 合并 / GIF 转视频`。
5. 做视频：优先看 `视频转 GIF / 视频截图 / 视频裁剪 / 视频拼接 / 视频改分辨率 / 提取音频`。
6. 重复处理一组素材：用 `批量处理`。
7. 一段视频要拆帧后继续加工：用 `视频流水线`。

三、图片类功能说明
1. 生成混淆图：把普通图变成可逆混淆图。需要 `密钥 + 分块 + 轮数`，输出 PNG。
2. 还原原图：把混淆图恢复成原图。参数必须和生成时完全一致。
3. 幻影坦克：两张图合成一张透明伪装图。现在支持白底/黑底预览、融合强度和背景切换。
4. 光棱坦克：可见图 + 隐藏图合成 RGB 图，适合滤镜玩法和“红色增强隐藏图”。
5. 隐藏文字：把一段文字写进图片。当前版本可显示容量估算和扰动预览。
6. 读取隐藏文字：读取藏在图片里的文本，结果支持直接复制。
7. 全类型还原：尝试从新版输出图里自动恢复原始素材，适合忘记原功能来源时快速诊断。
8. 通道拆分 / 合并：可拆 R/G/B 单通道，也可再合并还原。
9. 图片编辑类：包含裁剪、旋转、镜像、拼图、九宫格、长图拼接、批量重命名、批量改后缀。

四、GIF 类功能说明
1. 图片转 GIF：多图按顺序合成动图，适合做演示和序列预览。
2. GIF 转图片：把 GIF 拆成逐帧 PNG，方便继续做混淆、藏字或拼接。
3. GIF 调速：当前版本带倍率滑杆、原/新时长对比和循环设置。
4. GIF 压缩：通过目标宽度和帧间隔压缩体积。
5. GIF 倒放：按原帧序列反向导出。
6. GIF 裁剪：支持帧级时间轴、起止区间选择。
7. 提取首帧 / 指定帧：适合做封面或抽某一帧继续编辑。
8. GIF 合并：多段 GIF 可预览顺序、上下移调整后再合并。
9. GIF 改尺寸 / 转视频：可缩放为目标宽度，或转成 MP4 便于发布到平台。

五、视频类功能说明
1. 视频转 GIF：截取一段视频导出动图，支持开始时间、时长、FPS、宽度。
2. 视频拆帧：按抽帧频率把视频导出为图片序列。
3. 图片转视频：多图按顺序生成 MP4，当前版本支持“每张停留秒数”。
4. 视频裁剪：带时间轴和双手柄区间选择。
5. 视频截图：可在时间轴上标多个截图点，批量导出静态图。
6. 视频拼接：会探测各段视频信息，并提示是否需要统一重编码。
7. 视频旋转 / 镜像 / 改分辨率：都有对应的专属面板和常用预设。
8. 替换音轨 / 视频静音 / 提取音频：适合做纯画面、换 BGM、导出 mp3/wav 等。
9. 视频压缩：通过宽度、帧率和重编码减小体积。

六、批量处理与流水线
1. 批量处理：一次导入多文件，统一做同一种动作。当前版本会逐文件显示成功/失败状态。
2. 视频流水线：一段视频先拆帧，再对每帧做混淆、藏字、加水印、压缩、转格式等，最后可选择导回 GIF 或 MP4。

七、当前版本里值得用的增强项
1. 幻影坦克：实时预览融合强度，不需要盲调。
2. GIF / 视频时间轴：很多模式已经不是“填参数即执行”，而是先选区间、再导出。
3. 编码类诊断：混淆图支持“一键试还原”，藏字支持容量估算。
4. 视频拼接：能先看各段参数是否一致，再决定直接拼接还是统一重编码。
5. 提取音频：支持 MP3 / WAV / AAC / OGG / FLAC，并可直接试听结果。

八、输入输出规则
1. 大多数图片功能默认优先输出 PNG，避免压缩损伤。
2. GIF / 视频 / 批量 / 流水线 功能会自动放进对应子目录。
3. 如果目标文件重名，程序会自动追加编号，避免覆盖旧结果。
4. 某些目录型输出（如拆帧、批量、全类型还原）会生成同名文件夹。

九、常见问题
1. 为什么还原失败？
   生成混淆图时的密钥、分块、轮数不一致，或者输入文件不是本工具对应算法的输出。
2. 为什么全类型还原没结果？
   旧版输出、外部修改过的图、或不是新版带恢复信息的文件，可能无法一键还原。
3. 为什么建议用 PNG？
   JPG 有损压缩会破坏隐写、像素可逆性和通道细节。
4. 为什么视频 / GIF 处理看起来慢？
   这类功能会调用 ffmpeg 重编码，时长、尺寸和帧率越大，处理越慢。
5. 为什么批量处理里有的文件失败？
   当前版本会在批量结果里逐项显示失败原因，优先看文件缺失、格式不支持、参数不合法。

十、快捷键
1. Ctrl+O：选择当前功能输入。
2. Ctrl+Enter：开始处理。
3. Ctrl+L：打开输出位置。
4. Ctrl+D：清空当前功能输入。
5. Ctrl+R：恢复当前功能默认参数。
6. Ctrl+Z：撤销最近一次队列调整。
7. Esc：处理中请求取消。
8. F1：打开本帮助。

十一、推荐排错顺序
1. 先看底部 `摘要`：确认当前模式、参数和输出计划是否符合预期。
2. 再看底部 `结果`：定位是输入问题、参数问题还是编码/重编码失败。
3. 需要环境确认时，到 `设置` 页查看诊断状态。
"""


MODE_META.update(
    {
        "video_to_gif": {
            "label": "视频转 GIF",
            "title": "视频转 GIF",
            "description": "把本地视频截取一段并导出成 GIF，适合做演示、玩法预览和前后对比。",
            "action_text": "生成视频 GIF",
            "scenario": "适合从短视频里截出几秒钟的重点片段，直接变成可分享的动图。",
            "caution": "时长越短、尺寸越小，导出的 GIF 越轻便。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_视频转GIF",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "batch_process": {
            "label": "批量处理",
            "title": "批量处理",
            "description": "一次选多张图，连续执行同一种本地处理，先把高频重复动作做起来。",
            "action_text": "开始批量处理",
            "scenario": "适合一组图片都要混淆、藏字或拆通道时，减少重复点选。",
            "caution": "当前先提供基础版，批量混淆、批量藏字、批量拆通道都可直接复用现有算法。",
            "input_label": "输入图片（支持多选）",
            "second_label": "",
            "output_suffix": "_批量结果",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_to_images": {
            "label": "视频拆帧",
            "title": "视频拆帧",
            "description": "把本地视频按指定频率拆成 PNG 序列，方便继续做图片加工和二次处理。",
            "action_text": "开始视频拆帧",
            "scenario": "适合从短视频里抽取关键画面，再继续做藏字、混淆、通道处理。",
            "caution": "抽帧频率越高，输出图片越多；时长越短，处理会更快。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_视频拆帧",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "images_to_video": {
            "label": "图片转视频",
            "title": "图片转视频",
            "description": "把多张图片按顺序合成一个本地 MP4 视频，适合做演示、预览和素材整理。",
            "action_text": "生成本地视频",
            "scenario": "适合把一组步骤图、处理前后图或动效序列，快速拼成视频。",
            "caution": "建议至少选择 2 张图片；画面尺寸不一致时会按统一宽度缩放。",
            "input_label": "输入图片（支持多选）",
            "second_label": "",
            "output_suffix": "_图片转视频",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_to_video": {
            "label": "GIF 转视频",
            "title": "GIF 转视频",
            "description": "把 GIF 转成更容易保存和传播的本地 MP4，适合继续剪辑或合并到视频素材里。",
            "action_text": "生成本地 MP4",
            "scenario": "适合把动图转成视频后，继续做裁剪、拼接和导出。",
            "caution": "输出会按设定宽度缩放，并重新编码为常用 MP4。",
            "input_label": "输入 GIF",
            "second_label": "",
            "output_suffix": "_GIF转视频",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "trim_video": {
            "label": "视频裁剪",
            "title": "视频裁剪",
            "description": "从本地视频里截取一小段重点片段，快速导出成新的 MP4。",
            "action_text": "开始裁剪视频",
            "scenario": "适合先截一段核心片段，再继续做 GIF、拆帧或整理素材。",
            "caution": "开始时间和时长决定输出片段范围；时长越短，处理越快。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_视频裁剪",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_pipeline": {
            "label": "视频流水线",
            "title": "视频流水线",
            "description": "把一个视频先拆帧，再接图片处理：加水印、统一尺寸、压缩、格式转换、混淆、藏字、通道拆分。",
            "action_text": "开始视频流水线",
            "scenario": "适合先拆帧再做批量处理，支持回拼 GIF / MP4。拆帧后加水印适合批量素材保护；拆帧后统一尺寸适合批量适配。",
            "caution": "流水线完成后可导出 GIF 或 MP4。split_channels 产出 3x 通道图不适于回拼。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_视频流水线",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_compress": {
            "label": "视频压缩",
            "title": "视频压缩",
            "description": "把本地视频重新编码成更轻的 MP4，方便保存、分享和继续处理。",
            "action_text": "开始压缩视频",
            "scenario": "适合先把体积偏大的视频压小，再继续裁剪、转 GIF 或归档保存。",
            "caution": "宽度越小、帧率越低，导出体积通常越小。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_视频压缩",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_mute": {
            "label": "视频静音",
            "title": "视频静音",
            "description": "去掉本地视频里的声音，只保留画面，方便做素材整理和二次导出。",
            "action_text": "导出静音视频",
            "scenario": "适合先去掉原声，再把视频用于演示、动图或后续拼接。",
            "caution": "会重新导出为常用 MP4，同时移除原音轨。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_静音视频",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "extract_audio": {
            "label": "提取音频",
            "title": "提取音频",
            "description": "从本地视频里单独导出音频，方便留存台词、背景声或素材音轨。",
            "action_text": "提取音频",
            "scenario": "适合先把视频里的声音单独保存，再做整理、转写或后续使用。",
            "caution": "当前默认导出 MP3；如果原视频没有音轨，会直接报错提醒。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_提取音频",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_speed": {
            "label": "GIF 调速",
            "title": "GIF 调速",
            "description": "调整 GIF 每帧间隔，让动图更快或更慢，便于演示和节奏控制。",
            "action_text": "导出调速 GIF",
            "scenario": "适合把已有 GIF 加快、放慢，做更清晰的展示或更轻快的节奏。",
            "caution": "帧间隔越小，播放越快；原始画面内容不会被改动。",
            "input_label": "输入 GIF",
            "second_label": "",
            "output_suffix": "_GIF调速",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_compress": {
            "label": "GIF 压缩",
            "title": "GIF 压缩",
            "description": "缩小 GIF 尺寸并重新导出，减少体积，方便聊天、展示和本地整理。",
            "action_text": "导出压缩 GIF",
            "scenario": "适合把过大的 GIF 压轻一点，保留主要内容同时更容易发送和保存。",
            "caution": "缩小宽度会显著降低体积，也可以同时调整动图节奏。",
            "input_label": "输入 GIF",
            "second_label": "",
            "output_suffix": "_GIF压缩",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_reverse": {
            "label": "GIF 倒放",
            "title": "GIF 倒放",
            "description": "把 GIF 帧顺序反转，生成一个倒着播放的动图，适合做效果演示和趣味玩法。",
            "action_text": "生成倒放 GIF",
            "scenario": "适合把正向动图直接倒放，快速生成反向效果版本。",
            "caution": "倒放后帧序反转，原有帧间隔保持不变。",
            "input_label": "输入 GIF",
            "second_label": "",
            "output_suffix": "_倒放",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_trim": {
            "label": "GIF 裁剪时长",
            "title": "GIF 裁剪时长",
            "description": "按开始时间和时长截取 GIF 片段，只保留需要的帧段导出为新 GIF。",
            "action_text": "开始裁剪 GIF",
            "scenario": "适合从长动图里截出一小段核心动作，精简体积和时长。",
            "caution": "裁剪基于原始帧间隔累计时间计算，时间精度受帧间隔影响。",
            "input_label": "输入 GIF",
            "second_label": "",
            "output_suffix": "_GIF裁剪",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_first_frame": {
            "label": "GIF 提取首帧",
            "title": "GIF 提取首帧",
            "description": "从 GIF 里提取第一帧并保存为 PNG，适合做封面、缩略图和快速预览。",
            "action_text": "提取首帧 PNG",
            "scenario": "适合给动图做封面，或用首帧做静态对比。",
            "caution": "输出为 PNG 格式，不会改变原始 GIF。",
            "input_label": "输入 GIF",
            "second_label": "",
            "output_suffix": "_首帧",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_extract_frame": {
            "label": "GIF 提取指定帧",
            "title": "GIF 提取指定帧",
            "description": "从 GIF 里提取指定序号的一帧并保存为 PNG，编号从 1 开始。",
            "action_text": "提取指定帧",
            "scenario": "适合精准抓取动图中某一关键瞬间，做分析或素材提取。",
            "caution": "帧序号从 1 开始，超出 GIF 总帧数会提示报错。",
            "input_label": "输入 GIF",
            "second_label": "",
            "output_suffix": "_指定帧",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_merge": {
            "label": "GIF 合并",
            "title": "GIF 合并",
            "description": "把多个 GIF 按顺序合并成一个动图，保留各帧原始间隔，可选统一帧间隔。",
            "action_text": "开始合并 GIF",
            "scenario": "适合把多段动图拼成一条连贯动图，方便整体展示。",
            "caution": "至少选择 2 个 GIF，合并后帧数过少可能看起来不连贯。",
            "input_label": "输入 GIF（支持多选）",
            "second_label": "",
            "output_suffix": "_GIF合并",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "gif_resize": {
            "label": "GIF 改尺寸",
            "title": "GIF 改尺寸",
            "description": "把 GIF 每一帧缩放到指定宽高，适合适配特定展示区域。",
            "action_text": "导出新尺寸 GIF",
            "scenario": "适合把 GIF 调整到固定尺寸，用于预览、对比或嵌入其他内容。",
            "caution": "宽高独立设置，不按比例缩放；尺寸越小输出体积越小。",
            "input_label": "输入 GIF",
            "second_label": "",
            "output_suffix": "_改尺寸",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "image_crop": {
            "label": "图片裁剪",
            "title": "图片裁剪",
            "description": "按坐标裁剪图片，输入左上右下四个像素值，保留指定区域。",
            "action_text": "裁剪并保存",
            "scenario": "适合精确截取图片的一部分，快速出片不用打开 PS。",
            "caution": "坐标不能超出原图边界，右侧参数依次为左/上/右/下。",
            "input_label": "输入图片",
            "second_label": "",
            "output_suffix": "_裁剪",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "image_rotate": {
            "label": "图片旋转",
            "title": "图片旋转",
            "description": "把图片旋转任意角度（度），画布自动扩展适应旋转后的内容。",
            "action_text": "旋转并保存",
            "scenario": "适合精准旋转图片，任意角度自由控制。",
            "caution": "画布会自动扩展，旋转后背景为透明或黑色。",
            "input_label": "输入图片",
            "second_label": "",
            "output_suffix": "_旋转",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "image_mirror": {
            "label": "图片镜像",
            "title": "图片镜像",
            "description": "把图片水平或垂直翻转，适合纠正镜像或做对称效果。",
            "action_text": "镜像并保存",
            "scenario": "适合快速翻转自拍、做水面倒影或左右对比效果。",
            "caution": "通过批量动作菜单选择镜像方向。",
            "input_label": "输入图片",
            "second_label": "",
            "output_suffix": "_镜像",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "image_collage": {
            "label": "拼图",
            "title": "拼图",
            "description": "把多张图片按网格排列成一张大图，可调列数和单格宽度。",
            "action_text": "开始拼图",
            "scenario": "适合把一组图片快速拼成网格展示，做对比或合集。",
            "caution": "所有图片按统一宽度缩放后排列；列数和格宽可调整。",
            "input_label": "输入图片（支持多选）",
            "second_label": "",
            "output_suffix": "_拼图",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "image_nine_grid": {
            "label": "九宫格切图",
            "title": "九宫格切图",
            "description": "把一张图片切成 3×3 的九宫格，每格单独保存为 PNG。",
            "action_text": "开始切割九宫格",
            "scenario": "适合做九宫格朋友圈、微博或展示单图的分块效果。",
            "caution": "输出目录自动创建，间隙参数通过图片宽度设置。",
            "input_label": "输入图片",
            "second_label": "",
            "output_suffix": "_九宫格",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "image_stitch": {
            "label": "长图拼接",
            "title": "长图拼接",
            "description": "把多张图片垂直或水平拼接成一张长图，可设间距。",
            "action_text": "开始拼接长图",
            "scenario": "适合截图拼接、漫画拼接或长图文制作。",
            "caution": "所有图片按统一宽度缩放；方向通过批量动作菜单选择。",
            "input_label": "输入图片（支持多选）",
            "second_label": "",
            "output_suffix": "_长图",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "image_batch_rename": {
            "label": "批量重命名",
            "title": "批量重命名",
            "description": "把目录内的图片/GIF 文件按编号统一重命名，支持前缀和起始编号。",
            "action_text": "开始批量重命名",
            "scenario": "适合把散乱的截图、素材快速整理成有序命名。",
            "caution": "路径为目录，操作不可撤销；参数通过图片宽高行设置。",
            "input_label": "输入目录",
            "second_label": "",
            "output_suffix": "",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": False,
        },
        "image_batch_suffix": {
            "label": "批量改后缀",
            "title": "批量改后缀",
            "description": "把目录内某后缀的所有文件批量改为另一种后缀。",
            "action_text": "开始批量改后缀",
            "scenario": "适合批量把 .png 改 .jpg 等后缀整理需求。",
            "caution": "路径为目录，操作不可撤销；旧新后缀通过图片宽高行设置。",
            "input_label": "输入目录",
            "second_label": "",
            "output_suffix": "",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": False,
        },
        "video_thumbnail": {
            "label": "视频截图",
            "title": "视频截图 / 封面提取",
            "description": "从视频任意时间点截取一帧保存为图片，适合做封面、缩略图或预览。",
            "action_text": "截取当前帧 PNG",
            "scenario": "适合从视频里抓取关键画面做封面、缩略图或素材收集。",
            "caution": "默认截取开头第一帧；可调整截取时间定位到需要的画面。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_截图",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_concat": {
            "label": "视频拼接",
            "title": "视频拼接",
            "description": "把多个视频按顺序拼接成一个 MP4，统一输出帧率和宽度。",
            "action_text": "开始拼接视频",
            "scenario": "适合把多段视频片段合成一条完整视频，方便整体播放和分享。",
            "caution": "至少选择 2 个视频文件；输出会统一编码和尺寸。",
            "input_label": "输入视频（支持多选）",
            "second_label": "",
            "output_suffix": "_拼接",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_rotate": {
            "label": "视频旋转",
            "title": "视频旋转",
            "description": "把视频旋转 90°/180°/270° 或水平/垂直翻转，统一输出 MP4。",
            "action_text": "开始旋转视频",
            "scenario": "适合纠正横竖屏方向错误的视频。",
            "caution": "旋转角度通过右侧参数选择；180° 为两次 90° 翻转。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_旋转",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_mirror": {
            "label": "视频镜像",
            "title": "视频镜像",
            "description": "把视频水平或垂直镜像翻转，适合纠正自拍或做特殊效果。",
            "action_text": "开始镜像视频",
            "scenario": "适合把自拍视频镜像还原，或做左右翻转效果。",
            "caution": "通过参数选择水平 / 垂直 / 双向镜像方向。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_镜像",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_resize": {
            "label": "视频改分辨率",
            "title": "视频改分辨率",
            "description": "把视频缩放到指定宽高分辨率，重新编码输出 MP4。",
            "action_text": "导出新分辨率 MP4",
            "scenario": "适合把高分辨率视频压成常用尺寸，节省空间并加快处理。",
            "caution": "宽高独立设置，不是按比例缩放；过小可能模糊。",
            "input_label": "输入视频",
            "second_label": "",
            "output_suffix": "_改分辨率",
            "needs_second": False,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
        "video_replace_audio": {
            "label": "视频替换音轨",
            "title": "视频替换音轨",
            "description": "把视频的原始音频替换为另一个音频文件，画面保持不变。",
            "action_text": "开始替换音轨",
            "scenario": "适合给视频配上新配音或背景音乐，替换掉原音轨。",
            "caution": "需要选择视频和音频两个文件；输出时长取较短的。",
            "input_label": "输入视频",
            "second_label": "输入音频（替换音轨）",
            "output_suffix": "_替换音轨",
            "needs_second": True,
            "needs_key": False,
            "needs_params": False,
            "needs_text": False,
            "supports_output": True,
        },
    }
)

PARAM_HINTS = {
    "encode": {
        "key": "建议 4 位以上，后续还原必须使用相同密钥。",
        "block_size": "分块建议 8-64，越小越细，通常 16 最稳妥。",
        "rounds": "轮数建议 1-12，默认 3，越高耗时越久。",
    },
    "decode": {
        "key": "必须与生成时完全一致，否则无法正确还原。",
        "block_size": "分块数必须与生成时一致。",
        "rounds": "轮数必须与生成时一致。",
    },
    "images_to_gif": {
        "gif_duration": "帧间隔建议 40-300 ms；越小越流畅，体积越大。",
        "gif_loop": "循环次数 0 表示无限循环。",
    },
    "video_to_gif": {
        "video_fps": "帧率 1-30，常用 8/12/15。",
        "video_width": "宽度 64-1920，常用 320/480/640。",
        "video_start": "开始时间需 >= 0 秒。",
        "video_duration": "截取时长建议 1-10 秒。",
    },
    "video_to_images": {
        "video_fps": "抽帧频率 1-30，数值越高导出越多。",
        "video_width": "宽度 64-1920，0 以外都将统一缩放。",
        "video_start": "开始时间需 >= 0 秒。",
        "video_duration": "截取时长需 > 0 秒。",
    },
    "images_to_video": {
        "video_fps": "帧率建议 12-30。",
        "video_width": "宽度 64-1920，建议与素材比例接近。",
    },
    "gif_to_video": {
        "video_fps": "帧率建议 12-30。",
        "video_width": "宽度 64-1920。",
    },
    "trim_video": {
        "video_start": "开始时间需 >= 0 秒。",
        "video_duration": "时长需 > 0 秒，建议 1-30 秒。",
        "video_fps": "帧率需 >= 1。",
        "video_width": "宽度需 >= 64。",
    },
    "gif_speed": {
        "gif_duration": "新的帧间隔需 >= 20 ms。",
        "gif_loop": "循环次数 0 表示无限循环。",
    },
    "gif_compress": {
        "gif_duration": "帧间隔建议 40-150 ms。",
        "gif_loop": "循环次数 0 表示无限循环。",
        "video_width": "压缩宽度 64-1280，越小体积越低。",
    },
    "gif_extract_frame": {
        "gif_duration": "这里表示帧序号，从 1 开始。",
    },
    "gif_resize": {
        "gif_duration": "填 0 保持原始帧间隔，其他值需 >= 20 ms。",
        "gif_loop": "循环次数 0 表示无限循环。",
        "image_width": "宽高都需 >= 4。",
        "image_height": "宽高都需 >= 4。",
    },
    "video_compress": {
        "video_fps": "帧率建议 12-30。",
        "video_width": "压缩宽度建议 320-1280。",
    },
    "video_mute": {
        "video_fps": "帧率建议 12-30。",
        "video_width": "宽度建议 320-1920。",
    },
    "gif_trim": {
        "video_start": "开始时间需 >= 0 秒。",
        "video_duration": "时长需 > 0 秒。",
    },
    "gif_merge": {
        "gif_duration": "填 0 保持原始帧间隔，其他值需 >= 20 ms。",
        "gif_loop": "循环次数 0 表示无限循环。",
    },
    "image_crop": {
        "image_width": "依次填左、上、右、下坐标。",
        "image_height": "依次填左、上、右、下坐标。",
    },
    "image_rotate": {
        "gif_duration": "这里表示旋转角度，常用 90 / 180 / 270。",
    },
    "image_collage": {
        "image_width": "单图宽度建议 200-2000。",
        "image_height": "单图高度建议 200-2000。",
        "image_quality": "这里表示间距，建议 0-64。",
    },
    "image_nine_grid": {
        "image_width": "这里表示宫格间距，建议 0-64。",
    },
    "image_stitch": {
        "image_width": "目标宽度建议 200-4000。",
        "image_quality": "这里表示拼接间距，建议 0-64。",
    },
    "image_batch_rename": {
        "image_width": "起始序号建议 >= 1。",
        "image_height": "补零位数建议 1-8。",
    },
    "batch_process:encode": {
        "key": "批量混淆会复用同一密钥。",
        "block_size": "分块建议 8-64，默认 16。",
        "rounds": "轮数建议 1-12，默认 3。",
    },
    "batch_process:resize": {
        "image_width": "统一宽度和高度至少要有一个 > 0。",
        "image_height": "统一宽度和高度至少要有一个 > 0。",
    },
    "batch_process:compress": {
        "image_quality": "压缩质量 10-100，常用 70-85。",
    },
    "batch_process:convert": {
        "image_quality": "转换质量 10-100。",
        "image_format": "仅支持 jpg / png / webp。",
    },
    "batch_process:watermark_text": {
        "image_quality": "导出质量 10-100。",
    },
    "batch_process:video_to_gif": {
        "video_fps": "帧率 1-30。",
        "video_width": "宽度 64-1920。",
        "video_start": "开始时间需 >= 0 秒。",
        "video_duration": "时长需 > 0 秒。",
    },
    "video_pipeline:encode": {
        "key": "流水线混淆会对每帧使用同一密钥。",
        "block_size": "分块建议 8-64。",
        "rounds": "轮数建议 1-12。",
    },
    "video_pipeline:resize": {
        "image_width": "统一宽高至少一个 > 0。",
        "image_height": "统一宽高至少一个 > 0。",
    },
}

PRESETS = {
    "video_to_gif": [
        {"label": "小体积", "video_fps": "8", "video_width": "320", "video_duration": "3"},
        {"label": "标准", "video_fps": "12", "video_width": "480", "video_duration": "4"},
        {"label": "高清", "video_fps": "15", "video_width": "640", "video_duration": "5"},
    ],
    "gif_compress": [
        {"label": "轻度", "video_width": "480", "gif_duration": "120", "gif_loop": "0"},
        {"label": "标准", "video_width": "360", "gif_duration": "90", "gif_loop": "0"},
        {"label": "极限", "video_width": "280", "gif_duration": "70", "gif_loop": "0"},
    ],
    "encode": [
        {"label": "轻量", "block_var": "12", "rounds_var": "2"},
        {"label": "标准", "block_var": "16", "rounds_var": "3"},
        {"label": "强化", "block_var": "24", "rounds_var": "5"},
    ],
    "batch_process:encode": [
        {"label": "轻量", "block_var": "12", "rounds_var": "2"},
        {"label": "标准", "block_var": "16", "rounds_var": "3"},
        {"label": "强化", "block_var": "24", "rounds_var": "5"},
    ],
    "batch_process:compress": [
        {"label": "高质", "image_quality": "88"},
        {"label": "标准", "image_quality": "82"},
        {"label": "小体积", "image_quality": "70"},
    ],
    "images_to_gif": [
        {"label": "流畅", "gif_duration": "80", "gif_loop": "0"},
        {"label": "标准", "gif_duration": "150", "gif_loop": "0"},
        {"label": "省体积", "gif_duration": "240", "gif_loop": "0"},
    ],
}

for _mode_key, _hints in PARAM_HINTS.items():
    if ":" not in _mode_key and _mode_key in MODE_META:
        MODE_META[_mode_key]["param_hints"] = _hints

GIF_WORKBENCH_MODES = {
    "images_to_gif",
    "gif_reverse",
    "gif_trim",
    "gif_first_frame",
    "gif_extract_frame",
    "gif_merge",
    "gif_resize",
    "gif_speed",
    "gif_compress",
    "gif_to_images",
}

VIDEO_WORKBENCH_MODES = {
    "video_thumbnail",
    "video_concat",
    "video_rotate",
    "video_mirror",
    "video_resize",
    "video_replace_audio",
    "trim_video",
    "video_compress",
    "video_mute",
    "extract_audio",
    "video_to_images",
    "images_to_video",
    "gif_to_video",
    "video_to_gif",
}


class ConfuseImageApp(ctk.CTk if not DND_READY else type("DndCTkBase", (ctk.CTk, TkinterDnD.DnDWrapper), {})):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("light")
        if DND_READY:
            try:
                self.TkdndVersion = TkinterDnD._require(self)
            except Exception:
                pass

        self.title("影图工厂")
        self.geometry("1020x760")
        self.minsize(860, 680)
        self.configure(fg_color=COLOR["bg"])

        self.mode_var = ctk.StringVar(value="home")
        self.mode_title_var = ctk.StringVar()
        self.mode_desc_var = ctk.StringVar()
        self.mode_scenario_var = ctk.StringVar()
        self.mode_caution_var = ctk.StringVar()
        self.status_var = ctk.StringVar(value="待处理")
        self.input_var = ctk.StringVar()
        self.second_input_var = ctk.StringVar()
        self.third_input_var = ctk.StringVar()
        self.split_r_var = ctk.BooleanVar(value=True)
        self.split_g_var = ctk.BooleanVar(value=True)
        self.split_b_var = ctk.BooleanVar(value=True)
        self.phantom_intensity_var = ctk.StringVar(value="1.0")
        self.phantom_bg_var = ctk.StringVar(value="white")
        self.output_dir_var = ctk.StringVar()
        self.output_name_var = ctk.StringVar()
        self.key_var = ctk.StringVar()
        self.block_var = ctk.StringVar(value="16")
        self.rounds_var = ctk.StringVar(value="3")
        self._encode_estimate_var = ctk.StringVar(value="导入图片后预估混淆强度。")
        self._encode_restore_result_var = ctk.StringVar(value="")
        self._encode_restore_path = ""
        self._decode_diagnose_var = ctk.StringVar(value="导入混淆图并填写参数后显示诊断。")
        self._hide_capacity_var = ctk.StringVar(value="选择载体图后显示可隐藏容量。")
        self._hide_perturb_image = None
        self._hide_perturb_label = None
        self.gif_duration_var = ctk.StringVar(value="250")
        self.gif_loop_var = ctk.StringVar(value="0")
        self.gif_speed_factor_var = ctk.StringVar(value="1.0")
        self._gif_frame_durations_ms = []
        self.video_fps_var = ctk.StringVar(value="10")
        self.video_width_var = ctk.StringVar(value="480")
        self.video_height_var = ctk.StringVar(value="0")
        self.video_keep_aspect_var = ctk.BooleanVar(value=True)
        self.video_resize_strategy_var = ctk.StringVar(value="填充黑边")
        self.video_concat_compat_var = ctk.StringVar(value="")
        self._video_concat_metas: list = []
        self.video_start_var = ctk.StringVar(value="0")
        self.video_duration_var = ctk.StringVar(value="3")
        self.image_width_var = ctk.StringVar(value="1080")
        self.image_height_var = ctk.StringVar(value="1080")
        self.image_quality_var = ctk.StringVar(value="82")
        self.image_format_var = ctk.StringVar(value="jpg")
        self.batch_action_var = ctk.StringVar(value="encode")
        self.pipeline_action_var = ctk.StringVar(value="encode")
        self.pipeline_export_var = ctk.StringVar(value="none")
        self.hidden_text_var = ctk.StringVar()
        self.final_path_var = ctk.StringVar(value="尚未设置输出")
        self.params_value_var = ctk.StringVar(value="-")
        self.preview_note_var = ctk.StringVar(value="选择图片后会在这里显示预览。")
        self.input_preview_note_var = ctk.StringVar(value="拖入或选择图片后，会在这里显示输入预览。")
        self.output_preview_note_var = ctk.StringVar(value="处理完成后，会在这里显示输出预览。")
        self.text_result_var = ctk.StringVar(value="")
        self.last_result_var = ctk.StringVar(value="这里会显示最近一次处理结果和下一步建议。")
        self.default_output_dir_var = ctk.StringVar()
        self.auto_open_var = tk.BooleanVar(value=True)
        self.remember_history_var = tk.BooleanVar(value=True)
        self.dark_mode_var = tk.BooleanVar(value=False)
        self.output_estimate_var = ctk.StringVar(value="预估输出：等待输入")
        self.video_playhead_var = ctk.StringVar(value="00:00 / 00:00")
        self.video_range_var = ctk.StringVar(value="截取区间：尚未选择视频")
        self.video_summary_var = ctk.StringVar(value="导入视频后，这里会显示时长、尺寸、音轨和导出摘要。")
        self.video_exact_time_var = ctk.StringVar(value="当前定位：0.00s")
        self.video_timeline_scale_var = ctk.StringVar(value="0.00s / 0.00s")
        self.video_mode_hint_var = ctk.StringVar(value="按时间轴选画面后，再决定是导出 GIF、截图还是裁剪片段。")
        self.video_output_plan_var = ctk.StringVar(value="输出计划：导入视频并设置参数后显示。")
        self.video_points_var = ctk.StringVar(value="截图点位：暂无")
        self.audio_inspector_var = ctk.StringVar(value="音轨检查：导入视频后显示。")
        self.audio_format_var = ctk.StringVar(value="MP3")
        self._last_extract_audio_path = ""
        self.gif_playhead_var = ctk.StringVar(value="第 0 帧 / 共 0 帧")
        self.gif_range_var = ctk.StringVar(value="帧区间：尚未选择 GIF")
        self.gif_summary_var = ctk.StringVar(value="导入 GIF 后，这里会显示帧数、总时长、速度和导出摘要。")
        self.gif_exact_time_var = ctk.StringVar(value="当前帧：#0 · 0ms")
        self.gif_timeline_scale_var = ctk.StringVar(value="0.00s / 0.00s")
        self.gif_mode_hint_var = ctk.StringVar(value="先看帧，再决定抽帧、裁剪还是调速。")
        self.gif_selection_var = ctk.StringVar(value="裁剪标记：暂无")
        self.gif_output_plan_var = ctk.StringVar(value="输出计划：导入 GIF 或图片序列后显示。")
        self.crop_status_var = ctk.StringVar(value="裁剪框：等待输入图片")
        self.settings_diagnostics_var = ctk.StringVar(value="诊断状态：等待刷新")
        self.home_environment_var = ctk.StringVar(value="环境状态：等待检测")

        self._filename_dirty = False
        self._preview_image: ctk.CTkImage | None = None
        self._input_preview_image: ctk.CTkImage | None = None
        self._output_preview_image: ctk.CTkImage | None = None
        self._video_workbench_preview_image: ctk.CTkImage | None = None
        self._gif_workbench_preview_image: ctk.CTkImage | None = None
        self._mode_buttons: dict[str, ctk.CTkButton] = {}
        self._mode_groups: dict[str, list[str]] = {
            "首页": ["home"],
            "图片类": [
                "encode", "decode", "phantom", "prism", "hide_text", "read_text", "restore_bundle",
                "split_channels", "merge_channels", "image_crop", "image_rotate", "image_mirror",
                "image_collage", "image_nine_grid", "image_stitch", "image_batch_rename", "image_batch_suffix",
            ],
            "GIF 类": [
                "images_to_gif", "gif_to_images", "gif_speed", "gif_compress", "gif_reverse",
                "gif_trim", "gif_first_frame", "gif_extract_frame", "gif_merge", "gif_resize",
            ],
            "视频类": [
                "video_to_gif", "video_to_images", "images_to_video", "gif_to_video", "trim_video",
                "video_thumbnail", "video_concat", "video_rotate", "video_mirror", "video_resize",
                "video_replace_audio", "video_compress", "video_mute", "extract_audio",
            ],
            "批量与流水线": ["batch_process", "video_pipeline"],
            "管理": ["settings"],
        }
        self._expanded_groups: set[str] = set()
        self._quick_actions = [
            ("生成混淆图", "把普通图处理成可逆伪装图", "encode"),
            ("隐藏文字", "把一句话写进图片里", "hide_text"),
            ("自动还原", "自动尝试多种恢复方式", "restore_bundle"),
        ]
        self._templates = [
            {"title": "藏一句话到图片", "desc": "快速把一句短文本写进图片里，适合彩蛋图和私密分享。", "mode": "hide_text", "input": "1 张图片 + 文本 + 密钥", "output": "藏字 PNG"},
            {"title": "双图伪装玩法", "desc": "把白底图和黑底图组合成一张幻影坦克图。", "mode": "phantom", "input": "明图 + 暗图", "output": "透明伪装 PNG"},
            {"title": "RGB 通道拆分", "desc": "直接把图片拆成三个通道，适合观察和教学。", "mode": "split_channels", "input": "1 张图片", "output": "R/G/B 三张 PNG"},
            {"title": "可逆混淆图", "desc": "从一张普通图片开始，生成可恢复的伪装图。", "mode": "encode", "input": "1 张图片 + 密钥", "output": "可还原 PNG"},
        ]
        self._history_entries: list[dict[str, str]] = []
        self._multi_input_paths: list[str] = []
        self._queue_undo_stack: list[list[str]] = []
        self._gif_merge_selected: int = -1
        self._gif_merge_thumbs: list = []
        self._layout_mode = ""
        self._cancel_requested = False
        self._busy = False
        self._batch_results: dict[int, dict[str, str]] = {}
        self._batch_row_status_labels: list[tuple[int, ctk.CTkLabel]] = []
        self._preset_buttons: list[ctk.CTkButton] = []
        self._drag_enabled = False
        self._active_info_section: str | None = None
        self._info_toolbar_buttons: dict[str, ctk.CTkButton] = {}
        self._info_section_frames: dict[str, ctk.CTkFrame] = {}
        self._advanced_params_expanded = False
        self._advanced_sections_state: dict[str, bool] = {"gif": False, "video": False, "image": False, "text": False}
        self._video_duration_seconds = 0.0
        self._video_current_seconds = 0.0
        self._gif_total_frames = 0
        self._gif_total_duration_seconds = 0.0
        self._gif_current_frame_index = 0
        self._video_media_path: Path | None = None
        self._gif_media_path: Path | None = None
        self._gif_frame_offsets_ms: list[int] = []
        self._video_strip_images: list[ctk.CTkImage] = []
        self._gif_strip_images: list[ctk.CTkImage] = []
        self._video_slider_syncing = False
        self._gif_slider_syncing = False
        self._video_thumbnail_points: list[float] = []
        self._gif_extract_frame_points: list[int] = []
        self._video_source_width = 0
        self._video_source_height = 0
        self._compact_view = False
        self._video_workbench_ready = False
        self._gif_workbench_ready = False

        self._load_app_state()
        self._prepare_initial_theme()
        self._build_ui()
        self._bind_updates()
        # 默认展开首页、图片、GIF、视频分组，其余折叠
        for group_name in self._mode_groups:
            if group_name in {"首页", "图片类", "GIF 类", "视频类"}:
                self._expanded_groups.add(group_name)
                self._set_group_label_state(group_name, True)
            else:
                self._set_group_label_state(group_name, False)
                for btn in self._group_buttons.get(group_name, []):
                    btn.grid_remove()
        self._set_mode("home")
        self.bind("<Configure>", self._on_resize)
        self._bind_shortcuts()
        self._setup_drag_and_drop()
        self._apply_theme(initial=True)
        self.after(80, self._present_window)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_workspace()
        self._apply_responsive_layout()

    def _present_window(self) -> None:
        try:
            self.deiconify()
            self.lift()
            self.attributes("-topmost", True)
            self.focus_force()
            self.after(180, lambda: self.attributes("-topmost", False))
        except Exception:
            pass

    def _prepare_initial_theme(self) -> None:
        COLOR.clear()
        COLOR.update(self._theme_palette())
        ctk.set_appearance_mode("dark" if self.dark_mode_var.get() else "light")

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(self, width=190, corner_radius=0, fg_color=COLOR["sidebar_bg"])
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(sidebar, text="影图", text_color=COLOR["text_on_primary"], font=(*FONT, 28, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["lg"], pady=(SP["lg"], 0)
        )
        ctk.CTkLabel(
            sidebar,
            text="影图处理工厂",
            text_color=COLOR["sidebar_text"],
            font=(*FONT, FONT_SIZES["hint"]),
        ).grid(row=1, column=0, sticky="w", padx=SP["lg"], pady=(2, SP["md"]))

        self._toolbar_drawer_hide_button: ctk.CTkButton | None = None

        # 搜索框
        search_row = ctk.CTkFrame(sidebar, fg_color="transparent")
        search_row.grid(row=2, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["sm"]))
        search_row.grid_columnconfigure(0, weight=1)
        self.sidebar_search_var = ctk.StringVar()
        self.sidebar_search_var.trace_add("write", lambda *_: self._filter_sidebar())
        self.sidebar_search_entry = ctk.CTkEntry(
            search_row, textvariable=self.sidebar_search_var,
            height=32, placeholder_text="搜索功能...",
            border_color=COLOR["sidebar_hover"], fg_color=COLOR["sidebar_hover"],
            text_color=COLOR["sidebar_text_active"], corner_radius=RADIUS["sm"],
            font=(*FONT, FONT_SIZES["hint"]),
        )
        self.sidebar_search_entry.grid(row=0, column=0, sticky="ew")

        mode_list = ctk.CTkScrollableFrame(sidebar, fg_color="transparent")
        mode_list.grid(row=3, column=0, sticky="nsew", padx=SP["sm"])
        mode_list.grid_columnconfigure(0, weight=1)

        row = 0
        self._group_labels: dict[str, ctk.CTkLabel] = {}
        self._group_buttons: dict[str, list[ctk.CTkButton]] = {}
        self._sidebar_mode_list = mode_list
        for group_name, modes in self._mode_groups.items():
            group_label = ctk.CTkLabel(
                mode_list,
                text=self._group_label_text(group_name, False),
                text_color=COLOR["sidebar_group"],
                font=(*FONT, FONT_SIZES["hint"], "bold"),
                cursor="hand2",
            )
            group_label.grid(row=row, column=0, sticky="w", padx=10, pady=(SP["sm"] if row else 0, SP["xs"]))
            group_label.bind("<Button-1>", lambda e, g=group_name: self._toggle_group(g))
            self._group_labels[group_name] = group_label
            row += 1
            self._group_buttons[group_name] = []
            for mode in modes:
                button = ctk.CTkButton(
                    mode_list,
                    text=MODE_META[mode]["label"],
                    height=36,
                    corner_radius=RADIUS["md"],
                    anchor="w",
                    fg_color="transparent",
                    hover_color=COLOR["sidebar_hover"],
                    text_color=COLOR["sidebar_text_active"],
                    font=(*FONT, FONT_SIZES["body"], "bold"),
                    command=lambda m=mode: self._set_mode(m),
                )
                button.grid(row=row, column=0, sticky="ew", padx=8, pady=2)
                self._mode_buttons[mode] = button
                self._group_buttons[group_name].append(button)
                row += 1

    def _build_workspace(self) -> None:
        workspace = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace_frame = workspace
        workspace.grid(row=0, column=1, sticky="nsew", padx=(SP["lg"], SP["sm"]), pady=SP["lg"])
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_rowconfigure(2, weight=1)
        workspace.grid_rowconfigure(3, weight=0)

        toolbar = ctk.CTkFrame(workspace, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
        self.top_toolbar = toolbar
        toolbar.grid(row=0, column=0, sticky="ew", pady=(0, SP["md"]))
        toolbar.grid_columnconfigure(0, weight=1)

        top_row = ctk.CTkFrame(toolbar, fg_color="transparent")
        top_row.grid(row=0, column=0, sticky="ew", padx=SP["lg"], pady=(SP["xs"], SP["xs"]))
        top_row.grid_columnconfigure(1, weight=1)

        left_actions = ctk.CTkFrame(top_row, fg_color="transparent")
        left_actions.grid(row=0, column=0, sticky="w")
        self.toolbar_home_button = ctk.CTkButton(left_actions, text="首页", width=64, height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._set_mode("home"))
        self.toolbar_home_button.grid(row=0, column=0, padx=(0, SP["xs"]))
        self.toolbar_settings_button = ctk.CTkButton(left_actions, text="设置", width=64, height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._set_mode("settings"))
        self.toolbar_settings_button.grid(row=0, column=1, padx=(0, SP["xs"]))
        self.toolbar_help_button = ctk.CTkButton(left_actions, text="帮助", width=64, height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._show_help)
        self.toolbar_help_button.grid(row=0, column=2)

        right_actions = ctk.CTkFrame(top_row, fg_color="transparent")
        right_actions.grid(row=0, column=1, sticky="e")
        self.toolbar_compact_button = ctk.CTkButton(right_actions, text="紧凑", width=64, height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._toggle_compact_view)
        self.toolbar_compact_button.grid(row=0, column=0, padx=(0, SP["xs"]))
        self.toolbar_theme_button = ctk.CTkButton(right_actions, text="暗色", width=64, height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._toggle_theme_from_toolbar)
        self.toolbar_theme_button.grid(row=0, column=1)

        drawer_row = ctk.CTkFrame(toolbar, fg_color="transparent")
        drawer_row.grid(row=1, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.drawer_button_row = drawer_row
        drawer_row.grid_columnconfigure(0, weight=1)
        drawer_actions = ctk.CTkFrame(drawer_row, fg_color="transparent")
        drawer_actions.grid(row=0, column=0, sticky="w")
        for index, (label, section) in enumerate((("预览", "preview"), ("摘要", "summary"), ("结果反馈", "result"))):
            button = ctk.CTkButton(
                drawer_actions,
                text=label,
                width=74,
                height=28,
                fg_color=COLOR["btn_secondary"],
                text_color=COLOR["text_heading"],
                hover_color=COLOR["btn_secondary_hover"],
                command=lambda s=section: self._toggle_info_section(s),
            )
            button.grid(row=0, column=index, padx=(0, SP["xs"]))
            self._info_toolbar_buttons[section] = button
        self._toolbar_drawer_hide_button = ctk.CTkButton(drawer_row, text="收起", width=60, height=28, fg_color=COLOR["card_alt"], text_color=COLOR["text_muted"], hover_color=COLOR["btn_secondary_hover"], command=self._hide_info_drawer)
        self._toolbar_drawer_hide_button.grid(row=0, column=1, sticky="e")

        hero = ctk.CTkFrame(workspace, fg_color=COLOR["card_highlight"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border_strong"])
        self.hero_frame = hero
        hero.grid(row=1, column=0, sticky="ew", pady=(0, SP["md"]))
        hero.grid_columnconfigure(0, weight=1)

        self.hero_title_label = ctk.CTkLabel(hero, textvariable=self.mode_title_var, text_color=COLOR["text_heading"], font=(*FONT, 30, "bold"))
        self.hero_title_label.grid(
            row=0, column=0, sticky="w", padx=SP["xl"], pady=(SP["sm"], 2)
        )
        self.hero_desc_label = ctk.CTkLabel(hero, textvariable=self.mode_desc_var, text_color=COLOR["text_subheading"], font=(*FONT, 13, "bold"))
        self.hero_desc_label.grid(
            row=1, column=0, sticky="w", padx=SP["xl"], pady=(0, 2)
        )
        self.hero_scenario_label = ctk.CTkLabel(hero, textvariable=self.mode_scenario_var, text_color=COLOR["primary"], font=(*FONT, 10, "bold"))
        self.hero_scenario_label.grid(
            row=2, column=0, sticky="w", padx=SP["xl"], pady=(0, SP["xs"])
        )

        ctk.CTkButton(
            hero,
            text="帮助 F1",
            command=self._show_help,
            width=82,
            height=30,
            fg_color=COLOR["card"],
            hover_color=COLOR["card_soft"],
            text_color=COLOR["text"],
            border_width=1,
            border_color=COLOR["border_strong"],
            font=(*FONT, FONT_SIZES["body"], "bold"),
        ).grid(row=0, column=1, rowspan=4, sticky="e", padx=(SP["sm"], SP["xl"]))

        self.home_frame = ctk.CTkScrollableFrame(workspace, fg_color="transparent")
        self.home_frame.grid(row=2, column=0, sticky="nsew")
        self.home_frame.grid_columnconfigure((0, 1), weight=1)
        self._build_home_dashboard(self.home_frame)

        self.templates_frame = ctk.CTkScrollableFrame(workspace, fg_color="transparent")
        self.templates_frame.grid(row=2, column=0, sticky="nsew")
        self.templates_frame.grid_columnconfigure((0, 1), weight=1)
        self._build_templates_page(self.templates_frame)

        self.settings_frame = ctk.CTkScrollableFrame(workspace, fg_color="transparent")
        self.settings_frame.grid(row=2, column=0, sticky="nsew")
        self.settings_frame.grid_columnconfigure(0, weight=1)
        self._build_settings_page(self.settings_frame)

        self.video_workbench_frame = ctk.CTkScrollableFrame(workspace, fg_color="transparent")
        self.video_workbench_frame.grid(row=2, column=0, sticky="nsew")
        self.video_workbench_frame.grid_columnconfigure(0, weight=1)

        self.gif_workbench_frame = ctk.CTkScrollableFrame(workspace, fg_color="transparent")
        self.gif_workbench_frame.grid(row=2, column=0, sticky="nsew")
        self.gif_workbench_frame.grid_columnconfigure(0, weight=1)

        body = ctk.CTkScrollableFrame(workspace, fg_color="transparent")
        self.body = body
        body.grid(row=2, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)

        self.asset_card = self._make_card(body, "素材与结果", 0)
        self.settings_card = self._make_card(body, "参数与操作", 1)
        self.asset_card.grid_configure(column=0, columnspan=1, padx=6, pady=(4, 6))
        self.settings_card.grid_configure(column=0, columnspan=1, padx=6, pady=(0, 6))

        self._build_asset_card(self.asset_card)
        self._build_settings_card(self.settings_card)
        self.bottom_panel = ctk.CTkFrame(workspace, fg_color="transparent")
        self.bottom_panel.grid(row=3, column=0, sticky="ew", pady=(SP["sm"], 0))
        self.bottom_panel.grid_columnconfigure(0, weight=1)

        self.preview_panel = self._make_bottom_card(self.bottom_panel, "预览", 0)
        self.summary_panel = self._make_bottom_card(self.bottom_panel, "摘要", 0)
        self.result_panel = self._make_bottom_card(self.bottom_panel, "结果反馈", 0)
        self._info_section_frames = {
            "preview": self.preview_panel,
            "summary": self.summary_panel,
            "result": self.result_panel,
        }

        self.preview_label = ctk.CTkLabel(
            self.preview_panel,
            text="未选择图片",
            text_color=COLOR["text_hint"],
            font=(*FONT, 15),
            fg_color=COLOR["info_bg"],
            corner_radius=RADIUS["lg"],
            height=140,
        )
        self.preview_label.grid(row=1, column=0, sticky="nsew", padx=SP["lg"], pady=(0, SP["sm"]))
        ctk.CTkLabel(
            self.preview_panel,
            textvariable=self.preview_note_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, FONT_SIZES["hint"]),
            wraplength=280,
            justify="left",
        ).grid(row=2, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["md"]))

        summary = ctk.CTkFrame(self.summary_panel, fg_color=COLOR["card_alt"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border"])
        summary.grid(row=1, column=0, sticky="nsew", padx=SP["lg"], pady=(0, SP["md"]))
        summary.grid_columnconfigure(1, weight=1)
        self._summary_row(summary, 0, "状态", self.status_var)
        self._summary_row(summary, 1, "模式", self.mode_title_var)
        self._summary_row(summary, 2, "输出", self.final_path_var, wrap=260)
        self._summary_row(summary, 3, "参数", self.params_value_var, wrap=260)

        self.result_card_frame = ctk.CTkFrame(self.result_panel, fg_color="transparent")
        self.result_card_frame.grid(row=1, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.result_card_frame.grid_columnconfigure(0, weight=1)

        self._default_result_card = ctk.CTkLabel(
            self.result_card_frame,
            text="处理后结果会显示在这里",
            text_color=COLOR["text_hint"],
            font=(*FONT, FONT_SIZES["hint"]),
            wraplength=260,
            justify="left",
        )
        self._default_result_card.grid(row=0, column=0, sticky="w")

        ctk.CTkLabel(
            self.result_panel,
            textvariable=self.last_result_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, FONT_SIZES["hint"]),
            wraplength=280,
            justify="left",
        ).grid(row=2, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        ctk.CTkLabel(self.result_panel, text="读取结果", text_color=COLOR["text"], font=(*FONT, FONT_SIZES["title"], "bold")).grid(
            row=3, column=0, sticky="w", padx=SP["lg"], pady=(SP["xs"], SP["xs"])
        )
        self.text_result_label = ctk.CTkLabel(
            self.result_panel,
            textvariable=self.text_result_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, FONT_SIZES["hint"]),
            wraplength=280,
            justify="left",
        )
        self.text_result_label.grid(row=4, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["md"]))
        text_result_actions = ctk.CTkFrame(self.result_panel, fg_color="transparent")
        text_result_actions.grid(row=5, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["md"]))
        text_result_actions.grid_columnconfigure((0, 1), weight=1)
        self.copy_text_result_button = ctk.CTkButton(
            text_result_actions,
            text="复制文本",
            command=self._copy_text_result,
            height=30,
            state=tk.DISABLED,
            fg_color=COLOR["btn_secondary"],
            text_color=COLOR["text"],
            hover_color=COLOR["btn_secondary_hover"],
            font=(*FONT, 11, "bold"),
        )
        self.copy_text_result_button.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.save_text_result_button = ctk.CTkButton(
            text_result_actions,
            text="保存为 TXT",
            command=self._save_text_result,
            height=30,
            state=tk.DISABLED,
            fg_color=COLOR["btn_secondary"],
            text_color=COLOR["text"],
            hover_color=COLOR["btn_secondary_hover"],
            font=(*FONT, 11, "bold"),
        )
        self.save_text_result_button.grid(row=0, column=1, sticky="ew", padx=(SP["xs"], 0))
        self._hide_info_drawer()

    def _build_home_dashboard(self, parent: ctk.CTkScrollableFrame) -> None:
        welcome = ctk.CTkFrame(parent, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
        welcome.grid(row=0, column=0, columnspan=2, sticky="ew", padx=6, pady=6)
        welcome.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(welcome, text="把图片伪装、藏字、还原，一站完成", text_color=COLOR["text"], font=(*FONT, 24, "bold")).grid(
            row=0, column=0, sticky="w", padx=18, pady=(18, 6)
        )
        ctk.CTkLabel(
            welcome,
            text="更适合创作者、兴趣玩法和图像实验的桌面工具。先从首页推荐开始，再进入图片、GIF、视频等分类。",
            text_color=COLOR["text_muted"],
            font=(*FONT, FONT_SIZES["body"]),
            wraplength=620,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["md"]))
        action_row = ctk.CTkFrame(welcome, fg_color="transparent")
        action_row.grid(row=2, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["lg"]))
        ctk.CTkButton(action_row, text="立即开始", width=110, height=38, fg_color=COLOR["primary"], hover_color=COLOR["primary_hover"], command=lambda: self._set_mode("encode")).grid(
            row=0, column=0, padx=(0, SP["sm"])
        )
        ctk.CTkButton(
            action_row,
            text="试试示例图",
            width=110,
            height=38,
            fg_color=COLOR["btn_secondary"],
            hover_color=COLOR["btn_secondary_hover"],
            text_color=COLOR["text"],
            command=self._load_sample_image,
        ).grid(row=0, column=1)

        env_card = ctk.CTkFrame(welcome, fg_color=COLOR["card_alt"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border_strong"])
        env_card.grid(row=0, column=1, rowspan=3, sticky="nsew", padx=(SP["sm"], SP["lg"]), pady=SP["lg"])
        env_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(env_card, text="环境与输出", text_color=COLOR["text_heading"], font=(*FONT, 14, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["md"], pady=(SP["sm"], 2)
        )
        ctk.CTkLabel(
            env_card,
            textvariable=self.home_environment_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, FONT_SIZES["hint"]),
            wraplength=260,
            justify="left",
        ).grid(row=1, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        env_actions = ctk.CTkFrame(env_card, fg_color="transparent")
        env_actions.grid(row=2, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        env_actions.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkButton(env_actions, text="打开目录", height=28, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._open_default_output_dir).grid(
            row=0, column=0, sticky="ew", padx=(0, SP["xs"])
        )
        ctk.CTkButton(env_actions, text="去设置", height=28, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=lambda: self._set_mode("settings")).grid(
            row=0, column=1, sticky="ew", padx=(SP["xs"], 0)
        )
        self._refresh_home_environment()

        quick_card = ctk.CTkFrame(parent, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
        quick_card.grid(row=1, column=0, sticky="nsew", padx=6, pady=6)
        quick_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(quick_card, text="首页推荐", text_color=COLOR["text"], font=(*FONT, 17, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["lg"], pady=(SP["md"], SP["sm"])
        )
        for index, (title, desc, mode) in enumerate(self._quick_actions, start=1):
            item = ctk.CTkFrame(quick_card, fg_color=COLOR["card_alt"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border_strong"])
            item.grid(row=index, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
            item.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(item, text=title, text_color=COLOR["text"], font=(*FONT, FONT_SIZES["title"], "bold")).grid(
                row=0, column=0, sticky="w", padx=SP["md"], pady=(SP["sm"], 2)
            )
            ctk.CTkLabel(item, text=desc, text_color=COLOR["text_muted"], font=(*FONT, FONT_SIZES["hint"])).grid(
                row=1, column=0, sticky="w", padx=SP["md"], pady=(0, SP["sm"])
            )
            ctk.CTkButton(item, text="进入", width=78, height=30, fg_color=COLOR["sidebar_hover"], command=lambda m=mode: self._set_mode(m)).grid(
                row=0, column=1, rowspan=2, padx=SP["md"], pady=SP["sm"]
            )

        history_card = ctk.CTkFrame(parent, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
        history_card.grid(row=1, column=1, sticky="nsew", padx=6, pady=6)
        history_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(history_card, text="最近处理", text_color=COLOR["text"], font=(*FONT, 17, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["lg"], pady=(SP["md"], SP["sm"])
        )
        self.home_history_frame = ctk.CTkFrame(history_card, fg_color="transparent")
        self.home_history_frame.grid(row=1, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.home_history_frame.grid_columnconfigure(0, weight=1)
        self._refresh_home_history()

        # 功能分类入口卡片
        feat_card = ctk.CTkFrame(parent, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
        feat_card.grid(row=2, column=0, columnspan=2, sticky="ew", padx=6, pady=6)
        feat_card.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)
        ctk.CTkLabel(feat_card, text="功能分类", text_color=COLOR["text"], font=(*FONT, 17, "bold")).grid(
            row=0, column=0, columnspan=5, sticky="w", padx=SP["lg"], pady=(SP["md"], SP["sm"])
        )
        categories = [
            ("图片工具", "裁剪/旋转/镜像/拼图/九宫格/水印", "image_crop"),
            ("GIF 工具", "调速/压缩/倒放/裁剪/合并/改尺寸", "gif_reverse"),
            ("视频工具", "截图/拼接/旋转/镜像/静音/改分辨率", "video_thumbnail"),
            ("批量处理", "批量压缩/转换/静音/GIF调速/提取音频", "batch_process"),
            ("高级流水线", "视频拆帧→批量处理→回拼GIF/MP4", "video_pipeline"),
        ]
        for col, (title, desc, mode) in enumerate(categories):
            btn = ctk.CTkFrame(feat_card, fg_color=COLOR["btn_secondary"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border"])
            btn.grid(row=1, column=col, sticky="nsew", padx=6, pady=(0, SP["md"]))
            ctk.CTkLabel(btn, text=title, text_color=COLOR["primary"], font=(*FONT, FONT_SIZES["title"], "bold")).pack(pady=(SP["md"], SP["xs"]))
            ctk.CTkLabel(btn, text=desc, text_color=COLOR["text_hint"], font=(*FONT, 10), wraplength=120, justify="center").pack(pady=(0, SP["sm"]))
            btn.bind("<Button-1>", lambda e, m=mode: self._set_mode(m))
            for child in btn.winfo_children():
                child.bind("<Button-1>", lambda e, m=mode: self._set_mode(m))

    def _build_video_workbench(self, parent: ctk.CTkScrollableFrame) -> None:
        player_card = self._make_card(parent, "视频工作台", 0)
        player_card.grid_configure(padx=6, pady=(4, 6))
        player_card.grid_columnconfigure((0, 1), weight=1)

        self.video_preview_box = ctk.CTkLabel(
            player_card,
            text="视频主预览区\n\n这里将承载播放器、当前帧和关键画面定位。",
            text_color=COLOR["text_hint"],
            fg_color=COLOR["info_bg"],
            corner_radius=RADIUS["lg"],
            height=220,
            justify="center",
            font=(*FONT, 16, "bold"),
        )
        self.video_preview_box.grid(row=1, column=0, sticky="nsew", padx=(SP["lg"], SP["sm"]), pady=(0, SP["sm"]))

        video_summary_card = ctk.CTkFrame(player_card, fg_color=COLOR["card_alt"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border"])
        video_summary_card.grid(row=1, column=1, sticky="nsew", padx=(SP["sm"], SP["lg"]), pady=(0, SP["sm"]))
        video_summary_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(video_summary_card, text="任务摘要", text_color=COLOR["text_heading"], font=(*FONT, 14, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["md"], pady=(SP["sm"], SP["xs"])
        )
        ctk.CTkLabel(video_summary_card, textvariable=self.video_summary_var, text_color=COLOR["text"], font=(*FONT, 11), wraplength=280, justify="left").grid(
            row=1, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["xs"])
        )
        ctk.CTkLabel(video_summary_card, textvariable=self.video_playhead_var, text_color=COLOR["primary"], font=(*FONT, 12, "bold")).grid(
            row=2, column=0, sticky="w", padx=SP["md"], pady=(0, SP["xs"])
        )
        ctk.CTkLabel(video_summary_card, textvariable=self.video_range_var, text_color=COLOR["text_muted"], font=(*FONT, 11), wraplength=280, justify="left").grid(
            row=3, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"])
        )
        ctk.CTkLabel(video_summary_card, textvariable=self.video_mode_hint_var, text_color=COLOR["text_hint"], font=(*FONT, 10), wraplength=280, justify="left").grid(
            row=4, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"])
        )
        ctk.CTkLabel(
            video_summary_card,
            textvariable=self.video_output_plan_var,
            text_color=COLOR["text_muted"],
            fg_color=COLOR["estimate_bg"],
            corner_radius=RADIUS["md"],
            font=(*FONT, 10),
            wraplength=280,
            justify="left",
            anchor="w",
        ).grid(row=5, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.audio_inspector_card = ctk.CTkFrame(
            video_summary_card,
            fg_color=COLOR["card"],
            corner_radius=RADIUS["md"],
            border_width=1,
            border_color=COLOR["border_light"],
        )
        self.audio_inspector_card.grid(row=6, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.audio_inspector_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.audio_inspector_card,
            text="音轨检查",
            text_color=COLOR["text_subheading"],
            font=(*FONT, 12, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
        ctk.CTkLabel(
            self.audio_inspector_card,
            textvariable=self.audio_inspector_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, 10),
            wraplength=280,
            justify="left",
        ).grid(row=1, column=0, sticky="ew", padx=SP["sm"], pady=SP["xs"])
        audio_action_row = ctk.CTkFrame(self.audio_inspector_card, fg_color="transparent")
        audio_action_row.grid(row=2, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))
        audio_action_row.grid_columnconfigure((0, 1), weight=1)
        self.audio_select_button = ctk.CTkButton(
            audio_action_row,
            text="选择音频",
            height=26,
            fg_color=COLOR["btn_secondary"],
            text_color=COLOR["text"],
            hover_color=COLOR["btn_secondary_hover"],
            command=self._select_second_input,
        )
        self.audio_select_button.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.audio_check_button = ctk.CTkButton(
            audio_action_row,
            text="刷新检查",
            height=26,
            fg_color=COLOR["sidebar_hover"],
            hover_color=COLOR["btn_dark_hover"],
            command=self._refresh_special_workbench_state,
        )
        self.audio_check_button.grid(row=0, column=1, sticky="ew", padx=(SP["xs"], 0))

        # 导出格式选择（仅提取音频显示，选中高亮）
        self.audio_format_frame = ctk.CTkFrame(self.audio_inspector_card, fg_color="transparent")
        self.audio_format_frame.grid(row=3, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))
        self.audio_format_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.audio_format_frame, text="导出格式",
            text_color=COLOR["text_subheading"], font=(*FONT, 11, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, SP["xs"]))
        fmt_btn_row = ctk.CTkFrame(self.audio_format_frame, fg_color="transparent")
        fmt_btn_row.grid(row=1, column=0, sticky="ew")
        fmt_btn_row.grid_columnconfigure(tuple(range(5)), weight=1)
        self.audio_format_buttons = {}
        _audio_fmts = [("MP3", "MP3"), ("WAV", "WAV"), ("AAC", "AAC"), ("OGG", "OGG"), ("FLAC", "FLAC")]
        for _i, (_lbl, _val) in enumerate(_audio_fmts):
            _b = ctk.CTkButton(
                fmt_btn_row, text=_lbl, width=52, height=26,
                fg_color=COLOR["btn_secondary"], text_color=COLOR["text"],
                hover_color=COLOR["btn_secondary_hover"],
                command=lambda v=_val: (self.audio_format_var.set(v), self._sync_audio_inspector_panel("extract_audio")),
            )
            _b.grid(row=0, column=_i, padx=2, sticky="ew")
            self.audio_format_buttons[_val] = _b
        self.audio_format_frame.grid_remove()

        # 试听按钮（仅提取音频显示，提取完成后可点）
        self.audio_preview_button = ctk.CTkButton(
            self.audio_inspector_card, text="▶ 试听提取的音频",
            height=30, state=tk.DISABLED,
            fg_color=COLOR["primary"], hover_color=COLOR["primary_hover"],
            text_color="#FFFFFF",
            command=self._on_preview_extracted_audio,
        )
        self.audio_preview_button.grid(row=4, column=0, sticky="ew", padx=SP["sm"], pady=(SP["xs"], SP["xs"]))
        self.audio_preview_button.grid_remove()

        self.audio_inspector_card.grid_remove()

        timeline_card = self._make_card(parent, "时间轴与截取", 1)
        timeline_card.grid_configure(padx=6, pady=(0, 6))
        timeline_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            timeline_card,
            text="直接在这里定位画面、设定起止区间，再决定导出 GIF、截图还是裁剪片段。",
            text_color=COLOR["text_muted"],
            font=(*FONT, 10),
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_seek_slider = ctk.CTkSlider(timeline_card, from_=0, to=100, number_of_steps=100, command=self._on_video_seek_slider)
        self.video_seek_slider.grid(row=2, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_seek_slider.set(0)

        video_tick_row = ctk.CTkFrame(timeline_card, fg_color="transparent")
        video_tick_row.grid(row=3, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        video_tick_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(video_tick_row, text="0.00s", text_color=COLOR["text_hint"], font=(*FONT, 10)).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(video_tick_row, textvariable=self.video_exact_time_var, text_color=COLOR["primary"], font=(*FONT, 10, "bold")).grid(row=0, column=1, sticky="ew")
        ctk.CTkLabel(video_tick_row, textvariable=self.video_timeline_scale_var, text_color=COLOR["text_hint"], font=(*FONT, 10)).grid(row=0, column=2, sticky="e")

        self.video_strip_frame = ctk.CTkFrame(timeline_card, fg_color="transparent")
        self.video_strip_frame.grid(row=4, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_strip_frame.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)

        video_jump_row = ctk.CTkFrame(timeline_card, fg_color="transparent")
        video_jump_row.grid(row=5, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        video_jump_row.grid_columnconfigure((0, 1, 2, 3, 4), weight=1)
        ctk.CTkButton(video_jump_row, text="-1s", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._nudge_video_time(-1.0)).grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        ctk.CTkButton(video_jump_row, text="+1s", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._nudge_video_time(1.0)).grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(video_jump_row, text="设为起点", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._apply_video_current_as_start).grid(row=0, column=2, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(video_jump_row, text="设为终点", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._apply_video_current_as_end).grid(row=0, column=3, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(video_jump_row, text="使用全段", height=30, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=self._apply_video_full_range).grid(row=0, column=4, sticky="ew", padx=(SP["xs"], 0))

        self.video_preset_row = ctk.CTkFrame(timeline_card, fg_color="transparent")
        self.video_preset_row.grid(row=6, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_preset_row.grid_columnconfigure((0, 1, 2), weight=1)
        self.video_preset_a = ctk.CTkButton(self.video_preset_row, text="平滑 GIF", height=30, fg_color=COLOR["card_alt"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._apply_video_preset("smooth"))
        self.video_preset_a.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.video_preset_b = ctk.CTkButton(self.video_preset_row, text="标准 GIF", height=30, fg_color=COLOR["card_alt"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._apply_video_preset("standard"))
        self.video_preset_b.grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        self.video_preset_c = ctk.CTkButton(self.video_preset_row, text="高清截图", height=30, fg_color=COLOR["card_alt"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._apply_video_preset("thumbnail"))
        self.video_preset_c.grid(row=0, column=2, sticky="ew", padx=(SP["xs"], 0))

        self.video_points_card = ctk.CTkFrame(timeline_card, fg_color=COLOR["card_alt"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border"])
        self.video_points_card.grid(row=7, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_points_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.video_points_card, text="截图点位", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, sticky="w", padx=SP["md"], pady=(SP["sm"], SP["xs"]))
        ctk.CTkLabel(self.video_points_card, textvariable=self.video_points_var, text_color=COLOR["text_muted"], font=(*FONT, 10), wraplength=620, justify="left").grid(row=1, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["xs"]))
        self.video_points_frame = ctk.CTkFrame(self.video_points_card, fg_color="transparent")
        self.video_points_frame.grid(row=2, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["xs"]))
        self.video_points_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)
        video_points_action = ctk.CTkFrame(self.video_points_card, fg_color="transparent")
        video_points_action.grid(row=3, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        video_points_action.grid_columnconfigure((0, 1, 2), weight=1)
        ctk.CTkButton(video_points_action, text="加入点位", height=28, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._add_video_thumbnail_point).grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        ctk.CTkButton(video_points_action, text="使用最近点", height=28, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._apply_last_video_thumbnail_point).grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(video_points_action, text="清空点位", height=28, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=self._clear_video_thumbnail_points).grid(row=0, column=2, sticky="ew", padx=(SP["xs"], 0))

        video_range_row = ctk.CTkFrame(timeline_card, fg_color="transparent")
        video_range_row.grid(row=8, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        video_range_row.grid_columnconfigure((1, 3), weight=1)
        ctk.CTkLabel(video_range_row, text="起点", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, padx=(0, SP["xs"]))
        self.video_range_start_entry = ctk.CTkEntry(video_range_row, textvariable=self.video_start_var, height=30, border_color=COLOR["border"])
        self.video_range_start_entry.grid(row=0, column=1, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkLabel(video_range_row, text="时长", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=2, padx=(0, SP["xs"]))
        self.video_range_duration_entry = ctk.CTkEntry(video_range_row, textvariable=self.video_duration_var, height=30, border_color=COLOR["border"])
        self.video_range_duration_entry.grid(row=0, column=3, sticky="ew")
        self.video_range_start_entry.bind("<FocusOut>", lambda _e: self._sync_video_preview_from_entries())
        self.video_range_start_entry.bind("<Return>", lambda _e: self._sync_video_preview_from_entries())
        self.video_range_duration_entry.bind("<FocusOut>", lambda _e: self._sync_video_preview_from_entries())
        self.video_range_duration_entry.bind("<Return>", lambda _e: self._sync_video_preview_from_entries())

        # 视频裁剪区间：双手柄时间轴（与播放头滑块分离，专门选段）
        video_trim_frame = ctk.CTkFrame(timeline_card, fg_color="transparent")
        video_trim_frame.grid(row=9, column=0, sticky="ew", padx=SP["lg"], pady=(SP["xs"], SP["sm"]))
        video_trim_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(video_trim_frame, text="选中区间", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, sticky="w", padx=(0, SP["xs"]))
        self.video_trim_readout_var = ctk.StringVar(value="起点 0.00s → 终点 0.00s · 时长 0.00s")
        self.video_trim_readout_label = ctk.CTkLabel(video_trim_frame, textvariable=self.video_trim_readout_var, text_color=COLOR["primary"], font=(*FONT, 11, "bold"))
        self.video_trim_readout_label.grid(row=0, column=1, sticky="e")

        self.video_trim_band = tk.Canvas(timeline_card, height=22, bg=COLOR["info_bg"], highlightthickness=0)
        self.video_trim_band.grid(row=10, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_trim_band.bind("<Configure>", lambda _e: self._draw_video_trim_band())

        video_trim_sliders = ctk.CTkFrame(timeline_card, fg_color="transparent")
        video_trim_sliders.grid(row=11, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        video_trim_sliders.grid_columnconfigure((1, 3), weight=1)
        ctk.CTkLabel(video_trim_sliders, text="起点", text_color=COLOR["text_subheading"], font=(*FONT, 11)).grid(row=0, column=0, padx=(0, SP["xs"]))
        self.video_trim_start_slider = ctk.CTkSlider(video_trim_sliders, from_=0, to=100, number_of_steps=200, command=self._on_video_trim_start_slider)
        self.video_trim_start_slider.grid(row=0, column=1, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkLabel(video_trim_sliders, text="终点", text_color=COLOR["text_subheading"], font=(*FONT, 11)).grid(row=0, column=2, padx=(SP["xs"], SP["xs"]))
        self.video_trim_end_slider = ctk.CTkSlider(video_trim_sliders, from_=0, to=100, number_of_steps=200, command=self._on_video_trim_end_slider)
        self.video_trim_end_slider.grid(row=0, column=3, sticky="ew", padx=(SP["xs"], 0))

        video_trim_actions = ctk.CTkFrame(timeline_card, fg_color="transparent")
        video_trim_actions.grid(row=12, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        video_trim_actions.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkButton(video_trim_actions, text="预览裁剪段", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._preview_video_trim_segment).grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        ctk.CTkButton(video_trim_actions, text="用当前画面设起点", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._apply_video_current_as_start).grid(row=0, column=1, sticky="ew", padx=(SP["xs"], 0))

        controls_card = self._make_card(parent, "导入与导出", 2)
        controls_card.grid_configure(padx=6, pady=(0, 6))
        controls_card.grid_columnconfigure((1, 3), weight=1)
        ctk.CTkLabel(controls_card, text="输入视频", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=1, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_input_entry = ctk.CTkEntry(controls_card, textvariable=self.input_var, height=32, border_color=COLOR["border"])
        self.video_input_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["xs"]))
        self.video_queue_control_frame = self._build_queue_control_row(controls_card, "队列顺序")
        self.video_queue_control_frame.grid(row=2, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_fps_label = ctk.CTkLabel(controls_card, text="FPS", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold"))
        self.video_fps_label.grid(row=3, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["xs"]))
        self.video_workbench_fps_entry = ctk.CTkEntry(controls_card, textvariable=self.video_fps_var, height=30, border_color=COLOR["border"])
        self.video_workbench_fps_entry.grid(row=3, column=1, sticky="ew", padx=(0, SP["sm"]), pady=(0, SP["xs"]))
        ctk.CTkLabel(controls_card, text="宽度", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=3, column=2, sticky="w", padx=(0, SP["xs"]), pady=(0, SP["xs"]))
        self.video_workbench_width_entry = ctk.CTkEntry(controls_card, textvariable=self.video_width_var, height=30, border_color=COLOR["border"])
        self.video_workbench_width_entry.grid(row=3, column=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["xs"]))

        # ---- video_resize 专属面板：比例锁 / 高度 / 策略 / 平台预设 / 读数 ----
        self.video_resize_controls_frame = ctk.CTkFrame(controls_card, fg_color=COLOR["card_alt"], corner_radius=RADIUS["md"], border_width=1, border_color=COLOR["border"])
        self.video_resize_controls_frame.grid(row=4, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.video_resize_controls_frame.grid_columnconfigure((1, 3), weight=1)
        self.video_resize_lock_switch = ctk.CTkSwitch(
            self.video_resize_controls_frame, text="锁定比例", variable=self.video_keep_aspect_var,
            command=self._on_video_resize_keep_aspect, font=(*FONT, 11),
        )
        self.video_resize_lock_switch.grid(row=0, column=0, columnspan=2, sticky="w", padx=SP["md"], pady=(SP["sm"], SP["xs"]))
        ctk.CTkLabel(self.video_resize_controls_frame, text="高度", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=2, sticky="e", padx=(0, SP["xs"]), pady=(SP["sm"], SP["xs"]))
        self.video_resize_height_entry = ctk.CTkEntry(self.video_resize_controls_frame, textvariable=self.video_height_var, height=30, border_color=COLOR["border"])
        self.video_resize_height_entry.grid(row=0, column=3, sticky="ew", padx=(0, SP["md"]), pady=(SP["sm"], SP["xs"]))

        ctk.CTkLabel(self.video_resize_controls_frame, text="比例不符时", text_color=COLOR["text_subheading"], font=(*FONT, 11)).grid(row=1, column=0, sticky="w", padx=SP["md"], pady=(0, SP["xs"]))
        self.video_resize_strategy_segment = ctk.CTkSegmentedButton(
            self.video_resize_controls_frame, values=["填充黑边", "居中裁切"],
            variable=self.video_resize_strategy_var, command=self._on_video_resize_strategy, font=(*FONT, 11),
        )
        self.video_resize_strategy_segment.grid(row=1, column=1, columnspan=3, sticky="ew", padx=SP["md"], pady=(0, SP["xs"]))

        self.video_resize_preset_frame = ctk.CTkFrame(self.video_resize_controls_frame, fg_color="transparent")
        self.video_resize_preset_frame.grid(row=2, column=0, columnspan=4, sticky="ew", padx=SP["md"], pady=(0, SP["xs"]))
        self.video_resize_preset_frame.grid_columnconfigure(tuple(range(6)), weight=1)
        for col, (label, w, h) in enumerate([
            ("抖音竖屏", 1080, 1920), ("横屏16:9", 1920, 1080), ("微信750", 750, 0),
            ("方形", 1080, 1080), ("720P", 1280, 720), ("1080P", 1920, 1080),
        ]):
            ctk.CTkButton(
                self.video_resize_preset_frame, text=label, height=28, font=(*FONT, 10),
                fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"],
                command=lambda w=w, h=h: self._apply_video_resize_preset(w, h),
            ).grid(row=0, column=col, sticky="ew", padx=(0, SP["xs"]), pady=(0, SP["xs"]))

        self.video_resize_readout_var = ctk.StringVar(value="导入视频后显示目标尺寸与比例。")
        ctk.CTkLabel(self.video_resize_controls_frame, textvariable=self.video_resize_readout_var, text_color=COLOR["text_muted"], font=(*FONT, 11), wraplength=560, justify="left").grid(row=3, column=0, columnspan=4, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))

        # ---- video_concat 专属面板：各段信息 + 兼容检查 ----
        self.video_concat_controls_frame = ctk.CTkFrame(controls_card, fg_color=COLOR["card_alt"], corner_radius=RADIUS["md"], border_width=1, border_color=COLOR["border"])
        self.video_concat_controls_frame.grid(row=4, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.video_concat_controls_frame.grid_columnconfigure(1, weight=1)
        self.video_concat_controls_frame.grid_remove()
        concat_head = ctk.CTkFrame(self.video_concat_controls_frame, fg_color="transparent")
        concat_head.grid(row=0, column=0, columnspan=4, sticky="ew", padx=SP["md"], pady=(SP["sm"], SP["xs"]))
        concat_head.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(concat_head, text="各段视频信息（按选择顺序）", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, sticky="w")
        ctk.CTkButton(concat_head, text="重新探测", height=26, font=(*FONT, 10), fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._refresh_video_concat_probe).grid(row=0, column=1, sticky="e")
        self.video_concat_info_box = ctk.CTkTextbox(self.video_concat_controls_frame, height=120, font=(*FONT, 10), fg_color=COLOR["info_bg"], border_width=0)
        self.video_concat_info_box.grid(row=1, column=0, columnspan=4, sticky="ew", padx=SP["md"], pady=(0, SP["xs"]))
        self.video_concat_info_box.configure(state="disabled")
        self.video_concat_compat_label = ctk.CTkLabel(self.video_concat_controls_frame, textvariable=self.video_concat_compat_var, text_color=COLOR["text_muted"], font=(*FONT, 11), wraplength=560, justify="left")
        self.video_concat_compat_label.grid(row=2, column=0, columnspan=4, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))

        button_row = ctk.CTkFrame(controls_card, fg_color="transparent")
        button_row.grid(row=5, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        button_row.grid_columnconfigure((0, 1, 2), weight=1)
        ctk.CTkButton(button_row, text="导入视频", height=34, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._select_input).grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.video_workbench_run_button = ctk.CTkButton(button_row, text="开始处理", height=34, fg_color=COLOR["primary"], hover_color=COLOR["primary_hover"], command=self._start_process)
        self.video_workbench_run_button.grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(button_row, text="打开目录", height=34, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=self._open_output_folder).grid(row=0, column=2, sticky="ew", padx=(SP["xs"], 0))

    def _build_gif_workbench(self, parent: ctk.CTkScrollableFrame) -> None:
        preview_card = self._make_card(parent, "GIF 工作台", 0)
        preview_card.grid_configure(padx=6, pady=(4, 6))
        preview_card.grid_columnconfigure((0, 1), weight=1)

        self.gif_preview_box = ctk.CTkLabel(
            preview_card,
            text="GIF 主预览区\n\n这里将承载播放、暂停、逐帧查看和局部截取。",
            text_color=COLOR["text_hint"],
            fg_color=COLOR["info_bg"],
            corner_radius=RADIUS["lg"],
            height=220,
            justify="center",
            font=(*FONT, 16, "bold"),
        )
        self.gif_preview_box.grid(row=1, column=0, sticky="nsew", padx=(SP["lg"], SP["sm"]), pady=(0, SP["sm"]))

        gif_summary_card = ctk.CTkFrame(preview_card, fg_color=COLOR["card_alt"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border"])
        gif_summary_card.grid(row=1, column=1, sticky="nsew", padx=(SP["sm"], SP["lg"]), pady=(0, SP["sm"]))
        gif_summary_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(gif_summary_card, text="帧与导出摘要", text_color=COLOR["text_heading"], font=(*FONT, 14, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["md"], pady=(SP["sm"], SP["xs"])
        )
        ctk.CTkLabel(gif_summary_card, textvariable=self.gif_summary_var, text_color=COLOR["text"], font=(*FONT, 11), wraplength=280, justify="left").grid(
            row=1, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["xs"])
        )
        ctk.CTkLabel(gif_summary_card, textvariable=self.gif_playhead_var, text_color=COLOR["primary"], font=(*FONT, 12, "bold")).grid(
            row=2, column=0, sticky="w", padx=SP["md"], pady=(0, SP["xs"])
        )
        ctk.CTkLabel(gif_summary_card, textvariable=self.gif_range_var, text_color=COLOR["text_muted"], font=(*FONT, 11), wraplength=280, justify="left").grid(
            row=3, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"])
        )
        ctk.CTkLabel(gif_summary_card, textvariable=self.gif_mode_hint_var, text_color=COLOR["text_hint"], font=(*FONT, 10), wraplength=280, justify="left").grid(
            row=4, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"])
        )
        ctk.CTkLabel(gif_summary_card, text="输出计划", text_color=COLOR["text_subheading"], font=(*FONT, 11, "bold")).grid(
            row=5, column=0, sticky="w", padx=SP["md"], pady=(0, SP["xs"])
        )
        ctk.CTkLabel(gif_summary_card, textvariable=self.gif_output_plan_var, text_color=COLOR["text_muted"], font=(*FONT, 10), wraplength=280, justify="left").grid(
            row=6, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"])
        )

        frame_card = self._make_card(parent, "帧时间轴", 1)
        frame_card.grid_configure(padx=6, pady=(0, 6))
        frame_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frame_card, text="围绕帧来操作：先看每一帧，再决定抽哪一帧、从哪里截、速度要不要改。", text_color=COLOR["text_muted"], font=(*FONT, 10), justify="left").grid(
            row=1, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["xs"])
        )
        self.gif_seek_slider = ctk.CTkSlider(frame_card, from_=0, to=100, number_of_steps=100, command=self._on_gif_seek_slider)
        self.gif_seek_slider.grid(row=2, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_seek_slider.set(0)

        self.gif_tick_row = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_tick_row.grid(row=3, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_tick_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.gif_tick_row, text="第1帧", text_color=COLOR["text_hint"], font=(*FONT, 10)).grid(row=0, column=0, sticky="w")
        ctk.CTkLabel(self.gif_tick_row, textvariable=self.gif_exact_time_var, text_color=COLOR["primary"], font=(*FONT, 10, "bold")).grid(row=0, column=1, sticky="ew")
        ctk.CTkLabel(self.gif_tick_row, textvariable=self.gif_timeline_scale_var, text_color=COLOR["text_hint"], font=(*FONT, 10)).grid(row=0, column=2, sticky="e")

        self.gif_strip_frame = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_strip_frame.grid(row=4, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_strip_frame.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)

        self.gif_action_row = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_action_row.grid(row=5, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_action_row.grid_columnconfigure((0, 1, 2, 3, 4, 5), weight=1)
        ctk.CTkButton(self.gif_action_row, text="上一帧", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._nudge_gif_frame(-1)).grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        ctk.CTkButton(self.gif_action_row, text="下一帧", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._nudge_gif_frame(1)).grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        self.gif_pick_frame_button = ctk.CTkButton(self.gif_action_row, text="提取当前帧", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._apply_gif_current_frame_pick)
        self.gif_pick_frame_button.grid(row=0, column=2, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(self.gif_action_row, text="设为起点", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._apply_gif_current_as_start).grid(row=0, column=3, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(self.gif_action_row, text="设为终点", height=30, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._apply_gif_current_as_end).grid(row=0, column=4, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(self.gif_action_row, text="使用全段", height=30, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=self._apply_gif_full_range).grid(row=0, column=5, sticky="ew", padx=(SP["xs"], 0))

        self.gif_preset_row = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_preset_row.grid(row=6, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_preset_row.grid_columnconfigure((0, 1, 2), weight=1)
        self.gif_preset_a = ctk.CTkButton(self.gif_preset_row, text="慢速预设", height=30, fg_color=COLOR["card_alt"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._apply_gif_preset("slow"))
        self.gif_preset_a.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.gif_preset_b = ctk.CTkButton(self.gif_preset_row, text="标准预设", height=30, fg_color=COLOR["card_alt"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._apply_gif_preset("normal"))
        self.gif_preset_b.grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        self.gif_preset_c = ctk.CTkButton(self.gif_preset_row, text="快速预设", height=30, fg_color=COLOR["card_alt"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._apply_gif_preset("fast"))
        self.gif_preset_c.grid(row=0, column=2, sticky="ew", padx=(SP["xs"], 0))

        self.gif_trim_row = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_trim_row.grid(row=7, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_trim_row.grid_columnconfigure((1, 3), weight=1)
        ctk.CTkLabel(self.gif_trim_row, text="起点", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, padx=(0, SP["xs"]))
        self.gif_trim_start_entry = ctk.CTkEntry(self.gif_trim_row, textvariable=self.video_start_var, height=30, border_color=COLOR["border"])
        self.gif_trim_start_entry.grid(row=0, column=1, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkLabel(self.gif_trim_row, text="时长", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=2, padx=(0, SP["xs"]))
        self.gif_trim_duration_entry = ctk.CTkEntry(self.gif_trim_row, textvariable=self.video_duration_var, height=30, border_color=COLOR["border"])
        self.gif_trim_duration_entry.grid(row=0, column=3, sticky="ew")
        self.gif_trim_start_entry.bind("<FocusOut>", lambda _e: self._sync_gif_preview_from_entries())
        self.gif_trim_start_entry.bind("<Return>", lambda _e: self._sync_gif_preview_from_entries())
        self.gif_trim_duration_entry.bind("<FocusOut>", lambda _e: self._sync_gif_preview_from_entries())
        self.gif_trim_duration_entry.bind("<Return>", lambda _e: self._sync_gif_preview_from_entries())

        self.gif_selection_card = ctk.CTkFrame(frame_card, fg_color=COLOR["card_alt"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border"])
        self.gif_selection_card.grid(row=8, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_selection_card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(self.gif_selection_card, text="裁剪标记", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, sticky="w", padx=SP["md"], pady=(SP["sm"], SP["xs"]))
        ctk.CTkLabel(self.gif_selection_card, textvariable=self.gif_selection_var, text_color=COLOR["text_muted"], font=(*FONT, 10), wraplength=620, justify="left").grid(row=1, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))

        # GIF 裁剪：双手柄帧级时间轴（复用视频裁剪双手柄模式，按原始每帧时长画刻度）
        self.gif_trim_timeline_frame = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_trim_timeline_frame.grid(row=9, column=0, sticky="ew", padx=SP["lg"], pady=(SP["xs"], SP["sm"]))
        self.gif_trim_timeline_frame.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(self.gif_trim_timeline_frame, text="选中区间", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, sticky="w", padx=(0, SP["xs"]))
        self.gif_trim_readout_var = ctk.StringVar(value="起点 0.00s → 终点 0.00s · 时长 0.00s · 0帧")
        self.gif_trim_readout_label = ctk.CTkLabel(self.gif_trim_timeline_frame, textvariable=self.gif_trim_readout_var, text_color=COLOR["primary"], font=(*FONT, 11, "bold"))
        self.gif_trim_readout_label.grid(row=0, column=1, sticky="e")

        self.gif_trim_band = tk.Canvas(self.gif_trim_timeline_frame, height=26, bg=COLOR["info_bg"], highlightthickness=0)
        self.gif_trim_band.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(SP["xs"], SP["xs"]))
        self.gif_trim_band.bind("<Configure>", lambda _e: self._draw_gif_trim_band())

        gif_trim_sliders = ctk.CTkFrame(self.gif_trim_timeline_frame, fg_color="transparent")
        gif_trim_sliders.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        gif_trim_sliders.grid_columnconfigure((1, 3), weight=1)
        ctk.CTkLabel(gif_trim_sliders, text="起点", text_color=COLOR["text_subheading"], font=(*FONT, 11)).grid(row=0, column=0, padx=(0, SP["xs"]))
        self.gif_trim_start_slider = ctk.CTkSlider(gif_trim_sliders, from_=0, to=100, number_of_steps=200, command=self._on_gif_trim_start_slider)
        self.gif_trim_start_slider.grid(row=0, column=1, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkLabel(gif_trim_sliders, text="终点", text_color=COLOR["text_subheading"], font=(*FONT, 11)).grid(row=0, column=2, padx=(SP["xs"], SP["xs"]))
        self.gif_trim_end_slider = ctk.CTkSlider(gif_trim_sliders, from_=0, to=100, number_of_steps=200, command=self._on_gif_trim_end_slider)
        self.gif_trim_end_slider.grid(row=0, column=3, sticky="ew")
        self.gif_trim_timeline_frame.grid_remove()

        self.gif_range_row = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_range_row.grid(row=10, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.gif_range_row.grid_columnconfigure((1, 3), weight=1)
        self.gif_primary_label = ctk.CTkLabel(self.gif_range_row, text="帧间隔", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold"))
        self.gif_primary_label.grid(row=0, column=0, padx=(0, SP["xs"]))
        self.gif_workbench_duration_entry = ctk.CTkEntry(self.gif_range_row, textvariable=self.gif_duration_var, height=30, border_color=COLOR["border"])
        self.gif_workbench_duration_entry.grid(row=0, column=1, sticky="ew", padx=(0, SP["sm"]))
        self.gif_secondary_label = ctk.CTkLabel(self.gif_range_row, text="循环", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold"))
        self.gif_secondary_label.grid(row=0, column=2, padx=(0, SP["xs"]))
        self.gif_workbench_loop_entry = ctk.CTkEntry(self.gif_range_row, textvariable=self.gif_loop_var, height=30, border_color=COLOR["border"])
        self.gif_workbench_loop_entry.grid(row=0, column=3, sticky="ew")

        # GIF 调速专属：倍率滑杆 + 原/新时长对比（仅 gif_speed 模式显示）
        self.gif_speed_controls_frame = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_speed_controls_frame.grid(row=11, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.gif_speed_controls_frame.grid_columnconfigure(1, weight=1)
        self.gif_speed_controls_frame.grid_remove()

        gif_speed_head = ctk.CTkFrame(self.gif_speed_controls_frame, fg_color="transparent")
        gif_speed_head.grid(row=0, column=0, columnspan=3, sticky="ew")
        gif_speed_head.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(gif_speed_head, text="调速倍率", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, sticky="w", padx=(0, SP["xs"]))
        self.gif_speed_slider = ctk.CTkSlider(gif_speed_head, from_=0.25, to=4.0, number_of_steps=15, command=self._on_gif_speed_slider)
        self.gif_speed_slider.grid(row=0, column=1, sticky="ew", padx=(0, SP["sm"]))
        self.gif_speed_slider.set(1.0)
        self.gif_speed_value_label = ctk.CTkLabel(gif_speed_head, text="原速 1.0×", text_color=COLOR["primary"], font=(*FONT, 12, "bold"))
        self.gif_speed_value_label.grid(row=0, column=2, sticky="e")
        self.gif_speed_compare_label = ctk.CTkLabel(self.gif_speed_controls_frame, text="导入 GIF 后，这里实时显示原时长 → 新时长对比。", text_color=COLOR["text_muted"], font=(*FONT, 10), wraplength=620, justify="left")
        self.gif_speed_compare_label.grid(row=1, column=0, columnspan=3, sticky="w", pady=(SP["xs"], 0))

        gif_speed_loop_row = ctk.CTkFrame(self.gif_speed_controls_frame, fg_color="transparent")
        gif_speed_loop_row.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(SP["xs"], 0))
        gif_speed_loop_row.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(gif_speed_loop_row, text="循环", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=0, column=0, padx=(0, SP["xs"]))
        self.gif_speed_loop_entry = ctk.CTkEntry(gif_speed_loop_row, textvariable=self.gif_loop_var, height=30, border_color=COLOR["border"])
        self.gif_speed_loop_entry.grid(row=0, column=1, sticky="ew")

        # GIF 合并专属：横向段序列预览（首帧缩略 + 帧数/时长 + 点选 + 排序）
        self.gif_merge_preview_frame = ctk.CTkFrame(frame_card, fg_color="transparent")
        self.gif_merge_preview_frame.grid(row=12, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.gif_merge_preview_frame.grid_columnconfigure(0, weight=1)
        self.gif_merge_preview_frame.grid_remove()
        ctk.CTkLabel(
            self.gif_merge_preview_frame,
            text="合并顺序预览：每张卡片是一个 GIF 段，点选后可上/下移调整先后顺序。",
            text_color=COLOR["text_subheading"],
            font=(*FONT, 12, "bold"),
            justify="left",
        ).grid(row=0, column=0, sticky="w", pady=(0, SP["xs"]))
        self.gif_merge_scroll = ctk.CTkScrollableFrame(
            self.gif_merge_preview_frame,
            orientation="horizontal",
            height=130,
            fg_color=COLOR["card_alt"],
            corner_radius=RADIUS["md"],
            border_width=1,
            border_color=COLOR["border"],
        )
        self.gif_merge_scroll.grid(row=1, column=0, sticky="ew", pady=(0, SP["xs"]))
        self.gif_merge_sort_row = ctk.CTkFrame(self.gif_merge_preview_frame, fg_color="transparent")
        self.gif_merge_sort_row.grid(row=2, column=0, sticky="w", pady=(0, SP["xs"]))
        self.gif_merge_selected_var = ctk.StringVar(value="未选中段")
        self.gif_merge_selected_label = ctk.CTkLabel(self.gif_merge_sort_row, textvariable=self.gif_merge_selected_var, text_color=COLOR["text_muted"], font=(*FONT, 10))
        self.gif_merge_selected_label.grid(row=0, column=0, padx=(0, SP["sm"]))
        ctk.CTkButton(self.gif_merge_sort_row, text="上移一段", width=84, height=28, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._move_gif_merge_segment(-1)).grid(row=0, column=1, padx=(0, SP["xs"]))
        ctk.CTkButton(self.gif_merge_sort_row, text="下移一段", width=84, height=28, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda: self._move_gif_merge_segment(1)).grid(row=0, column=2, padx=(0, SP["xs"]))
        ctk.CTkButton(self.gif_merge_sort_row, text="移除该段", width=84, height=28, fg_color=COLOR["card_danger"], text_color=COLOR["text_danger"], hover_color=COLOR["danger_border"], command=self._remove_gif_merge_segment).grid(row=0, column=3, padx=(0, SP["xs"]))

        controls_card = self._make_card(parent, "导入与导出", 2)
        controls_card.grid_configure(padx=6, pady=(0, 6))
        controls_card.grid_columnconfigure((1, 3), weight=1)
        ctk.CTkLabel(controls_card, text="输入 GIF", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=1, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_input_entry = ctk.CTkEntry(controls_card, textvariable=self.input_var, height=32, border_color=COLOR["border"])
        self.gif_input_entry.grid(row=1, column=1, columnspan=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["xs"]))
        self.gif_queue_control_frame = self._build_queue_control_row(controls_card, "队列顺序")
        self.gif_queue_control_frame.grid(row=2, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))
        ctk.CTkLabel(controls_card, text="宽度", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=3, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["xs"]))
        self.gif_workbench_width_entry = ctk.CTkEntry(controls_card, textvariable=self.video_width_var, height=30, border_color=COLOR["border"])
        self.gif_workbench_width_entry.grid(row=3, column=1, sticky="ew", padx=(0, SP["sm"]), pady=(0, SP["xs"]))
        ctk.CTkLabel(controls_card, text="导出名", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(row=3, column=2, sticky="w", padx=(0, SP["xs"]), pady=(0, SP["xs"]))
        self.gif_output_name_entry = ctk.CTkEntry(controls_card, textvariable=self.output_name_var, height=30, border_color=COLOR["border"])
        self.gif_output_name_entry.grid(row=3, column=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["xs"]))

        button_row = ctk.CTkFrame(controls_card, fg_color="transparent")
        button_row.grid(row=4, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        button_row.grid_columnconfigure((0, 1, 2), weight=1)
        ctk.CTkButton(button_row, text="导入 GIF", height=34, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._select_input).grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.gif_workbench_run_button = ctk.CTkButton(button_row, text="开始处理", height=34, fg_color=COLOR["primary"], hover_color=COLOR["primary_hover"], command=self._start_process)
        self.gif_workbench_run_button.grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        ctk.CTkButton(button_row, text="打开目录", height=34, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=self._open_output_folder).grid(row=0, column=2, sticky="ew", padx=(SP["xs"], 0))

    def _build_templates_page(self, parent: ctk.CTkScrollableFrame) -> None:
        intro = ctk.CTkFrame(parent, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
        intro.grid(row=0, column=0, columnspan=2, sticky="ew", padx=6, pady=6)
        intro.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(intro, text="从常见玩法开始，不用先研究参数", text_color=COLOR["text"], font=(*FONT, 22, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["lg"], pady=(SP["lg"], SP["xs"])
        )
        ctk.CTkLabel(
            intro,
            text="模板会直接带你进入对应功能。你只需要换成自己的图片，或者先用示例素材体验一遍。",
            text_color=COLOR["text_muted"],
            font=(*FONT, FONT_SIZES["body"]),
            wraplength=680,
            justify="left",
        ).grid(row=1, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["lg"]))

        for index, template in enumerate(self._templates):
            card = ctk.CTkFrame(parent, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
            card.grid(row=1 + index // 2, column=index % 2, sticky="nsew", padx=6, pady=6)
            card.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(card, text=template["title"], text_color=COLOR["text"], font=(*FONT, 17, "bold")).grid(
                row=0, column=0, sticky="w", padx=SP["lg"], pady=(SP["lg"], SP["xs"])
            )
            ctk.CTkLabel(
                card,
                text=template["desc"],
                text_color=COLOR["text_muted"],
                font=(*FONT, FONT_SIZES["hint"]),
                wraplength=300,
                justify="left",
            ).grid(row=1, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["md"]))
            ctk.CTkLabel(
                card,
                text=f"输入：{template.get('input', '按功能页要求')}  |  输出：{template.get('output', '处理结果')}",
                text_color=COLOR["text_hint"],
                font=(*FONT, 10, "bold"),
                wraplength=320,
                justify="left",
            ).grid(row=2, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["md"]))
            action_row = ctk.CTkFrame(card, fg_color="transparent")
            action_row.grid(row=3, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["lg"]))
            ctk.CTkButton(action_row, text="立即使用", width=92, height=32, fg_color=COLOR["sidebar_hover"], command=lambda m=template["mode"]: self._set_mode(m)).grid(
                row=0, column=0, padx=(0, SP["sm"])
            )
            ctk.CTkButton(
                action_row,
                text="试示例",
                width=88,
                height=32,
                fg_color=COLOR["btn_secondary"],
                text_color=COLOR["text"],
                hover_color=COLOR["btn_secondary_hover"],
                command=lambda m=template["mode"]: self._load_template_sample(m),
            ).grid(row=0, column=1)

    def _build_settings_page(self, parent: ctk.CTkScrollableFrame) -> None:
        export_card = self._make_card(parent, "默认导出", 0)
        export_card.grid_configure(padx=6, pady=6)
        ctk.CTkLabel(export_card, text="默认导出目录", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold")).grid(
            row=1, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["sm"])
        )
        dir_row = ctk.CTkFrame(export_card, fg_color="transparent")
        dir_row.grid(row=2, column=0, columnspan=2, sticky="ew", padx=SP["lg"], pady=(0, SP["md"]))
        dir_row.grid_columnconfigure(0, weight=1)
        self.default_output_dir_entry = ctk.CTkEntry(dir_row, textvariable=self.default_output_dir_var, height=38, border_color=COLOR["border"])
        self.default_output_dir_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkButton(dir_row, text="选择", width=72, height=38, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._select_default_output_dir).grid(
            row=0, column=1, padx=(0, SP["xs"])
        )
        ctk.CTkButton(dir_row, text="打开", width=72, height=38, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._open_default_output_dir).grid(
            row=0, column=2, padx=(0, SP["xs"])
        )
        ctk.CTkButton(dir_row, text="应用到当前任务", width=118, height=38, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=self._apply_default_output_dir_to_current).grid(
            row=0, column=3
        )

        behavior_card = self._make_card(parent, "处理行为", 1)
        behavior_card.grid_configure(padx=6, pady=6)
        self.auto_open_switch = ctk.CTkSwitch(
            behavior_card,
            text="处理完成后自动打开结果目录",
            variable=self.auto_open_var,
            onvalue=True,
            offvalue=False,
            text_color=COLOR["text"],
            progress_color=COLOR["primary"],
        )
        self.auto_open_switch.grid(row=1, column=0, columnspan=2, sticky="w", padx=SP["lg"], pady=(0, SP["md"]))
        self.remember_history_switch = ctk.CTkSwitch(
            behavior_card,
            text="保存最近处理记录，方便下次继续",
            variable=self.remember_history_var,
            onvalue=True,
            offvalue=False,
            text_color=COLOR["text"],
            progress_color=COLOR["primary"],
        )
        self.remember_history_switch.grid(row=2, column=0, columnspan=2, sticky="w", padx=SP["lg"], pady=(0, SP["md"]))

        self.dark_mode_switch = ctk.CTkSwitch(
            behavior_card,
            text="使用暗色模式",
            variable=self.dark_mode_var,
            onvalue=True,
            offvalue=False,
            text_color=COLOR["text"],
            progress_color=COLOR["primary"],
            command=self._toggle_theme,
        )
        self.dark_mode_switch.grid(row=3, column=0, columnspan=2, sticky="w", padx=SP["lg"], pady=(0, SP["md"]))

        action_card = self._make_card(parent, "设置操作", 2)
        action_card.grid_configure(padx=6, pady=6)
        action_row = ctk.CTkFrame(action_card, fg_color="transparent")
        action_row.grid(row=1, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 16))
        action_row.grid_columnconfigure((0, 1), weight=1)
        ctk.CTkButton(action_row, text="保存设置", height=40, fg_color=COLOR["primary"], hover_color=COLOR["primary_hover"], command=self._save_settings).grid(
            row=0, column=0, sticky="ew", padx=(0, 6)
        )
        ctk.CTkButton(
            action_row,
            text="清空历史",
            height=40,
            fg_color=COLOR["btn_secondary"],
            text_color=COLOR["text"],
            hover_color=COLOR["btn_secondary_hover"],
            command=self._clear_history_entries,
        ).grid(row=0, column=1, sticky="ew", padx=(6, 0))

        diagnostics_card = self._make_card(parent, "帮助与诊断", 3)
        diagnostics_card.grid_configure(padx=6, pady=6)
        ctk.CTkLabel(
            diagnostics_card,
            textvariable=self.settings_diagnostics_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, 12),
            wraplength=720,
            justify="left",
        ).grid(row=1, column=0, columnspan=2, sticky="ew", padx=SP["lg"], pady=(0, SP["md"]))
        ctk.CTkButton(
            diagnostics_card,
            text="刷新诊断",
            height=36,
            fg_color=COLOR["btn_secondary"],
            text_color=COLOR["text"],
            hover_color=COLOR["btn_secondary_hover"],
            command=self._refresh_settings_diagnostics,
        ).grid(row=2, column=0, sticky="ew", padx=SP["lg"], pady=(0, SP["md"]))
        self._refresh_settings_diagnostics()

    def _make_card(self, parent: ctk.CTkFrame, title: str, row: int) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
        card.grid(row=row, column=0, sticky="ew", padx=6, pady=6)
        card.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(card, text=title, text_color=COLOR["text_heading"], font=(*FONT, 18, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=SP["lg"], pady=(SP["sm"], SP["sm"])
        )
        return card

    def _make_bottom_card(self, parent: ctk.CTkFrame, title: str, column: int) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, fg_color=COLOR["card"], corner_radius=RADIUS["xl"], border_width=1, border_color=COLOR["border"])
        card.grid(row=0, column=column, sticky="ew", padx=6, pady=6)
        card.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(card, text=title, text_color=COLOR["text_heading"], font=(*FONT, 18, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["lg"], pady=(SP["md"], SP["md"])
        )
        return card

    def _build_asset_card(self, card: ctk.CTkFrame) -> None:
        card.grid_columnconfigure(0, weight=1)
        card.grid_columnconfigure(1, weight=1)
        card.grid_rowconfigure(1, weight=1)

        input_panel = ctk.CTkFrame(card, fg_color="transparent")
        self.input_panel = input_panel
        input_panel.grid(row=1, column=0, sticky="nsew", padx=(SP["lg"], SP["sm"]), pady=(0, SP["md"]))
        input_panel.grid_columnconfigure(1, weight=1)

        output_panel = ctk.CTkFrame(card, fg_color="transparent")
        self.output_panel = output_panel
        output_panel.grid(row=1, column=1, sticky="nsew", padx=(SP["sm"], SP["lg"]), pady=(0, SP["md"]))
        output_panel.grid_columnconfigure(1, weight=1)

        self.input_media_title = ctk.CTkLabel(input_panel, text="输入预览", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold"))
        self.input_media_title.grid(row=0, column=0, sticky="w", pady=(0, SP["xs"]))
        self.input_preview_box = ctk.CTkLabel(
            input_panel,
            text="输入图片区\n点击选择或拖入图片",
            text_color=COLOR["text_hint"],
            fg_color=COLOR["info_bg"],
            corner_radius=RADIUS["lg"],
            height=220,
            anchor="center",
            justify="center",
            font=(*FONT, 15, "bold"),
        )
        self.input_preview_box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        self.input_preview_box.configure(cursor="hand2")
        self.input_preview_box.bind("<Button-1>", lambda _e: self._select_input())
        self.input_preview_note_label = ctk.CTkLabel(
            input_panel,
            textvariable=self.input_preview_note_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, 9),
            wraplength=340,
            justify="center",
        )
        self.input_preview_note_label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, SP["sm"]))
        self.input_label = ctk.CTkLabel(input_panel, text="输入图片", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold"))
        self.input_label.grid(row=3, column=0, sticky="w", pady=(0, SP["xs"]))
        input_row = ctk.CTkFrame(input_panel, fg_color="transparent")
        input_row.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, SP["sm"]))
        input_row.grid_columnconfigure(0, weight=1)
        self.input_entry = ctk.CTkEntry(input_row, textvariable=self.input_var, height=32, border_color=COLOR["border"], placeholder_text="选择或拖入输入图片")
        self.input_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkButton(input_row, text="选图", command=self._select_input, width=74, height=32, fg_color=COLOR["sidebar_hover"], font=(*FONT, FONT_SIZES["body"], "bold")).grid(
            row=0, column=1, sticky="e"
        )

        self.second_input_label = ctk.CTkLabel(input_panel, text="第二张图", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.second_input_label.grid(row=5, column=0, sticky="w", pady=(0, 2))
        self.second_input_row = ctk.CTkFrame(input_panel, fg_color="transparent")
        self.second_input_row.grid(row=6, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        self.second_input_row.grid_columnconfigure(0, weight=1)
        self.second_input_entry = ctk.CTkEntry(self.second_input_row, textvariable=self.second_input_var, height=32, border_color=COLOR["border"])
        self.second_input_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkButton(self.second_input_row, text="选图", command=self._select_second_input, width=74, height=32, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], font=(*FONT, FONT_SIZES["body"], "bold")).grid(
            row=0, column=1, sticky="e"
        )

        self.third_input_label = ctk.CTkLabel(input_panel, text="第三张图", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.third_input_label.grid(row=7, column=0, sticky="w", pady=(0, 2))
        self.third_input_row = ctk.CTkFrame(input_panel, fg_color="transparent")
        self.third_input_row.grid(row=8, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        self.third_input_row.grid_columnconfigure(0, weight=1)
        self.third_input_entry = ctk.CTkEntry(self.third_input_row, textvariable=self.third_input_var, height=32, border_color=COLOR["border"])
        self.third_input_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkButton(self.third_input_row, text="选图", command=self._select_third_input, width=74, height=32, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], font=(*FONT, FONT_SIZES["body"], "bold")).grid(
            row=0, column=1, sticky="e"
        )
        self.output_media_title = ctk.CTkLabel(output_panel, text="输出预览", text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold"))
        self.output_media_title.grid(row=0, column=0, sticky="w", pady=(0, SP["xs"]))
        self.output_preview_box = ctk.CTkLabel(
            output_panel,
            text="输出图片区\n处理完成后显示结果",
            text_color=COLOR["text_hint"],
            fg_color=COLOR["info_bg"],
            corner_radius=RADIUS["lg"],
            height=220,
            anchor="center",
            justify="center",
            font=(*FONT, 15, "bold"),
        )
        self.output_preview_box.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        self.output_preview_box.configure(cursor="hand2")
        self.output_preview_box.bind("<Button-1>", lambda _e: self._open_output_folder())
        self.output_preview_note_label = ctk.CTkLabel(
            output_panel,
            textvariable=self.output_preview_note_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, 9),
            wraplength=300,
            justify="center",
        )
        self.output_preview_note_label.grid(row=2, column=0, columnspan=2, sticky="ew", pady=(0, SP["sm"]))
        out_row = ctk.CTkFrame(output_panel, fg_color="transparent")
        out_row.grid(row=3, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        out_row.grid_columnconfigure(0, weight=1)
        self.output_dir_entry = ctk.CTkEntry(out_row, textvariable=self.output_dir_var, height=32, border_color=COLOR["border"], placeholder_text="输出目录")
        self.output_dir_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkButton(out_row, text="目录", command=self._select_output_dir, width=74, height=32, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], font=(*FONT, FONT_SIZES["body"], "bold")).grid(
            row=0, column=1, sticky="e"
        )

        name_row = ctk.CTkFrame(output_panel, fg_color="transparent")
        name_row.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        name_row.grid_columnconfigure(0, weight=1)
        self.output_name_entry = ctk.CTkEntry(name_row, textvariable=self.output_name_var, height=32, border_color=COLOR["border"], placeholder_text="输出文件名")
        self.output_name_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["sm"]))
        self.output_name_entry.bind("<KeyRelease>", self._on_filename_typed)
        self.open_folder_button = ctk.CTkButton(
            name_row,
            text="打开",
            command=self._open_output_folder,
            width=74,
            height=32,
            fg_color=COLOR["sidebar_hover"],
            hover_color=COLOR["btn_dark_hover"],
            state=tk.DISABLED,
            font=(*FONT, 12, "bold"),
        )
        self.open_folder_button.grid(row=0, column=1, sticky="e")

        self.output_meta_frame = ctk.CTkFrame(output_panel, fg_color="transparent")
        self.output_meta_frame.grid(row=4, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        self.output_meta_frame.grid_columnconfigure(0, weight=1)
        self.output_path_value_label = ctk.CTkLabel(self.output_meta_frame, textvariable=self.final_path_var, text_color=COLOR["text"], font=(*FONT, 10), wraplength=300, justify="left")
        self.output_path_value_label.grid(row=0, column=0, sticky="ew", pady=(0, SP["xs"]))
        self.output_estimate_label = ctk.CTkLabel(
            self.output_meta_frame,
            textvariable=self.output_estimate_var,
            text_color=COLOR["text_muted"],
            fg_color=COLOR["estimate_bg"],
            corner_radius=RADIUS["md"],
            font=(*FONT, 10),
            anchor="w",
            justify="left",
            height=24,
        )
        self.output_estimate_label.grid(row=1, column=0, sticky="ew")

        self.mode_fit_frame = ctk.CTkFrame(
            card,
            fg_color=COLOR["card_alt"],
            corner_radius=RADIUS["lg"],
            border_width=1,
            border_color=COLOR["border_light"],
        )
        self.mode_fit_frame.grid(row=2, column=0, columnspan=2, sticky="ew", padx=SP["lg"], pady=(0, SP["md"]))
        self.mode_fit_frame.grid_columnconfigure(0, weight=1)
        self.mode_fit_title = ctk.CTkLabel(
            self.mode_fit_frame,
            text="功能工作台",
            text_color=COLOR["text_heading"],
            font=(*FONT, 13, "bold"),
        )
        self.mode_fit_title.grid(row=0, column=0, sticky="w", padx=SP["md"], pady=(SP["sm"], 0))
        self.mode_fit_desc = ctk.CTkLabel(
            self.mode_fit_frame,
            text="",
            text_color=COLOR["text_muted"],
            font=(*FONT, 10),
            justify="left",
            wraplength=980,
        )
        self.mode_fit_desc.grid(row=1, column=0, sticky="ew", padx=SP["md"], pady=(SP["xs"], SP["sm"]))
        self.mode_fit_slots = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.mode_fit_slots.grid(row=2, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self._mode_fit_slot_widgets: list[ctk.CTkFrame] = []
        self.channel_preview_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.channel_preview_frame.grid(row=3, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.channel_preview_frame.grid_columnconfigure((0, 1, 2), weight=1)
        self._channel_preview_images: list[ctk.CTkImage] = []
        self._channel_preview_labels: list[ctk.CTkLabel] = []
        self.dual_preview_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.dual_preview_frame.grid(row=4, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.dual_preview_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self._dual_preview_images: list[ctk.CTkImage] = []
        self.image_edit_preview_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.image_edit_preview_frame.grid(row=5, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.image_edit_preview_frame.grid_columnconfigure((0, 1), weight=1)
        self._image_edit_preview_images: list[ctk.CTkImage] = []
        self.layout_preview_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.layout_preview_frame.grid(row=6, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.layout_preview_frame.grid_columnconfigure(0, weight=1)
        self._layout_preview_images: list[ctk.CTkImage] = []
        self.pipeline_preview_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.pipeline_preview_frame.grid(row=7, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.pipeline_preview_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.restore_flow_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.restore_flow_frame.grid(row=8, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.restore_flow_frame.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.file_batch_preview_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.file_batch_preview_frame.grid(row=9, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.file_batch_preview_frame.grid_columnconfigure(0, weight=1)

        # Encode-specific: confusion estimate + one-click try-restore.
        self.encode_preview_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.encode_preview_frame.grid(row=10, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.encode_preview_frame.grid_columnconfigure(0, weight=1)
        self.encode_preview_frame.grid_columnconfigure(1, weight=0)
        ctk.CTkLabel(
            self.encode_preview_frame, text="混淆预估 & 一键试还原",
            text_color=COLOR["text_heading"], font=(*FONT, 12, "bold"),
        ).grid(row=0, column=0, columnspan=2, sticky="w", pady=(0, SP["xs"]))
        self.encode_estimate_label = ctk.CTkLabel(
            self.encode_preview_frame, textvariable=self._encode_estimate_var,
            text_color=COLOR["text_muted"], font=(*FONT, 11), wraplength=900, justify="left",
        )
        self.encode_estimate_label.grid(row=1, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
        self.encode_try_restore_button = ctk.CTkButton(
            self.encode_preview_frame, text="▶ 一键试还原", width=120, height=32,
            fg_color=COLOR["primary"], hover_color=COLOR["primary_hover"],
            command=self._on_try_restore, state="disabled",
        )
        self.encode_try_restore_button.grid(row=2, column=0, sticky="w", pady=(SP["xs"], 0))
        self.encode_restore_result_label = ctk.CTkLabel(
            self.encode_preview_frame, textvariable=self._encode_restore_result_var,
            text_color=COLOR["text_hint"], font=(*FONT, 11), wraplength=740, justify="left",
        )
        self.encode_restore_result_label.grid(row=2, column=1, sticky="ew", padx=(SP["sm"], 0), pady=(SP["xs"], 0))

        # Decode-specific: three-state restore diagnosis.
        self.decode_diagnose_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.decode_diagnose_frame.grid(row=11, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.decode_diagnose_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.decode_diagnose_frame, text="还原诊断",
            text_color=COLOR["text_heading"], font=(*FONT, 12, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, SP["xs"]))
        self.decode_diagnose_label = ctk.CTkLabel(
            self.decode_diagnose_frame, textvariable=self._decode_diagnose_var,
            text_color=COLOR["text_hint"], font=(*FONT, 11), wraplength=900, justify="left",
        )
        self.decode_diagnose_label.grid(row=1, column=0, sticky="ew", pady=(0, SP["xs"]))

        # Hide-text specific: capacity meter + perturbation preview.
        self.hide_text_capacity_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.hide_text_capacity_frame.grid(row=12, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.hide_text_capacity_frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(
            self.hide_text_capacity_frame, text="容量计 & 扰动预览",
            text_color=COLOR["text_heading"], font=(*FONT, 12, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, SP["xs"]))
        self.hide_capacity_label = ctk.CTkLabel(
            self.hide_text_capacity_frame, textvariable=self._hide_capacity_var,
            text_color=COLOR["text_muted"], font=(*FONT, 11), wraplength=900, justify="left",
        )
        self.hide_capacity_label.grid(row=1, column=0, sticky="ew", pady=(0, SP["xs"]))
        self.hide_perturb_preview = ctk.CTkLabel(
            self.hide_text_capacity_frame, text="输入文字后预览隐写扰动",
            fg_color=COLOR["info_bg"], text_color=COLOR["text_hint"],
            corner_radius=RADIUS["sm"], font=(*FONT, 10), width=180, height=120,
        )
        self.hide_perturb_preview.grid(row=2, column=0, sticky="w", pady=(SP["xs"], 0))

        # Split-channel specific: per-channel export toggles.
        self.split_options_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.split_options_frame.grid(row=13, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        ctk.CTkLabel(
            self.split_options_frame, text="导出通道（拆分时生效）",
            text_color=COLOR["text_heading"], font=(*FONT, 12, "bold"),
        ).grid(row=0, column=0, sticky="w", pady=(0, SP["xs"]))
        split_toggles = ctk.CTkFrame(self.split_options_frame, fg_color="transparent")
        split_toggles.grid(row=1, column=0, sticky="w", pady=(0, SP["xs"]))
        for col, (var, label) in enumerate(((self.split_r_var, "R 红"), (self.split_g_var, "G 绿"), (self.split_b_var, "B 蓝"))):
            ctk.CTkCheckBox(
                split_toggles, text=label, variable=var, font=(*FONT, 11),
                command=self._sync_mode_fit_panel,
            ).grid(row=0, column=col, padx=(0, SP["md"]), sticky="w")

        # Phantom-tank specific controls: fusion intensity + background switch.
        self.phantom_controls_frame = ctk.CTkFrame(self.mode_fit_frame, fg_color="transparent")
        self.phantom_controls_frame.grid(row=10, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
        self.phantom_controls_frame.grid_columnconfigure(0, weight=0)
        self.phantom_controls_frame.grid_columnconfigure(1, weight=1)
        self.phantom_controls_frame.grid_columnconfigure(2, weight=0)
        self.phantom_controls_frame.grid_remove()

        ctk.CTkLabel(
            self.phantom_controls_frame,
            text="融合强度",
            text_color=COLOR["text_subheading"],
            font=(*FONT, 12, "bold"),
        ).grid(row=0, column=0, sticky="w", padx=(0, SP["sm"]))
        self.phantom_intensity_slider = ctk.CTkSlider(
            self.phantom_controls_frame,
            from_=0.2,
            to=2.0,
            number_of_steps=18,
            command=self._on_phantom_intensity_change,
        )
        self.phantom_intensity_slider.grid(row=0, column=1, sticky="ew", padx=(0, SP["sm"]))
        self.phantom_intensity_slider.set(1.0)
        self.phantom_intensity_value_label = ctk.CTkLabel(
            self.phantom_controls_frame,
            text="1.0x",
            text_color=COLOR["text"],
            font=(*FONT, 12, "bold"),
            width=52,
            anchor="e",
        )
        self.phantom_intensity_value_label.grid(row=0, column=2, sticky="e")

        ctk.CTkLabel(
            self.phantom_controls_frame,
            text="背景切换",
            text_color=COLOR["text_subheading"],
            font=(*FONT, 12, "bold"),
        ).grid(row=1, column=0, sticky="w", padx=(0, SP["sm"]), pady=(SP["xs"], 0))
        self.phantom_bg_segment = ctk.CTkSegmentedButton(
            self.phantom_controls_frame,
            values=["white", "black", "checker"],
            variable=self.phantom_bg_var,
            command=self._on_phantom_bg_change,
        )
        self.phantom_bg_segment.grid(row=1, column=1, columnspan=2, sticky="w", pady=(SP["xs"], 0))
        self.phantom_bg_segment.set("white")
        self._phantom_bg_label_map = {"white": "白底", "black": "黑底", "checker": "棋盘格"}

        self.phantom_result_preview = ctk.CTkLabel(
            self.phantom_controls_frame,
            text="选择双图后预览效果",
            text_color=COLOR["text_hint"],
            fg_color=COLOR["info_bg"],
            corner_radius=RADIUS["lg"],
            height=150,
            anchor="center",
            justify="center",
            font=(*FONT, 12, "bold"),
        )
        self.phantom_result_preview.grid(row=2, column=0, columnspan=3, sticky="ew", pady=(SP["sm"], 0))

        self._phantom_result_preview_image: "ctk.CTkImage | None" = None

    def _build_settings_card(self, card: ctk.CTkFrame) -> None:
        card.grid_columnconfigure(0, weight=0)
        card.grid_columnconfigure(1, weight=1)
        card.grid_columnconfigure(2, weight=0)
        card.grid_columnconfigure(3, weight=1)

        self.key_label = ctk.CTkLabel(card, text="密钥", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.key_label.grid(row=1, column=0, sticky="w", padx=(SP["lg"], SP["sm"]), pady=(0, SP["sm"]))
        self.key_row = ctk.CTkFrame(card, fg_color="transparent")
        self.key_row.grid(row=1, column=1, sticky="ew", padx=(0, SP["md"]), pady=(0, SP["sm"]))
        self.key_row.grid_columnconfigure(0, weight=1)
        self.key_entry = ctk.CTkEntry(self.key_row, textvariable=self.key_var, show="*", height=32, border_color=COLOR["border"])
        self.key_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["sm"]))
        self.random_key_button = ctk.CTkButton(
            self.key_row,
            text="随机",
            width=70,
            height=32,
            fg_color=COLOR["btn_secondary"],
            text_color=COLOR["text"],
            hover_color=COLOR["btn_secondary_hover"],
            command=self._fill_random_key,
        )
        self.random_key_button.grid(row=0, column=1, sticky="e")
        self.key_strength_var = ctk.StringVar(value="")
        self.key_strength_label = ctk.CTkLabel(self.key_row, textvariable=self.key_strength_var, text_color=COLOR["text_hint"], font=(*FONT, 10))
        self.key_strength_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(SP["xs"], 0))

        self.param_label = ctk.CTkLabel(card, text="分块 / 轮数", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.param_label.grid(row=1, column=2, sticky="w", padx=(SP["md"], SP["sm"]), pady=(0, SP["sm"]))
        self.param_row = ctk.CTkFrame(card, fg_color="transparent")
        self.param_row.grid(row=1, column=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["sm"]))
        self.param_row.grid_columnconfigure((0, 1), weight=1)
        self.block_entry = ctk.CTkEntry(self.param_row, textvariable=self.block_var, height=32, border_color=COLOR["border"])
        self.block_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.rounds_entry = ctk.CTkEntry(self.param_row, textvariable=self.rounds_var, height=32, border_color=COLOR["border"])
        self.rounds_entry.grid(row=0, column=1, sticky="ew", padx=(SP["xs"], 0))
        self.param_hint_var = ctk.StringVar(value="")
        self.param_hint_label = ctk.CTkLabel(self.param_row, textvariable=self.param_hint_var, text_color=COLOR["text_hint"], font=(*FONT, 10), wraplength=460, justify="left")
        self.param_hint_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(SP["xs"], 0))

        self.gif_label = ctk.CTkLabel(card, text="帧间隔 / 循环", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.gif_label.grid(row=2, column=0, sticky="w", padx=(SP["lg"], SP["sm"]), pady=(0, SP["sm"]))
        self.gif_row = ctk.CTkFrame(card, fg_color="transparent")
        self.gif_row.grid(row=2, column=1, sticky="ew", padx=(0, SP["md"]), pady=(0, SP["sm"]))
        self.gif_row.grid_columnconfigure((0, 1), weight=1)
        self.gif_duration_entry = ctk.CTkEntry(self.gif_row, textvariable=self.gif_duration_var, height=32, border_color=COLOR["border"])
        self.gif_duration_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.gif_loop_entry = ctk.CTkEntry(self.gif_row, textvariable=self.gif_loop_var, height=32, border_color=COLOR["border"])
        self.gif_loop_entry.grid(row=0, column=1, sticky="ew", padx=(SP["xs"], 0))
        self.gif_hint_var = ctk.StringVar(value="")
        self.gif_hint_label = ctk.CTkLabel(self.gif_row, textvariable=self.gif_hint_var, text_color=COLOR["text_hint"], font=(*FONT, 10), wraplength=460, justify="left")
        self.gif_hint_label.grid(row=1, column=0, columnspan=2, sticky="w", pady=(SP["xs"], 0))

        self.video_label = ctk.CTkLabel(card, text="视频参数", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.video_label.grid(row=2, column=2, sticky="w", padx=(SP["md"], SP["sm"]), pady=(0, SP["sm"]))
        self.video_row = ctk.CTkFrame(card, fg_color="transparent")
        self.video_row.grid(row=2, column=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["sm"]))
        self.video_row.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.video_fps_entry = ctk.CTkEntry(self.video_row, textvariable=self.video_fps_var, height=32, border_color=COLOR["border"])
        self.video_fps_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.video_width_entry = ctk.CTkEntry(self.video_row, textvariable=self.video_width_var, height=32, border_color=COLOR["border"])
        self.video_width_entry.grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        self.video_start_entry = ctk.CTkEntry(self.video_row, textvariable=self.video_start_var, height=32, border_color=COLOR["border"])
        self.video_start_entry.grid(row=0, column=2, sticky="ew", padx=SP["xs"])
        self.video_duration_entry = ctk.CTkEntry(self.video_row, textvariable=self.video_duration_var, height=32, border_color=COLOR["border"])
        self.video_duration_entry.grid(row=0, column=3, sticky="ew", padx=(SP["xs"], 0))
        self.video_hint_var = ctk.StringVar(value="")
        self.video_hint_label = ctk.CTkLabel(self.video_row, textvariable=self.video_hint_var, text_color=COLOR["text_hint"], font=(*FONT, 10), wraplength=460, justify="left")
        self.video_hint_label.grid(row=1, column=0, columnspan=4, sticky="w", pady=(SP["xs"], 0))

        self.image_label = ctk.CTkLabel(card, text="图片参数", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.image_label.grid(row=3, column=0, sticky="w", padx=(SP["lg"], SP["sm"]), pady=(0, SP["sm"]))
        self.image_row = ctk.CTkFrame(card, fg_color="transparent")
        self.image_row.grid(row=3, column=1, sticky="ew", padx=(0, SP["md"]), pady=(0, SP["sm"]))
        self.image_row.grid_columnconfigure((0, 1, 2, 3), weight=1)
        self.image_width_entry = ctk.CTkEntry(self.image_row, textvariable=self.image_width_var, height=32, border_color=COLOR["border"])
        self.image_width_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.image_height_entry = ctk.CTkEntry(self.image_row, textvariable=self.image_height_var, height=32, border_color=COLOR["border"])
        self.image_height_entry.grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        self.image_quality_entry = ctk.CTkEntry(self.image_row, textvariable=self.image_quality_var, height=32, border_color=COLOR["border"])
        self.image_quality_entry.grid(row=0, column=2, sticky="ew", padx=SP["xs"])
        self.image_format_menu = ctk.CTkOptionMenu(
            self.image_row,
            variable=self.image_format_var,
            values=["jpg", "png", "webp"],
            height=32,
            fg_color=COLOR["sidebar_hover"],
            button_color=COLOR["sidebar_hover"],
            button_hover_color=COLOR["btn_dark_hover"],
            dynamic_resizing=False,
        )
        self.image_format_menu.grid(row=0, column=3, sticky="ew", padx=(SP["xs"], 0))
        self.image_hint_var = ctk.StringVar(value="")
        self.image_hint_label = ctk.CTkLabel(self.image_row, textvariable=self.image_hint_var, text_color=COLOR["text_hint"], font=(*FONT, 10), wraplength=460, justify="left")
        self.image_hint_label.grid(row=1, column=0, columnspan=4, sticky="w", pady=(SP["xs"], 0))

        self.batch_label = ctk.CTkLabel(card, text="批量动作", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.batch_label.grid(row=3, column=2, sticky="w", padx=(SP["md"], SP["sm"]), pady=(0, SP["sm"]))
        self.batch_menu = ctk.CTkOptionMenu(
            card,
            variable=self.batch_action_var,
            values=list(BATCH_ACTIONS.keys()),
            height=32,
            fg_color=COLOR["sidebar_hover"],
            button_color=COLOR["sidebar_hover"],
            button_hover_color=COLOR["btn_dark_hover"],
            dynamic_resizing=False,
        )
        self.batch_menu.grid(row=3, column=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["sm"]))

        self.pipeline_label = ctk.CTkLabel(card, text="流水线动作", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.pipeline_label.grid(row=4, column=0, sticky="w", padx=(SP["lg"], SP["sm"]), pady=(0, SP["sm"]))
        self.pipeline_menu = ctk.CTkOptionMenu(
            card,
            variable=self.pipeline_action_var,
            values=list(PIPELINE_ACTIONS.keys()),
            height=32,
            fg_color=COLOR["sidebar_hover"],
            button_color=COLOR["sidebar_hover"],
            button_hover_color=COLOR["btn_dark_hover"],
            dynamic_resizing=False,
        )
        self.pipeline_menu.grid(row=4, column=1, sticky="ew", padx=(0, SP["md"]), pady=(0, SP["sm"]))

        self.pipeline_export_label = ctk.CTkLabel(card, text="流水线导出", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.pipeline_export_label.grid(row=4, column=2, sticky="w", padx=(SP["md"], SP["sm"]), pady=(0, SP["sm"]))
        self.pipeline_export_menu = ctk.CTkOptionMenu(
            card,
            variable=self.pipeline_export_var,
            values=list(PIPELINE_EXPORTS.keys()),
            height=32,
            fg_color=COLOR["sidebar_hover"],
            button_color=COLOR["sidebar_hover"],
            button_hover_color=COLOR["btn_dark_hover"],
            dynamic_resizing=False,
        )
        self.pipeline_export_menu.grid(row=4, column=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["sm"]))

        self.text_label = ctk.CTkLabel(card, text="隐藏文本", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.advanced_toggle_button = ctk.CTkButton(
            card,
            text="展开高级参数",
            height=28,
            fg_color=COLOR["btn_secondary"],
            text_color=COLOR["text_heading"],
            hover_color=COLOR["btn_secondary_hover"],
            font=(*FONT, 12, "bold"),
            command=self._toggle_advanced_params,
        )
        self.advanced_toggle_button.grid(row=5, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))

        self.text_label.grid(row=6, column=0, sticky="nw", padx=(SP["lg"], SP["sm"]), pady=(0, SP["sm"]))
        self.text_entry = ctk.CTkTextbox(card, height=68, border_width=1, border_color=COLOR["border"], fg_color=COLOR["card"], text_color=COLOR["text"], corner_radius=RADIUS["md"])
        self.text_entry.grid(row=6, column=1, columnspan=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["sm"]))
        self.text_entry.bind("<KeyRelease>", lambda _e: (self._update_summary(), self._refresh_param_feedback(), self._refresh_hide_text_panels()))

        self.preset_label = ctk.CTkLabel(card, text="预设方案", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.preset_label.grid(row=7, column=0, sticky="w", padx=(SP["lg"], SP["sm"]), pady=(0, SP["sm"]))
        self.preset_row = ctk.CTkFrame(card, fg_color="transparent")
        self.preset_row.grid(row=7, column=1, columnspan=3, sticky="ew", padx=(0, SP["lg"]), pady=(0, SP["sm"]))
        self.preset_row.grid_columnconfigure(0, weight=1)

        action_row = ctk.CTkFrame(card, fg_color="transparent")
        action_row.grid(row=8, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        action_row.grid_columnconfigure((0, 1), weight=2)
        action_row.grid_columnconfigure(2, weight=1)
        self.run_button = ctk.CTkButton(action_row, text="开始处理", command=self._start_process, height=34, fg_color=COLOR["primary"], hover_color=COLOR["primary_hover"], font=(*FONT, FONT_SIZES["body"], "bold"))
        self.run_button.grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
        self.clear_button = ctk.CTkButton(action_row, text="清空", command=self._clear_mode_inputs, height=34, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], font=(*FONT, FONT_SIZES["body"], "bold"))
        self.clear_button.grid(row=0, column=1, sticky="ew", padx=SP["xs"])
        self.reset_button = ctk.CTkButton(action_row, text="默认", command=self._reset_params, height=34, fg_color=COLOR["btn_secondary"], text_color=COLOR["text_muted"], hover_color=COLOR["btn_secondary_hover"], font=(*FONT, FONT_SIZES["hint"]))
        self.reset_button.grid(row=0, column=2, sticky="ew", padx=(SP["xs"], 0))

        # 进度条（处理中显示）
        self.progress_bar = ctk.CTkProgressBar(card, height=4, corner_radius=2, fg_color=COLOR["border"], progress_color=COLOR["primary"], mode="indeterminate")
        self.progress_bar.grid(row=9, column=0, columnspan=4, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))

    def _build_output_card(self, card: ctk.CTkFrame) -> None:
        card.grid_columnconfigure(0, weight=1)
        card.grid_columnconfigure(1, weight=0)
        self.output_preview_box = ctk.CTkLabel(
            card,
            text="输出图片区",
            text_color=COLOR["text_hint"],
            fg_color=COLOR["info_bg"],
            corner_radius=RADIUS["lg"],
            height=204,
            anchor="center",
            justify="center",
            font=(*FONT, 15, "bold"),
        )
        self.output_preview_box.grid(row=1, column=0, columnspan=2, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.output_preview_note_label = ctk.CTkLabel(
            card,
            textvariable=self.output_preview_note_var,
            text_color=COLOR["text_muted"],
            font=(*FONT, 10),
            wraplength=300,
            justify="left",
        )
        self.output_preview_note_label.grid(row=2, column=0, columnspan=2, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))

        self.output_dir_label = ctk.CTkLabel(card, text="输出目录", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.output_dir_label.grid(row=3, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["sm"]))
        out_row = ctk.CTkFrame(card, fg_color="transparent")
        out_row.grid(row=4, column=0, columnspan=2, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        out_row.grid_columnconfigure(0, weight=1)
        self.output_dir_entry = ctk.CTkEntry(out_row, textvariable=self.output_dir_var, height=38, border_color=COLOR["border"])
        self.output_dir_entry.grid(row=0, column=0, sticky="ew", padx=(0, SP["sm"]))
        ctk.CTkButton(out_row, text="目录", command=self._select_output_dir, width=86, height=38, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], font=(*FONT, FONT_SIZES["body"], "bold")).grid(
            row=0, column=1, sticky="e"
        )

        self.output_name_label = ctk.CTkLabel(card, text="输出文件名", text_color=COLOR["text_subheading"], font=(*FONT, 14, "bold"))
        self.output_name_label.grid(row=5, column=0, sticky="w", padx=SP["lg"], pady=(0, SP["sm"]))
        self.output_name_entry = ctk.CTkEntry(card, textvariable=self.output_name_var, height=38, border_color=COLOR["border"])
        self.output_name_entry.grid(row=6, column=0, columnspan=2, sticky="ew", padx=SP["lg"], pady=(0, SP["sm"]))
        self.output_name_entry.bind("<KeyRelease>", self._on_filename_typed)

        ctk.CTkLabel(card, text="最终输出路径", text_color=COLOR["text_hint"], font=(*FONT, FONT_SIZES["hint"], "bold")).grid(
            row=7, column=0, sticky="nw", padx=SP["lg"], pady=(0, 2)
        )
        ctk.CTkLabel(card, textvariable=self.final_path_var, text_color=COLOR["text"], font=(*FONT, FONT_SIZES["hint"]), wraplength=280, justify="left").grid(
            row=8, column=0, columnspan=2, sticky="w", padx=SP["lg"], pady=(0, SP["xs"])
        )
        self.output_estimate_label = ctk.CTkLabel(
            card,
            textvariable=self.output_estimate_var,
            text_color=COLOR["text_muted"],
            fg_color=COLOR["estimate_bg"],
            corner_radius=RADIUS["md"],
            font=(*FONT, FONT_SIZES["hint"]),
            anchor="w",
            justify="left",
        )
        self.output_estimate_label.grid(row=9, column=0, columnspan=2, sticky="ew", padx=SP["lg"], pady=(0, SP["xs"]))

        self.open_folder_button = ctk.CTkButton(
            card,
            text="打开输出目录",
            command=self._open_output_folder,
            height=36,
            fg_color=COLOR["sidebar_hover"],
            hover_color=COLOR["btn_dark_hover"],
            state=tk.DISABLED,
            font=(*FONT, FONT_SIZES["body"], "bold"),
        )
        self.open_folder_button.grid(row=10, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 12))

    def _refresh_home_history(self) -> None:
        for child in self.home_history_frame.winfo_children():
            child.destroy()
        if not self._history_entries:
            ctk.CTkLabel(
                self.home_history_frame,
                text="这里会显示最近处理过的任务，方便你快速继续。",
                text_color=COLOR["text_muted"],
                font=(*FONT, FONT_SIZES["hint"]),
                wraplength=280,
                justify="left",
            ).grid(row=0, column=0, sticky="w", pady=(0, SP["sm"]))
            return
        for index, item in enumerate(self._history_entries[:5]):
            row = ctk.CTkFrame(self.home_history_frame, fg_color=COLOR["card_alt"], corner_radius=RADIUS["lg"], border_width=1, border_color=COLOR["border_strong"])
            row.grid(row=index, column=0, sticky="ew", pady=(0, SP["sm"]))
            row.grid_columnconfigure(0, weight=1)
            row.configure(cursor="hand2")
            mode = item["mode"]
            row.bind("<Button-1>", lambda e, m=mode: self._set_mode(m))
            ctk.CTkLabel(row, text=item["title"], text_color=COLOR["text"], font=(*FONT, FONT_SIZES["body"], "bold")).grid(
                row=0, column=0, sticky="w", padx=10, pady=(SP["sm"], 2)
            )
            ctk.CTkLabel(row, text="点击重新进入此功能", text_color=COLOR["sidebar_group"], font=(*FONT, 10)).grid(
                row=1, column=0, sticky="w", padx=10, pady=(0, SP["sm"])
            )
            output_path = Path(item.get("output_path", ""))
            output_state = " · 可打开" if item.get("output_path") and (output_path.exists() or output_path.parent.exists()) else " · 位置待确认"
            ctk.CTkLabel(row, text=f"{item['detail']}{output_state}", text_color=COLOR["text_muted"], font=(*FONT, 10), wraplength=220, justify="left").grid(
                row=2, column=0, sticky="w", padx=10, pady=(0, SP["sm"])
            )
            action_row = ctk.CTkFrame(row, fg_color="transparent")
            action_row.grid(row=0, column=1, rowspan=3, padx=10, pady=8)
            ctk.CTkButton(action_row, text="恢复任务", width=78, height=28, fg_color=COLOR["sidebar_hover_strong"], command=lambda item=item: self._restore_history_entry(item)).grid(
                row=0, column=0, pady=(0, 4)
            )
            ctk.CTkButton(action_row, text="打开输出", width=78, height=28, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda p=item.get("output_path", ""): self._open_history_output(p)).grid(
                row=1, column=0
            )

    def _load_sample_image(self) -> None:
        sample = Path(__file__).with_name("sample.png")
        if not sample.exists():
            messagebox.showerror("缺少示例", "当前目录没有找到 sample.png。")
            return
        self._set_mode("encode")
        self.input_var.set(str(sample))
        if not self.output_dir_var.get().strip():
            self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(sample.parent))
        self._set_default_output_name(sample)
        self._load_preview(sample)
        self.status_var.set("已载入示例图")
        self.last_result_var.set("示例图已载入。你现在可以直接生成混淆图，体验完整流程。")
        self._update_summary()

    def _load_template_sample(self, mode: str) -> None:
        self._load_sample_image()
        self._set_mode(mode)

    def _select_default_output_dir(self) -> None:
        initial = self.default_output_dir_var.get().strip() or str(Path.home())
        path = filedialog.askdirectory(title="选择默认导出目录", initialdir=initial)
        if path:
            self.default_output_dir_var.set(path)
            self._refresh_settings_diagnostics()
            self._refresh_home_environment()

    def _open_default_output_dir(self) -> None:
        raw = self.default_output_dir_var.get().strip() or self.output_dir_var.get().strip()
        if not raw:
            self.status_var.set("默认输出目录未设置")
            messagebox.showwarning("默认输出目录未设置", "请先在设置页选择一个默认导出目录。")
            return
        folder = Path(raw)
        if folder.exists() and folder.is_dir():
            os.startfile(folder)
            self.status_var.set(f"已打开默认输出目录：{folder}")
            return
        self.status_var.set("默认输出目录不存在")
        messagebox.showwarning("默认输出目录不存在", f"找不到默认输出目录：\n{folder}\n\n请重新选择一个存在的文件夹。")

    def _apply_default_output_dir_to_current(self) -> None:
        raw = self.default_output_dir_var.get().strip()
        if not raw:
            self.status_var.set("默认输出目录未设置")
            messagebox.showwarning("默认输出目录未设置", "请先选择默认导出目录，再应用到当前任务。")
            return
        folder = Path(raw)
        if not folder.exists() or not folder.is_dir():
            self.status_var.set("默认输出目录不存在")
            messagebox.showwarning("默认输出目录不存在", f"找不到默认输出目录：\n{folder}")
            return
        self.output_dir_var.set(str(folder))
        self.status_var.set("已把默认输出目录应用到当前任务")
        self.last_result_var.set(f"当前任务输出目录已改为：{folder}")
        self._update_summary()
        self._refresh_home_environment()

    def _save_settings(self) -> None:
        self._save_app_state()
        self._refresh_settings_diagnostics()
        self._refresh_home_environment()
        self.last_result_var.set("设置已保存。后续处理会优先使用这些默认行为。")
        self.status_var.set("设置已保存")
        messagebox.showinfo("设置已保存", "新的默认设置已经生效。")

    def _clear_history_entries(self) -> None:
        self._history_entries = []
        self._refresh_home_history()
        self._refresh_home_environment()
        self._save_app_state()
        self.last_result_var.set("最近处理记录已清空。")
        self.status_var.set("历史已清空")

    def _summary_row(self, parent: ctk.CTkFrame, row: int, label: str, var: ctk.StringVar, wrap: int = 0) -> None:
        ctk.CTkLabel(parent, text=label, text_color=COLOR["text_subheading"], font=(*FONT, 12, "bold")).grid(
            row=row, column=0, sticky="nw", padx=(SP["md"], SP["sm"]), pady=(SP["sm"] if row == 0 else SP["xs"], SP["xs"])
        )
        ctk.CTkLabel(parent, textvariable=var, text_color=COLOR["text"], font=(*FONT, FONT_SIZES["hint"]), wraplength=wrap, justify="left").grid(
            row=row, column=1, sticky="ew", padx=(0, SP["md"]), pady=(SP["sm"] if row == 0 else SP["xs"], SP["xs"])
        )

    def _toggle_theme_from_toolbar(self) -> None:
        self.dark_mode_var.set(not self.dark_mode_var.get())
        self._toggle_theme()

    def _group_label_text(self, group_name: str, expanded: bool) -> str:
        icon = "▾" if expanded else "▸"
        return f"{icon} {group_name} · {len(self._mode_groups[group_name])}"

    def _set_group_label_state(self, group_name: str, expanded: bool) -> None:
        self._group_labels[group_name].configure(text=self._group_label_text(group_name, expanded))

    def _toggle_advanced_params(self) -> None:
        self._advanced_params_expanded = not self._advanced_params_expanded
        self._sync_advanced_params_visibility()

    def _sync_advanced_params_visibility(self, reset: bool = False) -> None:
        active_count = sum(1 for value in self._advanced_sections_state.values() if value)
        basic_present = any(
            widget.winfo_manager()
            for widget in (self.key_row, self.param_row, self.batch_menu, self.pipeline_menu, self.pipeline_export_menu)
        )
        if reset:
            self._advanced_params_expanded = active_count == 1 and not basic_present

        button_text = "收起高级参数" if self._advanced_params_expanded else "展开高级参数"
        self.advanced_toggle_button.configure(text=button_text)
        if active_count:
            self.advanced_toggle_button.grid()
        else:
            self.advanced_toggle_button.grid_remove()

        for name, widgets in (
            ("gif", (self.gif_label, self.gif_row)),
            ("video", (self.video_label, self.video_row)),
            ("image", (self.image_label, self.image_row)),
            ("text", (self.text_label, self.text_entry)),
        ):
            should_show = self._advanced_sections_state.get(name, False) and self._advanced_params_expanded
            for widget in widgets:
                if should_show:
                    widget.grid()
                else:
                    widget.grid_remove()

    def _refresh_info_toolbar_state(self) -> None:
        for section, button in self._info_toolbar_buttons.items():
            active = self._active_info_section == section and self.bottom_panel.winfo_manager()
            button.configure(
                fg_color=COLOR["primary"] if active else COLOR["btn_secondary"],
                text_color=COLOR["text_on_primary"] if active else COLOR["text_heading"],
                hover_color=COLOR["primary_hover"] if active else COLOR["btn_secondary_hover"],
            )
        if hasattr(self, "toolbar_theme_button"):
            self.toolbar_theme_button.configure(text="亮色" if self.dark_mode_var.get() else "暗色")

    def _hide_info_drawer(self) -> None:
        self._active_info_section = None
        self.bottom_panel.grid_remove()
        for frame in self._info_section_frames.values():
            frame.grid_remove()
        self._refresh_info_toolbar_state()

    def _open_info_section(self, section: str) -> None:
        if self.mode_var.get() in ("home", "templates", "settings"):
            return
        self._active_info_section = section
        self.bottom_panel.grid()
        for name, frame in self._info_section_frames.items():
            if name == section:
                frame.grid()
            else:
                frame.grid_remove()
        self._refresh_info_toolbar_state()

    def _toggle_info_section(self, section: str) -> None:
        if self.mode_var.get() in ("home", "templates", "settings"):
            return
        if self._active_info_section == section and self.bottom_panel.winfo_manager():
            self._hide_info_drawer()
            return
        self._open_info_section(section)

    def _toggle_compact_view(self) -> None:
        self._compact_view = not self._compact_view
        if self._compact_view:
            self.hero_frame.grid_remove()
            self.toolbar_compact_button.configure(text="舒展")
            self.status_var.set("已切换到紧凑视图")
        else:
            self.hero_frame.grid()
            self.toolbar_compact_button.configure(text="紧凑")
            self.status_var.set("已切换到舒展视图")

    def _current_hint_key(self) -> str:
        mode = self.mode_var.get()
        if mode == "batch_process":
            return f"{mode}:{self.batch_action_var.get()}"
        if mode == "video_pipeline":
            return f"{mode}:{self.pipeline_action_var.get()}"
        return mode

    def _current_param_hints(self) -> dict[str, str]:
        key = self._current_hint_key()
        if key in PARAM_HINTS:
            return PARAM_HINTS[key]
        meta = MODE_META.get(self.mode_var.get(), {})
        return meta.get("param_hints", {})

    def _current_presets(self) -> list[dict[str, str]]:
        return PRESETS.get(self._current_hint_key(), PRESETS.get(self.mode_var.get(), []))

    def _build_hint_text(self, *keys: str) -> str:
        hints = self._current_param_hints()
        values = [hints[key] for key in keys if hints.get(key)]
        return "  |  ".join(values)

    def _set_entry_validity(self, widget: tk.Widget, is_valid: bool | None) -> None:
        border_color = COLOR["border"] if is_valid is not False else COLOR["danger_border"]
        try:
            widget.configure(border_color=border_color)
        except Exception:
            pass

    def _check_key_strength(self) -> None:
        key = self.key_var.get().strip()
        needs_key = self.key_label.winfo_manager() != ""
        if not key:
            self.key_strength_var.set("请填写密钥" if needs_key else "")
            self.key_strength_label.configure(text_color=COLOR["text_hint"] if not needs_key else COLOR["text_danger"])
            self._set_entry_validity(self.key_entry, not needs_key)
            return
        length = len(key)
        if length < 4:
            self.key_strength_var.set("密钥强度：弱")
            self.key_strength_label.configure(text_color=COLOR["text_danger"])
        elif length <= 8:
            self.key_strength_var.set("密钥强度：中")
            self.key_strength_label.configure(text_color=COLOR["text_warning"])
        else:
            self.key_strength_var.set("密钥强度：强")
            self.key_strength_label.configure(text_color=COLOR["text_success"])
        self._set_entry_validity(self.key_entry, True)

    def _render_presets(self) -> None:
        for button in self._preset_buttons:
            button.destroy()
        self._preset_buttons.clear()

        presets = self._current_presets()
        if not presets:
            self.preset_label.grid_remove()
            self.preset_row.grid_remove()
            return

        self.preset_label.grid()
        self.preset_row.grid()
        for index, preset in enumerate(presets):
            button = ctk.CTkButton(
                self.preset_row,
                text=preset["label"],
                height=30,
                fg_color=COLOR["btn_secondary"],
                text_color=COLOR["text"],
                hover_color=COLOR["btn_secondary_hover"],
                font=(*FONT, 10, "bold"),
                command=lambda p=preset: self._apply_preset(p),
            )
            button.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else SP["xs"], 0))
            self.preset_row.grid_columnconfigure(index, weight=1)
            self._preset_buttons.append(button)

    def _apply_preset(self, preset: dict[str, str]) -> None:
        field_map = {
            "key": self.key_var,
            "block_var": self.block_var,
            "rounds_var": self.rounds_var,
            "gif_duration": self.gif_duration_var,
            "gif_loop": self.gif_loop_var,
            "video_fps": self.video_fps_var,
            "video_width": self.video_width_var,
            "video_start": self.video_start_var,
            "video_duration": self.video_duration_var,
            "image_width": self.image_width_var,
            "image_height": self.image_height_var,
            "image_quality": self.image_quality_var,
            "image_format": self.image_format_var,
        }
        for key, value in preset.items():
            if key == "label":
                continue
            variable = field_map.get(key)
            if variable is not None:
                variable.set(value)
        self.status_var.set(f"已应用预设：{preset['label']}")
        self._refresh_param_feedback()

    def _setup_drag_and_drop(self) -> None:
        if not DND_READY:
            self.last_result_var.set("当前未安装 tkinterdnd2，拖拽导入暂不可用。")
            return
        try:
            for widget, target in (
                (self.input_entry, "input"),
                (self.second_input_entry, "second"),
                (self.third_input_entry, "third"),
            ):
                widget.drop_target_register(DND_FILES)
                widget.dnd_bind("<<Drop>>", lambda event, t=target: self._on_drop_file(event, t))
            self._drag_enabled = True
        except Exception:
            self._drag_enabled = False

    def _normalize_drop_paths(self, data: str) -> list[str]:
        try:
            parts = list(self.tk.splitlist(data))
        except Exception:
            parts = [data]
        paths = []
        for item in parts:
            cleaned = item.strip().strip("{}").strip()
            if cleaned:
                paths.append(cleaned)
        return paths

    def _on_drop_file(self, event: tk.Event, target: str = "input") -> str:
        paths = self._normalize_drop_paths(getattr(event, "data", ""))
        if not paths:
            return "break"
        if target == "second":
            self.second_input_var.set(paths[0])
            self.last_result_var.set("已拖入第二输入文件。")
            return "break"
        if target == "third":
            self.third_input_var.set(paths[0])
            self.last_result_var.set("已拖入第三输入文件。")
            return "break"
        self._apply_dropped_input(paths)
        return "break"

    def _apply_dropped_input(self, paths: list[str]) -> None:
        mode = self.mode_var.get()
        if not paths:
            return
        src = Path(paths[0])
        self._multi_input_paths = []
        if mode in ("images_to_gif", "images_to_video", "gif_merge", "video_concat", "image_collage", "image_stitch", "batch_process"):
            self._multi_input_paths = paths
            self.input_var.set(" | ".join(Path(p).name for p in paths))
        else:
            self.input_var.set(str(src))
        self._reset_queue_undo()
        if not self.output_dir_var.get().strip():
            self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
        if MODE_META.get(mode, {}).get("supports_output") and (not self._filename_dirty or not self.output_name_var.get()):
            self._set_default_output_name(src)
        if src.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".tif", ".tiff"):
            self._load_preview(src)
        else:
            self.preview_label.configure(text=f"已拖入 {src.name}", image=None)
        self.last_result_var.set(f"已通过拖拽导入 {len(paths)} 个文件。")
        self._update_summary()

    def _toggle_theme(self) -> None:
        self._apply_theme()
        self._save_app_state()

    def _theme_palette(self) -> dict[str, str]:
        return COLOR_DARK if self.dark_mode_var.get() else COLOR_LIGHT

    def _map_theme_color(self, value):
        if isinstance(value, (tuple, list)):
            return tuple(self._map_theme_color(item) for item in value)
        if not isinstance(value, str):
            return value
        for key, light_value in COLOR_LIGHT.items():
            if value == light_value or value == COLOR_DARK.get(key):
                return COLOR[key]
        return value

    def _retheme_widget_tree(self, widget: tk.Widget) -> None:
        for option in ("fg_color", "hover_color", "text_color", "border_color", "button_color", "button_hover_color", "progress_color"):
            try:
                widget.configure(**{option: self._map_theme_color(widget.cget(option))})
            except Exception:
                pass
        for child in widget.winfo_children():
            self._retheme_widget_tree(child)

    def _apply_theme(self, initial: bool = False) -> None:
        COLOR.clear()
        COLOR.update(self._theme_palette())
        ctk.set_appearance_mode("dark" if self.dark_mode_var.get() else "light")
        self.configure(fg_color=COLOR["bg"])
        if not initial:
            self._retheme_widget_tree(self)
        if hasattr(self, "preview_label"):
            self.preview_label.configure(fg_color=COLOR["info_bg"], text_color=COLOR["text_hint"])
        if hasattr(self, "input_preview_box"):
            self.input_preview_box.configure(fg_color=COLOR["info_bg"], text_color=COLOR["text_hint"])
        if hasattr(self, "output_preview_box"):
            self.output_preview_box.configure(fg_color=COLOR["info_bg"], text_color=COLOR["text_hint"])
        if hasattr(self, "output_estimate_label"):
            self.output_estimate_label.configure(fg_color=COLOR["estimate_bg"], text_color=COLOR["text_muted"])
        self._refresh_info_toolbar_state()
        if not initial:
            self._set_mode(self.mode_var.get())

    def _ensure_workbench_built(self, kind: str) -> None:
        if kind == "video":
            if self._video_workbench_ready:
                return
            self._build_video_workbench(self.video_workbench_frame)
            self._video_workbench_ready = True
            return
        if kind == "gif":
            if self._gif_workbench_ready:
                return
            self._build_gif_workbench(self.gif_workbench_frame)
            self._gif_workbench_ready = True
            return
        raise ValueError(f"unknown workbench kind: {kind}")

    def _bind_updates(self) -> None:
        self.input_var.trace_add("write", lambda *_: self._refresh_special_workbench_state())
        self.input_var.trace_add("write", lambda *_: self._update_encode_estimate())
        self.block_var.trace_add("write", lambda *_: self._update_encode_estimate())
        self.rounds_var.trace_add("write", lambda *_: self._update_encode_estimate())
        self.input_var.trace_add("write", lambda *_: self._update_decode_diagnose())
        self.block_var.trace_add("write", lambda *_: self._update_decode_diagnose())
        self.rounds_var.trace_add("write", lambda *_: self._update_decode_diagnose())
        self.input_var.trace_add("write", lambda *_: self._update_hide_capacity())
        self.input_var.trace_add("write", lambda *_: self._update_hide_perturb())
        self.key_var.trace_add("write", lambda *_: self._update_hide_perturb())
        self.default_output_dir_var.trace_add("write", lambda *_: self._refresh_home_environment())
        self.output_dir_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_home_environment()))
        self.output_name_var.trace_add("write", lambda *_: self._update_summary())
        self.block_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback()))
        self.rounds_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback()))
        self.gif_duration_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._refresh_special_workbench_state()))
        self.gif_loop_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._refresh_special_workbench_state()))
        self.video_fps_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._refresh_special_workbench_state()))
        self.video_width_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._refresh_special_workbench_state()))
        self.video_start_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._refresh_special_workbench_state(), self._sync_video_trim_controls()))
        self.video_duration_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._refresh_special_workbench_state(), self._sync_video_trim_controls()))
        self.image_width_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._sync_mode_fit_panel()))
        self.image_height_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._sync_mode_fit_panel()))
        self.image_quality_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._sync_mode_fit_panel()))
        self.image_format_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback(), self._sync_mode_fit_panel()))
        self.batch_action_var.trace_add("write", lambda *_: (self._sync_mode_ui(), self._update_summary(), self._refresh_param_feedback(), self._sync_mode_fit_panel()))
        self.pipeline_action_var.trace_add("write", lambda *_: (self._sync_mode_ui(), self._update_summary(), self._refresh_param_feedback(), self._sync_mode_fit_panel()))
        self.pipeline_export_var.trace_add("write", lambda *_: (self._update_summary(), self._sync_mode_fit_panel()))
        self.second_input_var.trace_add("write", lambda *_: self._update_summary())
        self.third_input_var.trace_add("write", lambda *_: self._update_summary())
        self.key_var.trace_add("write", lambda *_: (self._update_summary(), self._refresh_param_feedback()))
        self.dark_mode_var.trace_add("write", lambda *_: self._update_summary())
        self.output_estimate_var.trace_add("write", lambda *_: self._refresh_special_workbench_state())

    def _bind_shortcuts(self) -> None:
        self.bind_all("<Control-o>", lambda event: self._shortcut_select_input(event))
        self.bind_all("<Control-Return>", lambda event: self._shortcut_start_process(event))
        self.bind_all("<Control-l>", lambda event: self._shortcut_open_output(event))
        self.bind_all("<Control-d>", lambda event: self._shortcut_clear_mode(event))
        self.bind_all("<Control-r>", lambda event: self._shortcut_reset_params(event))
        self.bind_all("<Control-z>", lambda event: self._shortcut_undo_queue(event))
        self.bind_all("<F1>", lambda event: self._shortcut_show_help(event))
        self.bind_all("<Escape>", lambda event: self._shortcut_cancel(event))

    def _shortcut_is_text_editing(self, event: tk.Event | None) -> bool:
        widget = getattr(event, "widget", None)
        if widget is None:
            return False
        if isinstance(widget, (ctk.CTkEntry, ctk.CTkTextbox, tk.Entry, tk.Text)):
            return True
        widget_class = str(widget.winfo_class()).lower()
        return "entry" in widget_class or "text" in widget_class

    def _shortcut_select_input(self, event: tk.Event | None = None) -> str:
        if self._shortcut_is_text_editing(event):
            return ""
        if self.mode_var.get() not in ("home", "templates", "settings"):
            self._select_input()
            self.status_var.set("快捷键 Ctrl+O：选择输入文件")
        return "break"

    def _shortcut_start_process(self, event: tk.Event | None = None) -> str:
        if self.mode_var.get() not in ("home", "templates", "settings"):
            self._start_process()
            self.status_var.set("快捷键 Ctrl+Enter：开始处理")
        return "break"

    def _shortcut_open_output(self, event: tk.Event | None = None) -> str:
        if self._shortcut_is_text_editing(event):
            return ""
        self._open_output_folder()
        self.status_var.set("快捷键 Ctrl+L：打开输出位置")
        return "break"

    def _shortcut_clear_mode(self, event: tk.Event | None = None) -> str:
        if self._shortcut_is_text_editing(event):
            return ""
        if self.mode_var.get() not in ("home", "templates", "settings"):
            self._clear_mode_inputs()
        return "break"

    def _shortcut_reset_params(self, event: tk.Event | None = None) -> str:
        if self._shortcut_is_text_editing(event):
            return ""
        if self.mode_var.get() not in ("home", "templates", "settings"):
            self._reset_params()
        return "break"

    def _shortcut_undo_queue(self, event: tk.Event | None = None) -> str:
        if self._shortcut_is_text_editing(event):
            return ""
        self._undo_queue_change()
        return "break"

    def _shortcut_show_help(self, event: tk.Event | None = None) -> str:
        self._show_help()
        return "break"

    def _shortcut_cancel(self, event: tk.Event | None = None) -> str:
        if self.run_button.cget("text") == "取消":
            self._request_cancel()
        return "break"

    def _refresh_param_feedback(self) -> None:
        self.param_hint_var.set(self._build_hint_text("block_size", "rounds"))
        self.gif_hint_var.set(self._build_hint_text("gif_duration", "gif_loop"))
        self.video_hint_var.set(self._build_hint_text("video_fps", "video_width", "video_start", "video_duration"))
        self.image_hint_var.set(self._build_hint_text("image_width", "image_height", "image_quality", "image_format"))

        self._check_key_strength()

        def parse_int(value: str) -> int | None:
            try:
                return int(value)
            except ValueError:
                return None

        def parse_float(value: str) -> float | None:
            try:
                return float(value)
            except ValueError:
                return None

        mode = self.mode_var.get()
        self._set_entry_validity(self.block_entry, None)
        self._set_entry_validity(self.rounds_entry, None)
        self._set_entry_validity(self.gif_duration_entry, None)
        self._set_entry_validity(self.gif_loop_entry, None)
        self._set_entry_validity(self.video_fps_entry, None)
        self._set_entry_validity(self.video_width_entry, None)
        self._set_entry_validity(self.video_start_entry, None)
        self._set_entry_validity(self.video_duration_entry, None)
        self._set_entry_validity(self.image_width_entry, None)
        self._set_entry_validity(self.image_height_entry, None)
        self._set_entry_validity(self.image_quality_entry, None)

        if self.param_row.winfo_manager():
            block_size = parse_int(self.block_var.get())
            rounds = parse_int(self.rounds_var.get())
            self._set_entry_validity(self.block_entry, block_size is not None and block_size >= 2)
            self._set_entry_validity(self.rounds_entry, rounds is not None and rounds >= 1)

        if self.gif_row.winfo_manager():
            duration = parse_int(self.gif_duration_var.get())
            loop = parse_int(self.gif_loop_var.get())
            if mode == "gif_extract_frame":
                self._set_entry_validity(self.gif_duration_entry, duration is not None and duration >= 1)
                self._set_entry_validity(self.gif_loop_entry, True)
            elif mode == "image_rotate":
                self._set_entry_validity(self.gif_duration_entry, duration is not None)
                self._set_entry_validity(self.gif_loop_entry, True)
            else:
                duration_ok = duration is not None and (
                    duration >= 20 or (mode in ("gif_merge", "gif_resize") and duration == 0)
                )
                self._set_entry_validity(self.gif_duration_entry, duration_ok)
                self._set_entry_validity(self.gif_loop_entry, loop is not None and loop >= 0)

        if self.video_row.winfo_manager():
            fps = parse_int(self.video_fps_var.get())
            width = parse_int(self.video_width_var.get())
            start = parse_float(self.video_start_var.get())
            duration = parse_float(self.video_duration_var.get())
            self._set_entry_validity(self.video_fps_entry, fps is not None and 1 <= fps <= 120)
            self._set_entry_validity(self.video_width_entry, width is not None and 64 <= width <= 7680)
            if mode in ("gif_trim",):
                self._set_entry_validity(self.video_start_entry, start is not None and start >= 0)
                self._set_entry_validity(self.video_duration_entry, duration is not None and duration > 0)
            else:
                self._set_entry_validity(self.video_start_entry, start is not None and start >= 0)
                self._set_entry_validity(self.video_duration_entry, duration is not None and duration > 0)

        if self.image_row.winfo_manager():
            width = parse_int(self.image_width_var.get())
            height = parse_int(self.image_height_var.get())
            quality = parse_int(self.image_quality_var.get())
            if mode in ("image_batch_rename",):
                self._set_entry_validity(self.image_width_entry, width is not None and width >= 1)
                self._set_entry_validity(self.image_height_entry, height is not None and 1 <= height <= 8)
            elif mode in ("gif_resize",):
                self._set_entry_validity(self.image_width_entry, width is not None and width >= 4)
                self._set_entry_validity(self.image_height_entry, height is not None and height >= 4)
            elif mode in ("image_collage", "image_stitch", "video_resize"):
                self._set_entry_validity(self.image_width_entry, width is not None and width > 0)
                self._set_entry_validity(self.image_height_entry, True if mode != "image_collage" else height is not None and height > 0)
                self._set_entry_validity(self.image_quality_entry, quality is not None and quality >= 0)
            else:
                self._set_entry_validity(self.image_width_entry, width is not None and width >= 0)
                self._set_entry_validity(self.image_height_entry, height is not None and height >= 0)
                self._set_entry_validity(self.image_quality_entry, quality is not None and 0 <= quality <= 100)

    def _format_size(self, size_bytes: float) -> str:
        units = ["B", "KB", "MB", "GB"]
        size = float(max(size_bytes, 0))
        unit_index = 0
        while size >= 1024 and unit_index < len(units) - 1:
            size /= 1024
            unit_index += 1
        return f"{size:.1f} {units[unit_index]}"

    def _output_safety_text(self) -> str:
        mode = self.mode_var.get()
        if mode not in MODE_META or not MODE_META[mode]["supports_output"]:
            return ""
        output_dir = self.output_dir_var.get().strip()
        output_name = self.output_name_var.get().strip()
        if not output_dir or not output_name:
            return "输出安全：等待输出目录和文件名"
        base_dir = Path(output_dir)
        if not base_dir.exists() or not base_dir.is_dir():
            return f"输出安全：目录不存在 · {base_dir}"
        final_path = self._final_output_path()
        if not final_path:
            return "输出安全：等待输出路径"
        directory_modes = {
            "gif_to_images", "restore_bundle", "batch_process", "video_to_images",
            "video_pipeline", "image_nine_grid", "image_batch_rename", "image_batch_suffix",
        }
        if mode in directory_modes:
            return f"输出安全：目录型输出 · {final_path.name}"
        if final_path.parent != base_dir:
            return f"输出安全：将写入子目录 · {final_path.parent.name}"
        if final_path.name != output_name:
            return f"输出安全：自动命名 · {final_path.name}"
        return "输出安全：路径可用"

    def _estimate_output_size_text(self) -> str:
        mode = self.mode_var.get()
        def finish(text: str) -> str:
            safety = self._output_safety_text()
            return f"{text} | {safety}" if safety else text
        try:
            if mode in ("home", "templates", "settings"):
                return "预估输出：当前页面不生成文件"
            if self._multi_input_paths:
                input_paths = [Path(p) for p in self._multi_input_paths if Path(p).exists()]
                total_size = sum(path.stat().st_size for path in input_paths if path.is_file())
            else:
                current_input = Path(self.input_var.get().strip()) if self.input_var.get().strip() else None
                total_size = current_input.stat().st_size if current_input and current_input.exists() and current_input.is_file() else 0
                input_paths = [current_input] if current_input and current_input.exists() else []
            if total_size <= 0:
                return finish("预估输出：等待输入")

            estimated = None
            if mode in ("video_to_gif",):
                frames = max(int(float(self.video_fps_var.get() or "0") * float(self.video_duration_var.get() or "0")), 1)
                width = max(int(self.video_width_var.get() or "0"), 64)
                estimated = frames * width * width * 0.035
            elif mode in ("gif_compress",):
                estimated = total_size * max(min(int(self.video_width_var.get() or "480"), 1920), 64) / 720 * max(int(self.gif_duration_var.get() or "120"), 20) / 120
            elif mode in ("video_compress", "video_mute"):
                estimated = total_size * max(min(int(self.video_width_var.get() or "720"), 1920), 64) / 1280 * max(min(int(self.video_fps_var.get() or "24"), 60), 1) / 24
            elif mode in ("images_to_gif",):
                frames = max(len(self._multi_input_paths), 1)
                estimated = total_size * 0.6 + frames * 24 * 1024
            elif mode in ("batch_process",) and self.batch_action_var.get() == "compress":
                estimated = total_size * max(min(int(self.image_quality_var.get() or "82"), 100), 10) / 100
            elif mode in ("batch_process",) and self.batch_action_var.get() == "convert":
                estimated = total_size * 0.9
            elif mode in ("image_crop", "image_rotate", "image_mirror", "gif_first_frame", "gif_extract_frame", "video_thumbnail"):
                estimated = total_size * 0.85
            elif mode in ("encode", "decode", "hide_text", "read_text", "phantom", "prism"):
                estimated = total_size * 1.02
            elif mode in ("gif_to_video", "images_to_video", "trim_video", "video_resize", "video_rotate", "video_mirror"):
                estimated = total_size * 0.8
            elif mode in ("restore_bundle", "video_to_images", "gif_to_images"):
                estimated = total_size * 1.8
            elif mode in ("image_stitch", "image_collage", "image_nine_grid"):
                estimated = total_size * 1.1

            if estimated is None:
                return finish(f"预估输出：约 {self._format_size(total_size)}")
            return finish(f"预估输出：约 {self._format_size(estimated)}")
        except Exception:
            return finish("预估输出：暂时无法估算")

    def _on_resize(self, _event: tk.Event) -> None:
        self._apply_responsive_layout()

    def _resolve_workbench(self, mode: str) -> str:
        if mode in VIDEO_WORKBENCH_MODES:
            return "video"
        if mode in GIF_WORKBENCH_MODES:
            return "gif"
        return "standard"

    def _safe_float(self, value: str, default: float = 0.0) -> float:
        try:
            return float(value)
        except (TypeError, ValueError):
            return default

    def _safe_int(self, value: str, default: int = 0) -> int:
        try:
            return int(value)
        except (TypeError, ValueError):
            return default

    def _format_media_time(self, seconds: float) -> str:
        seconds = max(float(seconds), 0.0)
        minutes = int(seconds // 60)
        remain = int(seconds % 60)
        return f"{minutes:02d}:{remain:02d}"

    def _get_primary_workbench_input_path(self) -> Path | None:
        input_text = self.input_var.get().strip()
        if input_text:
            path = Path(input_text)
            if path.exists():
                return path
        for item in self._multi_input_paths:
            path = Path(item)
            if path.exists():
                return path
        return None

    def _set_workbench_preview_box(
        self,
        box: ctk.CTkLabel,
        image_attr: str,
        title: str,
        subtitle: str,
        image: Image.Image | None = None,
    ) -> None:
        try:
            box.configure(image=None)
        except tk.TclError:
            pass
        if image is not None:
            preview = image.copy()
            preview.thumbnail((680, 360))
            tk_image = ImageTk.PhotoImage(preview.copy(), master=self)
            setattr(self, image_attr, tk_image)
            try:
                box.configure(text=subtitle, image=tk_image, compound="top")
            except tk.TclError:
                setattr(self, image_attr, None)
                try:
                    box.configure(text=f"{title}\n\n{subtitle}", image=None)
                except tk.TclError:
                    pass
        else:
            setattr(self, image_attr, None)
            try:
                box.configure(text=f"{title}\n\n{subtitle}", image=None)
            except tk.TclError:
                pass

    def _clear_strip_frame(self, frame: ctk.CTkFrame, image_attr: str) -> None:
        for child in frame.winfo_children():
            child.destroy()
        setattr(self, image_attr, [])

    def _build_queue_control_row(self, parent: ctk.CTkFrame, label_text: str) -> ctk.CTkFrame:
        frame = ctk.CTkFrame(parent, fg_color=COLOR["card_alt"], corner_radius=RADIUS["md"], border_width=1, border_color=COLOR["border"])
        self._populate_queue_control_row(frame, label_text)
        return frame

    def _populate_queue_control_row(self, frame: ctk.CTkFrame, label_text: str) -> None:
        for child in frame.winfo_children():
            child.destroy()
        frame.grid_columnconfigure(0, weight=1)
        ctk.CTkLabel(frame, text=label_text, text_color=COLOR["text_subheading"], font=(*FONT, 11, "bold")).grid(
            row=0, column=0, sticky="w", padx=SP["sm"], pady=SP["xs"]
        )
        actions = ctk.CTkFrame(frame, fg_color="transparent")
        actions.grid(row=0, column=1, sticky="e", padx=SP["sm"], pady=SP["xs"])
        ctk.CTkButton(actions, text="按名排序", width=68, height=24, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._sort_multi_input_queue).grid(row=0, column=0, padx=(0, 4))
        ctk.CTkButton(actions, text="反转", width=48, height=24, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._reverse_multi_input_queue).grid(row=0, column=1, padx=(0, 4))
        ctk.CTkButton(actions, text="撤销", width=48, height=24, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._undo_queue_change).grid(row=0, column=2, padx=(0, 4))
        ctk.CTkButton(actions, text="清空", width=48, height=24, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=self._clear_multi_input_queue).grid(row=0, column=3)
        self._build_queue_health_card(frame, 1, 2)
        self._build_inline_queue_editor(frame, 2)

    def _build_queue_health_card(self, parent: ctk.CTkFrame, row: int, columnspan: int = 2) -> None:
        info = self._queue_health_info()
        level = info["level"]
        if level == "error":
            fg, border, title_color = COLOR["card_danger"], COLOR["danger_border"], COLOR["text_danger"]
        elif level == "warn":
            fg, border, title_color = COLOR["estimate_bg"], COLOR["border_strong"], COLOR["text_warning"]
        elif level == "ok":
            fg, border, title_color = COLOR["card_success"], COLOR["success_border"], COLOR["text_success"]
        else:
            fg, border, title_color = COLOR["card_alt"], COLOR["border_light"], COLOR["text_hint"]
        card = ctk.CTkFrame(parent, fg_color=fg, corner_radius=RADIUS["sm"], border_width=1, border_color=border)
        card.grid(row=row, column=0, columnspan=columnspan, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))
        card.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(card, text=info["title"], text_color=title_color, font=(*FONT, 9, "bold"), anchor="w").grid(
            row=0, column=0, sticky="w", padx=(SP["sm"], SP["xs"]), pady=SP["xs"]
        )
        ctk.CTkLabel(card, text=info["detail"], text_color=COLOR["text_muted"], font=(*FONT, 9), anchor="w", wraplength=340).grid(
            row=0, column=1, sticky="ew", padx=(0, SP["sm"]), pady=SP["xs"]
        )

    def _build_inline_queue_editor(self, parent: ctk.CTkFrame, start_row: int) -> None:
        if not self._multi_input_paths:
            return
        ctk.CTkLabel(parent, text="前 4 项可直接调整顺序", text_color=COLOR["text_hint"], font=(*FONT, 9)).grid(
            row=start_row, column=0, columnspan=2, sticky="w", padx=SP["sm"], pady=(0, SP["xs"])
        )
        for offset, raw_path in enumerate(self._multi_input_paths[:4], start=1):
            item_index = offset - 1
            path = Path(raw_path)
            state = "" if path.exists() else " · 缺失"
            ctk.CTkLabel(
                parent,
                text=f"#{offset} {path.name}{state}",
                text_color=COLOR["text_danger"] if state else COLOR["text"],
                font=(*FONT, 9),
                anchor="w",
                wraplength=220,
            ).grid(row=start_row + offset, column=0, sticky="ew", padx=SP["sm"], pady=1)
            actions = ctk.CTkFrame(parent, fg_color="transparent")
            actions.grid(row=start_row + offset, column=1, sticky="e", padx=SP["sm"], pady=1)
            ctk.CTkButton(actions, text="上", width=26, height=21, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda i=item_index: self._move_multi_input_item(i, -1)).grid(row=0, column=0, padx=(0, 3))
            ctk.CTkButton(actions, text="下", width=26, height=21, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda i=item_index: self._move_multi_input_item(i, 1)).grid(row=0, column=1, padx=(0, 3))
            ctk.CTkButton(actions, text="移除", width=40, height=21, fg_color=COLOR["card_danger"], text_color=COLOR["text_danger"], hover_color=COLOR["danger_border"], command=lambda i=item_index: self._remove_multi_input_item(i)).grid(row=0, column=2)

    def _get_ffmpeg_tools(self) -> tuple[str | None, str | None]:
        try:
            from confuse_image import imageio_ffmpeg
            ffmpeg = imageio_ffmpeg.get_ffmpeg_exe() if imageio_ffmpeg else None
            if not ffmpeg:
                return None, None
            ffprobe = str(Path(ffmpeg).with_name("ffprobe.exe"))
            if not Path(ffprobe).exists():
                ffprobe = ffmpeg.replace("ffmpeg", "ffprobe")
            return ffmpeg, ffprobe
        except Exception:
            return None, None

    def _probe_video_metadata(self, path: Path) -> dict[str, float | int]:
        ffmpeg, ffprobe = self._get_ffmpeg_tools()
        try:
            if ffprobe and Path(ffprobe).exists():
                result = subprocess.run(
                    [
                        ffprobe,
                        "-v",
                        "quiet",
                        "-select_streams",
                        "v:0",
                        "-show_entries",
                        "stream=width,height,duration:format=duration",
                        "-of",
                        "json",
                        str(path),
                    ],
                    capture_output=True,
                    text=True,
                    timeout=12,
                )
                payload = json.loads(result.stdout or "{}")
                stream = (payload.get("streams") or [{}])[0]
                duration = self._safe_float(str(stream.get("duration") or payload.get("format", {}).get("duration") or 0.0))
                if duration > 0 or stream.get("width") or stream.get("height"):
                    return {
                        "duration": duration,
                        "width": int(stream.get("width") or 0),
                        "height": int(stream.get("height") or 0),
                    }
            if not ffmpeg:
                return {"duration": 0.0, "width": 0, "height": 0}
            probe = subprocess.run(
                [ffmpeg, "-i", str(path)],
                capture_output=True,
                text=True,
                timeout=12,
            )
            stderr = probe.stderr or ""
            duration_match = re.search(r"Duration:\s*(\d+):(\d+):(\d+(?:\.\d+)?)", stderr)
            size_match = re.search(r"(\d{2,5})x(\d{2,5})", stderr)
            duration = 0.0
            width = 0
            height = 0
            if duration_match:
                hours = int(duration_match.group(1))
                minutes = int(duration_match.group(2))
                seconds = float(duration_match.group(3))
                duration = hours * 3600 + minutes * 60 + seconds
            if size_match:
                width = int(size_match.group(1))
                height = int(size_match.group(2))
            return {"duration": duration, "width": width, "height": height}
        except Exception:
            return {"duration": 0.0, "width": 0, "height": 0}

    def _probe_media_duration(self, path: Path) -> float:
        _, ffprobe = self._get_ffmpeg_tools()
        if not ffprobe or not Path(ffprobe).exists() or not path.exists():
            return 0.0
        try:
            result = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "quiet",
                    "-show_entries",
                    "format=duration",
                    "-of",
                    "default=noprint_wrappers=1:nokey=1",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return max(self._safe_float((result.stdout or "").strip(), 0.0), 0.0)
        except Exception:
            return 0.0

    def _probe_has_audio_stream(self, path: Path | None) -> bool | None:
        if not path or not path.exists():
            return None
        _, ffprobe = self._get_ffmpeg_tools()
        if not ffprobe or not Path(ffprobe).exists():
            return None
        try:
            result = subprocess.run(
                [
                    ffprobe,
                    "-v",
                    "error",
                    "-select_streams",
                    "a:0",
                    "-show_entries",
                    "stream=codec_type",
                    "-of",
                    "csv=p=0",
                    str(path),
                ],
                capture_output=True,
                text=True,
                timeout=10,
            )
            return "audio" in (result.stdout or "").lower()
        except Exception:
            return None

    def _audio_inspection_text(self, mode: str) -> str:
        video_path = self._get_primary_workbench_input_path()
        raw_video = self.input_var.get().strip()
        missing_video = Path(raw_video) if raw_video and not video_path else None
        has_audio = self._probe_has_audio_stream(video_path)
        video_duration = self._video_duration_seconds or (self._probe_media_duration(video_path) if video_path else 0.0)
        if missing_video:
            base = f"源视频：文件不存在\n路径：{missing_video.name}"
            if mode == "video_replace_audio":
                audio_path = Path(self.second_input_var.get().strip()) if self.second_input_var.get().strip() else None
                audio_text = f"替换音频：{audio_path.name}" if audio_path else "替换音频：未选择"
                return f"{base}\n{audio_text}\n下一步：重新选择视频。"
            return f"{base}\n下一步：重新选择视频。"
        if not video_path:
            return "音轨检查：请先导入视频。"
        if has_audio is True:
            audio_state = "源视频：检测到音轨"
        elif has_audio is False:
            audio_state = "源视频：未检测到音轨"
        else:
            audio_state = "源视频：音轨状态待检测"
        base = f"{audio_state}\n视频时长：{video_duration:.2f}s"
        if mode == "extract_audio":
            fmt = self._map_audio_format(self.audio_format_var.get())
            risk = f"将导出为 {fmt.upper()}。" if has_audio is True else "没有音轨时会失败或导出空内容。"
            return f"{base}\n任务：提取整段音频\n格式：{fmt.upper()}\n风险：{risk}"
        if mode == "video_mute":
            risk = "将移除音轨并保留画面。" if has_audio is True else "源视频无音轨时，结果可能与原视频接近。"
            return f"{base}\n任务：导出静音 MP4\n风险：{risk}"
        if mode == "video_replace_audio":
            audio_path = Path(self.second_input_var.get().strip()) if self.second_input_var.get().strip() else None
            if not audio_path:
                return f"{base}\n替换音频：未选择\n下一步：点击“选择音频”。"
            audio_duration = self._probe_media_duration(audio_path) if audio_path.exists() else 0.0
            if not audio_path.exists():
                relation = "替换音频不存在，请重新选择。"
            elif video_duration <= 0 or audio_duration <= 0:
                relation = "音画时长暂时无法完整比对。"
            elif audio_duration + 0.05 < video_duration:
                relation = f"音频短 {video_duration - audio_duration:.2f}s，结尾可能无声。"
            elif audio_duration > video_duration + 0.05:
                relation = f"音频长 {audio_duration - video_duration:.2f}s，超出部分会被截断。"
            else:
                relation = "音频与视频时长基本匹配。"
            return f"{base}\n替换音频：{audio_path.name}\n音频时长：{audio_duration:.2f}s\n{relation}"
        return base

    def _map_audio_format(self, zh: str) -> str:
        return {"MP3": "mp3", "WAV": "wav", "AAC": "aac", "OGG": "ogg", "FLAC": "flac"}.get(
            (zh or "MP3").upper(), "mp3"
        )

    def _sync_audio_inspector_panel(self, mode: str) -> None:
        if not hasattr(self, "audio_inspector_card"):
            return
        audio_modes = {"extract_audio", "video_mute", "video_replace_audio"}
        if mode not in audio_modes:
            self.audio_inspector_card.grid_remove()
            return
        self.audio_inspector_card.grid()
        self.audio_inspector_var.set(self._audio_inspection_text(mode))

        show_format = mode == "extract_audio"
        if show_format:
            self.audio_format_frame.grid()
            cur = self.audio_format_var.get()
            for _val, _btn in self.audio_format_buttons.items():
                if _val == cur:
                    _btn.configure(fg_color=COLOR["primary"], text_color="#FFFFFF", hover_color=COLOR["primary_hover"])
                else:
                    _btn.configure(fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"])
        else:
            self.audio_format_frame.grid_remove()

        # 选择音频按钮只在替换音轨模式出现
        if mode == "video_replace_audio":
            self.audio_select_button.grid()
        else:
            self.audio_select_button.grid_remove()

        # 试听按钮只在提取音频模式出现，且需有可试听的输出
        if show_format:
            self.audio_preview_button.grid()
            if self._last_extract_audio_path and os.path.exists(self._last_extract_audio_path):
                self.audio_preview_button.configure(state=tk.NORMAL)
            else:
                self.audio_preview_button.configure(state=tk.DISABLED)
        else:
            self.audio_preview_button.grid_remove()

    def _on_preview_extracted_audio(self) -> None:
        path = self._last_extract_audio_path
        if not path or not os.path.exists(path):
            return
        try:
            if sys.platform.startswith("win"):
                os.startfile(path)
            elif sys.platform == "darwin":
                subprocess.run(["open", path], check=False)
            else:
                subprocess.run(["xdg-open", path], check=False)
        except Exception:
            pass
        if hasattr(self, "audio_select_button"):
            if mode == "video_replace_audio":
                self.audio_select_button.grid()
            else:
                self.audio_select_button.grid_remove()

    def _make_image_sequence_contact_sheet(self) -> tuple[Image.Image | None, str]:
        paths = [Path(item) for item in self._multi_input_paths if Path(item).exists()]
        if not paths:
            return None, "选择多张图片后，会按文件队列顺序生成视频。"
        thumbs: list[tuple[int, Path, Image.Image]] = []
        for index, path in enumerate(paths[:8], start=1):
            try:
                image = Image.open(path).convert("RGB")
                image.thumbnail((132, 86))
                thumbs.append((index, path, image.copy()))
            except Exception:
                continue
        if not thumbs:
            return None, f"已选择 {len(paths)} 张，但当前素材不可预览。"
        cell_w, cell_h = 150, 116
        cols = min(4, len(thumbs))
        rows = (len(thumbs) + cols - 1) // cols
        canvas = Image.new("RGB", (cols * cell_w, rows * cell_h), (242, 246, 242))
        draw = ImageDraw.Draw(canvas)
        for pos, (index, path, thumb) in enumerate(thumbs):
            col = pos % cols
            row = pos // cols
            x0 = col * cell_w + 8
            y0 = row * cell_h + 8
            draw.rectangle((x0, y0, x0 + cell_w - 16, y0 + cell_h - 16), outline=(198, 214, 202), width=2)
            canvas.paste(thumb, (x0 + (cell_w - 16 - thumb.width) // 2, y0 + 18))
            draw.text((x0 + 6, y0 + 5), f"#{index}", fill=(20, 40, 32))
            draw.text((x0 + 6, y0 + cell_h - 30), path.name[:18], fill=(71, 84, 77))
        canvas.thumbnail((680, 360))
        fps = max(1, self._safe_int(self.video_fps_var.get(), 1))
        duration = len(paths) / fps
        more = f" · 仅预览前 {len(thumbs)} 张" if len(paths) > len(thumbs) else ""
        return canvas, f"{len(paths)} 张 · FPS {fps} · 预计 {duration:.2f}s{more}"

    def _extract_video_frame_image(self, path: Path, time_sec: float) -> Image.Image | None:
        ffmpeg, _ = self._get_ffmpeg_tools()
        if not ffmpeg or not Path(ffmpeg).exists():
            return None
        temp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".png", delete=False) as temp_file:
                temp_path = Path(temp_file.name)
            subprocess.run(
                [
                    ffmpeg,
                    "-y",
                    "-ss",
                    f"{max(time_sec, 0.0):.3f}",
                    "-i",
                    str(path),
                    "-frames:v",
                    "1",
                    "-vf",
                    "scale=960:-1:force_original_aspect_ratio=decrease",
                    str(temp_path),
                ],
                capture_output=True,
                text=True,
                timeout=20,
            )
            if temp_path.exists() and temp_path.stat().st_size > 0:
                image = Image.open(temp_path).convert("RGB")
                return image.copy()
        except Exception:
            return None
        finally:
            if temp_path and temp_path.exists():
                try:
                    temp_path.unlink()
                except OSError:
                    pass
        return None

    def _load_video_workbench_media(self, path: Path) -> None:
        self._video_media_path = path
        meta = self._probe_video_metadata(path)
        self._video_duration_seconds = max(float(meta.get("duration", 0.0)), 0.0)
        self._video_source_width = int(meta.get("width", 0) or 0)
        self._video_source_height = int(meta.get("height", 0) or 0)
        if self._video_duration_seconds > 0:
            start = min(self._safe_float(self.video_start_var.get(), 0.0), max(self._video_duration_seconds - 0.1, 0.0))
            self.video_start_var.set(f"{start:.2f}".rstrip("0").rstrip("."))
            if self._safe_float(self.video_duration_var.get(), 0.0) <= 0:
                remain = max(self._video_duration_seconds - start, 0.1)
                self.video_duration_var.set(f"{min(remain, 3.0):.2f}".rstrip("0").rstrip("."))
            self._jump_video_to_time(start, render=True)
            self._rebuild_video_strip()
        else:
            self._clear_strip_frame(self.video_strip_frame, "_video_strip_images")
            self._set_workbench_preview_box(self.video_preview_box, "_video_workbench_preview_image", MODE_META[self.mode_var.get()]["label"], path.name)

    def _get_gif_frame_image(self, path: Path, frame_index: int) -> Image.Image | None:
        try:
            image = Image.open(path)
            frame_index = max(0, min(frame_index, getattr(image, "n_frames", 1) - 1))
            image.seek(frame_index)
            frame = image.convert("RGBA")
            bg = Image.new("RGBA", frame.size, (245, 248, 245, 255))
            merged = Image.alpha_composite(bg, frame)
            return merged.convert("RGB")
        except Exception:
            return None

    def _load_gif_workbench_media(self, path: Path) -> None:
        self._gif_media_path = path
        self._gif_frame_offsets_ms = []
        self._gif_frame_durations_ms = []
        total_ms = 0
        total_frames = 0
        try:
            image = Image.open(path)
            total_frames = getattr(image, "n_frames", 1)
            for index in range(total_frames):
                image.seek(index)
                self._gif_frame_offsets_ms.append(total_ms)
                frame_ms = int(image.info.get("duration", 100) or 100)
                self._gif_frame_durations_ms.append(frame_ms)
                total_ms += frame_ms
        except Exception:
            total_frames = 0
            total_ms = 0
            self._gif_frame_durations_ms = []
        self._gif_total_frames = total_frames
        self._gif_total_duration_seconds = total_ms / 1000.0
        self._gif_current_frame_index = 0
        self._jump_gif_to_frame(0, render=True)
        self._rebuild_gif_strip()

    def _rebuild_video_strip(self) -> None:
        self._clear_strip_frame(self.video_strip_frame, "_video_strip_images")
        if not self._video_media_path or self._video_duration_seconds <= 0:
            return
        images: list[ctk.CTkImage] = []
        for index in range(5):
            ratio = index / 4
            time_sec = self._video_duration_seconds * ratio
            image = self._extract_video_frame_image(self._video_media_path, time_sec)
            if image is not None:
                thumb = image.copy()
                thumb.thumbnail((110, 62))
                ctk_image = ctk.CTkImage(light_image=thumb.copy(), dark_image=thumb.copy(), size=thumb.size)
                images.append(ctk_image)
                button = ctk.CTkButton(
                    self.video_strip_frame,
                    text=self._format_media_time(time_sec),
                    image=ctk_image,
                    compound="top",
                    height=86,
                    fg_color=COLOR["card_alt"],
                    text_color=COLOR["text"],
                    hover_color=COLOR["btn_secondary_hover"],
                    command=lambda t=time_sec: self._jump_video_to_time(t, render=True),
                )
            else:
                button = ctk.CTkButton(
                    self.video_strip_frame,
                    text=self._format_media_time(time_sec),
                    height=86,
                    fg_color=COLOR["card_alt"],
                    text_color=COLOR["text"],
                    hover_color=COLOR["btn_secondary_hover"],
                    command=lambda t=time_sec: self._jump_video_to_time(t, render=True),
                )
            button.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 3, 0 if index == 4 else 3))
        self._video_strip_images = images

    def _rebuild_gif_strip(self) -> None:
        self._clear_strip_frame(self.gif_strip_frame, "_gif_strip_images")
        if not self._gif_media_path or self._gif_total_frames <= 0:
            return
        sample_count = min(6, self._gif_total_frames)
        images: list[ctk.CTkImage] = []
        highlight_start = self._safe_float(self.video_start_var.get(), 0.0)
        highlight_end = highlight_start + self._safe_float(self.video_duration_var.get(), 0.0)
        highlight_enabled = self.mode_var.get() == "gif_trim" and self._gif_total_duration_seconds > 0
        for index in range(sample_count):
            frame_index = round((self._gif_total_frames - 1) * (index / max(sample_count - 1, 1)))
            image = self._get_gif_frame_image(self._gif_media_path, frame_index)
            frame_time = self._gif_frame_offsets_ms[frame_index] / 1000.0 if frame_index < len(self._gif_frame_offsets_ms) else 0.0
            in_range = highlight_enabled and highlight_start <= frame_time <= highlight_end + 0.0001
            fg_color = COLOR["card_highlight"] if in_range else COLOR["card_alt"]
            if image is not None:
                thumb = image.copy()
                thumb.thumbnail((96, 62))
                ctk_image = ctk.CTkImage(light_image=thumb.copy(), dark_image=thumb.copy(), size=thumb.size)
                images.append(ctk_image)
                button = ctk.CTkButton(
                    self.gif_strip_frame,
                    text=f"#{frame_index + 1}\n{frame_time:.1f}s",
                    image=ctk_image,
                    compound="top",
                    height=86,
                    fg_color=fg_color,
                    text_color=COLOR["text"],
                    hover_color=COLOR["btn_secondary_hover"],
                    command=lambda f=frame_index: self._jump_gif_to_frame(f, render=True),
                )
            else:
                button = ctk.CTkButton(
                    self.gif_strip_frame,
                    text=f"#{frame_index + 1}",
                    height=86,
                    fg_color=fg_color,
                    text_color=COLOR["text"],
                    hover_color=COLOR["btn_secondary_hover"],
                    command=lambda f=frame_index: self._jump_gif_to_frame(f, render=True),
                )
            button.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else 3, 0 if index == sample_count - 1 else 3))
        self._gif_strip_images = images

    def _jump_video_to_time(self, seconds: float, render: bool = False) -> None:
        if self._video_duration_seconds <= 0:
            return
        current = min(max(seconds, 0.0), self._video_duration_seconds)
        self._video_current_seconds = current
        self.video_playhead_var.set(f"{self._format_media_time(current)} / {self._format_media_time(self._video_duration_seconds)}")
        self.video_exact_time_var.set(f"当前定位：{current:.2f}s")
        self.video_timeline_scale_var.set(f"总时长 {self._video_duration_seconds:.2f}s")
        self._video_slider_syncing = True
        self.video_seek_slider.set((current / self._video_duration_seconds) * 100.0)
        self._video_slider_syncing = False
        if render and self._video_media_path:
            image = self._extract_video_frame_image(self._video_media_path, current)
            subtitle = f"{self._video_media_path.name} · 当前定位 {current:.2f}s"
            self._set_workbench_preview_box(self.video_preview_box, "_video_workbench_preview_image", MODE_META[self.mode_var.get()]["label"], subtitle, image)

    def _jump_gif_to_frame(self, frame_index: int, render: bool = False) -> None:
        if self._gif_total_frames <= 0:
            return
        current_index = max(0, min(frame_index, self._gif_total_frames - 1))
        self._gif_current_frame_index = current_index
        current_sec = self._gif_frame_offsets_ms[current_index] / 1000.0 if current_index < len(self._gif_frame_offsets_ms) else 0.0
        self.gif_playhead_var.set(f"第 {current_index + 1} 帧 / 共 {self._gif_total_frames} 帧")
        self.gif_exact_time_var.set(f"当前帧：#{current_index + 1} · {int(round(current_sec * 1000))}ms")
        self.gif_timeline_scale_var.set(f"总时长 {self._gif_total_duration_seconds:.2f}s")
        self._gif_slider_syncing = True
        if self._gif_total_frames > 1:
            self.gif_seek_slider.set((current_index / (self._gif_total_frames - 1)) * 100.0)
        else:
            self.gif_seek_slider.set(0)
        self._gif_slider_syncing = False
        if render and self._gif_media_path:
            image = self._get_gif_frame_image(self._gif_media_path, current_index)
            subtitle = f"{self._gif_media_path.name} · 第 {current_index + 1} 帧 · {current_sec:.2f}s"
            self._set_workbench_preview_box(self.gif_preview_box, "_gif_workbench_preview_image", MODE_META[self.mode_var.get()]["label"], subtitle, image)

    def _sync_video_preview_from_entries(self) -> None:
        if self.mode_var.get() not in VIDEO_WORKBENCH_MODES or not self._video_media_path:
            return
        self._jump_video_to_time(self._safe_float(self.video_start_var.get(), 0.0), render=True)
        self._refresh_special_workbench_state()

    def _sync_gif_preview_from_entries(self) -> None:
        if self.mode_var.get() not in GIF_WORKBENCH_MODES or not self._gif_media_path:
            return
        frame_index = self._gif_current_frame_index
        start_sec = self._safe_float(self.video_start_var.get(), 0.0)
        for index, offset_ms in enumerate(self._gif_frame_offsets_ms):
            if offset_ms / 1000.0 >= start_sec:
                frame_index = index
                break
        self._jump_gif_to_frame(frame_index, render=True)
        self._refresh_special_workbench_state()

    def _nudge_video_time(self, delta_seconds: float) -> None:
        if self._video_duration_seconds <= 0:
            return
        self._jump_video_to_time(self._video_current_seconds + delta_seconds, render=True)
        self.status_var.set(f"已微调到 {self._video_current_seconds:.2f}s")
        self._refresh_special_workbench_state()

    def _nudge_gif_frame(self, delta_frames: int) -> None:
        if self._gif_total_frames <= 0:
            return
        self._jump_gif_to_frame(self._gif_current_frame_index + delta_frames, render=True)
        self.status_var.set(f"已切到第 {self._gif_current_frame_index + 1} 帧")
        self._refresh_special_workbench_state()

    def _apply_video_preset(self, preset: str) -> None:
        mode = self.mode_var.get()
        if mode == "video_thumbnail" or preset == "thumbnail":
            self.video_width_var.set("1280")
            self.video_fps_var.set("1")
            self.video_mode_hint_var.set("截图模式：先拖到准确秒数，再直接导出当前画面。")
            self.status_var.set("已切到高清截图预设")
            return
        if preset == "smooth":
            self.video_fps_var.set("15")
            self.video_width_var.set("560")
            if mode == "video_to_gif":
                self.video_duration_var.set("3")
            self.video_mode_hint_var.set("平滑 GIF：更高帧率，更适合动作连续的片段。")
            self.status_var.set("已应用平滑 GIF 预设")
        elif preset == "standard":
            self.video_fps_var.set("10")
            self.video_width_var.set("480")
            if mode == "video_to_gif":
                self.video_duration_var.set("3")
            self.video_mode_hint_var.set("标准导出：兼顾体积和流畅度，适合大多数视频片段。")
            self.status_var.set("已应用标准预设")
        elif preset == "light":
            self.video_fps_var.set("8")
            self.video_width_var.set("360")
            if mode == "video_to_gif":
                self.video_duration_var.set("2.5")
            self.video_mode_hint_var.set("轻量 GIF：体积更小，适合发聊天或评论区。")
            self.status_var.set("已应用轻量 GIF 预设")
        else:
            self.video_width_var.set("720")
            self.video_fps_var.set("24")
            self.video_mode_hint_var.set("当前工作台已切到更清晰的导出参数。")
            self.status_var.set("已应用清晰导出预设")
        self._refresh_special_workbench_state()

    def _apply_gif_preset(self, preset: str) -> None:
        mode = self.mode_var.get()
        if mode == "gif_extract_frame":
            self.gif_mode_hint_var.set("抽帧模式：拖到目标帧，再点击“提取当前帧”。")
            self.status_var.set("当前是抽帧模式，直接选帧即可")
            return
        if preset == "slow":
            self.gif_duration_var.set("180")
            self.gif_loop_var.set("0")
            self.gif_mode_hint_var.set("慢速预设：每帧停留更久，适合看细节或字幕。")
            self.status_var.set("已应用慢速预设")
        elif preset == "normal":
            self.gif_duration_var.set("120")
            self.gif_loop_var.set("0")
            self.gif_mode_hint_var.set("标准预设：适合大多数 GIF 调速、裁剪和压缩场景。")
            self.status_var.set("已应用标准预设")
        else:
            self.gif_duration_var.set("70")
            self.gif_loop_var.set("0")
            self.gif_mode_hint_var.set("快速预设：更适合节奏快的动作或强调重复感。")
            self.status_var.set("已应用快速预设")
        self._refresh_special_workbench_state()

    def _apply_video_current_as_start(self) -> None:
        if self._video_duration_seconds <= 0:
            return
        self.video_start_var.set(f"{self._video_current_seconds:.2f}".rstrip("0").rstrip("."))
        remain = max(self._video_duration_seconds - self._video_current_seconds, 0.1)
        current_duration = self._safe_float(self.video_duration_var.get(), 3.0)
        self.video_duration_var.set(f"{min(current_duration, remain):.2f}".rstrip("0").rstrip("."))
        self.status_var.set("已用当前画面更新视频起点")
        self._refresh_special_workbench_state()

    def _apply_video_current_as_end(self) -> None:
        start = self._safe_float(self.video_start_var.get(), 0.0)
        if self._video_current_seconds <= start:
            self.status_var.set("终点需要在起点之后")
            return
        self.video_duration_var.set(f"{(self._video_current_seconds - start):.2f}".rstrip("0").rstrip("."))
        self.status_var.set("已用当前画面更新视频终点")
        self._refresh_special_workbench_state()

    def _apply_video_full_range(self) -> None:
        if self._video_duration_seconds <= 0:
            return
        self.video_start_var.set("0")
        self.video_duration_var.set(f"{self._video_duration_seconds:.2f}".rstrip("0").rstrip("."))
        self._jump_video_to_time(0.0, render=True)
        self.status_var.set("已切回整段视频")
        self._refresh_special_workbench_state()

    def _apply_video_middle_clip(self) -> None:
        if self._video_duration_seconds <= 0:
            return
        clip_duration = min(5.0, self._video_duration_seconds)
        start = max((self._video_duration_seconds - clip_duration) / 2.0, 0.0)
        self.video_start_var.set(f"{start:.2f}".rstrip("0").rstrip("."))
        self.video_duration_var.set(f"{clip_duration:.2f}".rstrip("0").rstrip("."))
        self._jump_video_to_time(start, render=True)
        self.status_var.set("已切到中间片段")
        self._refresh_special_workbench_state()

    def _format_precise_time(self, seconds: float) -> str:
        return f"{max(seconds, 0.0):.2f}s"

    def _rebuild_video_thumbnail_points(self) -> None:
        if not hasattr(self, "video_points_frame"):
            return
        for child in self.video_points_frame.winfo_children():
            child.destroy()
        points = sorted(self._video_thumbnail_points)
        if not points:
            self.video_points_var.set("截图点位：暂无")
            return
        self.video_points_var.set("截图点位：" + " / ".join(self._format_precise_time(point) for point in points[:8]))
        for index, point in enumerate(points[:4]):
            btn = ctk.CTkButton(
                self.video_points_frame,
                text=self._format_precise_time(point),
                height=28,
                fg_color=COLOR["card"],
                text_color=COLOR["text"],
                hover_color=COLOR["btn_secondary_hover"],
                command=lambda p=point: self._jump_video_to_time(p, render=True),
            )
            btn.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else SP["xs"], 0))

    def _add_video_thumbnail_point(self) -> None:
        if self._video_duration_seconds <= 0:
            return
        point = round(self._video_current_seconds, 2)
        if point not in self._video_thumbnail_points:
            self._video_thumbnail_points.append(point)
            self._video_thumbnail_points.sort()
        self.status_var.set(f"已加入截图点 {point:.2f}s")
        self._rebuild_video_thumbnail_points()
        self._refresh_special_workbench_state()

    def _apply_last_video_thumbnail_point(self) -> None:
        if not self._video_thumbnail_points:
            self.status_var.set("当前还没有截图点位")
            return
        self._jump_video_to_time(self._video_thumbnail_points[-1], render=True)
        self.video_start_var.set(f"{self._video_thumbnail_points[-1]:.2f}".rstrip("0").rstrip("."))
        self.status_var.set("已跳到最近截图点")
        self._refresh_special_workbench_state()

    def _clear_video_thumbnail_points(self) -> None:
        self._video_thumbnail_points = []
        self.status_var.set("截图点位已清空")
        self._rebuild_video_thumbnail_points()
        self._refresh_special_workbench_state()

    def _apply_video_thumbnail_triplet(self) -> None:
        if self._video_duration_seconds <= 0:
            self.status_var.set("导入视频后才能生成三点封面")
            return
        points = [
            round(self._video_duration_seconds * 0.25, 2),
            round(self._video_duration_seconds * 0.50, 2),
            round(self._video_duration_seconds * 0.75, 2),
        ]
        self._video_thumbnail_points = sorted(set(points))
        self.status_var.set("已生成 25% / 50% / 75% 三个截图点")
        self._rebuild_video_thumbnail_points()
        self._refresh_special_workbench_state()

    def _build_video_thumbnail_targets(self, base_output_path: str, points: list[float]) -> list[str]:
        if not points:
            return [base_output_path]
        base = Path(base_output_path)
        target_dir = base.parent / f"{base.stem}_截图点位"
        target_dir.mkdir(parents=True, exist_ok=True)
        targets: list[str] = []
        for index, point in enumerate(points, start=1):
            safe_point = f"{point:.2f}".replace(".", "_")
            targets.append(str(target_dir / f"{base.stem}_{index:02d}_{safe_point}s.png"))
        return targets

    def _build_gif_frame_targets(self, base_output_path: str, points: list[int]) -> list[str]:
        if not points:
            return [base_output_path]
        base = Path(base_output_path)
        target_dir = base.parent / f"{base.stem}_GIF抽帧点位"
        target_dir.mkdir(parents=True, exist_ok=True)
        return [str(target_dir / f"{base.stem}_{index:02d}_frame{point:03d}.png") for index, point in enumerate(points, start=1)]

    def _sync_gif_extract_points_text(self) -> None:
        if not self._gif_extract_frame_points:
            current = self._gif_current_frame_index + 1 if self._gif_total_frames else 1
            self.gif_selection_var.set(f"抽帧点位：暂无；当前帧 #{current}")
            return
        points = sorted(set(self._gif_extract_frame_points))
        preview = ", ".join(f"#{point}" for point in points[:12])
        if len(points) > 12:
            preview += f" ... 共 {len(points)} 个"
        self.gif_selection_var.set(f"抽帧点位：{preview}")

    def _add_gif_extract_frame_point(self) -> None:
        if self._gif_total_frames <= 0:
            self.status_var.set("导入 GIF 后才能加入抽帧点")
            return
        point = self._gif_current_frame_index + 1
        if point not in self._gif_extract_frame_points:
            self._gif_extract_frame_points.append(point)
            self._gif_extract_frame_points.sort()
        self.gif_duration_var.set(str(point))
        self.status_var.set(f"已加入抽帧点 #{point}")
        self._sync_gif_extract_points_text()
        self._refresh_special_workbench_state()

    def _apply_gif_extract_triplet(self) -> None:
        if self._gif_total_frames <= 0:
            self.status_var.set("导入 GIF 后才能生成三帧点位")
            return
        points = {
            max(1, round(self._gif_total_frames * 0.25)),
            max(1, round(self._gif_total_frames * 0.50)),
            max(1, round(self._gif_total_frames * 0.75)),
        }
        self._gif_extract_frame_points = sorted(min(self._gif_total_frames, point) for point in points)
        self.gif_duration_var.set(str(self._gif_extract_frame_points[0]))
        self.status_var.set("已生成 25% / 50% / 75% 三个抽帧点")
        self._sync_gif_extract_points_text()
        self._refresh_special_workbench_state()

    def _clear_gif_extract_frame_points(self) -> None:
        self._gif_extract_frame_points = []
        self.status_var.set("GIF 抽帧点位已清空")
        self._sync_gif_extract_points_text()
        self._refresh_special_workbench_state()

    def _apply_gif_current_frame_pick(self) -> None:
        if self._gif_total_frames <= 0:
            return
        self.gif_duration_var.set(str(self._gif_current_frame_index + 1))
        self.status_var.set("已把当前帧写入帧序号")
        self._refresh_special_workbench_state()

    def _apply_gif_current_as_start(self) -> None:
        if self._gif_total_frames <= 0:
            return
        start_sec = self._gif_frame_offsets_ms[self._gif_current_frame_index] / 1000.0 if self._gif_current_frame_index < len(self._gif_frame_offsets_ms) else 0.0
        self.video_start_var.set(f"{start_sec:.2f}".rstrip("0").rstrip("."))
        remain = max(self._gif_total_duration_seconds - start_sec, 0.1)
        current_duration = self._safe_float(self.video_duration_var.get(), remain)
        self.video_duration_var.set(f"{min(current_duration, remain):.2f}".rstrip("0").rstrip("."))
        self.status_var.set("已用当前帧更新 GIF 起点")
        self._refresh_special_workbench_state()

    def _apply_gif_current_as_end(self) -> None:
        if self._gif_total_frames <= 0:
            return
        start = self._safe_float(self.video_start_var.get(), 0.0)
        current_sec = self._gif_frame_offsets_ms[self._gif_current_frame_index] / 1000.0 if self._gif_current_frame_index < len(self._gif_frame_offsets_ms) else 0.0
        if current_sec <= start:
            self.status_var.set("终点需要在起点之后")
            return
        self.video_duration_var.set(f"{(current_sec - start):.2f}".rstrip("0").rstrip("."))
        self.status_var.set("已用当前帧更新 GIF 终点")
        self._refresh_special_workbench_state()

    def _apply_gif_full_range(self) -> None:
        if self._gif_total_duration_seconds <= 0:
            return
        self.video_start_var.set("0")
        self.video_duration_var.set(f"{self._gif_total_duration_seconds:.2f}".rstrip("0").rstrip("."))
        self._jump_gif_to_frame(0, render=True)
        self.status_var.set("已切回整段 GIF")
        self._refresh_special_workbench_state()

    def _apply_gif_half_clip(self, direction: str) -> None:
        if self._gif_total_duration_seconds <= 0:
            return
        half = max(self._gif_total_duration_seconds / 2.0, 0.1)
        start = 0.0 if direction == "front" else half
        duration = half if direction == "front" else max(self._gif_total_duration_seconds - start, 0.1)
        self.video_start_var.set(f"{start:.2f}".rstrip("0").rstrip("."))
        self.video_duration_var.set(f"{duration:.2f}".rstrip("0").rstrip("."))
        self._sync_gif_preview_from_entries()
        self.status_var.set("已套用半段裁剪")
        self._refresh_special_workbench_state()

    def _refresh_special_workbench_state(self) -> None:
        mode = self.mode_var.get()
        input_path = self._get_primary_workbench_input_path()
        self._sync_queue_control_visibility()
        if mode in VIDEO_WORKBENCH_MODES:
            self.video_fps_label.configure(text="每图停留(秒)" if mode == "images_to_video" else "FPS")
            self._sync_video_trim_controls()
            if mode == "images_to_video":
                self._video_media_path = None
                self._video_duration_seconds = 0.0
                self._video_current_seconds = 0.0
                self._video_source_width = 0
                self._video_source_height = 0
                self._clear_strip_frame(self.video_strip_frame, "_video_strip_images")
                sequence_image, sequence_note = self._make_image_sequence_contact_sheet()
                self._set_workbench_preview_box(self.video_preview_box, "_video_workbench_preview_image", "图片序列预览", sequence_note, sequence_image)
            elif input_path and input_path != self._video_media_path:
                self._load_video_workbench_media(input_path)
            elif not input_path:
                self._video_media_path = None
                self._video_duration_seconds = 0.0
                self._video_current_seconds = 0.0
                self._video_source_width = 0
                self._video_source_height = 0
                self._video_thumbnail_points = []
                self._clear_strip_frame(self.video_strip_frame, "_video_strip_images")
            fps_text = self.video_fps_var.get().strip() or "-"
            width_text = self.video_width_var.get().strip() or "-"
            duration_text = self.video_duration_var.get().strip() or "0"
            start_text = self.video_start_var.get().strip() or "0"
            if mode == "video_to_gif":
                self.video_mode_hint_var.set("视频转 GIF：先卡时间段，再决定帧率和宽度，避免导出太大。")
                self.video_preset_a.configure(text="平滑 GIF", command=lambda: self._apply_video_preset("smooth"))
                self.video_preset_b.configure(text="标准 GIF", command=lambda: self._apply_video_preset("standard"))
                self.video_preset_c.configure(text="轻量 GIF", command=lambda: self._apply_video_preset("light"))
            elif mode == "trim_video":
                self.video_mode_hint_var.set("视频裁剪：重点先把起点和终点卡准，再决定是否压缩宽度。")
                self.video_preset_a.configure(text="前3秒", command=lambda: (self.video_start_var.set("0"), self.video_duration_var.set("3"), self._sync_video_preview_from_entries()))
                self.video_preset_b.configure(text="中间5秒", command=lambda: self._apply_video_middle_clip())
                self.video_preset_c.configure(text="整段保留", command=self._apply_video_full_range)
            elif mode == "video_thumbnail":
                self.video_mode_hint_var.set("视频截图：先定位关键画面，再管理点位列表；多点截图会按点位批量命名。")
                self.video_preset_a.configure(text="加入当前点", command=self._add_video_thumbnail_point)
                self.video_preset_b.configure(text="三点封面", command=self._apply_video_thumbnail_triplet)
                self.video_preset_c.configure(text="清空点位", command=self._clear_video_thumbnail_points)
            elif mode == "video_to_images":
                self.video_mode_hint_var.set("视频拆帧：重点是抽帧频率、区间和预计输出数量，避免一次导出过多图片。")
                self.video_preset_a.configure(text="每秒1帧", command=lambda: (self.video_fps_var.set("1"), self._sync_video_preview_from_entries()))
                self.video_preset_b.configure(text="每秒5帧", command=lambda: (self.video_fps_var.set("5"), self._sync_video_preview_from_entries()))
                self.video_preset_c.configure(text="全段拆帧", command=self._apply_video_full_range)
            elif mode == "images_to_video":
                self.video_mode_hint_var.set("图片转视频：按队列顺序生成镜头，核心是图片顺序、每张停留时间和输出宽度。")
                self.video_preset_a.configure(text="每张1秒", command=lambda: (self.video_fps_var.set("1"), self._refresh_special_workbench_state()))
                self.video_preset_b.configure(text="每张0.5秒", command=lambda: (self.video_fps_var.set("0.5"), self._refresh_special_workbench_state()))
                self.video_preset_c.configure(text="快速0.2秒", command=lambda: (self.video_fps_var.set("0.2"), self._refresh_special_workbench_state()))
            elif mode == "video_replace_audio":
                self.video_mode_hint_var.set("替换音轨：视频画面保留，音频轨整体替换；重点检查音频时长是否覆盖视频。")
                self.video_preset_a.configure(text="保留画质", command=lambda: (self.video_fps_var.set("24"), self.video_width_var.set("0"), self._sync_video_preview_from_entries()))
                self.video_preset_b.configure(text="标准720P", command=lambda: (self.video_fps_var.set("24"), self.video_width_var.set("720"), self._sync_video_preview_from_entries()))
                self.video_preset_c.configure(text="检查音轨", command=self._refresh_special_workbench_state)
            elif mode == "video_resize":
                self.video_mode_hint_var.set("视频改分辨率：锁定比例可只填宽度自动算高度；比例不符时用填充黑边或居中裁切处理。")
                self.video_preset_a.configure(text="720P方适", command=lambda: self._apply_video_resize_preset(1280, 720))
                self.video_preset_b.configure(text="1080P", command=lambda: self._apply_video_resize_preset(1920, 1080))
                self.video_preset_c.configure(text="抖音竖屏", command=lambda: self._apply_video_resize_preset(1080, 1920))
            elif mode == "video_concat":
                self.video_mode_hint_var.set("视频拼接：按顺序合并多段视频；下方列出每段时长/分辨率/编码/帧率，并自动检查拼接兼容性（不一致会自动统一重编码）。")
                self.video_preset_a.configure(text="竖屏720P", command=lambda: (self.video_width_var.set("720"), self._refresh_special_workbench_state()))
                self.video_preset_b.configure(text="横屏1080P", command=lambda: (self.video_width_var.set("1920"), self._refresh_special_workbench_state()))
                self.video_preset_c.configure(text="标准720P", command=lambda: (self.video_width_var.set("1280"), self._refresh_special_workbench_state()))
            elif mode == "video_compress":
                self.video_mode_hint_var.set("视频压缩：核心是分辨率、帧率和体积取舍；宽度越小、FPS 越低，体积越小但细节越少。")
                self.video_preset_a.configure(text="保清晰", command=lambda: (self.video_fps_var.set("30"), self.video_width_var.set("1080"), self._sync_video_preview_from_entries()))
                self.video_preset_b.configure(text="均衡720P", command=lambda: (self.video_fps_var.set("24"), self.video_width_var.set("720"), self._sync_video_preview_from_entries()))
                self.video_preset_c.configure(text="小体积", command=lambda: (self.video_fps_var.set("15"), self.video_width_var.set("480"), self._sync_video_preview_from_entries()))
            elif mode == "video_mute":
                self.video_mode_hint_var.set("视频静音：只移除音轨并保留画面，适合去掉背景声或隐私声音。")
                self.video_preset_a.configure(text="保留画质", command=lambda: (self.video_fps_var.set("24"), self.video_width_var.set("0"), self._sync_video_preview_from_entries()))
                self.video_preset_b.configure(text="720P导出", command=lambda: (self.video_fps_var.set("24"), self.video_width_var.set("720"), self._sync_video_preview_from_entries()))
                self.video_preset_c.configure(text="检查音轨", command=self._refresh_special_workbench_state)
            elif mode == "extract_audio":
                self.video_mode_hint_var.set("提取音频：选择导出格式（MP3/WAV/AAC/OGG/FLAC），确认源视频含音轨后即可提取；提取完成可点“试听”。")
                self.video_preset_a.configure(text="MP3 标准", command=lambda: (self.audio_format_var.set("MP3"), self._sync_audio_inspector_panel("extract_audio")))
                self.video_preset_b.configure(text="WAV 无损", command=lambda: (self.audio_format_var.set("WAV"), self._sync_audio_inspector_panel("extract_audio")))
                self.video_preset_c.configure(text="检查音轨", command=self._refresh_special_workbench_state)
            elif mode == "gif_to_video":
                self.video_mode_hint_var.set("GIF 转视频：输出 MP4 更适合平台上传；透明 GIF 会被编码成普通视频背景。")
                self.video_preset_a.configure(text="保流畅", command=lambda: (self.video_fps_var.set("24"), self.video_width_var.set("720"), self._sync_video_preview_from_entries()))
                self.video_preset_b.configure(text="标准MP4", command=lambda: (self.video_fps_var.set("15"), self.video_width_var.set("720"), self._sync_video_preview_from_entries()))
                self.video_preset_c.configure(text="轻量MP4", command=lambda: (self.video_fps_var.set("12"), self.video_width_var.set("480"), self._sync_video_preview_from_entries()))
            elif mode == "video_rotate":
                self.video_mode_hint_var.set("视频旋转：执行前确认方向和画布尺寸变化；90/270 会交换宽高。")
                self.video_preset_a.configure(text="右转90°", command=lambda: (self.batch_action_var.set("90"), self._refresh_special_workbench_state()))
                self.video_preset_b.configure(text="转180°", command=lambda: (self.batch_action_var.set("180"), self._refresh_special_workbench_state()))
                self.video_preset_c.configure(text="左转270°", command=lambda: (self.batch_action_var.set("270"), self._refresh_special_workbench_state()))
            elif mode == "video_mirror":
                self.video_mode_hint_var.set("视频镜像：重点确认方向，水平镜像会让字幕、路牌、界面文字左右反向。")
                self.video_preset_a.configure(text="水平镜像", command=lambda: (self.batch_action_var.set("horizontal"), self._refresh_special_workbench_state()))
                self.video_preset_b.configure(text="垂直镜像", command=lambda: (self.batch_action_var.set("vertical"), self._refresh_special_workbench_state()))
                self.video_preset_c.configure(text="双向镜像", command=lambda: (self.batch_action_var.set("both"), self._refresh_special_workbench_state()))
            else:
                self.video_mode_hint_var.set("当前模式已支持精确秒级定位，可直接按时间点和区间操作。")
                self.video_preset_a.configure(text="平滑导出", command=lambda: self._apply_video_preset("smooth"))
                self.video_preset_b.configure(text="标准导出", command=lambda: self._apply_video_preset("standard"))
                self.video_preset_c.configure(text="清晰导出", command=lambda: self._apply_video_preset("thumbnail"))
            input_label = "未选择图片序列" if mode == "images_to_video" else "未选择视频"
            if mode == "images_to_video" and self._multi_input_paths:
                input_label = f"{len(self._multi_input_paths)} 张图片"
            elif input_path:
                input_label = input_path.name
            self.video_summary_var.set(
                f"当前模式：{MODE_META[mode]['label']}\n输入：{input_label}\n导出：FPS {fps_text} / 宽度 {width_text} / 预估 {self.output_estimate_var.get()}"
                + (f"\n{self._queue_summary_text()}" if mode in ("images_to_video", "video_concat") and self._multi_input_paths else "")
            )
            if mode == "images_to_video":
                image_count = len(self._multi_input_paths)
                fps = max(1, self._safe_int(self.video_fps_var.get(), 1))
                estimated = image_count / fps if image_count else 0.0
                self.video_playhead_var.set(f"预计成片：{estimated:.2f}s")
                self.video_range_var.set(f"图片序列：{image_count} 张 · 每张约 {1 / fps:.2f}s · 宽度 {width_text}")
            else:
                self.video_playhead_var.set(f"{self._format_media_time(self._video_current_seconds if input_path else self._safe_float(start_text, 0.0))} / {self._format_media_time(self._video_duration_seconds)}")
                self.video_range_var.set(f"截取区间：起点 {start_text}s，时长 {duration_text}s，原视频 {self._video_duration_seconds:.2f}s")
            self.video_output_plan_var.set(self._video_output_plan_text(mode))
            self.video_workbench_run_button.configure(text=MODE_META[mode].get("action_text", "开始处理"))
            if mode == "video_thumbnail":
                self.video_points_card.grid()
                self._rebuild_video_thumbnail_points()
            else:
                self.video_points_card.grid_remove()
            if mode == "video_resize":
                self.video_resize_controls_frame.grid()
                self.video_concat_controls_frame.grid_remove()
                self._update_video_resize_readout()
            elif mode == "video_concat":
                self.video_concat_controls_frame.grid()
                self.video_resize_controls_frame.grid_remove()
                self._refresh_video_concat_probe()
            else:
                self.video_resize_controls_frame.grid_remove()
                self.video_concat_controls_frame.grid_remove()
            self._sync_audio_inspector_panel(mode)
            if not input_path and mode != "images_to_video":
                self.video_exact_time_var.set("当前定位：0.00s")
                self.video_timeline_scale_var.set("总时长 0.00s")
                self._rebuild_video_thumbnail_points()
                self._set_workbench_preview_box(self.video_preview_box, "_video_workbench_preview_image", MODE_META[mode]["label"], "导入视频后，可直接点缩略图或拖动时间轴选画面")
        elif mode in GIF_WORKBENCH_MODES:
            if input_path and input_path != self._gif_media_path:
                self._load_gif_workbench_media(input_path)
            elif not input_path:
                self._gif_media_path = None
                self._gif_total_frames = 0
                self._gif_total_duration_seconds = 0.0
                self._gif_current_frame_index = 0
                self._gif_frame_offsets_ms = []
                self._gif_frame_durations_ms = []
                self._clear_strip_frame(self.gif_strip_frame, "_gif_strip_images")
            if mode == "gif_speed":
                speed_factor = self._safe_float(self.gif_speed_factor_var.get(), 1.0)
                duration_text = f"倍率 {speed_factor:.2f}×"
            else:
                duration_text = self.gif_duration_var.get().strip() or "-"
            loop_text = self.gif_loop_var.get().strip() or "-"
            if mode == "gif_extract_frame":
                self.gif_mode_hint_var.set("抽帧模式：可单帧导出，也可把多个帧加入点位列表后批量导出。")
                self.gif_preset_a.configure(text="加入当前帧", command=self._add_gif_extract_frame_point)
                self.gif_preset_b.configure(text="三帧点位", command=self._apply_gif_extract_triplet)
                self.gif_preset_c.configure(text="清空点位", command=self._clear_gif_extract_frame_points)
            elif mode == "gif_trim":
                self.gif_mode_hint_var.set("GIF 裁剪：拖动时间轴双手柄精确选段，刻度是每一帧；起点/终点也可手填。")
                self.gif_preset_a.configure(text="前半段", command=lambda: self._apply_gif_half_clip("front"))
                self.gif_preset_b.configure(text="后半段", command=lambda: self._apply_gif_half_clip("back"))
                self.gif_preset_c.configure(text="整段保留", command=self._apply_gif_full_range)
                self._sync_gif_trim_controls()
            elif mode == "gif_speed":
                self.gif_mode_hint_var.set("GIF 调速：拖动倍率滑杆实时看原/新时长对比；倍率<1 更快、>1 更慢，原始每帧节奏会被保留。")
                self.gif_preset_a.configure(text="0.5×（快2倍）", command=lambda: self._apply_gif_speed_factor(0.5))
                self.gif_preset_b.configure(text="1×（原速）", command=lambda: self._apply_gif_speed_factor(1.0))
                self.gif_preset_c.configure(text="2×（慢2倍）", command=lambda: self._apply_gif_speed_factor(2.0))
            elif mode == "gif_to_images":
                self.gif_mode_hint_var.set("GIF 转图片：重点是导出帧数、命名规则和是否需要先定位关键帧。")
                self.gif_preset_a.configure(text="跳到首帧", command=lambda: self._jump_gif_to_frame(0, render=True))
                self.gif_preset_b.configure(text="跳到中帧", command=lambda: self._jump_gif_to_frame(max(self._gif_total_frames // 2, 0), render=True))
                self.gif_preset_c.configure(text="跳到尾帧", command=lambda: self._jump_gif_to_frame(max(self._gif_total_frames - 1, 0), render=True))
            elif mode == "gif_reverse":
                self.gif_mode_hint_var.set("GIF 倒放：执行前重点确认首尾帧变化，倒放会保持原尺寸和原节奏。")
                self.gif_preset_a.configure(text="看首帧", command=lambda: self._jump_gif_to_frame(0, render=True))
                self.gif_preset_b.configure(text="看尾帧", command=lambda: self._jump_gif_to_frame(max(self._gif_total_frames - 1, 0), render=True))
                self.gif_preset_c.configure(text="整段倒放", command=self._apply_gif_full_range)
            elif mode == "gif_first_frame":
                self.gif_mode_hint_var.set("GIF 提取首帧：这是封面/缩略图任务，重点确认第 1 帧是否就是你要的画面。")
                self.gif_preset_a.configure(text="查看首帧", command=lambda: self._jump_gif_to_frame(0, render=True))
                self.gif_preset_b.configure(text="查看中帧", command=lambda: self._jump_gif_to_frame(max(self._gif_total_frames // 2, 0), render=True))
                self.gif_preset_c.configure(text="回到首帧", command=lambda: self._jump_gif_to_frame(0, render=True))
            elif mode == "gif_compress":
                self.gif_mode_hint_var.set("GIF 压缩：核心是宽度、帧间隔和体积取舍，执行前先看预计体积和画质风险。")
                self.gif_preset_a.configure(text="保清晰", command=lambda: (self.video_width_var.set("640"), self.gif_duration_var.set("90"), self._refresh_special_workbench_state()))
                self.gif_preset_b.configure(text="均衡", command=lambda: (self.video_width_var.set("480"), self.gif_duration_var.set("120"), self._refresh_special_workbench_state()))
                self.gif_preset_c.configure(text="强压缩", command=lambda: (self.video_width_var.set("320"), self.gif_duration_var.set("160"), self._refresh_special_workbench_state()))
            elif mode == "gif_resize":
                self.gif_mode_hint_var.set("GIF 改尺寸：关注前后尺寸、是否保留原始帧间隔，以及直接缩放可能带来的拉伸。")
                self.gif_preset_a.configure(text="480方图", command=lambda: (self.image_width_var.set("480"), self.image_height_var.set("480"), self._refresh_special_workbench_state()))
                self.gif_preset_b.configure(text="720宽屏", command=lambda: (self.image_width_var.set("720"), self.image_height_var.set("405"), self._refresh_special_workbench_state()))
                self.gif_preset_c.configure(text="保留节奏", command=lambda: (self.gif_duration_var.set("0"), self._refresh_special_workbench_state()))
            elif mode == "gif_merge":
                self.gif_mode_hint_var.set("GIF 合并：核心是素材顺序、总帧数和是否统一帧间隔。")
                self.gif_preset_a.configure(text="保留节奏", command=lambda: (self.gif_duration_var.set("0"), self._refresh_special_workbench_state()))
                self.gif_preset_b.configure(text="统一120ms", command=lambda: (self.gif_duration_var.set("120"), self._refresh_special_workbench_state()))
                self.gif_preset_c.configure(text="统一80ms", command=lambda: (self.gif_duration_var.set("80"), self._refresh_special_workbench_state()))
            elif mode == "images_to_gif":
                self.gif_mode_hint_var.set("图片转 GIF：按图片队列顺序合成，重点是每帧停留时间、循环次数和封面首图。")
                self.gif_preset_a.configure(text="慢速展示", command=lambda: (self.gif_duration_var.set("500"), self._refresh_special_workbench_state()))
                self.gif_preset_b.configure(text="标准轮播", command=lambda: (self.gif_duration_var.set("250"), self._refresh_special_workbench_state()))
                self.gif_preset_c.configure(text="快速动效", command=lambda: (self.gif_duration_var.set("120"), self._refresh_special_workbench_state()))
            else:
                self.gif_mode_hint_var.set("当前模式已支持逐帧定位，可精确到某一帧或某一段。")
                self.gif_preset_a.configure(text="慢速预设", command=lambda: self._apply_gif_preset("slow"))
                self.gif_preset_b.configure(text="标准预设", command=lambda: self._apply_gif_preset("normal"))
                self.gif_preset_c.configure(text="快速预设", command=lambda: self._apply_gif_preset("fast"))
            self.gif_summary_var.set(
                f"当前模式：{MODE_META[mode]['label']}\n输入：{input_path.name if input_path else '未选择 GIF'}\n导出：帧间隔 {duration_text}ms / 循环 {loop_text} / 预估 {self.output_estimate_var.get()}"
                + (f"\n{self._queue_summary_text()}" if mode in ("images_to_gif", "gif_merge") and self._multi_input_paths else "")
            )
            self.gif_range_var.set(f"帧区间：总时长 {self._gif_total_duration_seconds:.1f}s | 裁剪起点 {self.video_start_var.get().strip() or '0'}s | 裁剪时长 {self.video_duration_var.get().strip() or '0'}s")
            start_sec = self._safe_float(self.video_start_var.get(), 0.0)
            end_sec = min(start_sec + self._safe_float(self.video_duration_var.get(), 0.0), self._gif_total_duration_seconds)
            kept_frames = 0
            for offset_ms in self._gif_frame_offsets_ms:
                offset_sec = offset_ms / 1000.0
                if start_sec <= offset_sec <= end_sec + 0.0001:
                    kept_frames += 1
            self.gif_selection_var.set(
                f"入点 {start_sec:.2f}s | 出点 {end_sec:.2f}s | 预计保留 {max(kept_frames, 0)} 帧"
            )
            self.gif_output_plan_var.set(self._gif_output_plan_text(mode))
            if self._gif_media_path:
                self._rebuild_gif_strip()
            self.gif_workbench_run_button.configure(text=MODE_META[mode].get("action_text", "开始处理"))
            self.gif_primary_label.configure(text="帧序号" if mode == "gif_extract_frame" else "帧间隔")
            self.gif_secondary_label.configure(text="循环")
            self.gif_pick_frame_button.configure(
                text="加入当前帧" if mode == "gif_extract_frame" else "把当前帧写入",
                command=self._add_gif_extract_frame_point if mode == "gif_extract_frame" else self._apply_gif_current_frame_pick,
            )
            if mode == "gif_extract_frame":
                self._sync_gif_extract_points_text()
            if mode in ("gif_trim", "gif_extract_frame"):
                self.gif_trim_row.grid()
                self.gif_selection_card.grid()
            else:
                self.gif_trim_row.grid_remove()
                self.gif_selection_card.grid_remove()
            if mode == "gif_trim":
                self.gif_trim_timeline_frame.grid()
                self._sync_gif_trim_controls()
            else:
                self.gif_trim_timeline_frame.grid_remove()
            if mode == "gif_speed":
                self.gif_speed_controls_frame.grid()
                self.gif_range_row.grid_remove()
                self._update_gif_speed_compare()
            else:
                self.gif_speed_controls_frame.grid_remove()
                self.gif_range_row.grid()
            if mode == "gif_merge":
                self.gif_merge_preview_frame.grid()
                self._rebuild_gif_merge_preview()
                self.gif_seek_slider.grid_remove()
                self.gif_tick_row.grid_remove()
                self.gif_strip_frame.grid_remove()
                self.gif_action_row.grid_remove()
                self.gif_preset_row.grid_remove()
            else:
                self.gif_merge_preview_frame.grid_remove()
                self.gif_seek_slider.grid()
                self.gif_tick_row.grid()
                self.gif_strip_frame.grid()
                self.gif_action_row.grid()
                self.gif_preset_row.grid()
            if not input_path:
                self.gif_exact_time_var.set("当前帧：#0 · 0ms")
                self.gif_timeline_scale_var.set("总时长 0.00s")
                self.gif_selection_var.set("裁剪标记：暂无")
                self._set_workbench_preview_box(self.gif_preview_box, "_gif_workbench_preview_image", MODE_META[mode]["label"], "导入 GIF 后，可逐帧定位并直接决定截取区间")

    def _on_video_seek_slider(self, value: float) -> None:
        if self._video_slider_syncing:
            return
        if self._video_duration_seconds > 0:
            current = self._video_duration_seconds * (float(value) / 100.0)
            self._jump_video_to_time(current, render=True)

    def _on_gif_seek_slider(self, value: float) -> None:
        if self._gif_slider_syncing:
            return
        if self._gif_total_frames > 0:
            frame_index = int(round((self._gif_total_frames - 1) * (float(value) / 100.0)))
            self._jump_gif_to_frame(frame_index, render=True)
            if self.mode_var.get() == "gif_trim":
                self._draw_gif_trim_band()

    # ---- GIF 调速：倍率滑杆 + 原/新时长对比 ----
    def _format_speed_label(self, factor: float) -> str:
        if abs(factor - 1.0) < 1e-6:
            return "原速 1.0×"
        if factor < 1.0:
            return f"快 {1 / factor:.1f}倍 · {factor:.2f}×"
        return f"慢 {factor:.1f}倍 · {factor:.2f}×"

    # ---------- GIF 合并：段预览与排序 ----------
    def _compute_gif_merge_segment_meta(self, raw: str) -> tuple[int, int, object | None]:
        """返回 (帧数, 总时长ms, 首帧缩略图 PhotoImage|None)。"""
        frames = 0
        total_ms = 0
        thumb = None
        try:
            with Image.open(raw) as gif:
                frames = getattr(gif, "n_frames", 1)
                first = None
                for i in range(frames):
                    gif.seek(i)
                    total_ms += int(gif.info.get("duration", 100) or 100)
                    if first is None:
                        first = gif.convert("RGB")
                if first is not None:
                    w, h = first.size
                    th = 96
                    tw = max(1, int(round(w * th / h)))
                    thumb = ImageTk.PhotoImage(first.resize((tw, th)), master=self)
        except Exception:
            frames = 0
            total_ms = 0
            thumb = None
        return frames, total_ms, thumb

    def _rebuild_gif_merge_preview(self) -> None:
        if not hasattr(self, "gif_merge_scroll"):
            return
        for child in self.gif_merge_scroll.winfo_children():
            child.destroy()
        self._gif_merge_thumbs = []
        paths = self._multi_input_paths
        if self._gif_merge_selected >= len(paths):
            self._gif_merge_selected = -1
        if not paths:
            ctk.CTkLabel(
                self.gif_merge_scroll,
                text="尚未选择 GIF，导入多个文件后可在此预览每个片段。",
                text_color=COLOR["text_hint"],
                font=(*FONT, 10),
            ).grid(row=0, column=0, padx=SP["sm"], pady=SP["sm"])
            self._gif_merge_selected = -1
            self.gif_merge_selected_var.set("未选中段")
            return
        for index, raw in enumerate(paths):
            path = Path(raw)
            card = ctk.CTkFrame(
                self.gif_merge_scroll,
                fg_color=COLOR["card"],
                corner_radius=RADIUS["sm"],
                border_width=2 if index == self._gif_merge_selected else 1,
                border_color=COLOR["primary"] if index == self._gif_merge_selected else COLOR["border"],
            )
            card.grid(row=0, column=index, padx=(0, SP["sm"]), pady=SP["xs"], sticky="n")
            card.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(card, text=f"#{index + 1}", text_color=COLOR["primary"], font=(*FONT, 11, "bold")).grid(
                row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0)
            )
            frames, total_ms, thumb = self._compute_gif_merge_segment_meta(raw)
            if thumb is not None:
                self._gif_merge_thumbs.append(thumb)
                ctk.CTkLabel(card, image=thumb, text="").grid(row=1, column=0, padx=SP["sm"], pady=(SP["xs"], 0))
            info = f"{path.name}\n{frames} 帧 · {total_ms / 1000:.2f}s" if path.exists() else f"{path.name}\n缺失"
            ctk.CTkLabel(
                card,
                text=info,
                text_color=COLOR["text_danger"] if not path.exists() else COLOR["text"],
                font=(*FONT, 9),
                wraplength=120,
                justify="center",
            ).grid(row=2, column=0, padx=SP["sm"], pady=(0, SP["sm"]))
            card.bind("<Button-1>", lambda e, i=index: self._select_gif_merge_segment(i))

    def _select_gif_merge_segment(self, index: int) -> None:
        if index < 0 or index >= len(self._multi_input_paths):
            self._gif_merge_selected = -1
            self.gif_merge_selected_var.set("未选中段")
            return
        self._gif_merge_selected = index
        self.gif_merge_selected_var.set(f"已选中 #{index + 1} {Path(self._multi_input_paths[index]).name}")
        self._rebuild_gif_merge_preview()

    def _move_gif_merge_segment(self, delta: int) -> None:
        index = self._gif_merge_selected
        if index < 0:
            self.status_var.set("请先点选一个段，再上移/下移。")
            return
        self._move_multi_input_item(index, delta)
        new_index = index + delta
        if 0 <= new_index < len(self._multi_input_paths):
            self._gif_merge_selected = new_index
            self.gif_merge_selected_var.set(f"已选中 #{new_index + 1} {Path(self._multi_input_paths[new_index]).name}")
            self._rebuild_gif_merge_preview()

    def _remove_gif_merge_segment(self) -> None:
        index = self._gif_merge_selected
        if index < 0:
            self.status_var.set("请先点选一个段，再移除。")
            return
        self._remove_multi_input_item(index)
        self._gif_merge_selected = -1
        self.gif_merge_selected_var.set("未选中段")

    def _on_gif_speed_slider(self, value: float) -> None:
        factor = max(0.25, min(4.0, round(float(value) * 4) / 4))
        self.gif_speed_factor_var.set(f"{factor:.2f}")
        self._update_gif_speed_compare()

    def _apply_gif_speed_factor(self, factor: float) -> None:
        self.gif_speed_factor_var.set(f"{factor:.2f}")
        if getattr(self, "gif_speed_slider", None) is not None:
            self.gif_speed_slider.set(factor)
        self._update_gif_speed_compare()

    def _update_gif_speed_compare(self) -> None:
        label = getattr(self, "gif_speed_value_label", None)
        if label is None:
            return
        factor = self._safe_float(self.gif_speed_factor_var.get(), 1.0)
        label.configure(text=self._format_speed_label(factor))
        compare = getattr(self, "gif_speed_compare_label", None)
        if compare is None:
            return
        if not self._gif_frame_durations_ms or not self._gif_media_path:
            compare.configure(text="导入 GIF 后，这里实时显示原时长 → 新时长对比。")
            return
        orig_total_ms = sum(self._gif_frame_durations_ms)
        new_total_ms = sum(max(20, round(d * factor)) for d in self._gif_frame_durations_ms)
        n = len(self._gif_frame_durations_ms)
        avg = orig_total_ms / max(n, 1)
        compare.configure(
            text=f"原 {orig_total_ms / 1000:.2f}s（{n}帧·均{avg:.0f}ms） → 新 {new_total_ms / 1000:.2f}s（{factor:.2f}×）"
        )

    # ---- GIF 裁剪：双手柄帧级时间轴 ----
    def _count_gif_frames_in_trim(self, start_ms: float, end_ms: float):
        """返回裁剪区间内命中的（帧数, 首帧索引, 尾帧索引）；区间由 [start_ms, end_ms) 界定。"""
        count = 0
        first_idx = -1
        last_idx = -1
        for i, off in enumerate(self._gif_frame_offsets_ms):
            dur = self._gif_frame_durations_ms[i] if i < len(self._gif_frame_durations_ms) else 100
            f_end = off + dur
            if f_end > start_ms and off < end_ms:
                count += 1
                if first_idx < 0:
                    first_idx = i
                last_idx = i
        return count, first_idx, last_idx

    def _on_gif_trim_start_slider(self, value: float) -> None:
        if self._gif_total_duration_seconds <= 0:
            return
        start = self._safe_float(self.video_start_var.get(), 0.0)
        end = start + self._safe_float(self.video_duration_var.get(), 0.0)
        t = max(0.0, min(self._gif_total_duration_seconds * (float(value) / 100.0), end - 0.1))
        self.video_start_var.set(f"{t:.2f}".rstrip("0").rstrip("."))
        self._draw_gif_trim_band()
        self._update_gif_trim_readout()
        self._refresh_param_feedback()

    def _on_gif_trim_end_slider(self, value: float) -> None:
        if self._gif_total_duration_seconds <= 0:
            return
        start = self._safe_float(self.video_start_var.get(), 0.0)
        t = max(start + 0.1, min(self._gif_total_duration_seconds * (float(value) / 100.0), self._gif_total_duration_seconds))
        self.video_duration_var.set(f"{(t - start):.2f}".rstrip("0").rstrip("."))
        self._draw_gif_trim_band()
        self._update_gif_trim_readout()
        self._refresh_param_feedback()

    def _update_gif_trim_readout(self) -> None:
        if not hasattr(self, "gif_trim_readout_var"):
            return
        start = self._safe_float(self.video_start_var.get(), 0.0)
        dur = self._safe_float(self.video_duration_var.get(), 0.0)
        total = self._gif_total_duration_seconds
        end = min(start + dur, total) if total > 0 else start + dur
        start_ms = start * 1000.0
        end_ms = end * 1000.0
        count, first_idx, last_idx = self._count_gif_frames_in_trim(start_ms, end_ms)
        self.gif_trim_readout_var.set(
            f"起点 {start:.2f}s → 终点 {end:.2f}s · 时长 {dur:.2f}s · {count}帧"
        )
        if getattr(self, "_gif_frame_offsets_ms", None):
            if count > 0:
                self.gif_selection_var.set(
                    f"保留第 {first_idx + 1}–{last_idx + 1} 帧，共 {count} 帧；原始每帧时长会被完整保留。"
                )
            else:
                self.gif_selection_var.set("当前区间未命中任何帧，请加宽起点/终点。")
        else:
            self.gif_selection_var.set("导入 GIF 后，这里会显示选中区间命中的帧范围。")

    def _draw_gif_trim_band(self) -> None:
        if not hasattr(self, "gif_trim_band"):
            return
        canvas = self.gif_trim_band
        width = canvas.winfo_width()
        if width <= 1:
            return
        canvas.delete("all")
        total = self._gif_total_duration_seconds
        height = 26
        pad = 6
        x0, x1 = pad, width - pad
        canvas.create_rectangle(x0, height // 2 - 3, x1, height // 2 + 3, fill=COLOR["border_light"], outline="")
        if total > 0:
            start = self._safe_float(self.video_start_var.get(), 0.0)
            dur = self._safe_float(self.video_duration_var.get(), 0.0)
            end = min(start + dur, total)
            sx = x0 + (start / total) * (x1 - x0)
            ex = x0 + (end / total) * (x1 - x0)
            canvas.create_rectangle(sx, height // 2 - 5, ex, height // 2 + 5, fill=COLOR["primary"], outline="")
            # 逐帧刻度
            for off in self._gif_frame_offsets_ms:
                fx = x0 + (off / 1000.0 / total) * (x1 - x0)
                canvas.create_line(fx, 4, fx, height - 4, fill=COLOR["border"], width=1)
            # 双手柄
            for hx in (sx, ex):
                canvas.create_rectangle(hx - 3, 2, hx + 3, height - 2, fill=COLOR["text"], outline=COLOR["border"])
            # 播放头
            if 0 <= self._gif_current_frame_index < len(self._gif_frame_offsets_ms):
                poff = self._gif_frame_offsets_ms[self._gif_current_frame_index]
                px = x0 + (poff / 1000.0 / total) * (x1 - x0)
                if sx - 1 <= px <= ex + 1:
                    canvas.create_line(px, 0, px, height, fill=COLOR["text_danger"], width=1, dash=(3, 2))

    def _sync_gif_trim_controls(self) -> None:
        if not hasattr(self, "gif_trim_start_slider"):
            return
        total = self._gif_total_duration_seconds
        if total > 0:
            start = self._safe_float(self.video_start_var.get(), 0.0)
            dur = self._safe_float(self.video_duration_var.get(), 0.0)
            end = min(start + dur, total)
            self.gif_trim_start_slider.set((start / total) * 100.0)
            self.gif_trim_end_slider.set((end / total) * 100.0)
        self._draw_gif_trim_band()
        self._update_gif_trim_readout()

    def _on_video_trim_start_slider(self, value: float) -> None:
        if self._video_duration_seconds <= 0:
            return
        end = self._safe_float(self.video_start_var.get(), 0.0) + self._safe_float(self.video_duration_var.get(), 0.0)
        t = max(0.0, min(self._video_duration_seconds * (float(value) / 100.0), end - 0.1))
        self.video_start_var.set(f"{t:.2f}".rstrip("0").rstrip("."))
        self._draw_video_trim_band()
        self._update_trim_readout()
        self._refresh_param_feedback()

    def _on_video_trim_end_slider(self, value: float) -> None:
        if self._video_duration_seconds <= 0:
            return
        start = self._safe_float(self.video_start_var.get(), 0.0)
        t = max(start + 0.1, min(self._video_duration_seconds * (float(value) / 100.0), self._video_duration_seconds))
        self.video_duration_var.set(f"{(t - start):.2f}".rstrip("0").rstrip("."))
        self._draw_video_trim_band()
        self._update_trim_readout()
        self._refresh_param_feedback()

    def _update_trim_readout(self) -> None:
        if not hasattr(self, "video_trim_readout_var"):
            return
        start = self._safe_float(self.video_start_var.get(), 0.0)
        dur = self._safe_float(self.video_duration_var.get(), 0.0)
        self.video_trim_readout_var.set(f"起点 {start:.2f}s → 终点 {start + dur:.2f}s · 时长 {dur:.2f}s")

    def _draw_video_trim_band(self) -> None:
        if not hasattr(self, "video_trim_band"):
            return
        canvas = self.video_trim_band
        width = canvas.winfo_width()
        if width <= 1:
            return
        canvas.delete("all")
        total = self._video_duration_seconds
        height = 22
        pad = 6
        x0, x1 = pad, width - pad
        canvas.create_rectangle(x0, height // 2 - 3, x1, height // 2 + 3, fill=COLOR["border_light"], outline="")
        if total > 0:
            start = self._safe_float(self.video_start_var.get(), 0.0)
            dur = self._safe_float(self.video_duration_var.get(), 0.0)
            end = min(start + dur, total)
            sx = x0 + (start / total) * (x1 - x0)
            ex = x0 + (end / total) * (x1 - x0)
            canvas.create_rectangle(sx, height // 2 - 5, ex, height // 2 + 5, fill=COLOR["primary"], outline="")
            for hx in (sx, ex):
                canvas.create_rectangle(hx - 3, 2, hx + 3, height - 2, fill=COLOR["text"], outline=COLOR["border"])
            if 0 <= self._video_current_seconds <= total:
                px = x0 + (self._video_current_seconds / total) * (x1 - x0)
                canvas.create_line(px, 0, px, height, fill=COLOR["text_danger"], width=1, dash=(3, 2))

    def _sync_video_trim_controls(self) -> None:
        if not hasattr(self, "video_trim_start_slider"):
            return
        total = self._video_duration_seconds
        if total > 0:
            start = self._safe_float(self.video_start_var.get(), 0.0)
            dur = self._safe_float(self.video_duration_var.get(), 0.0)
            end = min(start + dur, total)
            self.video_trim_start_slider.set((start / total) * 100.0)
            self.video_trim_end_slider.set((end / total) * 100.0)
        self._draw_video_trim_band()
        self._update_trim_readout()

    # ---- 视频改分辨率：比例锁 / 策略 / 预设 / 读数 ----
    @staticmethod
    def _compute_resize_target(source_w: int, source_h: int, target_w: int, target_h: int, keep_aspect: bool) -> tuple[int, int]:
        """按比例锁计算最终输出宽高（纯函数，便于无头单测）。

        - keep_aspect=True 且 target_h<=0：按源比例由 target_w 推算高度（偶数）。
        - keep_aspect=True 且 target_h>0：高度仍由宽度比例推导（忽略手填高度）。
        - keep_aspect=False：直接使用 target_w / target_h（允许拉伸）。
        返回的尺寸均保证最小 64 且为偶数。
        """
        if keep_aspect:
            if source_w <= 0 or source_h <= 0:
                raise ValueError("源尺寸无效，无法锁定比例。")
            base_w = max(64, target_w)
            out_w = base_w
            out_h = max(64, int(round(base_w * source_h / source_w / 2) * 2))
            return out_w, out_h
        out_w = max(64, target_w)
        out_h = max(64, target_h if target_h > 0 else int(round(out_w * 9 / 16 / 2) * 2))
        out_w = out_w if out_w % 2 == 0 else out_w + 1
        out_h = out_h if out_h % 2 == 0 else out_h + 1
        return out_w, out_h

    @staticmethod
    def _map_resize_strategy(label: str) -> str:
        return {"填充黑边": "letterbox", "居中裁切": "crop"}.get(label, "letterbox")

    def _on_video_resize_keep_aspect(self) -> None:
        keep = self.video_keep_aspect_var.get()
        self.video_resize_height_entry.configure(state="disabled" if keep else "normal")
        if keep:
            self.video_height_var.set("0")
        self._update_video_resize_readout()

    def _on_video_resize_strategy(self, _value: str) -> None:
        self._update_video_resize_readout()

    def _apply_video_resize_preset(self, width: int, height: int) -> None:
        self.video_width_var.set(str(width))
        if height and height > 0:
            self.video_keep_aspect_var.set(False)
            self.video_height_var.set(str(height))
            self.video_resize_height_entry.configure(state="normal")
        else:
            self.video_keep_aspect_var.set(True)
            self.video_height_var.set("0")
            self.video_resize_height_entry.configure(state="disabled")
        self._update_video_resize_readout()
        self._refresh_param_feedback()

    def _update_video_resize_readout(self) -> None:
        sw, sh = self._video_source_width, self._video_source_height
        try:
            tw = max(64, int(self.video_width_var.get() or "0"))
        except ValueError:
            tw = 0
        try:
            th = int(self.video_height_var.get() or "0")
        except ValueError:
            th = 0
        if sw <= 0 or sh <= 0:
            self.video_resize_readout_var.set("请先导入视频以读取原始尺寸；当前宽度将按比例推算高度。")
            return
        try:
            out_w, out_h = self._compute_resize_target(sw, sh, tw, th, self.video_keep_aspect_var.get())
        except ValueError:
            self.video_resize_readout_var.set("原始尺寸无效，无法推算目标分辨率。")
            return
        strategy = "填充黑边（保留完整画面）" if self.video_resize_strategy_var.get() == "填充黑边" else "居中裁切（填满无黑边）"
        def ratio(w, h):
            from math import gcd
            g = gcd(w, h) or 1
            return f"{w // g}:{h // g}"
        self.video_resize_readout_var.set(
            f"原始 {sw}x{sh}（{ratio(sw, sh)}）→ 目标 {out_w}x{out_h}（{ratio(out_w, out_h)}）· 策略：{strategy}"
        )

    def _preview_video_trim_segment(self) -> None:
        if self._video_duration_seconds <= 0:
            messagebox.showinfo("暂无可预览视频", "请先导入视频再预览裁剪段。")
            return
        start = self._safe_float(self.video_start_var.get(), 0.0)
        dur = self._safe_float(self.video_duration_var.get(), 0.0)
        if dur <= 0:
            messagebox.showinfo("区间无效", "请先设定有效的裁剪时长。")
            return
        input_path = self.input_var.get().strip()
        if not input_path or not Path(input_path).exists():
            messagebox.showinfo("缺少视频", "请先选择输入视频。")
            return
        import tempfile

        try:
            out_dir = tempfile.mkdtemp(prefix="trim_preview_")
            out_path = Path(out_dir) / f"trim_preview_{start:.2f}_{dur:.2f}.mp4"
            width = self._safe_int(self.video_width_var.get(), 0)
            trim_video(
                input_path,
                str(out_path),
                start_sec=start,
                duration_sec=dur,
                fps=self._safe_int(self.video_fps_var.get(), 24),
                width=width if width >= 64 else 720,
            )
            if out_path.exists():
                if os.name == "nt":
                    os.startfile(str(out_path))
                else:
                    os.system(f'open "{out_path}"')
                self.status_var.set("已生成裁剪段预览，正在用默认播放器打开。")
            else:
                messagebox.showerror("预览失败", "裁剪段生成失败，未输出文件。")
        except Exception as exc:
            messagebox.showerror("预览失败", f"无法生成裁剪段预览：\n{exc}")

    def _filter_sidebar(self) -> None:
        """根据搜索框输入过滤侧栏功能。"""
        keyword = self.sidebar_search_var.get().strip().lower()
        if not keyword:
            # 恢复正常状态：按 _expanded_groups 控制
            for group_name in self._mode_groups:
                expanded = group_name in self._expanded_groups
                self._group_labels[group_name].grid()
                self._set_group_label_state(group_name, expanded)
                for btn in self._group_buttons[group_name]:
                    if expanded:
                        btn.grid()
                    else:
                        btn.grid_remove()
            return

        # 搜索模式：展开所有匹配的，隐藏不匹配的
        for group_name, modes in self._mode_groups.items():
            matched_buttons = []
            for i, mode in enumerate(modes):
                btn = self._group_buttons[group_name][i]
                label = MODE_META[mode]["label"].lower()
                title = MODE_META[mode].get("title", "").lower()
                if keyword in label or keyword in title:
                    btn.grid()
                    matched_buttons.append(btn)
                else:
                    btn.grid_remove()

            if matched_buttons:
                self._group_labels[group_name].grid()
            else:
                self._group_labels[group_name].grid_remove()

    def _toggle_group(self, group_name: str) -> None:
        """展开/折叠侧栏分组。"""
        if group_name in self._expanded_groups:
            self._expanded_groups.discard(group_name)
            self._set_group_label_state(group_name, False)
            for btn in self._group_buttons[group_name]:
                btn.grid_remove()
        else:
            for other_group in list(self._expanded_groups):
                if other_group != group_name:
                    self._expanded_groups.discard(other_group)
                    self._set_group_label_state(other_group, False)
                    for btn in self._group_buttons[other_group]:
                        btn.grid_remove()
            self._expanded_groups.add(group_name)
            self._set_group_label_state(group_name, True)
            # 重新显示按钮（需要按顺序 grid）
            # 找到分组标签的 row
            label_row = int(self._group_labels[group_name].grid_info()["row"])
            for i, btn in enumerate(self._group_buttons[group_name]):
                btn.grid(row=label_row + 1 + i, column=0, sticky="ew", padx=8, pady=2)

    def _expand_group_for_mode(self, mode: str) -> None:
        """自动展开包含当前模式的分组。"""
        for group_name, modes in self._mode_groups.items():
            if mode in modes and group_name not in self._expanded_groups:
                self._toggle_group(group_name)
            elif mode in modes and group_name in self._expanded_groups:
                self._set_group_label_state(group_name, True)

    def _apply_responsive_layout(self) -> None:
        mode = "wide" if self.winfo_width() >= 1220 else "compact"
        if mode == self._layout_mode:
            return
        self._layout_mode = mode
        self._apply_toolbar_layout()
        if mode == "wide":
            self.body.grid_columnconfigure(0, weight=1)
            self.asset_card.grid_columnconfigure(0, weight=1)
            self.asset_card.grid_columnconfigure(1, weight=1)
            self.asset_card.grid_configure(column=0, row=0, columnspan=1, padx=6)
            self.settings_card.grid_configure(column=0, row=1, columnspan=1, padx=6)
            self.input_panel.grid_configure(row=1, column=0, columnspan=1, padx=(SP["lg"], SP["sm"]), pady=(0, SP["md"]))
            self.output_panel.grid_configure(row=1, column=1, columnspan=1, padx=(SP["sm"], SP["lg"]), pady=(0, SP["md"]))
            self.input_preview_note_label.configure(wraplength=340)
            self.output_preview_note_label.configure(wraplength=300)
            self.output_path_value_label.configure(wraplength=300)
            wrap = 320
        else:
            self.body.grid_columnconfigure(0, weight=1)
            self.asset_card.grid_columnconfigure(0, weight=1)
            self.asset_card.grid_columnconfigure(1, weight=1)
            self.asset_card.grid_configure(column=0, row=0, columnspan=1, padx=6)
            self.settings_card.grid_configure(column=0, row=1, columnspan=1, padx=6)
            self.input_panel.grid_configure(row=1, column=0, columnspan=2, padx=SP["lg"], pady=(0, SP["sm"]))
            self.output_panel.grid_configure(row=2, column=0, columnspan=2, padx=SP["lg"], pady=(0, SP["md"]))
            self.input_preview_note_label.configure(wraplength=540)
            self.output_preview_note_label.configure(wraplength=540)
            self.output_path_value_label.configure(wraplength=540)
            wrap = 220
        self.text_result_label.configure(wraplength=wrap)
        self._default_result_card.configure(wraplength=wrap)

    def _apply_toolbar_layout(self) -> None:
        width = max(self.winfo_toplevel().winfo_width(), self.winfo_width(), 0)
        compact_toolbar = width < 1450
        section_labels = {"preview": "预览", "summary": "摘要", "result": "结果"} if compact_toolbar else {"preview": "预览", "summary": "摘要", "result": "结果反馈"}
        section_width = 62 if compact_toolbar else 74
        top_width = 56 if compact_toolbar else 64
        for button in (self.toolbar_home_button, self.toolbar_settings_button, self.toolbar_help_button, self.toolbar_compact_button, self.toolbar_theme_button):
            button.configure(width=top_width)
        for section, button in self._info_toolbar_buttons.items():
            button.configure(text=section_labels[section], width=section_width)
        if self._toolbar_drawer_hide_button is not None:
            self._toolbar_drawer_hide_button.configure(width=52 if compact_toolbar else 60, text="收起")

    def _set_mode(self, mode: str) -> None:
        self.mode_var.set(mode)
        self._batch_results = {}
        self._batch_row_status_labels = []
        # 自动展开当前模式所在分组
        self._expand_group_for_mode(mode)
        meta = MODE_META[mode]
        self.mode_title_var.set(meta["title"])
        self.mode_desc_var.set(meta["description"])
        scenario_text = meta.get("scenario", "").strip()
        caution_text = meta.get("caution", "").strip()
        helper_text = scenario_text
        if caution_text:
            helper_text = f"{scenario_text}  |  {caution_text}" if scenario_text else caution_text
        self.mode_scenario_var.set(helper_text)
        self.mode_caution_var.set(meta.get("caution", ""))
        self.hero_desc_label.grid()
        if helper_text:
            self.hero_scenario_label.grid()
        else:
            self.hero_scenario_label.grid_remove()
        self._set_text_result("")
        self._preview_image = None
        try:
            self.preview_label.configure(image=None)
            if hasattr(self.preview_label, "_label"):
                self.preview_label._label.configure(image="")
        except tk.TclError:
            pass
        for name, button in self._mode_buttons.items():
            if name == mode:
                button.configure(fg_color=COLOR["sidebar_button_active"], text_color=COLOR["text"])
            else:
                button.configure(fg_color="transparent", text_color=COLOR["sidebar_text_active"])
        self.home_frame.grid_remove()
        self.templates_frame.grid_remove()
        self.settings_frame.grid_remove()
        self.video_workbench_frame.grid_remove()
        self.gif_workbench_frame.grid_remove()
        self.body.grid_remove()
        if mode == "home":
            self.home_frame.grid()
            self._hide_info_drawer()
            self._update_output_preview_box(None)
            self.status_var.set("浏览首页")
            self.preview_label.configure(text="从左侧选择分类功能，或在首页直接进入推荐入口。", image=None)
            self.last_result_var.set("首页会保留最近处理记录、推荐入口和环境信息，方便继续处理。")
            self._refresh_home_history()
            self._refresh_home_environment()
            self._update_summary()
            return
        if mode == "templates":
            self.templates_frame.grid()
            self._hide_info_drawer()
            self._update_output_preview_box(None)
            self.status_var.set("浏览模板中心")
            self.preview_label.configure(text="先选一个模板，再换成你自己的素材。", image=None)
            self.last_result_var.set("模板中心适合第一次上手。先跑通一遍流程，再慢慢调整参数。")
            self._update_summary()
            return
        if mode == "settings":
            self.settings_frame.grid()
            self._hide_info_drawer()
            self._update_output_preview_box(None)
            self.status_var.set("调整默认设置")
            self._refresh_settings_diagnostics()
            self.preview_label.configure(text="把常用默认行为设好，后续每次处理会更省事。", image=None)
            self.last_result_var.set("设置支持默认导出目录、自动打开结果目录和历史记录保存。")
            self._update_summary()
            return
        workbench = self._resolve_workbench(mode)
        if workbench == "video":
            self._ensure_workbench_built("video")
            self.video_workbench_frame.grid()
        elif workbench == "gif":
            self._ensure_workbench_built("gif")
            self.gif_workbench_frame.grid()
        else:
            self.body.grid()
        self._hide_info_drawer()
        self._update_output_preview_box(None)
        self.status_var.set("待处理")
        self.last_result_var.set(f"已进入“{meta['label']}”。补充输入和参数后即可开始。")
        if self.input_var.get().strip():
            current_input = Path(self._multi_input_paths[0]) if self._multi_input_paths else Path(self.input_var.get().strip())
            if current_input.exists() and current_input.is_file() and current_input.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".tif", ".tiff"):
                self._load_preview(current_input)
            else:
                self.preview_label.configure(text=meta["description"], image=None)
        else:
            self.preview_label.configure(text=meta["description"], image=None)
        if self.input_var.get() and (not self._filename_dirty or not self.output_name_var.get()):
            self._set_default_output_name(Path(self.input_var.get()))
        self._sync_mode_ui()
        self._sync_mode_fit_panel()
        self._refresh_special_workbench_state()
        self._update_summary()
        self._refresh_param_feedback()

    def _queue_summary_text(self) -> str:
        paths = [Path(item) for item in self._multi_input_paths]
        if not paths:
            return "队列：暂无"
        existing = [path for path in paths if path.exists()]
        missing = len(paths) - len(existing)
        total_size = sum(path.stat().st_size for path in existing if path.is_file())
        first = paths[0].name
        last = paths[-1].name
        missing_text = f" · 缺失 {missing}" if missing else ""
        return f"队列：{len(paths)} 个 · {self._format_size(total_size)} · 首 {first} → 尾 {last}{missing_text}"

    def _queue_min_count(self, mode: str | None = None) -> int:
        mode = mode or self.mode_var.get()
        return 2 if mode in ("images_to_gif", "images_to_video", "gif_merge", "video_concat", "image_collage", "image_stitch") else 1

    def _queue_dimension_summary(self, paths: list[Path]) -> tuple[int, str]:
        image_modes = {"images_to_gif", "images_to_video", "image_collage", "image_stitch", "batch_process"}
        if self.mode_var.get() not in image_modes:
            return 0, ""
        sizes: list[tuple[int, int]] = []
        checked = 0
        for path in paths[:12]:
            if not path.exists() or not path.is_file():
                continue
            try:
                with Image.open(path) as image:
                    sizes.append(image.size)
                    checked += 1
            except Exception:
                continue
        if not sizes:
            return 0, ""
        unique_sizes = set(sizes)
        first_size = sizes[0]
        if len(unique_sizes) <= 1:
            return 0, f"尺寸一致 {first_size[0]}×{first_size[1]}（已查 {checked} 项）"
        return len(unique_sizes), f"发现 {len(unique_sizes)} 种尺寸，首项 {first_size[0]}×{first_size[1]}，将按功能规则缩放或拼接"

    def _queue_health_info(self) -> dict[str, str]:
        paths = [Path(item) for item in self._multi_input_paths]
        mode = self.mode_var.get()
        if not paths:
            return {"level": "idle", "title": "等待导入队列", "detail": "选择多文件后会在这里显示执行前检查。"}
        missing = [path for path in paths if not path.exists()]
        if missing:
            return {
                "level": "error",
                "title": f"需处理：{len(missing)} 个文件缺失",
                "detail": f"先移除缺失项或重新导入；首个缺失：{missing[0].name}",
            }
        minimum = self._queue_min_count(mode)
        if len(paths) < minimum:
            return {
                "level": "error",
                "title": f"需处理：至少需要 {minimum} 个文件",
                "detail": "当前数量不足，继续执行会失败。",
            }
        duplicate_names = len(paths) - len({path.name.lower() for path in paths})
        size_variants, size_detail = self._queue_dimension_summary(paths)
        if duplicate_names:
            return {
                "level": "warn",
                "title": f"可执行：有 {duplicate_names} 个重名项",
                "detail": "队列按完整路径处理，但结果核对时建议确认来源目录。",
            }
        if size_variants:
            return {
                "level": "warn",
                "title": "可执行：素材尺寸不一致",
                "detail": size_detail,
            }
        sequence_modes = {"images_to_gif", "images_to_video", "gif_merge", "video_concat", "image_stitch"}
        order_note = "顺序会直接影响结果。" if mode in sequence_modes else "执行前检查通过。"
        return {"level": "ok", "title": f"可执行：{len(paths)} 个文件", "detail": size_detail or order_note}

    def _sync_multi_input_text(self) -> None:
        if self._multi_input_paths:
            self.input_var.set(" | ".join(Path(path).name for path in self._multi_input_paths))
        else:
            self.input_var.set("")

    def _refresh_queue_dependent_ui(self, message: str = "") -> None:
        self._sync_multi_input_text()
        self._sync_mode_fit_panel()
        self._refresh_special_workbench_state()
        self._update_summary()
        if message:
            self.status_var.set(message)

    def _remember_queue_state(self) -> None:
        self._queue_undo_stack.append(list(self._multi_input_paths))
        self._queue_undo_stack = self._queue_undo_stack[-10:]

    def _reset_queue_undo(self) -> None:
        self._queue_undo_stack = []

    def _undo_queue_change(self) -> None:
        if not self._queue_undo_stack:
            self.status_var.set("没有可撤销的队列操作")
            return
        self._multi_input_paths = self._queue_undo_stack.pop()
        self._refresh_queue_dependent_ui("已撤销上一步队列操作")

    def _sync_queue_control_visibility(self) -> None:
        mode = self.mode_var.get()
        video_queue_modes = {"images_to_video", "video_concat"}
        gif_queue_modes = {"images_to_gif", "gif_merge"}
        if hasattr(self, "video_queue_control_frame"):
            if mode in video_queue_modes and self._multi_input_paths:
                self._populate_queue_control_row(self.video_queue_control_frame, "队列顺序")
                self.video_queue_control_frame.grid()
            else:
                self.video_queue_control_frame.grid_remove()
        if hasattr(self, "gif_queue_control_frame"):
            if mode in gif_queue_modes and self._multi_input_paths:
                self._populate_queue_control_row(self.gif_queue_control_frame, "队列顺序")
                self.gif_queue_control_frame.grid()
            else:
                self.gif_queue_control_frame.grid_remove()

    def _sort_multi_input_queue(self) -> None:
        if self._busy:
            return
        self._batch_results = {}
        self._batch_row_status_labels = []
        if not self._multi_input_paths:
            return
        self._remember_queue_state()
        self._multi_input_paths = sorted(self._multi_input_paths, key=lambda item: Path(item).name.lower())
        self._refresh_queue_dependent_ui("队列已按文件名排序")

    def _reverse_multi_input_queue(self) -> None:
        if self._busy:
            return
        self._batch_results = {}
        self._batch_row_status_labels = []
        if not self._multi_input_paths:
            return
        self._remember_queue_state()
        self._multi_input_paths = list(reversed(self._multi_input_paths))
        self._refresh_queue_dependent_ui("队列顺序已反转")

    def _clear_multi_input_queue(self) -> None:
        if self._busy:
            return
        self._batch_results = {}
        self._batch_row_status_labels = []
        if not self._multi_input_paths:
            return
        self._remember_queue_state()
        self._multi_input_paths = []
        self._refresh_queue_dependent_ui("队列已清空")

    def _move_multi_input_item(self, index: int, delta: int) -> None:
        if self._busy:
            return
        self._batch_results = {}
        self._batch_row_status_labels = []
        target = index + delta
        if index < 0 or index >= len(self._multi_input_paths) or target < 0 or target >= len(self._multi_input_paths):
            return
        self._remember_queue_state()
        self._multi_input_paths[index], self._multi_input_paths[target] = self._multi_input_paths[target], self._multi_input_paths[index]
        direction = "上移" if delta < 0 else "下移"
        self._refresh_queue_dependent_ui(f"队列项已{direction}：{Path(self._multi_input_paths[target]).name}")

    def _remove_multi_input_item(self, index: int) -> None:
        if self._busy:
            return
        self._batch_results = {}
        self._batch_row_status_labels = []
        if index < 0 or index >= len(self._multi_input_paths):
            return
        self._remember_queue_state()
        removed = Path(self._multi_input_paths.pop(index)).name
        self._refresh_queue_dependent_ui(f"已从队列移除：{removed}")

    def _mode_fit_config(self) -> dict | None:
        mode = self.mode_var.get()
        text_len = len(self.text_entry.get("1.0", "end").strip()) if hasattr(self, "text_entry") else 0
        text_bytes = len(self.text_entry.get("1.0", "end").strip().encode("utf-8")) if hasattr(self, "text_entry") else 0
        steg_capacity = self._steg_capacity_info()
        if steg_capacity:
            capacity_label = f"{text_bytes}/{steg_capacity['capacity']} 字节"
        else:
            capacity_label = f"{text_len} 字 / 待选图"
        selected = len(self._multi_input_paths)
        configs = {
            "encode": {
                "title": "可逆混淆工作台",
                "desc": "重点是“原图 -> 混淆图 -> 可还原”。后续应补三栏对比和一键试还原；当前先把密钥、分块、轮数作为核心风险项展示。",
                "slots": [("原图", "已选" if self.input_var.get().strip() else "未选"), ("密钥", "已填" if self.key_var.get().strip() else "未填"), ("强度", f"{self.block_var.get()}块 / {self.rounds_var.get()}轮"), ("输出", "混淆 PNG")],
            },
            "decode": {
                "title": "还原诊断工作台",
                "desc": "还原页应突出输入是否来自本工具、密钥是否匹配、参数是否可还原。失败提示要从“处理失败”升级为诊断结果。",
                "slots": [("混淆图", "已选" if self.input_var.get().strip() else "未选"), ("密钥", "已填" if self.key_var.get().strip() else "未填"), ("参数", f"{self.block_var.get()}块 / {self.rounds_var.get()}轮"), ("输出", "还原预览")],
            },
            "phantom": {
                "title": "双图伪装工作台",
                "desc": "幻影坦克围绕明图、暗图、白底/黑底/棋盘格实时预览设计；融合强度滑杆调节两张图的分离强弱，强度越高两图区分越明显。",
                "slots": [("明图/白底图", "已选" if self.input_var.get().strip() else "未选"), ("暗图/黑底图", "已选" if self.second_input_var.get().strip() else "未选"), ("融合强度", f"{self._phantom_intensity_value():.1f}x"), ("背景切换", "白底/黑底/棋盘格")],
            },
            "prism": {
                "title": "光棱合成工作台",
                "desc": "光棱坦克与幻影坦克不同：用伪装图包裹目标图，算法固定融合（无强度滑杆），实时预览伪装图/目标图与合成效果，边缘保护由算法保证。",
                "slots": [("目标图", "已选" if self.input_var.get().strip() else "未选"), ("伪装图", "已选" if self.second_input_var.get().strip() else "未选"), ("融合算法", "固定融合"), ("融合预览", "实时预览")],
            },
            "hide_text": {
                "title": "隐写工作台",
                "desc": "隐藏文字的核心是容量、密钥安全、隐写后差异。面板实时显示可隐藏字节数，并在输入文字后预览隐写扰动（×64 放大），超容量会红字预警。",
                "slots": [("载体图", "已选" if self.input_var.get().strip() else "未选"), ("容量", capacity_label), ("密钥", "已填" if self.key_var.get().strip() else "未填"), ("输出", "藏字图")],
            },
            "read_text": {
                "title": "隐藏文字读取工作台",
                "desc": "读取结果是文本，主结果区显示提取内容，并支持一键复制 / 保存为 TXT。密钥错误或非本工具藏字图会给出明确诊断而不是崩溃。",
                "slots": [("藏字图", "已选" if self.input_var.get().strip() else "未选"), ("密钥", "已填" if self.key_var.get().strip() else "未填"), ("提取结果", "结果区显示"), ("复制/保存", "已可用")],
            },
            "split_channels": {
                "title": "RGB 通道实验室",
                "desc": "通道拆分是“一图拆三图”，必须显示 R/G/B 三个结果槽。后续应加入三通道预览和单通道导出开关。",
                "slots": [("原图", "已选" if self.input_var.get().strip() else "未选"), ("R 通道", "待生成"), ("G 通道", "待生成"), ("B 通道", "待生成")],
            },
            "merge_channels": {
                "title": "RGB 三槽合并工作台",
                "desc": "通道合并是三个同级输入，不是主图加附件。R/G/B 任一缺失直接在槽位提示；三图齐全时实时预览合并效果。",
                "slots": [("R 通道图", "已选" if self.input_var.get().strip() else "未选"), ("G 通道图", "已选" if self.second_input_var.get().strip() else "未选"), ("B 通道图", "已选" if self.third_input_var.get().strip() else "未选"), ("合并预览", "实时预览")],
            },
            "restore_bundle": {
                "title": "全类型还原识别台",
                "desc": "全类型还原不是普通出图，而是先读取可还原数据，再判断来源类型，最后导出对应原始素材。",
                "slots": [("输入文件", "已选" if self.input_var.get().strip() else "未选"), ("识别类型", self._restore_payload_label()), ("还原策略", "按嵌入数据自动选择"), ("输出", "目录型结果")],
            },
            "batch_process": {
                "title": "批量任务中心",
                "desc": f"批量处理应该以文件表、状态、失败重试为核心。{self._queue_summary_text()}",
                "slots": [("文件队列", f"{selected} 个"), ("批量动作", BATCH_ACTIONS.get(self.batch_action_var.get(), self.batch_action_var.get())), ("首尾顺序", "已显示"), ("输出目录", "批量结果")],
            },
            "video_pipeline": {
                "title": "视频流水线编排器",
                "desc": "流水线不是单个参数表：先拆帧，再逐帧处理，最后按策略导出。这里直接展示步骤节点、参数风险和最终目录。",
                "slots": [("输入视频", "已选" if self.input_var.get().strip() else "未选"), ("帧处理", PIPELINE_ACTIONS.get(self.pipeline_action_var.get(), self.pipeline_action_var.get())), ("导出", PIPELINE_EXPORTS.get(self.pipeline_export_var.get(), self.pipeline_export_var.get())), ("步骤预览", "已启用")],
            },
            "image_crop": {
                "title": "图片裁剪画布",
                "desc": "裁剪应先看框再执行。当前用左、上、右、下坐标生成裁剪框和结果预览，后续再升级为鼠标拖拽裁剪框。",
                "slots": [("原图", "已选" if self.input_var.get().strip() else "未选"), ("左/上", f"{self.image_width_var.get()} / {self.image_height_var.get()}"), ("右/下", f"{self.image_quality_var.get()} / {self.image_format_var.get()}"), ("输出", "裁剪 PNG")],
            },
            "image_rotate": {
                "title": "图片旋转预览",
                "desc": "旋转不是纯参数输入，执行前应看到方向和画面边界。当前显示原图与旋转后预览。",
                "slots": [("原图", "已选" if self.input_var.get().strip() else "未选"), ("角度", f"{self.gif_duration_var.get()}°"), ("边界", "自动扩展"), ("输出", "旋转 PNG")],
            },
            "image_mirror": {
                "title": "图片镜像预览",
                "desc": "镜像方向必须视觉确认，尤其图片里有文字时。当前显示原图与镜像后预览。",
                "slots": [("原图", "已选" if self.input_var.get().strip() else "未选"), ("方向", self.batch_action_var.get()), ("对比", "前后预览"), ("输出", "镜像 PNG")],
            },
            "image_collage": {
                "title": "拼图画布",
                "desc": f"拼图核心是素材顺序、列数和格子尺寸。{self._queue_summary_text()}",
                "slots": [("图片队列", f"{selected} 张"), ("列数", self.image_width_var.get()), ("格宽", self.image_height_var.get()), ("首尾顺序", "已显示")],
            },
            "image_nine_grid": {
                "title": "九宫格切图画布",
                "desc": "九宫格应在执行前看到 3×3 切线和编号，避免切图后才发现主体被切断。",
                "slots": [("原图", "已选" if self.input_var.get().strip() else "未选"), ("切线", "3×3"), ("间隙", f"{self.image_width_var.get()}px"), ("输出", "9 张图")],
            },
            "image_stitch": {
                "title": "长图拼接画布",
                "desc": f"长图拼接需要先确认顺序和方向。{self._queue_summary_text()}",
                "slots": [("图片队列", f"{selected} 张"), ("方向", self.batch_action_var.get()), ("统一宽度", self.image_width_var.get()), ("首尾顺序", "已显示")],
            },
            "image_batch_rename": {
                "title": "文件重命名映射表",
                "desc": "批量重命名会直接改文件名，必须先看到原文件名、新文件名和冲突风险，而不是只填几个数字。",
                "slots": [("输入目录", "已选" if self.input_var.get().strip() else "未选"), ("前缀", self.text_entry.get("1.0", "end").strip() or "img_"), ("起始/位数", f"{self.image_width_var.get()} / {self.image_height_var.get()}"), ("预览", "已启用")],
            },
            "image_batch_suffix": {
                "title": "后缀改名风险表",
                "desc": "改后缀不是格式转换。这里先展示匹配数量、目标后缀和冲突风险，避免误以为图片被重新编码。",
                "slots": [("输入目录", "已选" if self.input_var.get().strip() else "未选"), ("旧后缀", f".{self.batch_action_var.get()}"), ("新后缀", f".{self.pipeline_export_var.get()}"), ("预览", "已启用")],
            },
            "video_to_gif": {
                "title": "视频转 GIF 工作台",
                "desc": "视频转 GIF 的关键是帧率、尺寸和时长。高帧率更流畅但体积暴涨，建议先试 10–15 FPS、宽度 480。下方进度条可直接框选截取区间。",
                "slots": [("源视频", "已选" if self.input_var.get().strip() else "未选"), ("帧率", f"{self.video_fps_var.get()} FPS"), ("宽度", f"{self.video_width_var.get()} px"), ("时长", f"{self.video_duration_var.get()} s")],
            },
            "video_to_images": {
                "title": "视频拆帧工作台",
                "desc": "拆帧把视频逐帧导出为图片序列，帧率决定密度：1 FPS 适合缩略图，25 FPS 几乎逐帧。输出到以视频名命名的子目录。",
                "slots": [("源视频", "已选" if self.input_var.get().strip() else "未选"), ("抽帧频率", f"{self.video_fps_var.get()} FPS"), ("宽度", f"{self.video_width_var.get()} px"), ("输出", "frames 子目录")],
            },
            "images_to_video": {
                "title": "图片序列转视频工作台",
                "desc": "把多张图片按顺序排列成视频。FPS 决定播放速度，图片尺寸建议一致或统一宽度。顺序可在下方文件队列拖动调整。",
                "slots": [("图片队列", f"{selected} 张"), ("帧率", f"{self.video_fps_var.get()} FPS"), ("宽度", f"{self.video_width_var.get()} px"), ("编码", "H.264 MP4")],
            },
            "trim_video": {
                "title": "视频截取工作台",
                "desc": "截取是时间轴上的片段，用开始秒数和时长定位（支持小数）。下方进度条可直接框选区间，注意结尾不要超出视频总时长。",
                "slots": [("源视频", "已选" if self.input_var.get().strip() else "未选"), ("开始", f"{self.video_start_var.get()} s"), ("时长", f"{self.video_duration_var.get()} s"), ("宽度", f"{self.video_width_var.get()} px")],
            },
            "video_compress": {
                "title": "视频压缩工作台",
                "desc": "压缩靠降低分辨率与帧率实现：宽度越小、帧率越低，体积越小。需要更强压缩可在批量/流水线里进一步控制参数。",
                "slots": [("源视频", "已选" if self.input_var.get().strip() else "未选"), ("目标帧率", f"{self.video_fps_var.get()} FPS"), ("最大宽度", f"{self.video_width_var.get()} px"), ("策略", "重编码瘦身")],
            },
            "video_replace_audio": {
                "title": "替换音轨工作台",
                "desc": "用一首音频替换原视频声音，或选择静音。新音频长度建议≥视频时长，以免结尾无声音；支持 MP3/WAV 等常见格式。",
                "slots": [("视频", "已选" if self.input_var.get().strip() else "未选"), ("新音频", "已选" if self.second_input_var.get().strip() else "未选"), ("策略", "替换 / 静音"), ("输出", "新音轨 MP4")],
            },
            "images_to_gif": {
                "title": "图片合成 GIF 工作台",
                "desc": "把多张图片按顺序排列成 GIF。帧间隔决定播放速度，间隔越小越流畅但体积越大。顺序可在文件队列调整，循环次数控制是否反复播放。",
                "slots": [("图片队列", f"{selected} 张"), ("帧间隔", f"{self.gif_duration_var.get()} ms"), ("循环", f"{self.gif_loop_var.get()} 次" if self.gif_loop_var.get() != "0" else "无限"), ("编码", "GIF")],
            },
            "gif_to_images": {
                "title": "GIF 拆帧工作台",
                "desc": "把 GIF 的每一帧导出为图片序列，输出到以 GIF 名命名的子目录。适合从动图里提取单帧或做二次编辑。",
                "slots": [("GIF", "已选" if self.input_var.get().strip() else "未选"), ("输出", "frames 子目录"), ("方式", "逐帧导出"), ("数量", "总帧数")],
            },
            "gif_compress": {
                "title": "GIF 压缩工作台",
                "desc": "压缩靠降低分辨率实现：宽度越小体积越小。需要更强压缩可配合减少颜色或调整帧间隔。",
                "slots": [("GIF", "已选" if self.input_var.get().strip() else "未选"), ("最大宽度", f"{self.video_width_var.get()} px"), ("策略", "重编码瘦身"), ("输出", "压缩 GIF")],
            },
            "gif_extract_frame": {
                "title": "GIF 提取指定帧工作台",
                "desc": "在时间轴上选好目标帧（也可输入帧序号），把这单帧导出为 PNG。下方时间轴点击即选中，当前帧号会实时显示。",
                "slots": [("GIF", "已选" if self.input_var.get().strip() else "未选"), ("目标帧", f"#{self._gif_current_frame_index + 1}"), ("时间轴", "点选帧"), ("输出", "单帧 PNG")],
            },
            "gif_resize": {
                "title": "GIF 改尺寸工作台",
                "desc": "把整段 GIF 逐帧缩放为目标宽度，保持原始帧节奏。宽度越小体积越小，注意人物/文字可能被压扁。",
                "slots": [("GIF", "已选" if self.input_var.get().strip() else "未选"), ("目标宽度", f"{self.video_width_var.get()} px"), ("策略", "逐帧缩放"), ("输出", "改尺寸 GIF")],
            },
            "gif_to_video": {
                "title": "GIF 转视频工作台",
                "desc": "把 GIF 转成可播的 MP4，便于发到不支持动图的平台。帧率与宽度决定清晰度，通常沿用原 GIF 节奏即可。",
                "slots": [("GIF", "已选" if self.input_var.get().strip() else "未选"), ("帧率", f"{self.video_fps_var.get()} FPS"), ("宽度", f"{self.video_width_var.get()} px"), ("输出", "MP4")],
            },
            "video_thumbnail": {
                "title": "视频截图工作台",
                "desc": "在视频时间轴上标记若干截图点（可一次多张），逐点导出静态图。宽度参数控制截图清晰度，点位可在下方列表增删。",
                "slots": [("视频", "已选" if self.input_var.get().strip() else "未选"), ("截图点", f"{len(self._video_thumbnail_points)} 个"), ("宽度", f"{self.video_width_var.get()} px"), ("输出", "JPG/PNG")],
            },
            "video_rotate": {
                "title": "视频旋转工作台",
                "desc": "按 90° 倍数旋转视频画面，旋转后画面边界自动扩展。需要翻转（镜像）请用对应的镜像工具。",
                "slots": [("视频", "已选" if self.input_var.get().strip() else "未选"), ("角度", self.batch_action_var.get() or "90"), ("策略", "重编码旋转"), ("输出", "旋转 MP4")],
            },
        }
        return configs.get(mode)

    def _sync_mode_fit_panel(self) -> None:
        if not hasattr(self, "mode_fit_frame"):
            return
        config = self._mode_fit_config()
        if not config:
            self.mode_fit_frame.grid_remove()
            if hasattr(self, "channel_preview_frame"):
                self.channel_preview_frame.grid_remove()
            if hasattr(self, "dual_preview_frame"):
                self.dual_preview_frame.grid_remove()
            if hasattr(self, "image_edit_preview_frame"):
                self.image_edit_preview_frame.grid_remove()
            if hasattr(self, "layout_preview_frame"):
                self.layout_preview_frame.grid_remove()
            if hasattr(self, "pipeline_preview_frame"):
                self.pipeline_preview_frame.grid_remove()
            if hasattr(self, "restore_flow_frame"):
                self.restore_flow_frame.grid_remove()
            if hasattr(self, "file_batch_preview_frame"):
                self.file_batch_preview_frame.grid_remove()
            if hasattr(self, "encode_preview_frame"):
                self.encode_preview_frame.grid_remove()
            if hasattr(self, "decode_diagnose_frame"):
                self.decode_diagnose_frame.grid_remove()
            if hasattr(self, "hide_text_capacity_frame"):
                self.hide_text_capacity_frame.grid_remove()
            if hasattr(self, "split_options_frame"):
                self.split_options_frame.grid_remove()
            return

        self.mode_fit_frame.grid()
        self.mode_fit_title.configure(text=config["title"])
        self.mode_fit_desc.configure(text=config["desc"])
        for child in self.mode_fit_slots.winfo_children():
            child.destroy()
        for index, (label, value) in enumerate(config.get("slots", [])):
            self.mode_fit_slots.grid_columnconfigure(index, weight=1)
            filled = "未选" not in value and "待补" not in value and "待生成" not in value
            slot = ctk.CTkFrame(
                self.mode_fit_slots,
                fg_color=COLOR["card"] if filled else COLOR["info_bg"],
                corner_radius=RADIUS["md"],
                border_width=1,
                border_color=COLOR["success_border"] if filled else COLOR["border_light"],
            )
            slot.grid(row=0, column=index, sticky="ew", padx=(0 if index == 0 else SP["xs"], 0))
            ctk.CTkLabel(slot, text=label, text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            ctk.CTkLabel(slot, text=value, text_color=COLOR["text_success"] if filled else COLOR["text_hint"], font=(*FONT, 11, "bold"), anchor="w").grid(row=1, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))
        self._sync_channel_preview_panel()
        self._sync_dual_preview_panel()
        self._sync_image_edit_preview_panel()
        self._sync_layout_preview_panel()
        self._sync_pipeline_preview_panel()
        self._sync_restore_flow_panel()
        self._sync_file_batch_preview_panel()
        self._sync_encode_preview_panel()
        self._sync_decode_diagnose_panel()
        self._sync_hide_text_panel()
        self._sync_split_options_panel()

        if mode == "phantom":
            self.phantom_controls_frame.grid()
            self.phantom_intensity_slider.set(self._phantom_intensity_value())
            self.phantom_intensity_value_label.configure(text=f"{self._phantom_intensity_value():.1f}x")
            self._render_phantom_result_preview()
        else:
            self.phantom_controls_frame.grid_remove()

    def _sync_encode_preview_panel(self) -> None:
        if not hasattr(self, "encode_preview_frame"):
            return
        if self.mode_var.get() != "encode":
            self.encode_preview_frame.grid_remove()
            return
        self.encode_preview_frame.grid()
        self._update_encode_estimate()
        ready = bool(self.input_var.get().strip()) and bool(self.key_var.get().strip())
        self.encode_try_restore_button.configure(state="normal" if ready else "disabled")
        if not ready:
            self._encode_restore_result_var.set("")
        elif not self._encode_restore_result_var.get():
            self._encode_restore_result_var.set("填好密钥后点“一键试还原”验证可还原性。")

    def _update_encode_estimate(self) -> None:
        if not hasattr(self, "encode_preview_frame"):
            return
        if self.mode_var.get() != "encode":
            return
        path = self.input_var.get().strip()
        try:
            block_size = self._safe_int(self.block_var.get(), 16)
            rounds = self._safe_int(self.rounds_var.get(), 3)
        except Exception:
            block_size, rounds = 16, 3
        if not path or not Path(path).exists():
            self._encode_estimate_var.set("导入图片后预估混淆强度。")
            return
        try:
            with Image.open(path) as im:
                width, height = im.size
            est = estimate_confuse_strength(block_size, rounds, width, height)
            self._encode_estimate_var.set(
                f"原图 {width}×{height} → 输出同尺寸 PNG；"
                f"分块 {est['block_count']} 个 · 总混洗 {est['total_ops']} 次 · 强度：{est['level_text']}"
            )
        except Exception as exc:
            self._encode_estimate_var.set(f"无法读取图片尺寸：{exc}")

    def _on_try_restore(self) -> None:
        path = self.input_var.get().strip()
        key = self.key_var.get()
        if not path or not Path(path).exists():
            self._encode_restore_result_var.set("请先选择一张原图。")
            return
        if not key:
            self._encode_restore_result_var.set("请先填写密钥再试还原。")
            return
        block_size = self._safe_int(self.block_var.get(), 16)
        rounds = self._safe_int(self.rounds_var.get(), 3)
        if block_size < 2 or rounds < 1:
            self._encode_restore_result_var.set("分块需 ≥2、轮数需 ≥1。")
            return
        self.encode_try_restore_button.configure(state="disabled")
        self._encode_restore_result_var.set("正在验证可逆性…")
        threading.Thread(
            target=self._run_try_restore,
            args=(path, key, block_size, rounds),
            daemon=True,
        ).start()

    def _run_try_restore(self, path: str, key: str, block_size: int, rounds: int) -> None:
        try:
            result = verify_confuse_reversible(path, key=key, block_size=block_size, rounds=rounds)
            if result["identical"]:
                msg = f"✓ 可逆：还原像素 100% 一致（差异 {result['diff_pixels']}）。"
            elif result["diff_pixels"] < 0:
                msg = "✗ 还原后尺寸不一致，参数或图片异常。"
            else:
                msg = f"✗ 不可逆：还原有 {result['diff_pixels']} 个像素差异，请检查密钥/参数。"
            self._encode_restore_path = result["restored_path"]
        except Exception as exc:
            msg = f"试还原失败：{exc}"
            self._encode_restore_path = ""
        self.after(0, lambda: self._finish_try_restore(msg))

    def _finish_try_restore(self, msg: str) -> None:
        self._encode_restore_result_var.set(msg)
        ready = bool(self.input_var.get().strip()) and bool(self.key_var.get().strip())
        self.encode_try_restore_button.configure(state="normal" if ready else "disabled")

    def _refresh_confuse_panels(self) -> None:
        self._update_encode_estimate()
        self._update_decode_diagnose()

    def _sync_decode_diagnose_panel(self) -> None:
        if not hasattr(self, "decode_diagnose_frame"):
            return
        if self.mode_var.get() != "decode":
            self.decode_diagnose_frame.grid_remove()
            return
        self.decode_diagnose_frame.grid()
        self._update_decode_diagnose()

    def _update_decode_diagnose(self) -> None:
        if not hasattr(self, "decode_diagnose_frame"):
            return
        if self.mode_var.get() != "decode":
            return
        path = self.input_var.get().strip()
        try:
            block_size = self._safe_int(self.block_var.get(), 16)
            rounds = self._safe_int(self.rounds_var.get(), 3)
        except Exception:
            block_size, rounds = 16, 3
        if not path or not Path(path).exists():
            self._decode_diagnose_var.set("导入混淆图并填写参数后显示诊断。")
            self.decode_diagnose_label.configure(text_color=COLOR["text_hint"])
            return
        try:
            result = diagnose_restore(path, key=self.key_var.get(), block_size=block_size, rounds=rounds)
            state = result.get("state", "unknown")
            if state == "match":
                color = COLOR["text_success"]
            elif state == "mismatch":
                color = COLOR["text_danger"]
            else:
                color = COLOR["text_hint"]
            self._decode_diagnose_var.set(result.get("reason", "无法诊断。"))
            self.decode_diagnose_label.configure(text_color=color)
        except Exception as exc:
            self._decode_diagnose_var.set(f"诊断失败：{exc}")
            self.decode_diagnose_label.configure(text_color=COLOR["text_danger"])

    def _refresh_hide_text_panels(self) -> None:
        if self.mode_var.get() != "hide_text":
            return
        self._update_hide_capacity()
        self._update_hide_perturb()

    def _sync_hide_text_panel(self) -> None:
        if not hasattr(self, "hide_text_capacity_frame"):
            return
        if self.mode_var.get() != "hide_text":
            self.hide_text_capacity_frame.grid_remove()
            return
        self.hide_text_capacity_frame.grid()
        self._update_hide_capacity()
        self._update_hide_perturb()

    def _update_hide_capacity(self) -> None:
        if not hasattr(self, "hide_text_capacity_frame"):
            return
        if self.mode_var.get() != "hide_text":
            return
        path = self.input_var.get().strip()
        if not path or not Path(path).exists():
            self._hide_capacity_var.set("选择载体图后显示可隐藏容量。")
            self.hide_capacity_label.configure(text_color=COLOR["text_muted"])
            return
        try:
            capacity = estimate_stego_capacity(path)
            text = self.text_entry.get("1.0", "end").strip() if hasattr(self, "text_entry") else ""
            used = len(text.encode("utf-8")) if text else 0
            if used > capacity:
                self._hide_capacity_var.set(
                    f"已用 {used} / 容量 {capacity} 字节 —— 超出 {used - capacity} 字节，请删减或换更大图！"
                )
                self.hide_capacity_label.configure(text_color=COLOR["text_danger"])
            else:
                self._hide_capacity_var.set(
                    f"可隐藏容量 {capacity} 字节；当前输入 {used} 字节（剩余 {capacity - used}）。"
                )
                self.hide_capacity_label.configure(text_color=COLOR["text_success"])
        except Exception as exc:
            self._hide_capacity_var.set(f"无法估算容量：{exc}")
            self.hide_capacity_label.configure(text_color=COLOR["text_hint"])

    def _update_hide_perturb(self) -> None:
        if not hasattr(self, "hide_text_capacity_frame"):
            return
        if self.mode_var.get() != "hide_text":
            return
        path = self.input_var.get().strip()
        text = self.text_entry.get("1.0", "end").strip() if hasattr(self, "text_entry") else ""
        if not path or not Path(path).exists() or not text:
            self.hide_perturb_preview.configure(image=None, text="输入文字后预览隐写扰动")
            self.hide_perturb_preview.configure(text_color=COLOR["text_hint"])
            return
        key = self.key_var.get()
        threading.Thread(target=self._run_hide_perturb, args=(path, text, key), daemon=True).start()

    def _run_hide_perturb(self, path: str, text: str, key: str) -> None:
        try:
            perturb = preview_stego_perturbation(path, text, key)
            perturb.thumbnail((180, 120))
            ctk_image = ctk.CTkImage(light_image=perturb, dark_image=perturb, size=perturb.size)
            self.after(0, lambda: self._finish_hide_perturb(ctk_image, None))
        except ValueError:
            self.after(0, lambda: self._finish_hide_perturb(None, "over"))
        except Exception as exc:
            self.after(0, lambda: self._finish_hide_perturb(None, f"预览失败：{exc}"))

    def _finish_hide_perturb(self, ctk_image: "ctk.CTkImage | None", error: str | None) -> None:
        if not hasattr(self, "hide_perturb_preview"):
            return
        if ctk_image is not None:
            self._hide_perturb_image = ctk_image
            self.hide_perturb_preview.configure(image=ctk_image, text="")
        else:
            self._hide_perturb_image = None
            if error == "over":
                self.hide_perturb_preview.configure(image=None, text="⚠ 文字超出容量，无法预览")
                self.hide_perturb_preview.configure(text_color=COLOR["text_danger"])
            else:
                self.hide_perturb_preview.configure(image=None, text=error or "预览失败")
                self.hide_perturb_preview.configure(text_color=COLOR["text_hint"])

    def _sync_split_options_panel(self) -> None:
        if not hasattr(self, "split_options_frame"):
            return
        if self.mode_var.get() != "split_channels":
            self.split_options_frame.grid_remove()
            return
        self.split_options_frame.grid()

    def _make_channel_thumb(self, image: Image.Image, channel: str) -> Image.Image:
        gray = image.convert("RGB").getchannel(channel)
        blank = Image.new("L", gray.size, 0)
        if channel == "R":
            colored = Image.merge("RGB", (gray, blank, blank))
        elif channel == "G":
            colored = Image.merge("RGB", (blank, gray, blank))
        else:
            colored = Image.merge("RGB", (blank, blank, gray))
        colored.thumbnail((220, 130))
        return colored

    def _load_channel_thumb_from_path(self, raw_path: str, channel: str | None = None) -> Image.Image | None:
        path = Path(raw_path.strip()) if raw_path.strip() else None
        if not path or not path.exists() or not path.is_file():
            return None
        try:
            image = Image.open(path).convert("RGB")
            if channel:
                return self._make_channel_thumb(image, channel)
            image.thumbnail((220, 130))
            return image
        except Exception:
            return None

    def _channel_preview_specs(self) -> list[tuple[str, Image.Image | None, str]]:
        mode = self.mode_var.get()
        if mode == "split_channels":
            raw = self.input_var.get().strip()
            return [
                ("R 通道预览", self._load_channel_thumb_from_path(raw, "R"), "红色亮度会输出为 R 图"),
                ("G 通道预览", self._load_channel_thumb_from_path(raw, "G"), "绿色亮度会输出为 G 图"),
                ("B 通道预览", self._load_channel_thumb_from_path(raw, "B"), "蓝色亮度会输出为 B 图"),
            ]
        if mode == "merge_channels":
            return [
                ("R 输入预览", self._load_channel_thumb_from_path(self.input_var.get()), "红通道槽"),
                ("G 输入预览", self._load_channel_thumb_from_path(self.second_input_var.get()), "绿通道槽"),
                ("B 输入预览", self._load_channel_thumb_from_path(self.third_input_var.get()), "蓝通道槽"),
                ("合并预览", self._merged_preview(), "三通道合成效果"),
            ]
        return []

    def _merged_preview(self) -> Image.Image | None:
        paths = [self.input_var.get().strip(), self.second_input_var.get().strip(), self.third_input_var.get().strip()]
        if not all(p for p in paths):
            return None
        try:
            imgs = [Image.open(p).convert("L") for p in paths]
            w = min(i.width for i in imgs)
            h = min(i.height for i in imgs)
            imgs = [i.resize((w, h), Image.Resampling.LANCZOS) for i in imgs]
            merged = Image.merge("RGB", imgs)
            merged.thumbnail((210, 126))
            return merged
        except Exception:
            return None

    def _sync_channel_preview_panel(self) -> None:
        if not hasattr(self, "channel_preview_frame"):
            return
        specs = self._channel_preview_specs()
        for child in self.channel_preview_frame.winfo_children():
            child.destroy()
        self._channel_preview_images = []
        self._channel_preview_labels = []
        if not specs:
            self.channel_preview_frame.grid_remove()
            return
        self.channel_preview_frame.grid()
        self.channel_preview_frame.grid_columnconfigure(tuple(range(len(specs))), weight=1)
        for index, (title, image, hint) in enumerate(specs):
            panel = ctk.CTkFrame(
                self.channel_preview_frame,
                fg_color=COLOR["card"],
                corner_radius=RADIUS["md"],
                border_width=1,
                border_color=COLOR["border_light"],
            )
            panel.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else SP["xs"], 0))
            ctk.CTkLabel(panel, text=title, text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            preview = ctk.CTkLabel(
                panel,
                text="待选择图片" if image is None else "",
                image=None,
                height=118,
                fg_color=COLOR["info_bg"],
                text_color=COLOR["text_hint"],
                corner_radius=RADIUS["sm"],
                font=(*FONT, 10),
            )
            preview.grid(row=1, column=0, sticky="ew", padx=SP["sm"], pady=SP["xs"])
            if image is not None:
                ctk_image = ctk.CTkImage(light_image=image.copy(), dark_image=image.copy(), size=image.size)
                self._channel_preview_images.append(ctk_image)
                preview.configure(image=ctk_image, text="")
            self._channel_preview_labels.append(preview)
            ctk.CTkLabel(panel, text=hint, text_color=COLOR["text_hint"], font=(*FONT, 9), wraplength=180, justify="left").grid(row=2, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))

    def _load_dual_thumb(self, raw_path: str, mode: str = "RGB") -> Image.Image | None:
        path = Path(raw_path.strip()) if raw_path.strip() else None
        if not path or not path.exists() or not path.is_file():
            return None
        try:
            image = Image.open(path).convert(mode)
            image.thumbnail((210, 126))
            return image
        except Exception:
            return None

    def _phantom_preview_images(self) -> list[tuple[str, Image.Image | None, str]]:
        white_path = self.input_var.get().strip()
        black_path = self.second_input_var.get().strip()
        specs: list[tuple[str, Image.Image | None, str]] = [
            ("明图", self._load_dual_thumb(white_path, "RGB"), "白底角色"),
            ("暗图", self._load_dual_thumb(black_path, "RGB"), "黑底角色"),
        ]
        try:
            try:
                intensity = max(0.0, float(self.phantom_intensity_var.get() or "1"))
            except ValueError:
                intensity = 1.0
            white_img = Image.open(white_path).convert("L")
            black_img = Image.open(black_path).convert("L").resize(white_img.size, Image.Resampling.LANCZOS)
            import numpy as np

            white = np.array(white_img, dtype=np.float32)
            black = np.array(black_img, dtype=np.float32)
            white = np.maximum(white, black)
            base_alpha = 255.0 - (white - black)
            alpha = np.clip(128.0 + intensity * (base_alpha - 128.0), 0, 255)
            color = np.zeros_like(alpha)
            visible = alpha > 0
            color[visible] = black[visible] * 255.0 / alpha[visible]
            rgba = np.dstack([
                np.clip(color, 0, 255).astype(np.uint8),
                np.clip(color, 0, 255).astype(np.uint8),
                np.clip(color, 0, 255).astype(np.uint8),
                alpha.astype(np.uint8),
            ])
            phantom = Image.fromarray(rgba, mode="RGBA")
            white_bg = Image.new("RGBA", phantom.size, (255, 255, 255, 255))
            black_bg = Image.new("RGBA", phantom.size, (0, 0, 0, 255))
            white_comp = Image.alpha_composite(white_bg, phantom).convert("RGB")
            black_comp = Image.alpha_composite(black_bg, phantom).convert("RGB")
            white_comp.thumbnail((210, 126))
            black_comp.thumbnail((210, 126))
            specs.extend([("白底效果", white_comp, "接近明图"), ("黑底效果", black_comp, "接近暗图")])
        except Exception:
            specs.extend([("白底效果", None, "双图齐全后预览"), ("黑底效果", None, "双图齐全后预览")])
        return specs

    def _prism_preview_images(self) -> list[tuple[str, Image.Image | None, str]]:
        visible_path = self.input_var.get().strip()
        hidden_path = self.second_input_var.get().strip()
        specs: list[tuple[str, Image.Image | None, str]] = [
            ("目标图", self._load_dual_thumb(visible_path, "RGB"), "正常观看主体"),
            ("伪装图", self._load_dual_thumb(hidden_path, "RGB"), "红滤镜隐藏内容"),
        ]
        try:
            visible_img = Image.open(visible_path).convert("RGB")
            hidden_img = Image.open(hidden_path).convert("RGB").resize(visible_img.size, Image.Resampling.LANCZOS)
            import numpy as np

            visible = np.array(visible_img, dtype=np.float32)
            hidden = np.array(hidden_img, dtype=np.float32)
            visible_gray = 0.299 * visible[..., 0] + 0.587 * visible[..., 1] + 0.114 * visible[..., 2]
            hidden_gray = 0.299 * hidden[..., 0] + 0.587 * hidden[..., 1] + 0.114 * hidden[..., 2]
            r = np.clip(0.45 * visible_gray + 0.55 * hidden_gray, 0, 255)
            g = np.clip(0.95 * visible_gray, 0, 255)
            b = np.clip(0.95 * visible_gray, 0, 255)
            rgb = np.stack([r, g, b], axis=-1).astype(np.uint8)
            normal = Image.fromarray(rgb, mode="RGB")
            red_filter = Image.merge("RGB", (normal.getchannel("R"), Image.new("L", normal.size, 0), Image.new("L", normal.size, 0)))
            normal.thumbnail((210, 126))
            red_filter.thumbnail((210, 126))
            specs.extend([("正常效果", normal, "肉眼主图"), ("红滤镜效果", red_filter, "隐藏内容增强")])
        except Exception:
            specs.extend([("正常效果", None, "双图齐全后预览"), ("红滤镜效果", None, "双图齐全后预览")])
        return specs

    def _dual_preview_specs(self) -> list[tuple[str, Image.Image | None, str]]:
        mode = self.mode_var.get()
        if mode == "phantom":
            return self._phantom_preview_images()
        if mode == "prism":
            return self._prism_preview_images()
        return []

    def _phantom_intensity_value(self) -> float:
        try:
            return max(0.0, float(self.phantom_intensity_var.get() or "1"))
        except ValueError:
            return 1.0

    @staticmethod
    def _checkerboard_image(size: tuple[int, int], tile: int = 16) -> "Image.Image":
        from PIL import ImageDraw

        img = Image.new("RGBA", size, (200, 200, 200, 255))
        draw = ImageDraw.Draw(img)
        for y in range(0, size[1], tile):
            for x in range(0, size[0], tile):
                if ((x // tile) + (y // tile)) % 2 == 0:
                    draw.rectangle([x, y, x + tile - 1, y + tile - 1], fill=(120, 120, 120, 255))
        return img

    def _render_phantom_result_preview(self) -> None:
        if not hasattr(self, "phantom_result_preview"):
            return
        white_path = self.input_var.get().strip()
        black_path = self.second_input_var.get().strip()
        bg = self.phantom_bg_var.get()
        if not white_path or not black_path or not Path(white_path).exists() or not Path(black_path).exists():
            self.phantom_result_preview.configure(image=None)
            self._phantom_result_preview_image = None
            self.phantom_result_preview.configure(text=f"选择双图后预览（{self._phantom_bg_label_map.get(bg, bg)}）")
            return
        try:
            intensity = self._phantom_intensity_value()
            white_img = Image.open(white_path).convert("L")
            black_img = Image.open(black_path).convert("L").resize(white_img.size, Image.Resampling.LANCZOS)
            import numpy as np

            white = np.array(white_img, dtype=np.float32)
            black = np.array(black_img, dtype=np.float32)
            white = np.maximum(white, black)
            base_alpha = 255.0 - (white - black)
            alpha = np.clip(128.0 + intensity * (base_alpha - 128.0), 0, 255)
            color = np.zeros_like(alpha)
            visible = alpha > 0
            color[visible] = black[visible] * 255.0 / alpha[visible]
            color = np.clip(color, 0, 255).astype(np.uint8)
            alpha_u8 = alpha.astype(np.uint8)
            rgba = np.dstack([color, color, color, alpha_u8])
            phantom = Image.fromarray(rgba, mode="RGBA")
            if bg == "white":
                bg_img: Image.Image = Image.new("RGBA", phantom.size, (255, 255, 255, 255))
            elif bg == "black":
                bg_img = Image.new("RGBA", phantom.size, (0, 0, 0, 255))
            else:
                bg_img = self._checkerboard_image(phantom.size, 16)
            comp = Image.alpha_composite(bg_img, phantom).convert("RGB")
            comp.thumbnail((300, 150))
            self._phantom_result_preview_image = ctk.CTkImage(light_image=comp, dark_image=comp, size=(comp.width, comp.height))
            self.phantom_result_preview.configure(image=self._phantom_result_preview_image, text="")
        except Exception:
            self.phantom_result_preview.configure(image=None)
            self._phantom_result_preview_image = None
            self.phantom_result_preview.configure(text=f"选择双图后预览（{self._phantom_bg_label_map.get(bg, bg)}）")

    def _on_phantom_intensity_change(self, value: float) -> None:
        self.phantom_intensity_var.set(f"{float(value):.1f}")
        self.phantom_intensity_value_label.configure(text=f"{float(value):.1f}x")
        self._sync_dual_preview_panel()
        self._render_phantom_result_preview()

    def _on_phantom_bg_change(self, value: str) -> None:
        self._render_phantom_result_preview()

    def _sync_dual_preview_panel(self) -> None:
        if not hasattr(self, "dual_preview_frame"):
            return
        specs = self._dual_preview_specs()
        for child in self.dual_preview_frame.winfo_children():
            child.destroy()
        self._dual_preview_images = []
        if not specs:
            self.dual_preview_frame.grid_remove()
            return
        self.dual_preview_frame.grid()
        for index, (title, image, hint) in enumerate(specs):
            panel = ctk.CTkFrame(
                self.dual_preview_frame,
                fg_color=COLOR["card"],
                corner_radius=RADIUS["md"],
                border_width=1,
                border_color=COLOR["border_light"],
            )
            panel.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else SP["xs"], 0))
            ctk.CTkLabel(panel, text=title, text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            preview = ctk.CTkLabel(
                panel,
                text="待选择图片" if image is None else "",
                image=None,
                height=118,
                fg_color=COLOR["info_bg"],
                text_color=COLOR["text_hint"],
                corner_radius=RADIUS["sm"],
                font=(*FONT, 10),
            )
            preview.grid(row=1, column=0, sticky="ew", padx=SP["sm"], pady=SP["xs"])
            if image is not None:
                ctk_image = ctk.CTkImage(light_image=image.copy(), dark_image=image.copy(), size=image.size)
                self._dual_preview_images.append(ctk_image)
                preview.configure(image=ctk_image, text="")
            ctk.CTkLabel(panel, text=hint, text_color=COLOR["text_hint"], font=(*FONT, 9), wraplength=170, justify="left").grid(row=2, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))

    def _parse_crop_box(self, size: tuple[int, int]) -> tuple[int, int, int, int] | None:
        try:
            left = int(self.image_width_var.get())
            top = int(self.image_height_var.get())
            right = int(self.image_quality_var.get())
            bottom = int(self.image_format_var.get())
        except ValueError:
            return None
        width, height = size
        left = max(0, min(left, width))
        top = max(0, min(top, height))
        right = max(0, min(right, width))
        bottom = max(0, min(bottom, height))
        if right <= left or bottom <= top:
            return None
        return left, top, right, bottom

    def _get_input_image_size(self) -> tuple[int, int] | None:
        raw = self.input_var.get().strip()
        if not raw:
            return None
        path = Path(raw)
        if not path.exists() or not path.is_file():
            return None
        try:
            with Image.open(path) as image:
                return image.size
        except Exception:
            return None

    def _crop_status_text(self) -> str:
        size = self._get_input_image_size()
        if not size:
            return "裁剪框：请先选择输入图片。"
        crop_box = self._parse_crop_box(size)
        if not crop_box:
            return f"裁剪框：坐标无效 · 原图 {size[0]}×{size[1]}"
        crop_w = crop_box[2] - crop_box[0]
        crop_h = crop_box[3] - crop_box[1]
        area_ratio = crop_w * crop_h / max(size[0] * size[1], 1) * 100
        return f"裁剪框：{crop_w}×{crop_h}px · 保留 {area_ratio:.1f}% · 原图 {size[0]}×{size[1]}"

    def _set_crop_box(self, left: int, top: int, right: int, bottom: int, message: str = "") -> None:
        self.image_width_var.set(str(left))
        self.image_height_var.set(str(top))
        self.image_quality_var.set(str(right))
        self.image_format_var.set(str(bottom))
        self.crop_status_var.set(self._crop_status_text())
        self._sync_mode_fit_panel()
        self._update_summary()
        if message:
            self.status_var.set(message)

    def _apply_crop_preset(self, preset: str) -> None:
        size = self._get_input_image_size()
        if not size:
            self.status_var.set("请先选择图片后再设置裁剪框")
            return
        width, height = size
        if preset == "full":
            box = (0, 0, width, height)
            message = "裁剪框已设为全图"
        elif preset == "center_square":
            side = min(width, height)
            left = (width - side) // 2
            top = (height - side) // 2
            box = (left, top, left + side, top + side)
            message = "裁剪框已设为居中方图"
        elif preset == "left_half":
            box = (0, 0, max(width // 2, 1), height)
            message = "裁剪框已设为左半边"
        elif preset == "right_half":
            box = (width // 2, 0, width, height)
            message = "裁剪框已设为右半边"
        else:
            return
        self._set_crop_box(*box, message=message)

    def _image_edit_specs(self) -> list[tuple[str, Image.Image | None, str]]:
        mode = self.mode_var.get()
        raw = self.input_var.get().strip()
        if mode not in ("image_crop", "image_rotate", "image_mirror") or not raw:
            return []
        path = Path(raw)
        if not path.exists() or not path.is_file():
            return []
        try:
            source = Image.open(path).convert("RGB")
        except Exception:
            return []

        original = source.copy()
        original.thumbnail((260, 150))
        if mode == "image_crop":
            marked = source.copy()
            crop_box = self._parse_crop_box(source.size)
            if crop_box:
                draw = ImageDraw.Draw(marked)
                draw.rectangle(crop_box, outline="#E53935", width=max(3, min(source.size) // 120))
                result = source.crop(crop_box)
                hint = f"{crop_box[2] - crop_box[0]}×{crop_box[3] - crop_box[1]} px"
            else:
                result = None
                hint = "坐标无效：右需大于左，下需大于上"
            marked.thumbnail((260, 150))
            if result is not None:
                result.thumbnail((260, 150))
            return [("裁剪框", marked, "红框为保留区域"), ("裁剪结果", result, hint)]

        if mode == "image_rotate":
            try:
                angle = float(self.gif_duration_var.get())
                result = source.rotate(-angle, expand=True)
                result.thumbnail((260, 150))
                return [("原图", original, f"{source.size[0]}×{source.size[1]}"), ("旋转后", result, f"{angle:g}°，自动扩展画布")]
            except ValueError:
                return [("原图", original, f"{source.size[0]}×{source.size[1]}"), ("旋转后", None, "角度需为数字")]

        direction = self.batch_action_var.get()
        if direction == "vertical":
            result = source.transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            hint = "上下镜像"
        elif direction == "both":
            result = source.transpose(Image.Transpose.FLIP_LEFT_RIGHT).transpose(Image.Transpose.FLIP_TOP_BOTTOM)
            hint = "左右 + 上下镜像"
        else:
            result = source.transpose(Image.Transpose.FLIP_LEFT_RIGHT)
            hint = "左右镜像"
        result.thumbnail((260, 150))
        return [("原图", original, f"{source.size[0]}×{source.size[1]}"), ("镜像后", result, hint)]

    def _sync_image_edit_preview_panel(self) -> None:
        if not hasattr(self, "image_edit_preview_frame"):
            return
        specs = self._image_edit_specs()
        for child in self.image_edit_preview_frame.winfo_children():
            child.destroy()
        self._image_edit_preview_images = []
        if not specs:
            self.image_edit_preview_frame.grid_remove()
            return
        self.image_edit_preview_frame.grid()
        start_row = 0
        if self.mode_var.get() == "image_crop":
            self.crop_status_var.set(self._crop_status_text())
            tool = ctk.CTkFrame(
                self.image_edit_preview_frame,
                fg_color=COLOR["card_alt"],
                corner_radius=RADIUS["md"],
                border_width=1,
                border_color=COLOR["border_light"],
            )
            tool.grid(row=0, column=0, columnspan=2, sticky="ew", pady=(0, SP["xs"]))
            tool.grid_columnconfigure(0, weight=1)
            ctk.CTkLabel(
                tool,
                textvariable=self.crop_status_var,
                text_color=COLOR["text_muted"],
                font=(*FONT, 10, "bold"),
                anchor="w",
            ).grid(row=0, column=0, sticky="ew", padx=SP["sm"], pady=SP["xs"])
            action_row = ctk.CTkFrame(tool, fg_color="transparent")
            action_row.grid(row=0, column=1, sticky="e", padx=SP["sm"], pady=SP["xs"])
            for index, (label, preset) in enumerate((("全图", "full"), ("居中方图", "center_square"), ("左半", "left_half"), ("右半", "right_half"))):
                ctk.CTkButton(
                    action_row,
                    text=label,
                    width=58 if index else 48,
                    height=24,
                    fg_color=COLOR["btn_secondary"] if index else COLOR["sidebar_hover"],
                    text_color=COLOR["text"] if index else COLOR["text_on_primary"],
                    hover_color=COLOR["btn_secondary_hover"] if index else COLOR["btn_dark_hover"],
                    command=lambda p=preset: self._apply_crop_preset(p),
                ).grid(row=0, column=index, padx=(0 if index == 0 else 4, 0))
            start_row = 1
        for index, (title, image, hint) in enumerate(specs):
            panel = ctk.CTkFrame(
                self.image_edit_preview_frame,
                fg_color=COLOR["card"],
                corner_radius=RADIUS["md"],
                border_width=1,
                border_color=COLOR["border_light"],
            )
            panel.grid(row=start_row, column=index, sticky="nsew", padx=(0 if index == 0 else SP["xs"], 0))
            ctk.CTkLabel(panel, text=title, text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            preview = ctk.CTkLabel(
                panel,
                text="待设置有效参数" if image is None else "",
                image=None,
                height=136,
                fg_color=COLOR["info_bg"],
                text_color=COLOR["text_hint"],
                corner_radius=RADIUS["sm"],
                font=(*FONT, 10),
            )
            preview.grid(row=1, column=0, sticky="ew", padx=SP["sm"], pady=SP["xs"])
            if image is not None:
                ctk_image = ctk.CTkImage(light_image=image.copy(), dark_image=image.copy(), size=image.size)
                self._image_edit_preview_images.append(ctk_image)
                preview.configure(image=ctk_image, text="")
            ctk.CTkLabel(panel, text=hint, text_color=COLOR["text_hint"], font=(*FONT, 9), wraplength=240, justify="left").grid(row=2, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))

    def _load_layout_images(self, limit: int = 12) -> list[Image.Image]:
        images: list[Image.Image] = []
        for raw in self._multi_input_paths[:limit]:
            path = Path(raw)
            if not path.exists() or not path.is_file():
                continue
            try:
                images.append(Image.open(path).convert("RGB"))
            except Exception:
                continue
        return images

    def _make_collage_preview(self) -> tuple[Image.Image | None, str]:
        images = self._load_layout_images()
        if not images:
            return None, "请至少选择 2 张图片"
        try:
            cols = max(1, int(self.image_width_var.get()))
        except ValueError:
            cols = 2
        cols = min(cols, 6)
        rows = (len(images) + cols - 1) // cols
        cell_w, cell_h = 120, 90
        canvas = Image.new("RGB", (cols * cell_w, max(1, rows) * cell_h), (242, 246, 242))
        draw = ImageDraw.Draw(canvas)
        for index, image in enumerate(images):
            thumb = image.copy()
            thumb.thumbnail((cell_w - 14, cell_h - 20))
            x = (index % cols) * cell_w + (cell_w - thumb.width) // 2
            y = (index // cols) * cell_h + 10
            draw.rectangle((index % cols * cell_w + 4, index // cols * cell_h + 4, (index % cols + 1) * cell_w - 4, (index // cols + 1) * cell_h - 4), outline=(210, 224, 214), width=2)
            canvas.paste(thumb, (x, y))
            draw.text((index % cols * cell_w + 9, index // cols * cell_h + 7), str(index + 1), fill=(20, 40, 32))
        canvas.thumbnail((540, 260))
        return canvas, f"{len(images)} 张 · {cols} 列 · {rows} 行"

    def _make_nine_grid_preview(self) -> tuple[Image.Image | None, str]:
        raw = self.input_var.get().strip()
        if not raw:
            return None, "请选择原图"
        path = Path(raw)
        if not path.exists() or not path.is_file():
            return None, "输入图片不存在"
        try:
            image = Image.open(path).convert("RGB")
        except Exception:
            return None, "当前文件不可预览"
        image.thumbnail((360, 260))
        draw = ImageDraw.Draw(image)
        w, h = image.size
        for i in (1, 2):
            x = round(w * i / 3)
            y = round(h * i / 3)
            draw.line((x, 0, x, h), fill=(229, 57, 53), width=2)
            draw.line((0, y, w, y), fill=(229, 57, 53), width=2)
        for row in range(3):
            for col in range(3):
                draw.text((col * w / 3 + 8, row * h / 3 + 8), str(row * 3 + col + 1), fill=(20, 40, 32))
        return image, f"输出 9 张 · 单格约 {w // 3}×{h // 3} 预览像素"

    def _make_stitch_preview(self) -> tuple[Image.Image | None, str]:
        images = self._load_layout_images()
        if not images:
            return None, "请至少选择 2 张图片"
        direction = self.batch_action_var.get() if self.batch_action_var.get() in ("vertical", "horizontal") else "vertical"
        thumbs: list[Image.Image] = []
        for image in images:
            thumb = image.copy()
            if direction == "vertical":
                thumb.thumbnail((180, 90))
            else:
                thumb.thumbnail((120, 160))
            thumbs.append(thumb)
        gap = 8
        if direction == "vertical":
            width = max(t.width for t in thumbs) + 24
            height = sum(t.height for t in thumbs) + gap * (len(thumbs) - 1) + 24
            canvas = Image.new("RGB", (width, height), (242, 246, 242))
            y = 12
            for index, thumb in enumerate(thumbs):
                x = (width - thumb.width) // 2
                canvas.paste(thumb, (x, y))
                ImageDraw.Draw(canvas).text((8, y + 4), str(index + 1), fill=(20, 40, 32))
                y += thumb.height + gap
        else:
            width = sum(t.width for t in thumbs) + gap * (len(thumbs) - 1) + 24
            height = max(t.height for t in thumbs) + 24
            canvas = Image.new("RGB", (width, height), (242, 246, 242))
            x = 12
            for index, thumb in enumerate(thumbs):
                y = (height - thumb.height) // 2
                canvas.paste(thumb, (x, y))
                ImageDraw.Draw(canvas).text((x + 4, 8), str(index + 1), fill=(20, 40, 32))
                x += thumb.width + gap
        canvas.thumbnail((540, 260))
        return canvas, f"{len(thumbs)} 张 · {'纵向' if direction == 'vertical' else '横向'}拼接"

    def _layout_preview_spec(self) -> tuple[Image.Image | None, str] | None:
        mode = self.mode_var.get()
        if mode == "image_collage":
            return self._make_collage_preview()
        if mode == "image_nine_grid":
            return self._make_nine_grid_preview()
        if mode == "image_stitch":
            return self._make_stitch_preview()
        return None

    def _sync_layout_preview_panel(self) -> None:
        if not hasattr(self, "layout_preview_frame"):
            return
        for child in self.layout_preview_frame.winfo_children():
            child.destroy()
        self._layout_preview_images = []
        spec = self._layout_preview_spec()
        if not spec:
            self.layout_preview_frame.grid_remove()
            return
        image, hint = spec
        self.layout_preview_frame.grid()
        panel = ctk.CTkFrame(
            self.layout_preview_frame,
            fg_color=COLOR["card"],
            corner_radius=RADIUS["md"],
            border_width=1,
            border_color=COLOR["border_light"],
        )
        panel.grid(row=0, column=0, sticky="ew")
        ctk.CTkLabel(panel, text="排版预览", text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
        preview = ctk.CTkLabel(
            panel,
            text="待选择素材" if image is None else "",
            image=None,
            height=178,
            fg_color=COLOR["info_bg"],
            text_color=COLOR["text_hint"],
            corner_radius=RADIUS["sm"],
            font=(*FONT, 10),
        )
        preview.grid(row=1, column=0, sticky="ew", padx=SP["sm"], pady=SP["xs"])
        if image is not None:
            ctk_image = ctk.CTkImage(light_image=image.copy(), dark_image=image.copy(), size=image.size)
            self._layout_preview_images.append(ctk_image)
            preview.configure(image=ctk_image, text="")
        ctk.CTkLabel(panel, text=hint, text_color=COLOR["text_hint"], font=(*FONT, 9), wraplength=520, justify="left").grid(row=2, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))

    def _pipeline_preview_specs(self) -> list[tuple[str, str, str, str]]:
        if self.mode_var.get() != "video_pipeline":
            return []
        input_name = Path(self.input_var.get().strip()).name if self.input_var.get().strip() else "未选择视频"
        fps = self.video_fps_var.get().strip() or "-"
        width = self.video_width_var.get().strip() or "-"
        start = self.video_start_var.get().strip() or "0"
        duration = self.video_duration_var.get().strip() or "0"
        action = PIPELINE_ACTIONS.get(self.pipeline_action_var.get(), self.pipeline_action_var.get())
        export = PIPELINE_EXPORTS.get(self.pipeline_export_var.get(), self.pipeline_export_var.get())
        output_name = self.output_name_var.get().strip() or "输出目录待定"
        return [
            ("1 输入", input_name, "源视频只读取，不覆盖原文件。", "ready" if input_name != "未选择视频" else "pending"),
            ("2 拆帧", f"{start}s 起 · {duration}s · FPS {fps}", f"宽度 {width}px，生成 frames 子目录。", "ready" if fps != "-" else "pending"),
            ("3 帧处理", action, "逐帧执行当前动作；加密/隐写会使用密钥与文本参数。", "ready"),
            ("4 导出", export, f"输出到 {output_name}，同时保留 processed 子目录。", "ready" if output_name != "输出目录待定" else "pending"),
        ]

    def _sync_pipeline_preview_panel(self) -> None:
        if not hasattr(self, "pipeline_preview_frame"):
            return
        for child in self.pipeline_preview_frame.winfo_children():
            child.destroy()
        specs = self._pipeline_preview_specs()
        if not specs:
            self.pipeline_preview_frame.grid_remove()
            return
        self.pipeline_preview_frame.grid()
        for index, (title, value, hint, state) in enumerate(specs):
            panel = ctk.CTkFrame(
                self.pipeline_preview_frame,
                fg_color=COLOR["card"] if state == "ready" else COLOR["info_bg"],
                corner_radius=RADIUS["md"],
                border_width=1,
                border_color=COLOR["success_border"] if state == "ready" else COLOR["border_light"],
            )
            panel.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else SP["xs"], 0))
            ctk.CTkLabel(panel, text=title, text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            ctk.CTkLabel(panel, text=value, text_color=COLOR["text"], font=(*FONT, 11, "bold"), anchor="w", wraplength=150).grid(row=1, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))
            ctk.CTkLabel(panel, text=hint, text_color=COLOR["text_hint"], font=(*FONT, 9), anchor="w", justify="left", wraplength=155).grid(row=2, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))

    def _read_restore_payload_kind(self) -> str | None:
        raw = self.input_var.get().strip()
        if not raw:
            return None
        path = Path(raw)
        if not path.exists() or not path.is_file() or path.suffix.lower() != ".png":
            return None
        try:
            with Image.open(path) as image:
                payload_raw = image.info.get("wb_payload_v1")
            if not payload_raw:
                return None
            payload = json.loads(payload_raw)
            return str(payload.get("kind") or "") or None
        except Exception:
            return None

    def _restore_payload_label(self) -> str:
        kind = self._read_restore_payload_kind()
        labels = {"phantom": "幻影坦克", "prism": "光棱坦克", "hide_text": "隐写载体"}
        return labels.get(kind, "未识别/待选择")

    def _restore_flow_specs(self) -> list[tuple[str, str, str, str]]:
        if self.mode_var.get() != "restore_bundle":
            return []
        raw = self.input_var.get().strip()
        path = Path(raw) if raw else None
        kind = self._read_restore_payload_kind()
        readable = path is not None and path.exists() and path.is_file()
        kind_label = self._restore_payload_label()
        if kind == "phantom":
            output_hint = "输出：白底图、黑底图"
        elif kind == "prism":
            output_hint = "输出：可见底图、隐藏图"
        elif kind == "hide_text":
            output_hint = "输出：原始载体图"
        else:
            output_hint = "无法预判输出，执行时会给出错误原因"
        return [
            ("1 扫描文件", path.name if readable else "未选择有效 PNG", "只读取 PNG 元数据，不修改原图。", "ready" if readable else "pending"),
            ("2 读取还原包", "已找到" if kind else "未找到", "需要本工具新版写入的 wb_payload_v1。", "ready" if kind else "pending"),
            ("3 判断类型", kind_label, "根据嵌入 kind 自动选择还原策略。", "ready" if kind else "pending"),
            ("4 输出内容", output_hint, "结果写入独立目录，避免覆盖输入。", "ready" if kind else "pending"),
        ]

    def _sync_restore_flow_panel(self) -> None:
        if not hasattr(self, "restore_flow_frame"):
            return
        for child in self.restore_flow_frame.winfo_children():
            child.destroy()
        specs = self._restore_flow_specs()
        if not specs:
            self.restore_flow_frame.grid_remove()
            return
        self.restore_flow_frame.grid()
        for index, (title, value, hint, state) in enumerate(specs):
            panel = ctk.CTkFrame(
                self.restore_flow_frame,
                fg_color=COLOR["card"] if state == "ready" else COLOR["info_bg"],
                corner_radius=RADIUS["md"],
                border_width=1,
                border_color=COLOR["success_border"] if state == "ready" else COLOR["border_light"],
            )
            panel.grid(row=0, column=index, sticky="nsew", padx=(0 if index == 0 else SP["xs"], 0))
            ctk.CTkLabel(panel, text=title, text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            ctk.CTkLabel(panel, text=value, text_color=COLOR["text"], font=(*FONT, 11, "bold"), anchor="w", wraplength=150).grid(row=1, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))
            ctk.CTkLabel(panel, text=hint, text_color=COLOR["text_hint"], font=(*FONT, 9), anchor="w", justify="left", wraplength=155).grid(row=2, column=0, sticky="ew", padx=SP["sm"], pady=(0, SP["xs"]))

    def _batch_file_preview_rows(self) -> tuple[list[tuple[str, str, str]], str]:
        mode = self.mode_var.get()
        if mode not in ("image_batch_rename", "image_batch_suffix"):
            return [], ""
        raw = self.input_var.get().strip()
        if not raw:
            return [], "请选择输入目录"
        folder = Path(raw)
        if not folder.exists() or not folder.is_dir():
            return [], "输入目录不存在"
        supported = {".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif"}
        rows: list[tuple[str, str, str]] = []
        conflicts = 0
        if mode == "image_batch_rename":
            prefix = self.text_entry.get("1.0", "end").strip() or "img_"
            start = max(1, self._safe_int(self.image_width_var.get(), 1))
            padding = min(max(1, self._safe_int(self.image_height_var.get(), 3)), 8)
            files = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() in supported], key=lambda p: p.name.lower())
            for index, path in enumerate(files):
                target_name = f"{prefix}{start + index:0{padding}d}{path.suffix.lower()}"
                target = path.with_name(target_name)
                status = "冲突" if target.exists() and target.name != path.name else "可改名"
                conflicts += 1 if status == "冲突" else 0
                if len(rows) < 6:
                    rows.append((path.name, target_name, status))
            return rows, f"匹配 {len(files)} 个文件 · 冲突 {conflicts} 个 · 仅预览前 {min(len(files), 6)} 个"
        old_ext = "." + (self.batch_action_var.get().strip().lower().lstrip(".") or "png")
        new_ext = "." + (self.pipeline_export_var.get().strip().lower().lstrip(".") or "jpg")
        files = sorted([p for p in folder.iterdir() if p.is_file() and p.suffix.lower() == old_ext], key=lambda p: p.name.lower())
        for path in files:
            target_name = f"{path.stem}{new_ext}"
            target = path.with_name(target_name)
            status = "冲突" if target.exists() and target.name != path.name else "只改后缀"
            conflicts += 1 if status == "冲突" else 0
            if len(rows) < 6:
                rows.append((path.name, target_name, status))
        return rows, f"匹配 {len(files)} 个 {old_ext} 文件 · 冲突 {conflicts} 个 · 注意：不重新编码"

    def _sync_file_batch_preview_panel(self) -> None:
        if not hasattr(self, "file_batch_preview_frame"):
            return
        for child in self.file_batch_preview_frame.winfo_children():
            child.destroy()
        rows, summary = self._batch_file_preview_rows()
        queue_modes = {"batch_process", "image_collage", "image_stitch"}
        if self.mode_var.get() in queue_modes and self._multi_input_paths:
            self.file_batch_preview_frame.grid()
            panel = ctk.CTkFrame(
                self.file_batch_preview_frame,
                fg_color=COLOR["card"],
                corner_radius=RADIUS["md"],
                border_width=1,
                border_color=COLOR["border_light"],
            )
            panel.grid(row=0, column=0, sticky="ew")
            panel.grid_columnconfigure(0, weight=0)
            panel.grid_columnconfigure(1, weight=1)
            panel.grid_columnconfigure(2, weight=0)
            panel.grid_columnconfigure(3, weight=0)
            ctk.CTkLabel(panel, text="队列顺序预览", text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, columnspan=2, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            action_row = ctk.CTkFrame(panel, fg_color="transparent")
            action_row.grid(row=0, column=2, columnspan=2, sticky="e", padx=SP["sm"], pady=(SP["xs"], 0))
            ctk.CTkButton(action_row, text="按名排序", width=68, height=24, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._sort_multi_input_queue).grid(row=0, column=0, padx=(0, 4))
            ctk.CTkButton(action_row, text="反转", width=48, height=24, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._reverse_multi_input_queue).grid(row=0, column=1, padx=(0, 4))
            ctk.CTkButton(action_row, text="撤销", width=48, height=24, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=self._undo_queue_change).grid(row=0, column=2, padx=(0, 4))
            ctk.CTkButton(action_row, text="清空", width=48, height=24, fg_color=COLOR["sidebar_hover"], hover_color=COLOR["btn_dark_hover"], command=self._clear_multi_input_queue).grid(row=0, column=3)
            self._build_queue_health_card(panel, 1, 4)
            for col, header in enumerate(("序号", "文件名", "状态", "操作")):
                ctk.CTkLabel(panel, text=header, text_color=COLOR["text_hint"], font=(*FONT, 9, "bold")).grid(row=2, column=col, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            self._batch_row_status_labels = []
            for row_index, raw_path in enumerate(self._multi_input_paths[:6], start=3):
                item_index = row_index - 3
                path = Path(raw_path)
                result = self._batch_results.get(item_index)
                if result:
                    state = "✓ 成功" if result["status"] == "ok" else "✗ 失败"
                    color = COLOR["text_success"] if result["status"] == "ok" else COLOR["text_danger"]
                else:
                    state = "可用" if path.exists() else "缺失"
                    color = COLOR["text_danger"] if state == "缺失" else COLOR["text"]
                ctk.CTkLabel(panel, text=f"#{row_index - 2}", text_color=COLOR["text_hint"], font=(*FONT, 9), anchor="w").grid(row=row_index, column=0, sticky="ew", padx=SP["sm"], pady=1)
                ctk.CTkLabel(panel, text=path.name, text_color=COLOR["text"], font=(*FONT, 9), anchor="w", wraplength=220).grid(row=row_index, column=1, sticky="ew", padx=SP["sm"], pady=1)
                status_label = ctk.CTkLabel(panel, text=state, text_color=color, font=(*FONT, 9, "bold"), anchor="w", wraplength=220)
                status_label.grid(row=row_index, column=2, sticky="ew", padx=SP["sm"], pady=1)
                self._batch_row_status_labels.append((item_index, status_label))
                if result and result["status"] == "fail" and result.get("reason"):
                    status_label.configure(text=f"✗ {result['reason'][:28]}")
                row_actions = ctk.CTkFrame(panel, fg_color="transparent")
                row_actions.grid(row=row_index, column=3, sticky="e", padx=SP["sm"], pady=1)
                ctk.CTkButton(row_actions, text="上", width=28, height=22, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda i=item_index: self._move_multi_input_item(i, -1)).grid(row=0, column=0, padx=(0, 3))
                ctk.CTkButton(row_actions, text="下", width=28, height=22, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], command=lambda i=item_index: self._move_multi_input_item(i, 1)).grid(row=0, column=1, padx=(0, 3))
                ctk.CTkButton(row_actions, text="移除", width=42, height=22, fg_color=COLOR["card_danger"], text_color=COLOR["text_danger"], hover_color=COLOR["danger_border"], command=lambda i=item_index: self._remove_multi_input_item(i)).grid(row=0, column=2)
            if len(self._multi_input_paths) > 6:
                ctk.CTkLabel(panel, text=f"仅显示前 6 项；共 {len(self._multi_input_paths)} 项。", text_color=COLOR["text_hint"], font=(*FONT, 9)).grid(row=9, column=0, columnspan=4, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
            ctk.CTkLabel(panel, text=self._queue_summary_text(), text_color=COLOR["text_hint"], font=(*FONT, 9), anchor="w", justify="left").grid(row=10, column=0, columnspan=4, sticky="ew", padx=SP["sm"], pady=(SP["xs"], SP["xs"]))
            return
        if self.mode_var.get() not in ("image_batch_rename", "image_batch_suffix"):
            self.file_batch_preview_frame.grid_remove()
            return
        self.file_batch_preview_frame.grid()
        panel = ctk.CTkFrame(
            self.file_batch_preview_frame,
            fg_color=COLOR["card"],
            corner_radius=RADIUS["md"],
            border_width=1,
            border_color=COLOR["border_light"],
        )
        panel.grid(row=0, column=0, sticky="ew")
        panel.grid_columnconfigure((0, 1, 2), weight=1)
        ctk.CTkLabel(panel, text="执行前映射预览", text_color=COLOR["text_subheading"], font=(*FONT, 10, "bold")).grid(row=0, column=0, columnspan=3, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
        for col, header in enumerate(("原文件名", "新文件名", "状态")):
            ctk.CTkLabel(panel, text=header, text_color=COLOR["text_hint"], font=(*FONT, 9, "bold")).grid(row=1, column=col, sticky="w", padx=SP["sm"], pady=(SP["xs"], 0))
        if rows:
            for row_index, row in enumerate(rows, start=2):
                for col, value in enumerate(row):
                    color = COLOR["text_danger"] if value == "冲突" else COLOR["text"]
                    ctk.CTkLabel(panel, text=value, text_color=color, font=(*FONT, 9), anchor="w", wraplength=190).grid(row=row_index, column=col, sticky="ew", padx=SP["sm"], pady=1)
        else:
            ctk.CTkLabel(panel, text=summary or "暂无可预览文件", text_color=COLOR["text_hint"], font=(*FONT, 10)).grid(row=2, column=0, columnspan=3, sticky="w", padx=SP["sm"], pady=SP["xs"])
        ctk.CTkLabel(panel, text=summary, text_color=COLOR["text_hint"], font=(*FONT, 9), anchor="w", justify="left").grid(row=9, column=0, columnspan=3, sticky="ew", padx=SP["sm"], pady=(SP["xs"], SP["xs"]))

    def _set_batch_row_status(self, item_index: int, status: str, output: str, reason: str) -> None:
        for idx, label in self._batch_row_status_labels:
            if idx == item_index:
                if status == "ok":
                    label.configure(text="✓ 成功", text_color=COLOR["text_success"])
                else:
                    label.configure(text=f"✗ {reason[:28]}", text_color=COLOR["text_danger"])
                break

    def _steg_capacity_info(self) -> dict | None:
        raw = self.input_var.get().strip()
        if not raw:
            return None
        path = Path(raw)
        if not path.exists() or not path.is_file():
            return None
        try:
            with Image.open(path) as image:
                width, height = image.size
            header_bytes = 9
            capacity = max(0, (width * height * 3) // 8 - header_bytes)
            used = len(self.text_entry.get("1.0", "end").strip().encode("utf-8")) if hasattr(self, "text_entry") else 0
            ratio = used / capacity if capacity else 1
            return {"capacity": capacity, "used": used, "ratio": ratio}
        except Exception:
            return None

    def _copy_text_result(self) -> None:
        text = self.text_result_var.get().strip()
        if not text:
            messagebox.showinfo("没有文本", "当前没有可复制的读取结果。")
            return
        self.clipboard_clear()
        self.clipboard_append(text)
        self.last_result_var.set("读取结果已复制到剪贴板。")

    def _save_text_result(self) -> None:
        text = self.text_result_var.get().strip()
        if not text:
            messagebox.showinfo("没有文本", "当前没有可保存的读取结果。")
            return
        initial_dir = self.output_dir_var.get().strip() or self.default_output_dir_var.get().strip() or str(Path.home())
        target = filedialog.asksaveasfilename(
            title="保存读取结果",
            initialdir=initial_dir,
            initialfile=f"隐藏文字_{datetime.now().strftime('%Y%m%d_%H%M%S')}.txt",
            defaultextension=".txt",
            filetypes=[("Text", "*.txt"), ("All Files", "*.*")],
        )
        if not target:
            return
        Path(target).write_text(text, encoding="utf-8")
        self.last_result_var.set(f"读取结果已保存：{target}")

    def _set_text_result(self, text: str) -> None:
        self.text_result_var.set(text)
        state = tk.NORMAL if text.strip() else tk.DISABLED
        if hasattr(self, "copy_text_result_button"):
            self.copy_text_result_button.configure(state=state)
        if hasattr(self, "save_text_result_button"):
            self.save_text_result_button.configure(state=state)
        if hasattr(self, "text_result_label"):
            self.text_result_label.configure(text_color=COLOR["text_muted"])

    def _set_text_result_error(self, text: str) -> None:
        self.text_result_var.set(text)
        if hasattr(self, "copy_text_result_button"):
            self.copy_text_result_button.configure(state=tk.DISABLED)
        if hasattr(self, "save_text_result_button"):
            self.save_text_result_button.configure(state=tk.DISABLED)
        if hasattr(self, "text_result_label"):
            self.text_result_label.configure(text_color=COLOR["text_danger"])

    def _refresh_settings_diagnostics(self) -> None:
        if not hasattr(self, "settings_diagnostics_var"):
            return
        output_dir = Path(self.default_output_dir_var.get().strip() or self.output_dir_var.get().strip() or "")
        if output_dir and str(output_dir) != ".":
            output_state = "可用" if output_dir.exists() and output_dir.is_dir() else "不存在"
            output_text = f"默认输出目录：{output_state} · {output_dir}"
        else:
            output_text = "默认输出目录：未设置，将跟随输入文件"
        ffmpeg, ffprobe = self._get_ffmpeg_tools()
        ffmpeg_text = "FFmpeg：可用" if ffmpeg and Path(ffmpeg).exists() else "FFmpeg：未检测到，视频/GIF 功能可能失败"
        ffprobe_text = "ffprobe：可用" if ffprobe and Path(ffprobe).exists() else "ffprobe：未检测到，时长/音轨检测会降级"
        history_text = f"历史记录：{len(self._history_entries)} 条 · {'启用' if self.remember_history_var.get() else '关闭'}"
        view_text = f"视图：{'暗色' if self.dark_mode_var.get() else '浅色'} · 结果目录自动打开 {'启用' if self.auto_open_var.get() else '关闭'}"
        self.settings_diagnostics_var.set("\n".join([output_text, ffmpeg_text, ffprobe_text, history_text, view_text]))
        self._refresh_home_environment()

    def _refresh_home_environment(self) -> None:
        if not hasattr(self, "home_environment_var"):
            return
        raw_output = self.default_output_dir_var.get().strip()
        if raw_output:
            output_dir = Path(raw_output)
            output_text = f"输出：{'可用' if output_dir.exists() and output_dir.is_dir() else '不存在'}"
        else:
            output_text = "输出：未设置默认目录"
        ffmpeg, ffprobe = self._get_ffmpeg_tools()
        media_state = "媒体：完整" if ffmpeg and ffprobe and Path(ffmpeg).exists() and Path(ffprobe).exists() else "媒体：部分功能可能降级"
        history_state = f"历史：{len(self._history_entries)} 条" if self.remember_history_var.get() else "历史：关闭"
        self.home_environment_var.set(f"{output_text}\n{media_state}\n{history_state}")

    def _sync_mode_ui(self) -> None:
        meta = MODE_META[self.mode_var.get()]
        self.input_label.configure(text=meta["input_label"])
        self.preview_note_var.set(meta["description"])
        self.run_button.configure(text=meta.get("action_text", "开始处理"))

        if meta["needs_second"]:
            self.second_input_label.configure(text=meta["second_label"])
            self.second_input_label.grid()
            self.second_input_row.grid()
        else:
            self.second_input_label.grid_remove()
            self.second_input_row.grid_remove()

        if self.mode_var.get() == "merge_channels":
            self.third_input_label.configure(text="B 通道图")
            self.third_input_label.grid()
            self.third_input_row.grid()
        else:
            self.third_input_label.grid_remove()
            self.third_input_row.grid_remove()

        needs_key = meta["needs_key"] or (
            self.mode_var.get() == "batch_process" and self.batch_action_var.get() in ("encode", "hide_text")
        ) or (
            self.mode_var.get() == "video_pipeline" and self.pipeline_action_var.get() in ("encode", "hide_text")
        )
        if needs_key:
            self.key_label.grid()
            self.key_row.grid()
        else:
            self.key_label.grid_remove()
            self.key_row.grid_remove()

        needs_params = meta["needs_params"] or (
            self.mode_var.get() == "batch_process" and self.batch_action_var.get() == "encode"
        ) or (
            self.mode_var.get() == "video_pipeline" and self.pipeline_action_var.get() == "encode"
        )
        if needs_params:
            self.param_label.grid()
            self.param_row.grid()
        else:
            self.param_label.grid_remove()
            self.param_row.grid_remove()

        show_gif = self.mode_var.get() in ("images_to_gif", "gif_speed", "gif_compress", "gif_merge", "gif_extract_frame", "image_rotate") or (
            self.mode_var.get() == "batch_process" and self.batch_action_var.get() in ("batch_gif_speed", "batch_gif_compress")
        )

        show_video = self.mode_var.get() in (
            "video_to_gif",
            "video_to_images",
            "images_to_video",
            "gif_to_video",
            "trim_video",
            "video_pipeline",
            "video_compress",
            "video_mute",
            "gif_compress",
            "gif_trim",
            "video_thumbnail",
            "video_concat",
            "video_rotate",
        ) or (
            self.mode_var.get() == "batch_process" and self.batch_action_var.get() in ("video_to_images", "video_to_gif", "gif_to_video", "trim_video", "batch_compress_video", "batch_mute_video", "batch_gif_compress")
        )

        show_image = False
        if self.mode_var.get() == "batch_process" and self.batch_action_var.get() in ("resize", "compress", "convert", "watermark_text"):
            show_image = True
        elif self.mode_var.get() == "video_pipeline" and self.pipeline_action_var.get() in ("resize", "compress", "convert", "watermark_text"):
            show_image = True
        elif self.mode_var.get() in ("gif_resize", "video_resize", "image_crop", "image_collage", "image_nine_grid", "image_stitch", "image_batch_rename"):
            show_image = True

        if self.mode_var.get() == "batch_process":
            self.batch_label.configure(text="批量动作")
            self.batch_menu.configure(values=list(BATCH_ACTIONS.keys()))
            self.batch_label.grid()
            self.batch_menu.grid()
        elif self.mode_var.get() == "video_rotate":
            self.batch_label.configure(text="旋转角度")
            self.batch_menu.configure(values=["90", "180", "270", "hflip", "vflip"])
            if self.batch_action_var.get() not in ("90", "180", "270", "hflip", "vflip"):
                self.batch_action_var.set("90")
            self.batch_label.grid()
            self.batch_menu.grid()
        elif self.mode_var.get() == "video_mirror":
            self.batch_label.configure(text="镜像方向")
            self.batch_menu.configure(values=["horizontal", "vertical", "both"])
            if self.batch_action_var.get() not in ("horizontal", "vertical", "both"):
                self.batch_action_var.set("horizontal")
            self.batch_label.grid()
            self.batch_menu.grid()
        elif self.mode_var.get() == "image_mirror":
            self.batch_label.configure(text="镜像方向")
            self.batch_menu.configure(values=["horizontal", "vertical", "both"])
            if self.batch_action_var.get() not in ("horizontal", "vertical", "both"):
                self.batch_action_var.set("horizontal")
            self.batch_label.grid()
            self.batch_menu.grid()
        elif self.mode_var.get() == "image_stitch":
            self.batch_label.configure(text="拼接方向")
            self.batch_menu.configure(values=["vertical", "horizontal"])
            self.batch_label.grid()
            self.batch_menu.grid()
        elif self.mode_var.get() == "image_batch_suffix":
            self.batch_label.configure(text="旧后缀")
            self.batch_menu.configure(values=["png", "jpg", "jpeg", "webp", "bmp", "gif"])
            self.batch_label.grid()
            self.batch_menu.grid()
        else:
            self.batch_label.grid_remove()
            self.batch_menu.grid_remove()

        if self.mode_var.get() == "video_pipeline":
            self.pipeline_label.configure(text="流水线动作")
            self.pipeline_menu.configure(values=list(PIPELINE_ACTIONS.keys()))
            self.pipeline_export_label.configure(text="流水线导出")
            self.pipeline_export_menu.configure(values=list(PIPELINE_EXPORTS.keys()))
            self.pipeline_label.grid()
            self.pipeline_menu.grid()
            self.pipeline_export_label.grid()
            self.pipeline_export_menu.grid()
        else:
            self.pipeline_label.grid_remove()
            self.pipeline_menu.grid_remove()
            self.pipeline_export_label.grid_remove()
            self.pipeline_export_menu.grid_remove()

        show_text = meta["needs_text"] or (
            self.mode_var.get() == "batch_process" and self.batch_action_var.get() in ("hide_text", "watermark_text")
        ) or (
            self.mode_var.get() == "video_pipeline" and self.pipeline_action_var.get() in ("hide_text", "watermark_text")
        ) or (
            self.mode_var.get() == "image_batch_rename"
        )

        self._render_presets()

        if meta["supports_output"]:
            self.output_panel.grid()
            self.output_name_entry.configure(state=tk.NORMAL)
            self.output_dir_entry.configure(state=tk.NORMAL)
            self.open_folder_button.configure(state=self.open_folder_button.cget("state"))
        else:
            self.output_panel.grid()
            self.output_name_entry.configure(state=tk.DISABLED)
            self.output_dir_entry.configure(state=tk.DISABLED)
            self.output_preview_note_var.set("本模式不写出独立文件，结果会显示在结果区或当前页面。")

        # gif_extract_frame: reuse GIF row as frame index input
        if self.mode_var.get() == "gif_extract_frame":
            self.gif_label.configure(text="帧序号（从1开始）")
            self.gif_loop_entry.grid_remove()
        else:
            self.gif_label.configure(text="帧间隔 / 循环")
            self.gif_loop_entry.grid()
        # gif_trim: video row only needs start/duration
        if self.mode_var.get() == "gif_trim":
            self.video_label.configure(text="裁剪范围")
        else:
            self.video_label.configure(text="视频参数")

        # image_rotate: reuse GIF row as angle input
        if self.mode_var.get() == "image_rotate":
            self.gif_label.configure(text="旋转角度(度)")
            try:
                float(self.gif_duration_var.get())
            except ValueError:
                self.gif_duration_var.set("90")
            self.gif_loop_entry.grid_remove()
        # image_crop: repurpose image_row as 左/上/右/下
        if self.mode_var.get() == "image_crop":
            self.image_label.configure(text="裁剪坐标（左 上 右 下）")
            self.image_format_menu.configure(values=["256", "512", "720", "1080", "1440", "2160"])
            try:
                int(self.image_width_var.get())
                int(self.image_height_var.get())
                int(self.image_quality_var.get())
                int(self.image_format_var.get())
            except ValueError:
                self.image_width_var.set("0")
                self.image_height_var.set("0")
                self.image_quality_var.set("256")
                self.image_format_var.set("256")
        else:
            self.image_label.configure(text="图片参数")
            self.image_format_menu.configure(values=["jpg", "png", "webp"])
        # image_batch_rename: text entry → prefix
        if self.mode_var.get() == "image_batch_rename":
            self.text_label.configure(text="文件名前缀")
        else:
            self.text_label.configure(text="隐藏文本")
        self._advanced_sections_state = {
            "gif": show_gif,
            "video": show_video,
            "image": show_image,
            "text": show_text,
        }
        self._sync_advanced_params_visibility(reset=True)
        self._refresh_param_feedback()

    def _fill_random_key(self) -> None:
        stamp = datetime.now().strftime("%H%M%S")
        self.key_var.set(f"img-{stamp}")
        self.last_result_var.set("已生成随机密钥。处理完成后请记住它，后续读取或还原需要用到。")

    def _select_input(self) -> None:
        if self.mode_var.get() == "batch_process":
            batch_action = self.batch_action_var.get()
            if batch_action in ("video_to_images", "video_to_gif", "trim_video", "batch_compress_video", "batch_mute_video", "batch_extract_audio"):
                paths = filedialog.askopenfilenames(title="选择输入视频", filetypes=VIDEO_TYPES)
            elif batch_action in ("gif_to_video", "batch_gif_speed", "batch_gif_compress"):
                paths = filedialog.askopenfilenames(title="选择输入 GIF", filetypes=GIF_TYPES)
            else:
                paths = filedialog.askopenfilenames(title="选择输入图片", filetypes=IMAGE_TYPES)
            if not paths:
                return
            self._multi_input_paths = list(paths)
            self._reset_queue_undo()
            src = Path(paths[0])
            self.input_var.set(" | ".join(Path(p).name for p in paths))
            if not self.output_dir_var.get().strip():
                self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
            if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
                self._set_default_output_name(src)
            self.preview_label.configure(text="已选择批量输入", image=None)
            self.last_result_var.set(f"已选择 {len(paths)} 个文件。可以开始批量处理。")
            self._update_summary()
            self._sync_mode_fit_panel()
            return
        if self.mode_var.get() == "video_pipeline":
            path = filedialog.askopenfilename(title="选择输入视频", filetypes=VIDEO_TYPES)
            if not path:
                return
            self._multi_input_paths = []
            self._reset_queue_undo()
            src = Path(path)
            self.input_var.set(str(src))
            if not self.output_dir_var.get().strip():
                self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
            if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
                self._set_default_output_name(src)
            self.preview_label.configure(text="视频文件已选择", image=None)
            self.last_result_var.set("已选择视频文件。现在可以直接运行拆帧 + 图片处理流水线。")
            self._update_summary()
            return
        if self.mode_var.get() in ("video_to_gif", "video_to_images", "trim_video", "video_compress", "video_mute", "extract_audio", "video_thumbnail", "video_rotate", "video_mirror", "video_resize", "video_replace_audio"):
            path = filedialog.askopenfilename(title="选择输入视频", filetypes=VIDEO_TYPES)
            if not path:
                return
            self._multi_input_paths = []
            self._reset_queue_undo()
            src = Path(path)
            self.input_var.set(str(src))
            if not self.output_dir_var.get().strip():
                self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
            if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
                self._set_default_output_name(src)
            self.preview_label.configure(text="视频文件已选择", image=None)
            if self.mode_var.get() == "video_to_gif":
                self.last_result_var.set("已选择视频文件。现在可以直接导出 GIF。")
            elif self.mode_var.get() == "trim_video":
                self.last_result_var.set("已选择视频文件。现在可以开始裁剪视频。")
            elif self.mode_var.get() == "video_compress":
                self.last_result_var.set("已选择视频文件。现在可以开始压缩。")
            elif self.mode_var.get() == "video_mute":
                self.last_result_var.set("已选择视频文件。现在可以导出静音版。")
            elif self.mode_var.get() == "extract_audio":
                self.last_result_var.set("已选择视频文件。现在可以提取音频。")
            else:
                self.last_result_var.set("已选择视频文件。现在可以开始拆帧。")
            self._update_summary()
            return

        # 多选 GIF（GIF 合并）
        if self.mode_var.get() == "gif_merge":
            paths = filedialog.askopenfilenames(title="选择输入的 GIF（支持多选）", filetypes=GIF_TYPES)
            if not paths:
                return
            self._multi_input_paths = list(paths)
            self._reset_queue_undo()
            src = Path(paths[0])
            self.input_var.set(" | ".join(Path(p).name for p in paths))
            if not self.output_dir_var.get().strip():
                self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
            if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
                self._set_default_output_name(src)
            self.preview_label.configure(text=f"已选择 {len(paths)} 个 GIF", image=None)
            self.last_result_var.set(f"已选择 {len(paths)} 个 GIF 文件。可以开始合并。")
            self._update_summary()
            self._refresh_special_workbench_state()
            return

        # 多选视频（视频拼接）
        if self.mode_var.get() == "video_concat":
            paths = filedialog.askopenfilenames(title="选择输入的视频（支持多选）", filetypes=VIDEO_TYPES)
            if not paths:
                return
            self._multi_input_paths = list(paths)
            self._reset_queue_undo()
            src = Path(paths[0])
            self.input_var.set(" | ".join(Path(p).name for p in paths))
            if not self.output_dir_var.get().strip():
                self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
            if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
                self._set_default_output_name(src)
            self.preview_label.configure(text=f"已选择 {len(paths)} 个视频", image=None)
            self.last_result_var.set(f"已选择 {len(paths)} 个视频文件。可以开始拼接。")
            self._refresh_video_concat_probe()
            self._update_summary()
            self._refresh_special_workbench_state()
            return

        # 目录选择（批量重命名/改后缀）
        if self.mode_var.get() in ("image_batch_rename", "image_batch_suffix"):
            path = filedialog.askdirectory(title="选择输入目录")
            if not path:
                return
            self._multi_input_paths = []
            self._reset_queue_undo()
            src = Path(path)
            self.input_var.set(str(src))
            self.output_dir_var.set(str(src))
            self.last_result_var.set("已选择目录。现在可以执行。")
            self._update_summary()
            return

        # 多选图片（拼图/长图拼接）
        if self.mode_var.get() in ("image_collage", "image_stitch"):
            paths = filedialog.askopenfilenames(title="选择输入图片（支持多选）", filetypes=IMAGE_TYPES)
            if not paths:
                return
            self._multi_input_paths = list(paths)
            self._reset_queue_undo()
            src = Path(paths[0])
            self.input_var.set(" | ".join(Path(p).name for p in paths))
            if not self.output_dir_var.get().strip():
                self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
            if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
                self._set_default_output_name(src)
            self.preview_label.configure(text=f"已选择 {len(paths)} 张图片", image=None)
            self.last_result_var.set(f"已选择 {len(paths)} 张图片。可以开始处理。")
            self._update_summary()
            self._sync_mode_fit_panel()
            return
        title = "选择输入图片"
        if self.mode_var.get() in ("images_to_gif", "images_to_video", "batch_process"):
            paths = filedialog.askopenfilenames(title=title, filetypes=IMAGE_TYPES)
            if not paths:
                return
            self._multi_input_paths = list(paths)
            self._reset_queue_undo()
            src = Path(paths[0])
            self.input_var.set(" | ".join(Path(p).name for p in paths))
            if not self.output_dir_var.get().strip():
                self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
            if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
                self._set_default_output_name(src)
            self._load_preview(src)
            if self.mode_var.get() == "batch_process":
                self.last_result_var.set(f"已选择 {len(paths)} 张图片。可以开始批量处理。")
            elif self.mode_var.get() == "images_to_video":
                self.last_result_var.set(f"已选择 {len(paths)} 张图片。现在可以直接生成视频。")
            else:
                self.last_result_var.set(f"已选择 {len(paths)} 张图片。可以直接生成 GIF。")
            self._update_summary()
            self._refresh_special_workbench_state()
            return
        filetypes = GIF_TYPES if self.mode_var.get() in ("gif_to_images", "gif_to_video", "gif_speed", "gif_compress", "gif_reverse", "gif_trim", "gif_first_frame", "gif_extract_frame", "gif_resize") else IMAGE_TYPES
        path = filedialog.askopenfilename(title=title, filetypes=filetypes)
        if not path:
            return
        self._multi_input_paths = []
        self._reset_queue_undo()
        src = Path(path)
        self.input_var.set(str(src))
        if self.mode_var.get() == "image_crop":
            try:
                with Image.open(src) as image:
                    if self._parse_crop_box(image.size) is None:
                        self._set_crop_box(0, 0, image.width, image.height)
            except Exception:
                pass
        if not self.output_dir_var.get().strip():
            self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(src.parent))
        if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
            self._set_default_output_name(src)
        self._load_preview(src)
        self._update_summary()

    def _select_second_input(self) -> None:
        if self.mode_var.get() == "video_replace_audio":
            path = filedialog.askopenfilename(title="选择音频文件", filetypes=[("音频文件", "*.mp3 *.wav *.aac *.ogg *.flac *.m4a *.wma")])
        else:
            path = filedialog.askopenfilename(title="选择第二张图", filetypes=IMAGE_TYPES)
        if path:
            self.second_input_var.set(path)
            if self.mode_var.get() == "video_replace_audio":
                self._refresh_special_workbench_state()
                self._update_summary()

    def _select_third_input(self) -> None:
        path = filedialog.askopenfilename(title="选择第三张图", filetypes=IMAGE_TYPES)
        if path:
            self.third_input_var.set(path)

    def _select_output_dir(self) -> None:
        initial = self.output_dir_var.get().strip() or str(Path.home())
        path = filedialog.askdirectory(title="选择输出目录", initialdir=initial)
        if path:
            self.output_dir_var.set(path)

    def _refresh_video_concat_probe(self, force: bool = False) -> None:
        """Probe every selected video's metadata (duration/resolution/codec/fps/audio).

        Cached: skips re-probing unless ``force`` or the queue changed.
        """
        if self.mode_var.get() != "video_concat":
            return
        paths = list(self._multi_input_paths)
        if not paths:
            self._video_concat_metas = []
            self._update_video_concat_panel()
            return
        if not force and len(self._video_concat_metas) == len(paths):
            self._update_video_concat_panel()
            return
        metas: list = []
        for p in paths:
            try:
                metas.append(probe_video_meta(p))
            except Exception as exc:  # noqa: BLE001
                metas.append({"error": str(exc), "name": Path(p).name})
        self._video_concat_metas = metas
        self._update_video_concat_panel()

    def _update_video_concat_panel(self) -> None:
        """Render per-segment info and compatibility conclusion into the panel."""
        metas = self._video_concat_metas
        lines: list = []
        for i, m in enumerate(metas, start=1):
            name = Path(self._multi_input_paths[i - 1]).name if 0 <= i - 1 < len(self._multi_input_paths) else f"#{i}"
            if m.get("error"):
                lines.append(f"{i}. {name}\n    ⚠ 读取失败：{m['error']}")
                continue
            dur = float(m.get("duration", 0.0) or 0.0)
            res = f"{int(m.get('width', 0))}×{int(m.get('height', 0))}"
            codec = (m.get("codec") or "?").lower()
            fps = float(m.get("fps", 0.0) or 0.0)
            audio = "有音轨" if m.get("has_audio") else "无声"
            lines.append(f"{i}. {name}\n    {dur:.2f}s · {res} · {codec} · {fps:.2f}fps · {audio}")
        valid = [m for m in metas if not m.get("error")]
        compat = analyze_concat_compatibility(valid)
        try:
            self.video_concat_info_box.configure(state="normal")
            self.video_concat_info_box.delete("0.0", "end")
            self.video_concat_info_box.insert("0.0", "\n".join(lines) if lines else "尚未选择视频。")
            self.video_concat_info_box.configure(state="disabled")
        except Exception:
            pass
        summary = compat["summary"]
        if not compat["consistent"] and compat["warnings"]:
            summary += "\n" + "；".join(compat["warnings"])
        self.video_concat_compat_var.set(summary)
        try:
            self.video_concat_compat_label.configure(
                text_color=COLOR["text_success"] if compat["consistent"] else COLOR["text_danger"]
            )
        except Exception:
            pass

    def _video_output_plan_text(self, mode: str) -> str:
        try:
            fps = max(1, int(self.video_fps_var.get()))
        except ValueError:
            fps = 0
        start = self._safe_float(self.video_start_var.get(), 0.0)
        duration = self._safe_float(self.video_duration_var.get(), 0.0)
        available = max(0.0, self._video_duration_seconds - start) if self._video_duration_seconds > 0 else duration
        effective_duration = min(duration, available) if duration > 0 and available > 0 else duration
        if mode == "video_to_images":
            if fps <= 0 or effective_duration <= 0:
                return "输出计划：请设置有效 FPS 和拆帧时长。"
            frame_count = max(1, int(effective_duration * fps + 0.999))
            risk = "数量偏多，建议缩短区间或降低 FPS。" if frame_count > 500 else "数量可控。"
            return (
                f"输出计划：约 {frame_count} 张 PNG\n"
                f"区间：{start:.2f}s - {start + effective_duration:.2f}s · FPS {fps}\n"
                f"命名示例：frame_000001.png ... frame_{frame_count:06d}.png\n"
                f"{risk}"
            )
        if mode == "video_to_gif":
            frame_count = max(1, int(max(effective_duration, 0.0) * max(fps, 1) + 0.999))
            return f"输出计划：约 {frame_count} 帧 GIF · 区间 {start:.2f}s - {start + max(effective_duration, 0.0):.2f}s"
        if mode == "trim_video":
            return f"输出计划：保留 {max(effective_duration, 0.0):.2f}s 视频片段。"
        if mode == "video_thumbnail":
            points = sorted(set(round(float(item), 2) for item in self._video_thumbnail_points if float(item) >= 0))
            if not points:
                point_text = f"{self._video_current_seconds:.2f}s"
                count = 1
            else:
                point_text = ", ".join(f"{point:.2f}s" for point in points[:8])
                if len(points) > 8:
                    point_text += f" ... 共 {len(points)} 个"
                count = len(points)
            output_name = self.output_name_var.get().strip() or "截图.png"
            if count > 1:
                sample = f"{Path(output_name).stem}_001.png ... {Path(output_name).stem}_{count:03d}.png"
            else:
                sample = output_name
            return (
                f"输出计划：导出 {count} 张截图\n"
                f"点位：{point_text}\n"
                f"命名：{sample}\n"
                f"宽度：{self.video_width_var.get().strip() or '-'}px"
            )
        if mode == "video_rotate":
            action = self.batch_action_var.get().strip() or "90"
            src_w = self._video_source_width
            src_h = self._video_source_height
            if action in ("90", "270"):
                size_text = f"{src_w}x{src_h} -> {src_h}x{src_w}" if src_w and src_h else "90/270 会交换宽高"
                direction = "旋转并交换画布宽高"
            elif action == "180":
                size_text = f"{src_w}x{src_h} -> {src_w}x{src_h}" if src_w and src_h else "尺寸不变"
                direction = "倒置 180°，画布尺寸不变"
            elif action == "hflip":
                size_text = f"{src_w}x{src_h} -> {src_w}x{src_h}" if src_w and src_h else "尺寸不变"
                direction = "水平翻转，文字左右会反向"
            elif action == "vflip":
                size_text = f"{src_w}x{src_h} -> {src_w}x{src_h}" if src_w and src_h else "尺寸不变"
                direction = "垂直翻转，画面上下颠倒"
            else:
                size_text = "待选择方向"
                direction = "请选择旋转方向"
            return (
                f"输出计划：{direction}\n"
                f"尺寸：{size_text}\n"
                f"FPS {fps or '-'} · 宽度参数 {self.video_width_var.get().strip() or '-'}\n"
                "说明：会重新编码为 MP4，执行前请确认方向。"
            )
        if mode == "video_mirror":
            action = self.batch_action_var.get().strip() or "horizontal"
            src_w = self._video_source_width
            src_h = self._video_source_height
            size_text = f"{src_w}x{src_h} -> {src_w}x{src_h}" if src_w and src_h else "镜像不会改变画布尺寸"
            direction_map = {
                "horizontal": "水平镜像，画面左右互换，字幕和文字会左右反向",
                "vertical": "垂直镜像，画面上下互换",
                "both": "双向镜像，相当于同时左右/上下翻转",
            }
            direction = direction_map.get(action, "请选择镜像方向")
            return (
                f"输出计划：{direction}\n"
                f"尺寸：{size_text}\n"
                f"FPS {fps or '-'} · 宽度参数 {self.video_width_var.get().strip() or '-'}\n"
                "说明：适合自拍纠正或方向特效，含文字画面请先确认可读性。"
            )
        if mode == "images_to_video":
            try:
                stay_seconds = max(0.1, float(self.video_fps_var.get() or "1"))
            except ValueError:
                stay_seconds = 1.0
            paths = [Path(item) for item in self._multi_input_paths if Path(item).exists()]
            if not paths:
                return "输出计划：请先选择图片序列。"
            total_duration = len(paths) * stay_seconds
            return (
                f"输出计划：{len(paths)} 张图片合成为约 {total_duration:.2f}s 视频\n"
                f"顺序：{paths[0].name} -> {paths[-1].name}\n"
                f"节奏：每张停留 {stay_seconds:.2f}s · 共 {total_duration:.2f}s\n"
                "说明：按当前队列顺序写入，不会重排文件。"
            )
        if mode == "video_replace_audio":
            video_duration = self._video_duration_seconds
            audio_path = Path(self.second_input_var.get().strip()) if self.second_input_var.get().strip() else None
            audio_duration = self._probe_media_duration(audio_path) if audio_path else 0.0
            if not audio_path:
                return "输出计划：请先选择要替换进去的音频文件。"
            if video_duration <= 0:
                return f"输出计划：已选择音频 {audio_path.name}，导入视频后可检查音画长度。"
            if audio_duration <= 0:
                relation = "音频时长暂时无法读取，执行时会按 FFmpeg 结果处理。"
            elif audio_duration + 0.05 < video_duration:
                relation = f"音频短 {video_duration - audio_duration:.2f}s，结尾可能变为静音/无音轨。"
            elif audio_duration > video_duration + 0.05:
                relation = f"音频长 {audio_duration - video_duration:.2f}s，超出视频部分会被截断。"
            else:
                relation = "音频与视频时长基本匹配。"
            return (
                f"输出计划：替换整条音轨\n"
                f"视频：{video_duration:.2f}s · 音频：{audio_duration:.2f}s\n"
                f"音频文件：{audio_path.name}\n"
                f"{relation}"
            )
        if mode == "video_compress":
            input_path = self._get_primary_workbench_input_path()
            original_size = input_path.stat().st_size if input_path and input_path.exists() and input_path.is_file() else 0
            width = self._safe_int(self.video_width_var.get(), 0)
            width_factor = min(max((width or 720) / 1280, 0.2), 1.5)
            fps_factor = min(max((fps or 24) / 24, 0.25), 2.0)
            estimated = original_size * width_factor * fps_factor * 0.85 if original_size else 0
            quality = "偏清晰，体积较大。" if width >= 1000 or fps >= 30 else ("小体积，运动细节会下降。" if width <= 480 or fps <= 15 else "均衡压缩。")
            size_text = self._format_size(estimated) if estimated else "待导入视频后估算"
            return (
                f"输出计划：重新编码压缩 MP4\n"
                f"目标：FPS {fps or '-'} · 宽度 {width or '保留'}px · 预计 {size_text}\n"
                f"{quality}"
            )

        if mode == "video_resize":
            sw, sh = self._video_source_width, self._video_source_height
            try:
                tw = max(64, int(self.video_width_var.get() or "0"))
            except ValueError:
                tw = 0
            try:
                th = int(self.video_height_var.get() or "0")
            except ValueError:
                th = 0
            if sw > 0 and sh > 0 and tw > 0:
                try:
                    out_w, out_h = self._compute_resize_target(sw, sh, tw, th, self.video_keep_aspect_var.get())
                except ValueError:
                    out_w, out_h = tw, (th if th > 0 else 0)
                strategy = "填充黑边（保留完整画面）" if self.video_resize_strategy_var.get() == "填充黑边" else "居中裁切（填满无黑边）"
                return (
                    f"输出计划：改分辨率导出 MP4\n"
                    f"原始 {sw}x{sh} → 目标 {out_w}x{out_h}\n"
                    f"策略：{strategy}"
                )
            return "输出计划：导入视频后显示原始尺寸与目标分辨率。"
        if mode == "video_mute":
            input_path = self._get_primary_workbench_input_path()
            has_audio = self._probe_has_audio_stream(input_path)
            audio_state = "检测到音轨，将移除音轨。" if has_audio is True else ("未检测到音轨，导出结果可能与原视频接近。" if has_audio is False else "音轨状态待检测。")
            return (
                f"输出计划：导出静音 MP4\n"
                f"视频时长：{self._video_duration_seconds:.2f}s · FPS {fps or '-'} · 宽度 {self.video_width_var.get().strip() or '-'}\n"
                f"{audio_state}"
            )
        if mode == "extract_audio":
            input_path = self._get_primary_workbench_input_path()
            has_audio = self._probe_has_audio_stream(input_path)
            fmt = self._map_audio_format(self.audio_format_var.get())
            audio_state = "检测到音轨，可导出。" if has_audio is True else ("未检测到音轨，执行可能失败或导出空文件。" if has_audio is False else "音轨状态待检测。")
            return (
                f"输出计划：提取整段音频为 {fmt.upper()}\n"
                f"音频长度：约 {self._video_duration_seconds:.2f}s\n"
                f"{audio_state}"
            )
        if mode == "gif_to_video":
            input_path = self._get_primary_workbench_input_path()
            info = self._gif_file_info(input_path) if input_path and input_path.exists() else {"frames": 0, "duration_ms": 0, "width": 0, "height": 0}
            frames = int(info.get("frames", 0))
            duration_ms = int(info.get("duration_ms", 0))
            source_size = f"{int(info.get('width', 0))}x{int(info.get('height', 0))}" if frames else "待导入 GIF"
            return (
                f"输出计划：GIF 编码为 MP4\n"
                f"源：{frames or '-'} 帧 · {duration_ms / 1000:.2f}s · {source_size}\n"
                f"目标：FPS {fps or '-'} · 宽度 {self.video_width_var.get().strip() or '-'} · 透明区域会转为普通视频背景"
            )
        if mode == "video_concat":
            n = len(self._multi_input_paths)
            if n < 2:
                return "输出计划：请至少选择 2 个视频文件。\n下方面板会列出每段时长、分辨率、编码与帧率，并自动检查兼容性。"
            width = self._safe_int(self.video_width_var.get(), 720)
            fps = max(1, self._safe_int(self.video_fps_var.get(), 24))
            valid = [m for m in self._video_concat_metas if not m.get("error")]
            compat = analyze_concat_compatibility(valid)
            if compat["consistent"]:
                return (
                    f"输出计划：{n} 段顺序合并（参数一致，直接无损拼接）\n"
                    f"统一规格：{width} 宽 · {fps}fps · H.264\n"
                    f"音轨：{'保留（含音轨段）' if any(m.get('has_audio') for m in valid) else '无音频输出'}"
                )
            return (
                f"输出计划：{n} 段顺序合并（参数不一致，将统一重编码）\n"
                f"统一规格：{width} 宽 · {fps}fps · H.264\n"
                f"兼容提示：{'; '.join(compat['warnings'])}"
            )
        return "输出计划：按当前参数导出，执行前请确认输出目录和文件名。"

    def _gif_file_info(self, path: Path) -> dict[str, float | int]:
        try:
            with Image.open(path) as image:
                frames = int(getattr(image, "n_frames", 1) or 1)
                total_ms = 0
                for frame in ImageSequence.Iterator(image):
                    total_ms += int(frame.info.get("duration", 100) or 100)
                return {
                    "frames": frames,
                    "duration_ms": total_ms or frames * 100,
                    "width": image.width,
                    "height": image.height,
                    "size": path.stat().st_size if path.exists() else 0,
                }
        except Exception:
            return {"frames": 0, "duration_ms": 0, "width": 0, "height": 0, "size": 0}

    def _gif_output_plan_text(self, mode: str) -> str:
        try:
            frame_interval = max(1, int(self.gif_duration_var.get()))
        except ValueError:
            frame_interval = 0
        try:
            target_width = max(0, int(self.video_width_var.get()))
        except ValueError:
            target_width = 0
        input_path = self._get_primary_workbench_input_path()
        info = self._gif_file_info(input_path) if input_path and input_path.exists() and input_path.suffix.lower() == ".gif" else {"frames": 0, "duration_ms": 0, "width": 0, "height": 0, "size": 0}
        frames = int(info.get("frames", 0))
        duration_ms = int(info.get("duration_ms", 0))
        duration_sec = duration_ms / 1000 if duration_ms else 0.0
        width = int(info.get("width", 0))
        height = int(info.get("height", 0))
        size = int(info.get("size", 0))

        if mode == "gif_to_images":
            if frames <= 0:
                return "输出计划：导入 GIF 后显示导出帧数和命名规则。"
            return (
                f"输出计划：导出 {frames} 张 PNG\n"
                f"命名示例：{input_path.stem}_000001.png ... {input_path.stem}_{frames:06d}.png\n"
                f"范围：当前版本导出全段 · 总时长 {duration_sec:.2f}s"
            )
        if mode == "gif_compress":
            if frames <= 0:
                return "输出计划：导入 GIF 后显示压缩档位和体积风险。"
            scale = (target_width / width) if width and target_width else 1.0
            timing_factor = max(frame_interval, 20) / 120 if frame_interval else 1.0
            estimated = size * min(max(scale, 0.1), 2.0) * min(max(timing_factor, 0.2), 2.0)
            risk = "强压缩，画质和节奏变化明显。" if target_width and width and target_width < width * 0.55 else "压缩较温和，适合优先保留观感。"
            return (
                f"输出计划：{frames} 帧 · {width}x{height} -> 宽 {target_width or width}px\n"
                f"帧间隔：{frame_interval or '原始'}ms · 预计体积约 {self._format_size(estimated)}\n"
                f"{risk}"
            )
        if mode == "gif_resize":
            target_w = self._safe_int(self.image_width_var.get(), 0)
            target_h = self._safe_int(self.image_height_var.get(), 0)
            if frames <= 0:
                return "输出计划：导入 GIF 后显示改尺寸前后对比。"
            return (
                f"输出计划：保持 {frames} 帧，尺寸 {width}x{height} -> {target_w}x{target_h}\n"
                f"帧间隔：{'保留原始' if frame_interval == 0 else str(frame_interval) + 'ms'}\n"
                "提示：当前为直接缩放，不做裁切构图。"
            )
        if mode == "gif_merge":
            paths = [Path(item) for item in self._multi_input_paths if Path(item).exists()]
            if len(paths) < 2:
                return "输出计划：请至少选择 2 个 GIF。"
            total_frames = 0
            total_ms = 0
            first_size = ""
            segments = []
            for index, path in enumerate(paths):
                gif_info = self._gif_file_info(path)
                total_frames += int(gif_info.get("frames", 0))
                total_ms += int(gif_info.get("duration_ms", 0))
                segments.append(f"#{index + 1}{int(gif_info.get('frames', 0))}帧")
                if index == 0:
                    first_size = f"{int(gif_info.get('width', 0))}x{int(gif_info.get('height', 0))}"
            interval_text = "保留原始节奏" if frame_interval == 0 else f"统一 {frame_interval}ms"
            return (
                f"输出计划：合并 {len(paths)} 个 GIF · 约 {total_frames} 帧\n"
                f"顺序：{paths[0].name} -> {paths[-1].name}\n"
                f"节奏：{interval_text} · 首个尺寸 {first_size} · 原始总时长 {total_ms / 1000:.2f}s\n"
                f"段序列：{' '.join(segments)}"
            )
        if mode == "images_to_gif":
            paths = [Path(item) for item in self._multi_input_paths if Path(item).exists()]
            if len(paths) < 2:
                return "输出计划：请至少选择 2 张图片。"
            total_duration = len(paths) * max(frame_interval, 20) / 1000
            return (
                f"输出计划：{len(paths)} 张图片合成为约 {total_duration:.2f}s GIF\n"
                f"顺序：{paths[0].name} -> {paths[-1].name}\n"
                f"节奏：每帧 {max(frame_interval, 20)}ms · 循环 {self.gif_loop_var.get().strip() or '0'}"
            )
        if mode == "gif_reverse":
            if frames <= 0:
                return "输出计划：导入 GIF 后显示首尾帧对调和倒放后时长。"
            return (
                f"输出计划：倒放 {frames} 帧 GIF\n"
                f"帧序：#{frames} -> #1 · 总时长保持 {duration_sec:.2f}s\n"
                f"尺寸：{width}x{height} · 节奏：保留原始帧间隔"
            )
        if mode == "gif_first_frame":
            if frames <= 0:
                return "输出计划：导入 GIF 后显示首帧尺寸和 PNG 输出。"
            alpha_note = "若首帧含透明通道，将尽量保留为 PNG 透明背景。"
            return (
                f"输出计划：导出首帧 PNG\n"
                f"首帧：#1 / 共 {frames} 帧 · {width}x{height}\n"
                f"来源总时长：{duration_sec:.2f}s · {alpha_note}"
            )
        if mode == "gif_extract_frame":
            points = sorted(set(self._gif_extract_frame_points))
            if points:
                point_text = ", ".join(f"#{point}" for point in points[:12])
                if len(points) > 12:
                    point_text += f" ... 共 {len(points)} 个"
                output_name = self.output_name_var.get().strip() or "抽帧.png"
                sample = f"{Path(output_name).stem}_01_frame{points[0]:03d}.png" if len(points) > 1 else output_name
                return (
                    f"输出计划：导出 {len(points)} 张指定帧 PNG\n"
                    f"点位：{point_text}\n"
                    f"命名示例：{sample}"
                )
            frame_no = self._safe_int(self.gif_duration_var.get(), self._gif_current_frame_index + 1)
            return f"输出计划：导出第 {frame_no} 帧为 PNG；也可加入多个点位批量导出。"
        if mode == "gif_trim":
            return self.gif_trim_readout_var.get()
        if mode == "gif_speed":
            factor = self._safe_float(self.gif_speed_factor_var.get(), 1.0)
            if frames <= 0:
                return "输出计划：导入 GIF 后显示调速前后的时长对比。"
            new_total_ms = sum(max(20, round(d * factor)) for d in self._gif_frame_durations_ms) if self._gif_frame_durations_ms else int(duration_ms * factor)
            direction = "原速" if abs(factor - 1.0) < 1e-6 else ("更快" if factor < 1.0 else "更慢")
            return (
                f"输出计划：{frames} 帧 GIF 调速为 {factor:.2f}×（{direction}）\n"
                f"总时长：{duration_sec:.2f}s -> {new_total_ms / 1000:.2f}s\n"
                f"节奏：保留原始每帧间隔比例 · 循环 {self.gif_loop_var.get().strip() or '0'}"
            )
        return "输出计划：按当前 GIF 参数导出，执行前请确认输出目录和文件名。"

    def _reset_params(self) -> None:
        """恢复当前模式的默认参数。"""
        mode = self.mode_var.get()
        # 视频类默认
        if mode in ("video_to_gif", "video_to_images", "trim_video", "video_pipeline",
                    "video_compress", "video_mute", "gif_to_video", "video_thumbnail",
                    "video_concat", "video_rotate", "video_mirror", "video_resize",
                    "video_replace_audio", "gif_compress", "gif_trim",
                    "images_to_video"):
            self.video_fps_var.set("10" if mode in ("video_to_gif", "video_pipeline") else "24")
            self.video_width_var.set("480" if mode in ("video_to_gif",) else "720")
            self.video_start_var.set("0.0")
            self.video_duration_var.set("3.0")
        if mode == "video_resize":
            self.video_keep_aspect_var.set(True)
            self.video_height_var.set("0")
            self.video_resize_strategy_var.set("填充黑边")
            self.video_resize_height_entry.configure(state="disabled")
        if mode == "video_concat":
            self._video_concat_metas = []
            self.video_concat_compat_var.set("")
        if mode == "extract_audio":
            self.audio_format_var.set("MP3")
            self._last_extract_audio_path = ""
            try:
                self.audio_preview_button.configure(state=tk.DISABLED)
            except Exception:
                pass
        if mode in ("images_to_gif", "gif_speed", "gif_compress", "gif_merge",
                    "gif_resize", "gif_reverse", "gif_trim",
                    "gif_first_frame", "gif_extract_frame"):
            self.gif_duration_var.set("250" if mode == "images_to_gif" else "120")
            self.gif_loop_var.set("0")
            if mode == "gif_speed":
                self.gif_speed_factor_var.set("1.0")
        if mode == "image_rotate":
            self.gif_duration_var.set("90")
        # 图片类默认
        if mode in ("image_crop", "image_rotate", "image_mirror", "image_collage",
                    "image_nine_grid", "image_stitch", "image_batch_rename",
                    "image_batch_suffix", "gif_resize", "video_resize"):
            if mode == "image_crop":
                self.image_width_var.set("0")
                self.image_height_var.set("0")
                self.image_quality_var.set("256")
                self.image_format_var.set("256")
            else:
                self.image_width_var.set("400" if mode == "image_collage" else "1080")
                self.image_height_var.set("300" if mode == "image_collage" else "1080")
                self.image_quality_var.set("82")
                self.image_format_var.set("jpg")
        if mode == "image_mirror":
            self.batch_action_var.set("horizontal")
        # 通用
        self.block_var.set("16")
        self.rounds_var.set("3")
        self.status_var.set("已恢复默认参数")
        self._update_summary()

    def _clear_mode_inputs(self) -> None:
        self.input_var.set("")
        self.second_input_var.set("")
        self.third_input_var.set("")
        self._multi_input_paths = []
        self._reset_queue_undo()
        self.output_name_var.set("")
        self.hidden_text_var.set("")
        self.text_entry.delete("1.0", "end")
        self._set_text_result("")
        self._filename_dirty = False
        if self.mode_var.get() not in ("phantom", "prism", "split_channels"):
            self.key_var.set("")
        self.block_var.set("16")
        self.rounds_var.set("3")
        self._preview_image = None
        self._input_preview_image = None
        self._output_preview_image = None
        self.preview_label.configure(text="未选择图片", image=None)
        self._update_input_preview_box(None)
        self._update_output_preview_box(None)
        self.status_var.set("已清空当前模式")
        self.last_result_var.set("当前模式已清空。你可以重新选择素材，或者回首页从推荐入口继续。")
        self.open_folder_button.configure(state=tk.DISABLED)
        self._video_thumbnail_points = []
        self._gif_extract_frame_points = []
        self.video_points_var.set("截图点位：暂无")
        self.gif_selection_var.set("裁剪标记：暂无")
        self._update_summary()

    def _set_default_output_name(self, input_path: Path) -> None:
        mode = self.mode_var.get()
        suffix = MODE_META[mode]["output_suffix"]
        if mode in ("images_to_gif", "video_to_gif", "gif_speed", "gif_compress", "gif_reverse", "gif_trim", "gif_merge", "gif_resize"):
            filename = f"{input_path.stem}{suffix}.gif"
        elif mode in ("images_to_video", "gif_to_video", "trim_video", "video_compress", "video_mute", "video_concat", "video_rotate", "video_mirror", "video_resize", "video_replace_audio"):
            filename = f"{input_path.stem}{suffix}.mp4"
        elif mode == "extract_audio":
            filename = f"{input_path.stem}{suffix}.mp3"
        elif mode in ("gif_to_images", "restore_bundle", "batch_process", "video_to_images", "video_pipeline", "image_nine_grid", "image_batch_rename", "image_batch_suffix"):
            filename = f"{input_path.stem}{suffix}"
        elif mode in ("image_collage", "image_stitch"):
            filename = f"{suffix.lstrip('_') or '拼接'}.png"
        elif mode in ("gif_first_frame", "gif_extract_frame", "video_thumbnail", "image_crop", "image_rotate", "image_mirror"):
            filename = f"{input_path.stem}{suffix}.png"
        else:
            filename = f"{input_path.stem}{suffix}.png"
        self.output_name_var.set(filename)
        self._filename_dirty = False

    def _on_filename_typed(self, _event: tk.Event) -> None:
        self._filename_dirty = True
        self._update_summary()

    def _set_preview_box_state(
        self,
        box: ctk.CTkLabel,
        image_attr: str,
        note_var: ctk.StringVar,
        title: str,
        note: str,
        image: Image.Image | None = None,
    ) -> None:
        if image is not None:
            preview = image.copy()
            preview.thumbnail((390, 250))
            ctk_image = ctk.CTkImage(light_image=preview.copy(), dark_image=preview.copy(), size=preview.size)
            setattr(self, image_attr, ctk_image)
            box.configure(text="", image=ctk_image)
        else:
            setattr(self, image_attr, None)
            box.configure(text=title, image=None)
        note_var.set(note)

    def _update_input_preview_box(self, path: Path | None, note: str = "") -> None:
        if path and path.exists():
            try:
                image = Image.open(path)
                preview_note = note or f"{path.name}"
                self._set_preview_box_state(self.input_preview_box, "_input_preview_image", self.input_preview_note_var, "", preview_note, image)
                return
            except Exception:
                fallback = note or f"{path.name}\n当前文件不支持图像预览"
                self._set_preview_box_state(self.input_preview_box, "_input_preview_image", self.input_preview_note_var, "输入图片区", fallback)
                return
        self._set_preview_box_state(self.input_preview_box, "_input_preview_image", self.input_preview_note_var, "输入图片区", note or "拖入或选择图片后，会在这里显示输入预览。")

    def _update_output_preview_box(self, path: Path | None, note: str = "") -> None:
        if path and path.exists() and path.is_file():
            try:
                image = Image.open(path)
                preview_note = note or f"{path.name}"
                self._set_preview_box_state(self.output_preview_box, "_output_preview_image", self.output_preview_note_var, "", preview_note, image)
                return
            except Exception:
                fallback = note or f"{path.name}\n当前结果不是可直接预览的图片"
                self._set_preview_box_state(self.output_preview_box, "_output_preview_image", self.output_preview_note_var, "输出图片区", fallback)
                return
        self._set_preview_box_state(self.output_preview_box, "_output_preview_image", self.output_preview_note_var, "输出图片区", note or "处理完成后，会在这里显示输出预览。")

    def _load_preview(self, path: Path) -> None:
        try:
            self.preview_label.configure(image=None)
            if hasattr(self.preview_label, "_label"):
                self.preview_label._label.configure(image="")
        except tk.TclError:
            pass
        info_parts = [f"文件: {path.name}"]
        try:
            size_kb = os.path.getsize(str(path)) / 1024
            info_parts.append(f"{size_kb:.1f} KB")
        except Exception:
            pass
        try:
            image = Image.open(path)
            w, h = image.size
            info_parts.append(f"{w}×{h}")
            # GIF 额外信息
            if getattr(image, "is_animated", False):
                frames = getattr(image, "n_frames", 0)
                total_ms = sum(int(frame.info.get("duration", 100)) for frame in ImageSequence.Iterator(image))
                info_parts.append(f"GIF {frames}帧 {total_ms/1000:.1f}s")
            image.thumbnail((220, 220))
            self._preview_image = ImageTk.PhotoImage(image.copy(), master=self)
            self.preview_label.configure(text="", image=self._preview_image)
            self._update_input_preview_box(path, " | ".join(info_parts))
        except Exception:
            self._preview_image = None
            # 视频文件尝试 ffprobe
            ext = path.suffix.lower()
            if ext in (".mp4", ".avi", ".mov", ".mkv", ".webm"):
                try:
                    import subprocess
                    from confuse_image import imageio_ffmpeg
                    ffprobe = (imageio_ffmpeg.get_ffmpeg_exe().replace("ffmpeg", "ffprobe") 
                              if imageio_ffmpeg else None)
                    if ffprobe:
                        r = subprocess.run(
                            [ffprobe, "-v", "quiet", "-show_entries",
                             "stream=width,height,duration", "-of", "csv=p=0", str(path)],
                            capture_output=True, text=True, timeout=10,
                        )
                        lines = r.stdout.strip().split("\n")
                        for line in lines:
                            parts = line.split(",")
                            if len(parts) >= 3:
                                info_parts.append(f"{parts[0]}×{parts[1]}")
                                dur = float(parts[2])
                                info_parts.append(f"{dur:.1f}s")
                                break
                except Exception:
                    pass
            self.preview_label.configure(text=" | ".join(info_parts), image=None)
            self._update_input_preview_box(path, " | ".join(info_parts))
        self.last_result_var.set(" | ".join(info_parts))

    def _final_output_path(self) -> Path | None:
        output_dir = self.output_dir_var.get().strip()
        output_name = self.output_name_var.get().strip()
        if not output_dir or not output_name:
            return None
        path = Path(output_dir) / output_name
        mode = self.mode_var.get()

        # 自动按功能创建子目录（不改变用户设置的 output_dir_var）
        auto_subdirs = {
            "encode": "混淆图", "decode": "还原图", "phantom": "幻影坦克", "prism": "光棱坦克",
            "hide_text": "藏字图", "read_text": "读取文字",
            "images_to_gif": "合成GIF", "gif_to_images": "GIF拆帧",
            "video_to_gif": "视频转GIF", "video_to_images": "视频拆帧",
            "images_to_video": "图片转视频", "gif_to_video": "GIF转视频",
            "trim_video": "视频裁剪", "video_compress": "视频压缩", "video_mute": "视频静音",
            "extract_audio": "提取音频", "gif_speed": "GIF调速", "gif_compress": "GIF压缩",
            "gif_reverse": "GIF倒放", "gif_trim": "GIF裁剪", "gif_first_frame": "首帧提取",
            "gif_extract_frame": "指定帧", "gif_merge": "GIF合并", "gif_resize": "GIF改尺寸",
            "video_thumbnail": "视频截图", "video_concat": "视频拼接", "video_rotate": "视频旋转",
            "video_mirror": "视频镜像", "video_resize": "改分辨率", "video_replace_audio": "替换音轨",
            "image_crop": "图片裁剪", "image_rotate": "图片旋转", "image_mirror": "图片镜像",
            "image_collage": "拼图", "image_nine_grid": "九宫格", "image_stitch": "长图拼接",
            "video_pipeline": "视频流水线", "batch_process": "批量处理",
        }
        if mode in auto_subdirs:
            sub = auto_subdirs[mode]
            path = path.parent / sub / path.name
        if mode in ("images_to_gif", "video_to_gif", "gif_speed", "gif_compress"):
            if path.suffix.lower() != ".gif":
                path = path.with_suffix(".gif")
        elif mode in ("images_to_video", "gif_to_video", "trim_video", "video_compress", "video_mute"):
            if path.suffix.lower() != ".mp4":
                path = path.with_suffix(".mp4")
        elif mode == "extract_audio":
            if path.suffix.lower() != ".mp3":
                path = path.with_suffix(".mp3")
        elif mode in ("gif_to_images", "restore_bundle", "batch_process", "video_to_images", "video_pipeline", "image_nine_grid", "image_batch_rename", "image_batch_suffix"):
            # 目录型输出自动避免重名
            if path.exists():
                parent = path.parent
                stem = path.name
                counter = 1
                while (parent / f"{stem}_{counter}").exists():
                    counter += 1
                path = parent / f"{stem}_{counter}"
            return path
        elif path.suffix.lower() != ".png":
            path = path.with_suffix(".png")

        # 自动避免重名覆盖
        if path.exists():
            stem = path.stem
            suffix = path.suffix
            parent = path.parent
            counter = 1
            while (parent / f"{stem}_{counter}{suffix}").exists():
                counter += 1
            path = parent / f"{stem}_{counter}{suffix}"

        return path

    def _update_summary(self) -> None:
        mode = self.mode_var.get()
        if mode == "home":
            self.final_path_var.set("首页不直接输出文件")
            self.params_value_var.set("从快捷入口开始，或查看最近处理记录")
            self.output_estimate_var.set(self._estimate_output_size_text())
            return
        if mode == "templates":
            self.final_path_var.set("模板中心不直接输出文件")
            self.params_value_var.set("选择模板后会跳转到对应功能页")
            self.output_estimate_var.set(self._estimate_output_size_text())
            return
        if mode == "settings":
            self.final_path_var.set(self.default_output_dir_var.get().strip() or "尚未设置默认导出目录")
            self.params_value_var.set(
                f"自动打开目录: {'开' if self.auto_open_var.get() else '关'} / 保存历史: {'开' if self.remember_history_var.get() else '关'} / 暗色: {'开' if self.dark_mode_var.get() else '关'}"
            )
            self.output_estimate_var.set(self._estimate_output_size_text())
            return
        output_path = self._final_output_path()
        if MODE_META[mode]["supports_output"] and output_path:
            self.final_path_var.set(str(output_path))
        elif not MODE_META[mode]["supports_output"]:
            self.final_path_var.set("本模式直接显示结果，不写输出文件")
        else:
            self.final_path_var.set("尚未设置输出")

        if mode in ("encode", "decode"):
            base = f"密钥: {'已填' if self.key_var.get() else '未填'} / 分块 {self.block_var.get()} / 轮数 {self.rounds_var.get()}"
            self.params_value_var.set(base + (" / 可一键试还原" if mode == "encode" else ""))
        elif mode == "images_to_gif":
            self.params_value_var.set(f"已选图片: {len(self._multi_input_paths)} / 帧间隔 {self.gif_duration_var.get()}ms / 循环 {self.gif_loop_var.get()}")
        elif mode == "video_to_gif":
            self.params_value_var.set(
                f"FPS {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()} / 开始 {self.video_start_var.get()}s / 时长 {self.video_duration_var.get()}s"
            )
        elif mode == "video_compress":
            self.params_value_var.set(f"FPS {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()} / 重新编码压缩")
        elif mode == "video_mute":
            self.params_value_var.set(f"FPS {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()} / 导出静音 MP4")
        elif mode == "extract_audio":
            self.params_value_var.set(f"导出 {self._map_audio_format(self.audio_format_var.get()).upper()} 音频 / 直接从视频提取")
        elif mode == "video_to_images":
            self.params_value_var.set(
                f"抽帧频率 {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()} / 开始 {self.video_start_var.get()}s / 时长 {self.video_duration_var.get()}s"
            )
        elif mode == "images_to_video":
            self.params_value_var.set(
                f"已选图片: {len(self._multi_input_paths)} / FPS {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()}"
            )
        elif mode == "gif_to_video":
            self.params_value_var.set(
                f"FPS {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()} / 输入 GIF 转 MP4"
            )
        elif mode == "trim_video":
            self.params_value_var.set(
                f"开始 {self.video_start_var.get()}s / 时长 {self.video_duration_var.get()}s / FPS {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()}"
            )
        elif mode == "gif_speed":
            factor = self._safe_float(self.gif_speed_factor_var.get(), 1.0)
            self.params_value_var.set(f"调速倍率 {factor:.2f}× / 循环 {self.gif_loop_var.get()}")
        elif mode == "gif_compress":
            self.params_value_var.set(
                f"宽度 {self.video_width_var.get()} / 帧间隔 {self.gif_duration_var.get()}ms / 循环 {self.gif_loop_var.get()}"
            )
        elif mode == "gif_reverse":
            self.params_value_var.set("帧序反转 / 保持原始帧间隔")
        elif mode == "gif_trim":
            self.params_value_var.set(
                f"开始 {self.video_start_var.get()}s / 时长 {self.video_duration_var.get()}s / 裁剪 GIF 片段"
            )
        elif mode == "gif_first_frame":
            self.params_value_var.set("提取第一帧 → PNG")
        elif mode == "gif_extract_frame":
            self.params_value_var.set(f"提取第 {self.gif_duration_var.get()} 帧 → PNG")
        elif mode == "gif_merge":
            self.params_value_var.set(
                f"已选 GIF: {len(self._multi_input_paths)} / 帧间隔 {'统一' if self.gif_duration_var.get() and int(self.gif_duration_var.get()) > 0 else '原始'} / 循环 {self.gif_loop_var.get()}"
            )
        elif mode == "gif_resize":
            self.params_value_var.set(
                f"尺寸 {self.image_width_var.get()}x{self.image_height_var.get()} / 帧间隔 {'统一' if self.gif_duration_var.get() and int(self.gif_duration_var.get()) > 0 else '原始'}"
            )
        elif mode == "video_thumbnail":
            self.params_value_var.set(
                f"截取时间 {self.video_start_var.get()}s / 宽度 {self.video_width_var.get()}"
            )
        elif mode == "video_concat":
            n = len(self._multi_input_paths)
            valid = [m for m in self._video_concat_metas if not m.get("error")]
            compat = analyze_concat_compatibility(valid)
            compat_text = "参数一致·无损拼接" if compat["consistent"] else "参数不一·统一重编码"
            self.params_value_var.set(
                f"已选视频 {n} / FPS {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()} / {compat_text}"
            )
        elif mode == "video_rotate":
            self.params_value_var.set(
                f"旋转 {self.batch_action_var.get()}°（如为 flip 则翻转）/ FPS {self.video_fps_var.get()}"
            )
        elif mode == "video_mirror":
            self.params_value_var.set(
                f"镜像方向: {self.batch_action_var.get()} / 宽度 {self.video_width_var.get()}"
            )
        elif mode == "video_resize":
            try:
                tw = int(self.video_width_var.get() or "0")
                th = int(self.video_height_var.get() or "0")
            except ValueError:
                tw = th = 0
            if self.video_keep_aspect_var.get() or th <= 0:
                size_text = f"{tw} 宽（按比例自动算高）"
            else:
                size_text = f"{tw}x{th}"
            strategy_text = "填充黑边" if self.video_resize_strategy_var.get() == "填充黑边" else "居中裁切"
            self.params_value_var.set(f"目标 {size_text} · {strategy_text}")
        elif mode == "video_replace_audio":
            self.params_value_var.set("替换音轨 / 画面不重新编码 / 时长取较短者")
        elif mode == "image_crop":
            self.params_value_var.set(
                f"左 {self.image_width_var.get()} 上 {self.image_height_var.get()} 右 {self.image_quality_var.get()} 下 {self.image_format_var.get()}"
            )
        elif mode == "image_rotate":
            self.params_value_var.set(f"旋转 {self.gif_duration_var.get()} 度")
        elif mode == "image_mirror":
            self.params_value_var.set(f"镜像方向: {self.batch_action_var.get()}")
        elif mode == "image_collage":
            self.params_value_var.set(
                f"已选 {len(self._multi_input_paths)} 张 / {self.image_width_var.get()} 列 / 格宽 {self.image_height_var.get()}"
            )
        elif mode == "image_nine_grid":
            self.params_value_var.set(f"3×3 九宫格 / 间隙 {self.image_width_var.get()}px")
        elif mode == "image_stitch":
            self.params_value_var.set(
                f"已选 {len(self._multi_input_paths)} 张 / 方向 {self.batch_action_var.get()} / 宽度 {self.image_width_var.get()}"
            )
        elif mode == "image_batch_rename":
            self.params_value_var.set(
                f"起始 {self.image_width_var.get()} / 位数 {self.image_height_var.get()}"
            )
        elif mode == "image_batch_suffix":
            self.params_value_var.set(f"改后缀 .{self.batch_action_var.get()} → .jpg")
        elif mode == "video_pipeline":
            self.params_value_var.set(
                f"{PIPELINE_ACTIONS.get(self.pipeline_action_var.get(), self.pipeline_action_var.get())} / {PIPELINE_EXPORTS.get(self.pipeline_export_var.get(), self.pipeline_export_var.get())} / FPS {self.video_fps_var.get()} / 时长 {self.video_duration_var.get()}s"
            )
        elif mode == "batch_process":
            action = self.batch_action_var.get()
            if action == "resize":
                self.params_value_var.set(f"{BATCH_ACTIONS[action]} / {self.image_width_var.get()}x{self.image_height_var.get()} / 已选 {len(self._multi_input_paths)}")
            elif action == "compress":
                self.params_value_var.set(f"{BATCH_ACTIONS[action]} / 质量 {self.image_quality_var.get()} / 已选 {len(self._multi_input_paths)}")
            elif action == "convert":
                self.params_value_var.set(f"{BATCH_ACTIONS[action]} / 转 {self.image_format_var.get().upper()} / 已选 {len(self._multi_input_paths)}")
            elif action == "watermark_text":
                self.params_value_var.set(f"{BATCH_ACTIONS[action]} / 质量 {self.image_quality_var.get()} / 已选 {len(self._multi_input_paths)}")
            elif action in ("batch_compress_video", "batch_mute_video"):
                self.params_value_var.set(f"{BATCH_ACTIONS[action]} / FPS {self.video_fps_var.get()} / 宽度 {self.video_width_var.get()} / 已选 {len(self._multi_input_paths)}")
            elif action == "batch_gif_speed":
                self.params_value_var.set(f"{BATCH_ACTIONS[action]} / 帧间隔 {self.gif_duration_var.get()}ms / 已选 {len(self._multi_input_paths)}")
            elif action == "batch_gif_compress":
                self.params_value_var.set(f"{BATCH_ACTIONS[action]} / 宽度 {self.video_width_var.get()} / 帧间隔 {self.gif_duration_var.get()}ms / 已选 {len(self._multi_input_paths)}")
            elif action == "batch_extract_audio":
                self.params_value_var.set(f"{BATCH_ACTIONS[action]} / 已选 {len(self._multi_input_paths)}（默认 MP3）")
            else:
                self.params_value_var.set(
                    f"{BATCH_ACTIONS.get(action, action)} / 已选图片 {len(self._multi_input_paths)}"
                )
        elif mode in ("phantom", "prism"):
            self.params_value_var.set(f"第二张图: {'已选' if self.second_input_var.get().strip() else '未选'}")
        elif mode == "merge_channels":
            second = "已选" if self.second_input_var.get().strip() else "未选"
            third = "已选" if self.third_input_var.get().strip() else "未选"
            self.params_value_var.set(f"G 通道: {second} / B 通道: {third}")
        elif mode in ("hide_text", "read_text"):
            self.params_value_var.set(f"密钥: {'已填' if self.key_var.get() else '未填'}")
        else:
            self.params_value_var.set("无额外参数")
        self.output_estimate_var.set(self._estimate_output_size_text())
        self._sync_mode_fit_panel()

    def _validate(self) -> dict | None:
        mode = self.mode_var.get()
        meta = MODE_META[mode]
        raw_input = self.input_var.get().strip()
        if mode in ("images_to_gif", "images_to_video", "batch_process"):
            input_path = Path(self._multi_input_paths[0]) if self._multi_input_paths else Path("")
        else:
            input_path = Path(raw_input)
        second_input = Path(self.second_input_var.get().strip()) if meta["needs_second"] else None
        third_input = Path(self.third_input_var.get().strip()) if mode == "merge_channels" else None
        output_path = self._final_output_path() if meta["supports_output"] else None
        key = self.key_var.get()
        if self._multi_input_paths:
            missing_inputs = [path for path in self._multi_input_paths if not Path(path).exists()]
            if missing_inputs:
                preview = "\n".join(missing_inputs[:5])
                more = f"\n... 另有 {len(missing_inputs) - 5} 个缺失" if len(missing_inputs) > 5 else ""
                messagebox.showerror("输入文件不存在", f"以下队列文件不存在，请重新选择：\n{preview}{more}")
                return None

        if mode == "images_to_gif":
            if len(self._multi_input_paths) < 2:
                messagebox.showerror("缺少输入", "请至少选择 2 张图片来合成 GIF。")
                return None
        elif mode == "images_to_video":
            if len(self._multi_input_paths) < 2:
                messagebox.showerror("缺少输入", "请至少选择 2 张图片来合成视频。")
                return None
        elif mode == "gif_merge":
            if len(self._multi_input_paths) < 2:
                messagebox.showerror("缺少输入", "请至少选择 2 个 GIF 文件来合并。")
                return None
        elif mode == "video_concat":
            if len(self._multi_input_paths) < 2:
                messagebox.showerror("缺少输入", "请至少选择 2 个视频文件来拼接。")
                return None
        elif mode == "image_collage" and len(self._multi_input_paths) < 2:
            messagebox.showerror("缺少输入", "请至少选择 2 张图片来拼图。")
            return None
        elif mode == "image_stitch" and len(self._multi_input_paths) < 2:
            messagebox.showerror("缺少输入", "请至少选择 2 张图片来拼接。")
            return None
        elif mode == "batch_process":
            if not self._multi_input_paths:
                messagebox.showerror("缺少输入", "请至少选择 1 张图片再开始批量处理。")
                return None
        elif not input_path.exists():
            messagebox.showerror("输入文件不存在", f"找不到输入文件：\n{input_path}\n\n如果这是从历史任务恢复的记录，请重新选择输入文件。")
            return None

        if meta["needs_second"] and (not second_input or not second_input.exists()):
            messagebox.showerror("第二输入不存在", f"找不到第二输入文件：\n{second_input or ''}\n\n请重新选择。")
            return None
        if second_input is not None and not second_input.exists():
            messagebox.showerror("第二输入不存在", f"找不到第二输入文件：\n{second_input}\n\n请重新选择。")
            return None
        if third_input is not None and not third_input.exists():
            messagebox.showerror("第三输入不存在", f"找不到 B 通道图：\n{third_input}\n\n请重新选择。")
            return None
        if (
            meta["needs_key"]
            or (mode == "batch_process" and self.batch_action_var.get() in ("encode", "hide_text"))
            or (mode == "video_pipeline" and self.pipeline_action_var.get() in ("encode", "hide_text"))
        ) and not key:
            messagebox.showerror("缺少密钥", "请填写密钥。")
            return None

        block_size = 16
        rounds = 3
        if (
            meta["needs_params"]
            or (mode == "batch_process" and self.batch_action_var.get() == "encode")
            or (mode == "video_pipeline" and self.pipeline_action_var.get() == "encode")
        ):
            try:
                block_size = int(self.block_var.get())
                rounds = int(self.rounds_var.get())
            except ValueError:
                messagebox.showerror("参数错误", "分块和轮数必须是数字。")
                return None
            if block_size < 2 or rounds < 1:
                messagebox.showerror("参数错误", "分块 >= 2 且轮数 >= 1。")
                return None

        text_payload = ""
        if (
            meta["needs_text"]
            or (mode == "batch_process" and self.batch_action_var.get() in ("hide_text", "watermark_text"))
            or (mode == "video_pipeline" and self.pipeline_action_var.get() in ("hide_text", "watermark_text"))
        ):
            text_payload = self.text_entry.get("1.0", "end").strip()
            if not text_payload:
                messagebox.showerror("缺少文本", "请填写要隐藏的文字。")
                return None
            if mode == "hide_text":
                capacity = self._steg_capacity_info()
                if capacity and capacity["used"] > capacity["capacity"]:
                    messagebox.showerror(
                        "文本超出容量",
                        f"当前图片最多可隐藏 {capacity['capacity']} 字节，当前文本为 {capacity['used']} 字节。\n请减少文字或换更大的图片。",
                    )
                    return None

        gif_duration = 250
        gif_loop = 0
        if mode in ("images_to_gif", "gif_speed", "gif_compress", "gif_merge", "gif_extract_frame") or (
            mode == "batch_process" and self.batch_action_var.get() in ("batch_gif_speed", "batch_gif_compress")
        ):
            try:
                gif_duration = int(self.gif_duration_var.get())
                gif_loop = int(self.gif_loop_var.get())
            except ValueError:
                messagebox.showerror("参数错误", "帧间隔和循环次数必须是数字。")
                return None
            if mode == "gif_extract_frame":
                if gif_duration < 1:
                    messagebox.showerror("参数错误", "帧序号从 1 开始，请填入有效的帧序号。")
                    return None
            elif mode in ("gif_merge", "gif_resize"):
                if gif_duration != 0 and gif_duration < 20:
                    messagebox.showerror("参数错误", "帧间隔不能小于 20 毫秒（填 0 表示保留原始帧间隔）。")
                    return None
            elif gif_duration < 20:
                messagebox.showerror("参数错误", "帧间隔不能小于 20 毫秒。")
                return None
            if gif_loop < 0:
                messagebox.showerror("参数错误", "循环次数不能小于 0。")
                return None

        video_fps = 10
        video_width = 480
        video_height = 0
        video_resize_strategy = "letterbox"
        video_start = 0.0
        video_duration = 3.0
        image_width = 1080
        image_height = 1080
        image_quality = 82
        target_format = self.image_format_var.get()
        if mode in (
            "video_to_gif",
            "video_to_images",
            "images_to_video",
            "gif_to_video",
            "trim_video",
            "video_pipeline",
            "video_compress",
            "video_mute",
            "gif_compress",
            "gif_trim",
            "video_thumbnail",
            "video_concat",
            "video_rotate",
        ) or (
            mode == "batch_process" and self.batch_action_var.get() in ("video_to_images", "video_to_gif", "gif_to_video", "trim_video", "batch_compress_video", "batch_mute_video", "batch_gif_compress")
        ):
            try:
                video_fps = int(self.video_fps_var.get())
                video_width = int(self.video_width_var.get())
                video_start = float(self.video_start_var.get())
                video_duration = float(self.video_duration_var.get())
            except ValueError:
                messagebox.showerror("参数错误", "视频参数格式不正确，请检查帧率、宽度、开始时间和时长。")
                return None
            if video_fps < 1 or video_width < 64:
                messagebox.showerror("参数错误", "帧率需 >= 1，宽度需 >= 64。")
                return None
            if (
                mode in ("video_to_gif", "video_to_images", "trim_video")
                or (mode == "batch_process" and self.batch_action_var.get() in ("video_to_images", "video_to_gif", "trim_video"))
            ) and (video_start < 0 or video_duration <= 0):
                messagebox.showerror("参数错误", "开始时间需 >= 0，时长需 > 0。")
                return None
            # 超短视频警告
            if mode in ("video_to_gif",) and video_duration < 0.1:
                messagebox.showerror("参数错误", "视频时长太短（< 0.1 秒），无法生成有效 GIF。")
                return None
            if video_fps > 120:
                messagebox.showerror("参数错误", "帧率不能超过 120。")
                return None
            if video_width > 7680:
                messagebox.showerror("参数错误", "输出宽度不能超过 7680（8K）。")
                return None

        elif mode == "video_resize":
            try:
                video_width = int(self.video_width_var.get())
            except ValueError:
                messagebox.showerror("参数错误", "目标宽度必须是数字。")
                return None
            if video_width < 64:
                messagebox.showerror("参数错误", "目标宽度需 >= 64。")
                return None
            try:
                video_height = int(self.video_height_var.get() or "0")
            except ValueError:
                messagebox.showerror("参数错误", "目标高度必须是数字。")
                return None
            if not self.video_keep_aspect_var.get() and video_height < 64:
                messagebox.showerror("参数错误", "未锁定比例时，目标高度需 >= 64。")
                return None
            video_resize_strategy = self._map_resize_strategy(self.video_resize_strategy_var.get())

        if mode == "batch_process" and self.batch_action_var.get() in ("resize", "compress", "convert", "watermark_text"):
            try:
                image_width = int(self.image_width_var.get())
                image_height = int(self.image_height_var.get())
                image_quality = int(self.image_quality_var.get())
            except ValueError:
                messagebox.showerror("参数错误", "图片宽高和质量必须是数字。")
                return None
            if self.batch_action_var.get() == "resize" and image_width < 1 and image_height < 1:
                messagebox.showerror("参数错误", "统一尺寸时宽度和高度至少要有一个大于 0。")
                return None
            if self.batch_action_var.get() in ("compress", "convert", "watermark_text") and not (10 <= image_quality <= 100):
                messagebox.showerror("参数错误", "图片质量请设置在 10 到 100 之间。")
                return None
            if self.batch_action_var.get() == "convert" and target_format not in ("jpg", "png", "webp"):
                messagebox.showerror("参数错误", "当前只支持转换到 JPG / PNG / WEBP。")
                return None
            if image_width > 15360 or image_height > 15360:
                messagebox.showerror("参数错误", "图片尺寸过大（不能超过 15360）。")
                return None
            if image_width < 0 or image_height < 0:
                messagebox.showerror("参数错误", "宽高不能为负数。")
                return None
        elif mode == "video_pipeline" and self.pipeline_action_var.get() in ("resize", "compress", "convert", "watermark_text"):
            try:
                image_width = int(self.image_width_var.get())
                image_height = int(self.image_height_var.get())
                image_quality = int(self.image_quality_var.get())
            except ValueError:
                messagebox.showerror("参数错误", "图片宽高和质量必须是数字。")
                return None
            if self.pipeline_action_var.get() == "resize" and image_width < 1 and image_height < 1:
                messagebox.showerror("参数错误", "统一尺寸时宽度和高度至少要有一个大于 0。")
                return None
            if self.pipeline_action_var.get() in ("compress", "convert", "watermark_text") and not (10 <= image_quality <= 100):
                messagebox.showerror("参数错误", "图片质量请设置在 10 到 100 之间。")
                return None
            if self.pipeline_action_var.get() == "convert" and target_format not in ("jpg", "png", "webp"):
                messagebox.showerror("参数错误", "当前只支持转换到 JPG / PNG / WEBP。")
                return None
        elif mode == "gif_resize":
            try:
                image_width = int(self.image_width_var.get())
                image_height = int(self.image_height_var.get())
            except ValueError:
                messagebox.showerror("参数错误", "图片宽高必须是数字。")
                return None
            if image_width < 4 or image_height < 4:
                messagebox.showerror("参数错误", "图片宽高不能小于 4。")
                return None
        elif mode == "image_crop":
            try:
                image_width = int(self.image_width_var.get())
                image_height = int(self.image_height_var.get())
                image_quality = int(self.image_quality_var.get())
                int(target_format)
            except ValueError:
                messagebox.showerror("参数错误", "裁剪坐标必须是数字：左、上、右、下。")
                return None
            if image_width < 0 or image_height < 0 or image_quality <= image_width or int(target_format) <= image_height:
                messagebox.showerror("参数错误", "裁剪坐标需满足：左/上 >= 0，右 > 左，下 > 上。")
                return None
        elif mode == "image_rotate":
            try:
                gif_duration = int(float(self.gif_duration_var.get()))
            except ValueError:
                messagebox.showerror("参数错误", "旋转角度必须是数字。")
                return None
        elif mode == "image_mirror":
            if self.batch_action_var.get() not in ("horizontal", "vertical", "both"):
                messagebox.showerror("参数错误", "镜像方向必须是 horizontal / vertical / both。")
                return None

        if meta["supports_output"]:
            if output_path is None:
                if not self.output_dir_var.get().strip():
                    self.output_dir_var.set(self.default_output_dir_var.get().strip() or str(input_path.parent))
                if not self.output_name_var.get().strip():
                    self._set_default_output_name(input_path)
                output_path = self._final_output_path()
            if output_path is None:
                messagebox.showerror("缺少输出", "请设置输出目录和文件名。")
                return None
            if any(ch in INVALID_FILENAME_CHARS for ch in output_path.name):
                messagebox.showerror("文件名错误", "文件名包含非法字符：<>:\"/\\|?*")
                return None
            base_output_dir = Path(self.output_dir_var.get().strip() or str(input_path.parent))
            if not base_output_dir.exists():
                messagebox.showerror("输出目录不存在", f"基础输出目录不存在：\n{base_output_dir}\n\n请先选择一个存在的文件夹。")
                return None
            try:
                output_path.parent.mkdir(parents=True, exist_ok=True)
            except Exception as exc:
                messagebox.showerror("无法创建输出子目录", f"无法创建输出位置：\n{output_path.parent}\n\n原因：{exc}")
                return None
            if output_path.exists() and not messagebox.askyesno("文件已存在", f"输出文件已存在：\n{output_path}\n\n是否覆盖？"):
                return None

            # 磁盘空间检查（输出目录）
            try:
                import shutil
                free = shutil.disk_usage(base_output_dir).free
                if free < 10 * 1024 * 1024:  # < 10 MB
                    messagebox.showerror("磁盘空间不足", f"输出目录剩余空间仅 {free/1024/1024:.1f} MB，可能不足以完成处理。")
                    return None
            except Exception:
                pass

        # 输入文件完整性快速检查
        if input_path and input_path.exists() and input_path.is_file() and input_path.stat().st_size == 0:
            messagebox.showerror("文件异常", "输入文件为空（0 字节），无法处理。")
            return None
        if input_path and input_path.exists() and input_path.is_file():
            ext = input_path.suffix.lower()
            if ext in (".png", ".jpg", ".jpeg", ".webp", ".bmp", ".gif", ".tif", ".tiff"):
                try:
                    with Image.open(str(input_path)) as test_img:
                        test_img.verify()
                except Exception:
                    # verify 可能触发无害警告，不强制阻断但给出提醒
                    pass

        return {
            "mode": mode,
            "input_path": str(input_path),
            "second_input_path": str(second_input) if second_input else None,
            "third_input_path": str(third_input) if third_input else None,
            "output_path": str(output_path) if output_path else None,
            "key": key,
            "block_size": block_size,
            "rounds": rounds,
            "text_payload": text_payload,
            "gif_duration": gif_duration,
            "gif_loop": gif_loop,
            "gif_duration_ms": gif_duration,
            "audio_format": self._map_audio_format(self.audio_format_var.get()) if mode == "extract_audio" else "mp3",
            "video_fps": video_fps,
            "video_width": video_width,
            "video_height": video_height,
            "video_resize_strategy": video_resize_strategy,
            "video_start": video_start,
            "video_duration": video_duration,
            "image_width": image_width,
            "image_height": image_height,
            "image_quality": image_quality,
            "target_format": target_format,
            "batch_action": self.batch_action_var.get(),
            "pipeline_action": self.pipeline_action_var.get(),
            "pipeline_export": self.pipeline_export_var.get(),
            "multi_input_paths": list(self._multi_input_paths),
            "video_thumbnail_points": list(self._video_thumbnail_points),
            "gif_extract_frame_points": list(self._gif_extract_frame_points),
            "split_channels": self._selected_split_channels(),
        }

    def _selected_split_channels(self) -> tuple[str, ...]:
        selected = tuple(ch for ch, var in (("R", self.split_r_var), ("G", self.split_g_var), ("B", self.split_b_var)) if var.get())
        return selected if selected else ("R", "G", "B")

    def _start_process(self) -> None:
        values = self._validate()
        if values is None:
            return
        self._cancel_requested = False
        self._set_busy(True)
        self.run_button.configure(text="取消", command=self._request_cancel)
        threading.Thread(target=self._process, args=(values,), daemon=True).start()

    def _request_cancel(self) -> None:
        self._cancel_requested = True
        self.run_button.configure(state=tk.DISABLED)
        self.status_var.set("正在取消...")

    def _process(self, values: dict) -> None:
        mode = values["mode"]
        try:
            result_message = ""
            output_path = values["output_path"]

            if mode in ("encode", "decode"):
                process_image(mode, values["input_path"], output_path, values["key"], values["block_size"], values["rounds"])
                result_message = f"已保存：\n{output_path}"
            elif mode == "phantom":
                create_phantom_image(
                    values["input_path"],
                    values["second_input_path"],
                    output_path,
                    intensity=self._phantom_intensity_value(),
                )
                result_message = f"已保存：\n{output_path}"
            elif mode == "prism":
                create_prism_tank_image(values["input_path"], values["second_input_path"], output_path)
                result_message = f"已保存：\n{output_path}"
            elif mode == "hide_text":
                hide_text_in_image(values["input_path"], output_path, values["text_payload"], values["key"])
                result_message = f"文字已写入：\n{output_path}"
            elif mode == "read_text":
                try:
                    text = extract_text_from_image(values["input_path"], values["key"])
                except ValueError as exc:
                    diag = f"读取失败：{exc}\n请确认图片是「隐写工作台」导出的藏字图，且密钥与写入时一致。"
                    self.after(0, self._set_text_result_error, diag)
                    result_message = diag
                else:
                    result_message = f"读取成功：\n{text}"
                    self.after(0, self._set_text_result, text)
            elif mode == "split_channels":
                path = Path(values["output_path"])
                prefix = str(path.with_suffix(""))
                r_path, g_path, b_path = split_rgb_channels(values["input_path"], prefix, channels=values["split_channels"])
                parts = [p for p in (r_path, g_path, b_path) if p]
                result_message = f"已输出：\n" + "\n".join(parts) if parts else "未选择任何导出通道，已跳过拆分。"
            elif mode == "images_to_gif":
                create_gif_from_images(
                    values["multi_input_paths"],
                    values["output_path"],
                    duration_ms=values["gif_duration"],
                    loop=values["gif_loop"],
                )
                result_message = f"GIF 已保存：\n{values['output_path']}"
            elif mode == "gif_to_images":
                output_dir = Path(values["output_path"]).with_suffix("")
                frames = extract_gif_frames(values["input_path"], str(output_dir), prefix=Path(values["input_path"]).stem)
                result_message = "已拆出 GIF 帧：\n" + "\n".join(frames[:8])
            elif mode == "gif_speed":
                change_gif_speed(
                    values["input_path"],
                    values["output_path"],
                    factor=self._safe_float(self.gif_speed_factor_var.get() or "1.0", 1.0),
                    loop=values["gif_loop"],
                )
                result_message = f"调速 GIF 已保存：\n{values['output_path']}"
            elif mode == "gif_compress":
                compress_gif(
                    values["input_path"],
                    values["output_path"],
                    width=values["video_width"],
                    duration_ms=values["gif_duration"],
                    loop=values["gif_loop"],
                )
                result_message = f"压缩 GIF 已保存：\n{values['output_path']}"
            elif mode == "gif_reverse":
                reverse_gif(values["input_path"], values["output_path"])
                result_message = f"倒放 GIF 已保存：\n{values['output_path']}"
            elif mode == "gif_trim":
                trim_gif_duration(
                    values["input_path"],
                    values["output_path"],
                    start_sec=values["video_start"],
                    duration_sec=values["video_duration"],
                )
                result_message = f"裁剪 GIF 已保存：\n{values['output_path']}"
            elif mode == "gif_first_frame":
                extract_gif_first_frame(values["input_path"], values["output_path"])
                result_message = f"首帧已保存：\n{values['output_path']}"
            elif mode == "gif_extract_frame":
                points = sorted(set(int(item) for item in values.get("gif_extract_frame_points", []) if int(item) >= 1))
                if len(points) > 1:
                    targets = self._build_gif_frame_targets(values["output_path"], points)
                    saved_paths: list[str] = []
                    for point, target in zip(points, targets):
                        extract_gif_frame(values["input_path"], target, frame_index=point)
                        saved_paths.append(target)
                    output_path = str(Path(targets[0]).parent)
                    result_message = "已批量导出 GIF 指定帧：\n" + "\n".join(saved_paths[:8])
                else:
                    frame_index = points[0] if points else values["gif_duration"]
                    extract_gif_frame(
                        values["input_path"],
                        values["output_path"],
                        frame_index=frame_index,
                    )
                    result_message = f"第 {frame_index} 帧已保存：\n{values['output_path']}"
            elif mode == "gif_merge":
                merge_gifs(
                    values["multi_input_paths"],
                    values["output_path"],
                    duration_ms=values["gif_duration"] if values["gif_duration"] > 0 else None,
                    loop=values["gif_loop"],
                )
                result_message = f"合并 GIF 已保存：\n{values['output_path']}"
            elif mode == "gif_resize":
                resize_gif(
                    values["input_path"],
                    values["output_path"],
                    width=values["image_width"],
                    height=values["image_height"],
                    duration_ms=values["gif_duration"] if values["gif_duration"] > 0 else None,
                    loop=values["gif_loop"],
                )
                result_message = f"改尺寸 GIF 已保存：\n{values['output_path']}"
            elif mode == "video_thumbnail":
                points = sorted(set(round(float(item), 2) for item in values.get("video_thumbnail_points", []) if float(item) >= 0))
                if len(points) > 1:
                    saved_paths: list[str] = []
                    targets = self._build_video_thumbnail_targets(values["output_path"], points)
                    for point, target in zip(points, targets):
                        extract_video_thumbnail(
                            values["input_path"],
                            target,
                            time_sec=point,
                            width=values["video_width"],
                        )
                        saved_paths.append(target)
                    output_path = str(Path(targets[0]).parent)
                    result_message = "已批量导出截图：\n" + "\n".join(saved_paths[:8])
                else:
                    shot_time = points[0] if points else values["video_start"]
                    extract_video_thumbnail(
                        values["input_path"],
                        values["output_path"],
                        time_sec=shot_time,
                        width=values["video_width"],
                    )
                    result_message = f"视频截图已保存：\n{values['output_path']}"
            elif mode == "video_concat":
                concat_videos(
                    values["multi_input_paths"],
                    values["output_path"],
                    fps=values["video_fps"],
                    width=values["video_width"],
                )
                result_message = f"拼接视频已保存：\n{values['output_path']}"
            elif mode == "video_rotate":
                rotate_video(
                    values["input_path"],
                    values["output_path"],
                    angle=values["batch_action"],  # reused for angle selection
                    fps=values["video_fps"],
                    width=values["video_width"],
                )
                result_message = f"旋转视频已保存：\n{values['output_path']}"
            elif mode == "video_mirror":
                mirror_video(
                    values["input_path"],
                    values["output_path"],
                    direction=values["batch_action"],  # reused for direction
                    width=values["video_width"],
                )
                result_message = f"镜像视频已保存：\n{values['output_path']}"
            elif mode == "video_resize":
                resize_video(
                    values["input_path"],
                    values["output_path"],
                    width=values["video_width"],
                    height=values["video_height"],
                    strategy=values["video_resize_strategy"],
                )
                result_message = f"改分辨率视频已保存：\n{values['output_path']}"
            elif mode == "video_replace_audio":
                replace_audio(
                    values["input_path"],
                    values["second_input_path"],
                    values["output_path"],
                )
                result_message = f"替换音轨视频已保存：\n{values['output_path']}"
            elif mode == "video_to_gif":
                video_to_gif(
                    values["input_path"],
                    values["output_path"],
                    fps=values["video_fps"],
                    start_sec=values["video_start"],
                    duration_sec=values["video_duration"],
                    width=values["video_width"],
                )
                result_message = f"GIF 已保存：\n{values['output_path']}"
            elif mode == "video_compress":
                compress_video(
                    values["input_path"],
                    values["output_path"],
                    fps=values["video_fps"],
                    width=values["video_width"],
                )
                result_message = f"压缩视频已保存：\n{values['output_path']}"
            elif mode == "video_mute":
                mute_video(
                    values["input_path"],
                    values["output_path"],
                    fps=values["video_fps"],
                    width=values["video_width"],
                )
                result_message = f"静音视频已保存：\n{values['output_path']}"
            elif mode == "extract_audio":
                out = extract_audio(values["input_path"], values["output_path"], audio_format=values["audio_format"])
                output_path = out
                result_message = f"音频已保存：\n{out}"
            elif mode == "video_to_images":
                output_dir = Path(values["output_path"]).with_suffix("")
                frames = extract_video_frames(
                    values["input_path"],
                    str(output_dir),
                    fps=values["video_fps"],
                    start_sec=values["video_start"],
                    duration_sec=values["video_duration"],
                    width=values["video_width"],
                    prefix=Path(values["input_path"]).stem,
                )
                output_path = str(output_dir)
                result_message = "已拆出视频帧：\n" + "\n".join(frames[:10])
            elif mode == "images_to_video":
                try:
                    stay_seconds = max(0.1, float(self.video_fps_var.get() or "1"))
                except ValueError:
                    stay_seconds = 1.0
                image_count = len(values["multi_input_paths"])
                create_video_from_images(
                    values["multi_input_paths"],
                    values["output_path"],
                    durations=[stay_seconds] * image_count,
                    width=values["video_width"],
                )
                result_message = f"视频已保存：\n{values['output_path']}"
            elif mode == "gif_to_video":
                gif_to_video(
                    values["input_path"],
                    values["output_path"],
                    fps=values["video_fps"],
                    width=values["video_width"],
                )
                result_message = f"视频已保存：\n{values['output_path']}"
            elif mode == "trim_video":
                trim_video(
                    values["input_path"],
                    values["output_path"],
                    start_sec=values["video_start"],
                    duration_sec=values["video_duration"],
                    fps=values["video_fps"],
                    width=values["video_width"],
                )
                result_message = f"裁剪片段已保存：\n{values['output_path']}"
            elif mode == "video_pipeline":
                self.after(0, self.status_var.set, "视频流水线处理中...")
                output_dir = Path(values["output_path"]).with_suffix("")
                pipeline_result = process_video_pipeline(
                    values["input_path"],
                    str(output_dir),
                    image_action=values["pipeline_action"],
                    export_mode=values["pipeline_export"],
                    key=values["key"],
                    block_size=values["block_size"],
                    rounds=values["rounds"],
                    text_payload=values["text_payload"],
                    video_fps=values["video_fps"],
                    video_width=values["video_width"],
                    video_start=values["video_start"],
                    video_duration=values["video_duration"],
                    image_width=values["image_width"],
                    image_height=values["image_height"],
                    image_quality=values["image_quality"],
                    target_format=values["target_format"],
                )
                output_path = str(output_dir)
                result_message = (
                    "视频流水线完成：\n"
                    f"拆帧目录：{pipeline_result['frames_dir']}\n"
                    f"处理目录：{pipeline_result['processed_dir']}\n"
                    f"拆出帧数：{pipeline_result['frame_count']}\n"
                    f"输出数量：{pipeline_result['output_count']}"
                )
                if pipeline_result.get("final_output"):
                    result_message += f"\n最终导出：{pipeline_result['final_output']}"
            elif mode == "batch_process":
                self.after(0, self.status_var.set, f"批量处理中（{len(values['multi_input_paths'])} 个文件）...")
                output_dir = Path(values["output_path"]).with_suffix("")
                self._batch_results = {}
                inputs = values["multi_input_paths"]

                def _batch_progress(index, status, output, reason):
                    self._batch_results[index] = {"status": status, "output": output, "reason": reason}
                    self.after(0, self._set_batch_row_status, index, status, output, reason)

                saved = batch_process_images(
                    values["batch_action"],
                    inputs,
                    str(output_dir),
                    key=values["key"],
                    block_size=values["block_size"],
                    rounds=values["rounds"],
                    text_payload=values["text_payload"],
                    video_fps=values["video_fps"],
                    video_width=values["video_width"],
                    video_start=values["video_start"],
                    video_duration=values["video_duration"],
                    image_width=values["image_width"],
                    image_height=values["image_height"],
                    image_quality=values["image_quality"],
                    target_format=values["target_format"],
                    gif_duration_ms=values["gif_duration_ms"],
                    audio_format=values["audio_format"],
                    progress_callback=_batch_progress,
                )
                output_path = str(output_dir)
                ok_count = sum(1 for r in self._batch_results.values() if r["status"] == "ok")
                fail_count = sum(1 for r in self._batch_results.values() if r["status"] == "fail")
                lines = [f"批量处理完成：成功 {ok_count} 个，失败 {fail_count} 个。", f"输出目录：{output_dir}"]
                ok_outputs = [r["output"] for r in self._batch_results.values() if r["status"] == "ok" and r["output"]]
                if ok_outputs:
                    lines.append("成功输出（前 10）：")
                    for out in ok_outputs[:10]:
                        lines.append(f"  {Path(out).name}")
                fails = [(idx, r) for idx, r in self._batch_results.items() if r["status"] == "fail"]
                if fails:
                    lines.append("失败明细：")
                    for idx, r in fails:
                        name = Path(inputs[idx]).name if idx < len(inputs) else f"#{idx + 1}"
                        lines.append(f"  #{idx + 1} {name}：{r['reason']}")
                result_message = "\n".join(lines)
                self.after(0, self._sync_file_batch_preview_panel)
            elif mode == "merge_channels":
                blue_path = values.get("third_input_path")
                if not blue_path:
                    raise ValueError("缺少 B 通道图。")
                merge_rgb_channels(values["input_path"], values["second_input_path"], blue_path, values["output_path"])
                result_message = f"已保存：\n{values['output_path']}"
            elif mode == "restore_bundle":
                output_dir = Path(values["output_path"]).with_suffix("")
                restored = restore_embedded_images(values["input_path"], str(output_dir))
                result_message = "已还原：\n" + "\n".join(restored)
            elif mode == "image_crop":
                crop_image(
                    values["input_path"], values["output_path"],
                    left=values["image_width"], top=values["image_height"],
                    right=values["image_quality"], bottom=int(self.image_format_var.get() or "0"),
                )
                result_message = f"裁剪已保存：\n{values['output_path']}"
            elif mode == "image_rotate":
                rotate_image(values["input_path"], values["output_path"], angle=values["gif_duration"])
                result_message = f"旋转已保存：\n{values['output_path']}"
            elif mode == "image_mirror":
                mirror_image_file(values["input_path"], values["output_path"], direction=values["batch_action"])
                result_message = f"镜像已保存：\n{values['output_path']}"
            elif mode == "image_collage":
                collage_images(values["multi_input_paths"], values["output_path"],
                              cols=values["image_width"], cell_width=values["image_height"])
                result_message = f"拼图已保存：\n{values['output_path']}"
            elif mode == "image_nine_grid":
                output_dir = Path(values["output_path"]).with_suffix("")
                tiles = split_nine_grid(values["input_path"], str(output_dir), gap=values["image_width"])
                result_message = f"九宫格完成，共 {len(tiles)} 张：\n" + "\n".join(tiles[:9])
            elif mode == "image_stitch":
                stitch_images(values["multi_input_paths"], values["output_path"],
                            direction=values["batch_action"], width=values["image_width"], gap=values["image_quality"])
                result_message = f"长图已保存：\n{values['output_path']}"
            elif mode == "image_batch_rename":
                batch_input = Path(values["input_path"])
                renamed = batch_rename_files(str(batch_input), prefix=values["text_payload"] or "img_",
                                           start_num=values["image_width"], padding=values["image_height"])
                result_message = f"批量重命名完成，{len(renamed)} 个文件。"
            elif mode == "image_batch_suffix":
                batch_input = Path(values["input_path"])
                old_ext = self.batch_action_var.get() or "png"
                new_ext = self.pipeline_export_var.get() or "jpg"
                changed = batch_change_suffix(str(batch_input), old_ext=old_ext, new_ext=new_ext)
                result_message = f"批量改后缀完成，{len(changed)} 个文件 .{old_ext} → .{new_ext}。"
            else:
                raise ValueError(f"未知模式: {mode}")

            self.after(0, self._finish_success, output_path or values["input_path"], result_message, values)
        except Exception as exc:
            self.after(0, self._finish_error, str(exc))

    def _set_busy(self, busy: bool) -> None:
        self._busy = busy
        state = tk.DISABLED if busy else tk.NORMAL
        current_mode = self.mode_var.get()
        idle_text = MODE_META[current_mode].get("action_text", "开始处理")
        self.run_button.configure(state=state, text="处理中..." if busy else idle_text)
        self.open_folder_button.configure(state=state)
        self.status_var.set("处理中" if busy else "已完成")
        if busy:
            self.progress_bar.start()
        else:
            self.progress_bar.stop()

    def _finish_success(self, output_path: str, message: str, values: dict | None = None) -> None:
        current_mode = self.mode_var.get()
        self.run_button.configure(state=tk.NORMAL, text=MODE_META[current_mode].get("action_text", "开始处理"), command=self._start_process)
        self.open_folder_button.configure(state=tk.NORMAL)
        self.progress_bar.stop()
        if self._cancel_requested:
            self.status_var.set("已取消")
            self.last_result_var.set("操作已取消。")
            self._show_result_card("cancelled", "已取消", "操作已被用户取消。", "")
            self._open_info_section("result")
            return
        self.status_var.set("已完成")
        if current_mode == "extract_audio":
            self._last_extract_audio_path = output_path
            try:
                self.audio_preview_button.configure(state=tk.NORMAL)
            except Exception:
                pass
        self.final_path_var.set(output_path)
        mode_label = MODE_META[current_mode]["label"]

        # 计算处理前后体积变化
        size_info = ""
        size_detail = ""
        try:
            if self._multi_input_paths:
                total_in = sum(os.path.getsize(p) for p in self._multi_input_paths)
                size_info = f"\n输入总体积: {total_in/1024:.1f} KB"
                size_detail = f"输入总体积: {total_in/1024:.1f} KB"
            elif self.input_var.get():
                inp = Path(self.input_var.get())
                if inp.exists() and inp.is_file():
                    total_in = os.path.getsize(str(inp))
                    if Path(output_path).exists() and Path(output_path).is_file():
                        total_out = os.path.getsize(str(output_path))
                        ratio = (1 - total_out / total_in) * 100 if total_in > 0 else 0
                        size_info = f"\n处理前: {total_in/1024:.1f} KB → 处理后: {total_out/1024:.1f} KB ({ratio:+.0f}%)"
                        size_detail = f"{total_in/1024:.1f} KB → {total_out/1024:.1f} KB ({ratio:+.0f}%)"
                    else:
                        size_info = f"\n输入体积: {total_in/1024:.1f} KB"
                        size_detail = f"输入: {total_in/1024:.1f} KB"
        except Exception:
            pass

        self.last_result_var.set(
            f"{mode_label}已完成。\n结果位置：{output_path}{size_info}\n你可以打开输出目录，或继续处理下一张。"
        )
        output_preview_path = Path(output_path)
        self._update_output_preview_box(
            output_preview_path if output_preview_path.exists() and output_preview_path.is_file() else None,
            f"{output_preview_path.name if output_preview_path else '输出结果'} | {size_detail or '处理完成'}",
        )
        self._show_result_card("success", f"{mode_label}完成", message, size_detail, output_path)
        self._open_info_section("result")
        self._append_history_entry(current_mode, output_path, values)
        if self.auto_open_var.get():
            self._open_output_folder()

    def _finish_error(self, message: str) -> None:
        current_mode = self.mode_var.get()
        self.run_button.configure(state=tk.NORMAL, text=MODE_META[current_mode].get("action_text", "开始处理"), command=self._start_process)
        self.progress_bar.stop()
        self.status_var.set("处理失败")

        # 错误分类：提供更具体的排查建议
        hint = ""
        msg_lower = message.lower()
        if "不存在" in message or "not found" in msg_lower or "no such file" in msg_lower:
            hint = "\n→ 请确认输入文件路径正确，且文件未被移动或删除。"
        elif "磁盘" in message or "space" in msg_lower or "no space" in msg_lower:
            hint = "\n→ 磁盘空间不足，请清理后重试。"
        elif "权限" in message or "permission" in msg_lower or "denied" in msg_lower:
            hint = "\n→ 没有写入权限，请更换输出目录或检查文件是否被占用。"
        elif "损坏" in message or "corrupt" in msg_lower or "cannot identify" in msg_lower:
            hint = "\n→ 文件可能已损坏或格式不正确，请换一张图片试试。"
        elif "音频" in message or "audio" in msg_lower or "音轨" in message:
            hint = "\n→ 当前视频可能没有音频轨道，请确认后再试。"
        elif "内存" in message or "memory" in msg_lower:
            hint = "\n→ 文件过大导致内存不足，试试压缩后再处理。"
        elif "超时" in message or "timeout" in msg_lower:
            hint = "\n→ 处理超时，可能是输入文件过大或帧数过多。"
        elif "ffmpeg" in msg_lower or "编码" in message:
            hint = "\n→ 视频编码失败，请检查输入视频格式或尝试转码后再处理。"

        self.last_result_var.set(
            f"这次处理没有成功。\n原因：{message}{hint}\n建议检查输入文件、参数或输出目录后重试。"
        )
        self._show_result_card("error", "处理失败", message, hint)
        self._open_info_section("result")

    def _show_result_card(self, status: str, title: str, detail: str, extra: str = "", output_path: str = "") -> None:
        """在结果区显示内联结果卡片，替代弹窗。"""
        # 清空旧卡片
        for child in self.result_card_frame.winfo_children():
            child.destroy()

        if status == "success":
            bg = COLOR["card_success"]
            border = COLOR["success_border"]
            title_color = COLOR["text_success"]
        elif status == "error":
            bg = COLOR["card_danger"]
            border = COLOR["danger_border"]
            title_color = COLOR["text_danger"]
        else:  # cancelled
            bg = COLOR["info_bg"]
            border = COLOR["border"]
            title_color = COLOR["text_muted"]

        card = ctk.CTkFrame(self.result_card_frame, fg_color=bg, corner_radius=RADIUS["md"], border_width=1, border_color=border)
        card.grid(row=0, column=0, sticky="ew", pady=(0, SP["xs"]))
        card.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(card, text=title, text_color=title_color, font=(*FONT, FONT_SIZES["body"], "bold"), anchor="w").grid(
            row=0, column=0, sticky="ew", padx=SP["md"], pady=(SP["sm"], SP["xs"])
        )

        # 详情文本（截断到合理长度）
        display_detail = detail if len(detail) < 200 else detail[:200] + "..."
        ctk.CTkLabel(card, text=display_detail, text_color=COLOR["text"], font=(*FONT, FONT_SIZES["hint"]), wraplength=200, justify="left", anchor="w").grid(
            row=1, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["xs"])
        )

        if extra:
            ctk.CTkLabel(card, text=extra, text_color=COLOR["text_muted"], font=(*FONT, FONT_SIZES["hint"]), wraplength=200, justify="left", anchor="w").grid(
                row=2, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["xs"])
            )

        if output_path and Path(output_path).exists():
            btn_row = ctk.CTkFrame(card, fg_color="transparent")
            btn_row.grid(row=3, column=0, sticky="ew", padx=SP["md"], pady=(0, SP["sm"]))
            btn_row.grid_columnconfigure((0, 1), weight=1)
            ctk.CTkButton(btn_row, text="打开目录", width=80, height=28, fg_color=COLOR["primary"], hover_color=COLOR["primary_hover"], font=(*FONT, 10, "bold"), command=self._open_output_folder).grid(row=0, column=0, sticky="ew", padx=(0, SP["xs"]))
            ctk.CTkButton(btn_row, text="继续处理", width=80, height=28, fg_color=COLOR["btn_secondary"], text_color=COLOR["text"], hover_color=COLOR["btn_secondary_hover"], font=(*FONT, 10, "bold"), command=self._clear_mode_inputs).grid(row=0, column=1, sticky="ew", padx=(SP["xs"], 0))

    def _append_history_entry(self, mode: str, output_path: str, values: dict | None = None) -> None:
        now = datetime.now().strftime("%m-%d %H:%M")
        title = f"{now} · {MODE_META[mode]['label']}"
        output = Path(output_path)
        detail = f"输出：{output.name}"
        entry = {"mode": mode, "title": title, "detail": detail, "output_path": str(output)}
        if values:
            entry.update(
                {
                    "input_path": str(values.get("input_path") or ""),
                    "second_input_path": str(values.get("second_input_path") or ""),
                    "third_input_path": str(values.get("third_input_path") or ""),
                    "multi_input_paths": list(values.get("multi_input_paths") or []),
                    "output_dir": str(Path(values.get("output_path") or output).parent),
                    "output_name": Path(values.get("output_path") or output).name,
                    "block_size": str(values.get("block_size", "")),
                    "rounds": str(values.get("rounds", "")),
                    "gif_duration": str(values.get("gif_duration", "")),
                    "gif_loop": str(values.get("gif_loop", "")),
                    "video_fps": str(values.get("video_fps", "")),
                    "video_width": str(values.get("video_width", "")),
                    "video_start": str(values.get("video_start", "")),
                    "video_duration": str(values.get("video_duration", "")),
                    "image_width": str(values.get("image_width", "")),
                    "image_height": str(values.get("image_height", "")),
                    "image_quality": str(values.get("image_quality", "")),
                    "target_format": str(values.get("target_format", "")),
                    "batch_action": str(values.get("batch_action", "")),
                    "pipeline_action": str(values.get("pipeline_action", "")),
                    "pipeline_export": str(values.get("pipeline_export", "")),
                }
            )
        self._history_entries.insert(0, entry)
        self._history_entries = self._history_entries[:8]
        self._refresh_home_history()
        if self.remember_history_var.get():
            self._save_app_state()

    def _restore_history_entry(self, item: dict[str, object]) -> None:
        mode = str(item.get("mode") or "home")
        if mode not in MODE_META:
            self.status_var.set("历史任务模式不存在")
            return
        self._set_mode(mode)
        multi_paths = [str(path) for path in item.get("multi_input_paths", []) if str(path)] if isinstance(item.get("multi_input_paths"), list) else []
        existing_multi = [path for path in multi_paths if Path(path).exists()]
        input_path = str(item.get("input_path") or "")
        if existing_multi:
            self._multi_input_paths = existing_multi
            self._reset_queue_undo()
            self.input_var.set(" | ".join(Path(path).name for path in existing_multi))
        elif input_path and Path(input_path).exists():
            self._multi_input_paths = []
            self._reset_queue_undo()
            self.input_var.set(input_path)
        elif input_path:
            self._multi_input_paths = []
            self._reset_queue_undo()
            self.input_var.set(input_path)
            self.status_var.set("历史输入文件不存在，请重新选择")
        self.second_input_var.set(str(item.get("second_input_path") or ""))
        self.third_input_var.set(str(item.get("third_input_path") or ""))
        if item.get("output_dir"):
            self.output_dir_var.set(str(item.get("output_dir")))
        if item.get("output_name"):
            self.output_name_var.set(str(item.get("output_name")))

        restore_pairs = [
            ("block_size", self.block_var),
            ("rounds", self.rounds_var),
            ("gif_duration", self.gif_duration_var),
            ("gif_loop", self.gif_loop_var),
            ("video_fps", self.video_fps_var),
            ("video_width", self.video_width_var),
            ("video_start", self.video_start_var),
            ("video_duration", self.video_duration_var),
            ("image_width", self.image_width_var),
            ("image_height", self.image_height_var),
            ("image_quality", self.image_quality_var),
            ("target_format", self.image_format_var),
            ("batch_action", self.batch_action_var),
            ("pipeline_action", self.pipeline_action_var),
            ("pipeline_export", self.pipeline_export_var),
        ]
        for key, var in restore_pairs:
            value = str(item.get(key) or "")
            if value:
                var.set(value)

        primary = Path(existing_multi[0]) if existing_multi else (Path(input_path) if input_path else None)
        if primary and primary.exists() and primary.is_file() and primary.suffix.lower() in (".png", ".jpg", ".jpeg", ".bmp", ".webp", ".gif", ".tif", ".tiff"):
            self._load_preview(primary)
            self._update_input_preview_box(primary)
        self._update_summary()
        self._refresh_special_workbench_state()
        self.status_var.set("已恢复历史任务")
        self.last_result_var.set("历史任务已恢复。敏感内容如密钥和隐藏文本不会从历史记录中恢复，请按需重新填写。")

    def _open_history_output(self, raw_path: str) -> None:
        if not raw_path:
            self.status_var.set("这条历史记录没有保存输出路径")
            return
        path = Path(raw_path)
        target = path if path.is_dir() else path.parent
        if target.exists():
            os.startfile(target)
            self.status_var.set(f"已打开输出位置：{target}")
        else:
            self.status_var.set("历史输出位置不存在")
            messagebox.showwarning("输出位置不存在", f"找不到输出位置：\n{target}")

    def _show_help(self) -> None:
        window = ctk.CTkToplevel(self)
        window.title("使用说明")
        window.geometry("700x620")
        window.configure(fg_color=COLOR["bg"])
        window.transient(self)
        window.grab_set()

        ctk.CTkLabel(window, text="使用说明", text_color=COLOR["text"], font=(*FONT, 24, "bold")).pack(anchor="w", padx=SP["xxl"], pady=(SP["xl"], SP["sm"]))
        textbox = ctk.CTkTextbox(window, fg_color=COLOR["card"], text_color=COLOR["text"], border_width=1, border_color=COLOR["border"], corner_radius=RADIUS["lg"], font=(*FONT, FONT_SIZES["body"]))
        textbox.pack(fill="both", expand=True, padx=SP["xxl"], pady=(0, SP["lg"]))
        textbox.insert("1.0", HELP_TEXT)
        textbox.configure(state=tk.DISABLED)
        ctk.CTkButton(window, text="知道了", command=window.destroy, height=40, fg_color=COLOR["primary"], font=(*FONT, FONT_SIZES["body"], "bold")).pack(anchor="e", padx=SP["xxl"], pady=(0, SP["xl"]))

    def _open_output_folder(self) -> None:
        output = self._final_output_path()
        if output and self.mode_var.get() in ("gif_to_images", "restore_bundle", "batch_process", "video_to_images", "video_pipeline"):
            folder = output
        else:
            folder = output.parent if output else Path(self.output_dir_var.get().strip() or ".")
        if folder.exists():
            os.startfile(folder)
            self.status_var.set(f"已打开输出位置：{folder}")
        else:
            self.status_var.set("输出目录不存在")
            messagebox.showwarning("输出目录不存在", f"找不到输出位置：\n{folder}\n\n请先在输出目录或设置页选择一个存在的文件夹。")

    def _load_app_state(self) -> None:
        if not APP_STATE_PATH.exists():
            self.default_output_dir_var.set(str(Path(__file__).parent))
            return
        try:
            data = json.loads(APP_STATE_PATH.read_text(encoding="utf-8"))
        except Exception:
            self.default_output_dir_var.set(str(Path(__file__).parent))
            return
        self.default_output_dir_var.set(data.get("default_output_dir") or str(Path(__file__).parent))
        self.auto_open_var.set(bool(data.get("auto_open_output", True)))
        self.remember_history_var.set(bool(data.get("remember_history", True)))
        self.dark_mode_var.set(bool(data.get("dark_mode", False)))
        history = data.get("history", [])
        if isinstance(history, list):
            self._history_entries = [item for item in history if isinstance(item, dict)][:8]

    def _save_app_state(self) -> None:
        payload = {
            "default_output_dir": self.default_output_dir_var.get().strip(),
            "auto_open_output": bool(self.auto_open_var.get()),
            "remember_history": bool(self.remember_history_var.get()),
            "dark_mode": bool(self.dark_mode_var.get()),
            "history": self._history_entries if self.remember_history_var.get() else [],
        }
        APP_STATE_PATH.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")


def main() -> int:
    try:
        app = ConfuseImageApp()
        app.mainloop()
        return 0
    except Exception as exc:
        _crash_box(type(exc), exc, exc.__traceback__)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
