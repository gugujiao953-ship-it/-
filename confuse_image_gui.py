#!/usr/bin/env python3
"""Desktop GUI for the image toolkit."""

from __future__ import annotations

import os
import threading
import tkinter as tk
from pathlib import Path
from tkinter import filedialog, messagebox

import customtkinter as ctk
from PIL import Image

from confuse_image import (
    create_phantom_image,
    create_prism_tank_image,
    extract_text_from_image,
    hide_text_in_image,
    merge_rgb_channels,
    process_image,
    restore_embedded_images,
    split_rgb_channels,
)

IMAGE_TYPES = [
    ("图片文件", "*.png *.bmp *.tif *.tiff *.webp *.jpg *.jpeg"),
    ("PNG 文件", "*.png"),
    ("所有文件", "*.*"),
]

INVALID_FILENAME_CHARS = set('<>:"/\\|?*')

MODE_META = {
    "encode": {
        "label": "生成混淆图",
        "title": "可逆混淆",
        "description": "把普通图像转成混淆图，再用相同参数还原。",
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
        "input_label": "R 通道图",
        "second_label": "G 通道图",
        "output_suffix": "_通道还原",
        "needs_second": True,
        "needs_key": False,
        "needs_params": False,
        "needs_text": False,
        "supports_output": True,
    },
}

HELP_TEXT = """影图转换器使用说明

一、功能列表与推荐顺序
1. 生成混淆图：普通图 -> 混淆图（可逆）
2. 还原原图：混淆图 -> 原图（参数必须一致）
3. 隐藏文字：将文本写入图片
4. 读取隐藏文字：读取已隐藏文本
5. 幻影坦克：白底/黑底双图合成透明图
6. 光棱坦克：可见底图 + 隐藏图合成 RGB 图
7. 通道拆分：拆出 R/G/B 三张图
8. 通道合并还原：R/G/B 三张图合并还原彩色图
9. 全类型还原：从新版输出图一键还原原始素材

二、各功能输入输出
1. 生成混淆图
- 输入：输入图片、密钥、分块、轮数
- 输出：混淆图 PNG

2. 还原原图
- 输入：混淆图、与生成时完全一致的密钥/分块/轮数
- 输出：还原图 PNG

3. 隐藏文字
- 输入：载体图片、文本、密钥
- 输出：带隐藏文本的 PNG

4. 读取隐藏文字
- 输入：隐藏文字图、密钥
- 输出：文本内容（界面直接显示）

5. 幻影坦克
- 输入：白底图、黑底图
- 输出：透明 PNG（黑白背景显示不同内容）

6. 光棱坦克
- 输入：可见底图、隐藏图
- 输出：RGB 合成图（红色滤镜下隐藏图更明显）

7. 通道拆分
- 输入：任意 RGB 图片
- 输出：_R.png / _G.png / _B.png 三张通道图

8. 通道合并还原
- 输入：R 通道图、G 通道图、B 通道图
- 输出：合并后的彩色图

9. 全类型还原
- 输入：由本工具新版生成的 幻影坦克/光棱坦克/隐藏文字 输出图
- 输出：自动还原出对应原始素材（输出到同名文件夹）

三、关键注意事项
1. 还原原图仅对“混淆图”生效，且参数必须完全一致。
2. 全类型还原仅对新版生成并写入还原信息的图片生效，旧版图片可能无法一键还原。
3. 建议统一使用 PNG，避免有损压缩影响隐写或可逆恢复效果。
4. 文件名不要包含以下字符：<>:"/\\|?*
"""


class ConfuseImageApp(ctk.CTk):
    def __init__(self) -> None:
        super().__init__()
        ctk.set_appearance_mode("light")

        self.title("影图转换器")
        self.geometry("1020x760")
        self.minsize(860, 680)
        self.configure(fg_color="#EEF3ED")

        self.mode_var = ctk.StringVar(value="encode")
        self.mode_title_var = ctk.StringVar()
        self.mode_desc_var = ctk.StringVar()
        self.status_var = ctk.StringVar(value="待处理")
        self.input_var = ctk.StringVar()
        self.second_input_var = ctk.StringVar()
        self.third_input_var = ctk.StringVar()
        self.output_dir_var = ctk.StringVar()
        self.output_name_var = ctk.StringVar()
        self.key_var = ctk.StringVar()
        self.block_var = ctk.StringVar(value="16")
        self.rounds_var = ctk.StringVar(value="3")
        self.hidden_text_var = ctk.StringVar()
        self.final_path_var = ctk.StringVar(value="尚未设置输出")
        self.params_value_var = ctk.StringVar(value="-")
        self.preview_note_var = ctk.StringVar(value="选择图片后会在这里显示预览。")
        self.text_result_var = ctk.StringVar(value="")

        self._filename_dirty = False
        self._preview_image: ctk.CTkImage | None = None
        self._mode_buttons: dict[str, ctk.CTkButton] = {}
        self._layout_mode = ""

        self._build_ui()
        self._bind_updates()
        self._set_mode("encode")
        self.bind("<Configure>", self._on_resize)

    def _build_ui(self) -> None:
        self.grid_columnconfigure(0, weight=0)
        self.grid_columnconfigure(1, weight=1)
        self.grid_columnconfigure(2, weight=0)
        self.grid_rowconfigure(0, weight=1)

        self._build_sidebar()
        self._build_workspace()
        self._build_inspector()
        self._apply_responsive_layout()

    def _build_sidebar(self) -> None:
        sidebar = ctk.CTkFrame(self, width=170, corner_radius=0, fg_color="#16261F")
        sidebar.grid(row=0, column=0, sticky="nsew")
        sidebar.grid_rowconfigure(3, weight=1)

        ctk.CTkLabel(sidebar, text="影图", text_color="#F7FBF7", font=("Microsoft YaHei UI", 30, "bold")).grid(
            row=0, column=0, sticky="w", padx=18, pady=(24, 0)
        )
        ctk.CTkLabel(
            sidebar,
            text="影图转换与隐写工具",
            text_color="#9FB2A8",
            font=("Microsoft YaHei UI", 12),
        ).grid(row=1, column=0, sticky="w", padx=18, pady=(4, 18))

        mode_list = ctk.CTkFrame(sidebar, fg_color="transparent")
        mode_list.grid(row=2, column=0, sticky="ew", padx=10)
        mode_order = ("encode", "decode", "hide_text", "read_text", "phantom", "prism", "split_channels", "merge_channels", "restore_bundle")
        for index, mode in enumerate(mode_order):
            button = ctk.CTkButton(
                mode_list,
                text=MODE_META[mode]["label"],
                height=40,
                corner_radius=10,
                anchor="w",
                fg_color="transparent",
                hover_color="#22342B",
                text_color="#E6EFE9",
                font=("Microsoft YaHei UI", 13, "bold"),
                command=lambda m=mode: self._set_mode(m),
            )
            button.grid(row=index, column=0, sticky="ew", padx=8, pady=4)
            self._mode_buttons[mode] = button

    def _build_workspace(self) -> None:
        workspace = ctk.CTkFrame(self, fg_color="transparent")
        self.workspace_frame = workspace
        workspace.grid(row=0, column=1, sticky="nsew", padx=(16, 8), pady=16)
        workspace.grid_columnconfigure(0, weight=1)
        workspace.grid_rowconfigure(1, weight=1)

        hero = ctk.CTkFrame(workspace, fg_color="#E7F0E8", corner_radius=16, border_width=1, border_color="#D5E1D6")
        hero.grid(row=0, column=0, sticky="ew", pady=(0, 12))
        hero.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(hero, textvariable=self.mode_title_var, text_color="#17211C", font=("Microsoft YaHei UI", 30, "bold")).grid(
            row=0, column=0, sticky="w", padx=20, pady=(16, 4)
        )
        ctk.CTkLabel(hero, textvariable=self.mode_desc_var, text_color="#4D5F56", font=("Microsoft YaHei UI", 12)).grid(
            row=1, column=0, sticky="w", padx=20, pady=(0, 14)
        )

        ctk.CTkButton(
            hero,
            text="说明",
            command=self._show_help,
            width=70,
            height=34,
            fg_color="#FFFFFF",
            hover_color="#F4F7F4",
            text_color="#17211C",
            border_width=1,
            border_color="#D5E1D6",
            font=("Microsoft YaHei UI", 12, "bold"),
        ).grid(row=0, column=1, rowspan=2, sticky="e", padx=(10, 20))

        body = ctk.CTkScrollableFrame(workspace, fg_color="transparent")
        self.body = body
        body.grid(row=1, column=0, sticky="nsew")
        body.grid_columnconfigure(0, weight=1)

        self.input_card = self._make_card(body, "输入资源", 0)
        self.settings_card = self._make_card(body, "参数与操作", 1)
        self.output_card = self._make_card(body, "导出设置", 2)

        self._build_input_card(self.input_card)
        self._build_settings_card(self.settings_card)
        self._build_output_card(self.output_card)

    def _build_inspector(self) -> None:
        inspector = ctk.CTkFrame(self, width=250, fg_color="#F8FBF8", corner_radius=16, border_width=1, border_color="#D8E3D8")
        self.inspector_frame = inspector
        inspector.grid(row=0, column=2, sticky="nsew", padx=(0, 16), pady=16)
        inspector.grid_columnconfigure(0, weight=1)

        ctk.CTkLabel(inspector, text="预览与状态", text_color="#17211C", font=("Microsoft YaHei UI", 18, "bold")).grid(
            row=0, column=0, sticky="w", padx=16, pady=(16, 10)
        )
        self.preview_label = ctk.CTkLabel(
            inspector,
            text="未选择图片",
            text_color="#78867E",
            font=("Microsoft YaHei UI", 15),
            fg_color="#F1F6F1",
            corner_radius=12,
            width=210,
            height=220,
        )
        self.preview_label.grid(row=1, column=0, sticky="ew", padx=16, pady=(0, 10))

        summary = ctk.CTkFrame(inspector, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#DCE6DC")
        summary.grid(row=2, column=0, sticky="ew", padx=16, pady=(0, 10))
        summary.grid_columnconfigure(1, weight=1)
        self._summary_row(summary, 0, "状态", self.status_var)
        self._summary_row(summary, 1, "模式", self.mode_title_var)
        self._summary_row(summary, 2, "输出", self.final_path_var, wrap=160)
        self._summary_row(summary, 3, "参数", self.params_value_var, wrap=160)

        result_box = ctk.CTkFrame(inspector, fg_color="#FFFFFF", corner_radius=12, border_width=1, border_color="#DCE6DC")
        result_box.grid(row=3, column=0, sticky="ew", padx=16, pady=(0, 16))
        ctk.CTkLabel(result_box, text="读取结果", text_color="#17211C", font=("Microsoft YaHei UI", 13, "bold")).pack(anchor="w", padx=12, pady=(10, 4))
        self.text_result_label = ctk.CTkLabel(
            result_box,
            textvariable=self.text_result_var,
            text_color="#4D5F56",
            font=("Microsoft YaHei UI", 11),
            wraplength=200,
            justify="left",
        )
        self.text_result_label.pack(anchor="w", padx=12, pady=(0, 10))

    def _make_card(self, parent: ctk.CTkFrame, title: str, row: int) -> ctk.CTkFrame:
        card = ctk.CTkFrame(parent, fg_color="#FFFFFF", corner_radius=16, border_width=1, border_color="#D8E3D8")
        card.grid(row=row, column=0, sticky="ew", padx=6, pady=6)
        card.grid_columnconfigure(1, weight=1)
        ctk.CTkLabel(card, text=title, text_color="#17211C", font=("Microsoft YaHei UI", 17, "bold")).grid(
            row=0, column=0, columnspan=2, sticky="w", padx=16, pady=(14, 12)
        )
        return card

    def _build_input_card(self, card: ctk.CTkFrame) -> None:
        self.input_label = ctk.CTkLabel(card, text="输入图片", text_color="#52625A", font=("Microsoft YaHei UI", 11, "bold"))
        self.input_label.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 8))
        input_row = ctk.CTkFrame(card, fg_color="transparent")
        input_row.grid(row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 10))
        input_row.grid_columnconfigure(0, weight=1)
        self.input_entry = ctk.CTkEntry(input_row, textvariable=self.input_var, height=38, border_color="#D8E3D8")
        self.input_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(input_row, text="选图", command=self._select_input, width=86, height=38, fg_color="#22342C", font=("Microsoft YaHei UI", 12, "bold")).grid(
            row=0, column=1, sticky="e"
        )

        self.second_input_label = ctk.CTkLabel(card, text="第二张图", text_color="#52625A", font=("Microsoft YaHei UI", 11, "bold"))
        self.second_input_label.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 8))
        self.second_input_row = ctk.CTkFrame(card, fg_color="transparent")
        self.second_input_row.grid(row=4, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 10))
        self.second_input_row.grid_columnconfigure(0, weight=1)
        self.second_input_entry = ctk.CTkEntry(self.second_input_row, textvariable=self.second_input_var, height=38, border_color="#D8E3D8")
        self.second_input_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(self.second_input_row, text="选图", command=self._select_second_input, width=86, height=38, fg_color="#EEF3EE", text_color="#17211C", font=("Microsoft YaHei UI", 12, "bold")).grid(
            row=0, column=1, sticky="e"
        )

        self.third_input_label = ctk.CTkLabel(card, text="第三张图", text_color="#52625A", font=("Microsoft YaHei UI", 11, "bold"))
        self.third_input_label.grid(row=5, column=0, sticky="w", padx=16, pady=(0, 8))
        self.third_input_row = ctk.CTkFrame(card, fg_color="transparent")
        self.third_input_row.grid(row=6, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 10))
        self.third_input_row.grid_columnconfigure(0, weight=1)
        self.third_input_entry = ctk.CTkEntry(self.third_input_row, textvariable=self.third_input_var, height=38, border_color="#D8E3D8")
        self.third_input_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(self.third_input_row, text="选图", command=self._select_third_input, width=86, height=38, fg_color="#EEF3EE", text_color="#17211C", font=("Microsoft YaHei UI", 12, "bold")).grid(
            row=0, column=1, sticky="e"
        )

    def _build_settings_card(self, card: ctk.CTkFrame) -> None:
        self.key_label = ctk.CTkLabel(card, text="密钥", text_color="#52625A", font=("Microsoft YaHei UI", 11, "bold"))
        self.key_label.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 10))
        self.key_entry = ctk.CTkEntry(card, textvariable=self.key_var, show="*", height=38, border_color="#D8E3D8")
        self.key_entry.grid(row=1, column=1, sticky="ew", padx=(0, 16), pady=(0, 10))

        self.param_label = ctk.CTkLabel(card, text="分块 / 轮数", text_color="#52625A", font=("Microsoft YaHei UI", 11, "bold"))
        self.param_label.grid(row=2, column=0, sticky="w", padx=16, pady=(0, 10))
        self.param_row = ctk.CTkFrame(card, fg_color="transparent")
        self.param_row.grid(row=2, column=1, sticky="ew", padx=(0, 16), pady=(0, 10))
        self.param_row.grid_columnconfigure((0, 1), weight=1)
        self.block_entry = ctk.CTkEntry(self.param_row, textvariable=self.block_var, height=36, border_color="#D8E3D8")
        self.block_entry.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.rounds_entry = ctk.CTkEntry(self.param_row, textvariable=self.rounds_var, height=36, border_color="#D8E3D8")
        self.rounds_entry.grid(row=0, column=1, sticky="ew", padx=(6, 0))

        self.text_label = ctk.CTkLabel(card, text="隐藏文本", text_color="#52625A", font=("Microsoft YaHei UI", 11, "bold"))
        self.text_label.grid(row=3, column=0, sticky="nw", padx=16, pady=(0, 10))
        self.text_entry = ctk.CTkTextbox(card, height=96, border_width=1, border_color="#D8E3D8", fg_color="#FFFFFF", text_color="#17211C", corner_radius=10)
        self.text_entry.grid(row=3, column=1, sticky="ew", padx=(0, 16), pady=(0, 10))

        action_row = ctk.CTkFrame(card, fg_color="transparent")
        action_row.grid(row=4, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 16))
        action_row.grid_columnconfigure((0, 1), weight=1)
        self.run_button = ctk.CTkButton(action_row, text="开始处理", command=self._start_process, height=40, fg_color="#0F766E", hover_color="#0B5F59", font=("Microsoft YaHei UI", 13, "bold"))
        self.run_button.grid(row=0, column=0, sticky="ew", padx=(0, 6))
        self.clear_button = ctk.CTkButton(action_row, text="清空当前模式", command=self._clear_mode_inputs, height=40, fg_color="#EEF3EE", text_color="#17211C", font=("Microsoft YaHei UI", 13, "bold"))
        self.clear_button.grid(row=0, column=1, sticky="ew", padx=(6, 0))

    def _build_output_card(self, card: ctk.CTkFrame) -> None:
        self.output_dir_label = ctk.CTkLabel(card, text="输出目录", text_color="#52625A", font=("Microsoft YaHei UI", 11, "bold"))
        self.output_dir_label.grid(row=1, column=0, sticky="w", padx=16, pady=(0, 8))
        out_row = ctk.CTkFrame(card, fg_color="transparent")
        out_row.grid(row=2, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 10))
        out_row.grid_columnconfigure(0, weight=1)
        self.output_dir_entry = ctk.CTkEntry(out_row, textvariable=self.output_dir_var, height=38, border_color="#D8E3D8")
        self.output_dir_entry.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        ctk.CTkButton(out_row, text="目录", command=self._select_output_dir, width=86, height=38, fg_color="#EEF3EE", text_color="#17211C", font=("Microsoft YaHei UI", 12, "bold")).grid(
            row=0, column=1, sticky="e"
        )

        self.output_name_label = ctk.CTkLabel(card, text="输出文件名", text_color="#52625A", font=("Microsoft YaHei UI", 11, "bold"))
        self.output_name_label.grid(row=3, column=0, sticky="w", padx=16, pady=(0, 8))
        self.output_name_entry = ctk.CTkEntry(card, textvariable=self.output_name_var, height=38, border_color="#D8E3D8")
        self.output_name_entry.grid(row=4, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 10))
        self.output_name_entry.bind("<KeyRelease>", self._on_filename_typed)

        ctk.CTkLabel(card, text="最终输出路径", text_color="#687770", font=("Microsoft YaHei UI", 11, "bold")).grid(
            row=5, column=0, sticky="nw", padx=16, pady=(0, 6)
        )
        ctk.CTkLabel(card, textvariable=self.final_path_var, text_color="#17211C", font=("Microsoft YaHei UI", 11), wraplength=540, justify="left").grid(
            row=6, column=0, columnspan=2, sticky="w", padx=16, pady=(0, 8)
        )

        self.open_folder_button = ctk.CTkButton(
            card,
            text="打开输出目录",
            command=self._open_output_folder,
            height=38,
            fg_color="#23342C",
            hover_color="#1B2822",
            state=tk.DISABLED,
            font=("Microsoft YaHei UI", 12, "bold"),
        )
        self.open_folder_button.grid(row=7, column=0, columnspan=2, sticky="ew", padx=16, pady=(0, 16))

    def _summary_row(self, parent: ctk.CTkFrame, row: int, label: str, var: ctk.StringVar, wrap: int = 0) -> None:
        ctk.CTkLabel(parent, text=label, text_color="#708078", font=("Microsoft YaHei UI", 11, "bold")).grid(
            row=row, column=0, sticky="nw", padx=(12, 8), pady=(10 if row == 0 else 6, 6)
        )
        ctk.CTkLabel(parent, textvariable=var, text_color="#17211C", font=("Microsoft YaHei UI", 11), wraplength=wrap, justify="left").grid(
            row=row, column=1, sticky="ew", padx=(0, 12), pady=(10 if row == 0 else 6, 6)
        )

    def _bind_updates(self) -> None:
        self.output_dir_var.trace_add("write", lambda *_: self._update_summary())
        self.output_name_var.trace_add("write", lambda *_: self._update_summary())
        self.block_var.trace_add("write", lambda *_: self._update_summary())
        self.rounds_var.trace_add("write", lambda *_: self._update_summary())
        self.second_input_var.trace_add("write", lambda *_: self._update_summary())
        self.third_input_var.trace_add("write", lambda *_: self._update_summary())
        self.key_var.trace_add("write", lambda *_: self._update_summary())

    def _on_resize(self, _event: tk.Event) -> None:
        self._apply_responsive_layout()

    def _apply_responsive_layout(self) -> None:
        mode = "wide" if self.winfo_width() >= 1320 else "compact"
        if mode == self._layout_mode:
            return
        self._layout_mode = mode
        if mode == "wide":
            self.grid_columnconfigure(2, minsize=250)
            self.inspector_frame.grid()
        else:
            self.grid_columnconfigure(2, minsize=0)
            self.inspector_frame.grid_remove()

    def _set_mode(self, mode: str) -> None:
        self.mode_var.set(mode)
        meta = MODE_META[mode]
        self.mode_title_var.set(meta["title"])
        self.mode_desc_var.set(meta["description"])
        self.text_result_var.set("")
        for name, button in self._mode_buttons.items():
            if name == mode:
                button.configure(fg_color="#F3F8F3", text_color="#17211C")
            else:
                button.configure(fg_color="transparent", text_color="#E6EFE9")
        if self.input_var.get() and (not self._filename_dirty or not self.output_name_var.get()):
            self._set_default_output_name(Path(self.input_var.get()))
        self._sync_mode_ui()
        self._update_summary()

    def _sync_mode_ui(self) -> None:
        meta = MODE_META[self.mode_var.get()]
        self.input_label.configure(text=meta["input_label"])
        self.preview_note_var.set(meta["description"])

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

        if meta["needs_key"]:
            self.key_label.grid()
            self.key_entry.grid()
        else:
            self.key_label.grid_remove()
            self.key_entry.grid_remove()

        if meta["needs_params"]:
            self.param_label.grid()
            self.param_row.grid()
        else:
            self.param_label.grid_remove()
            self.param_row.grid_remove()

        if meta["needs_text"]:
            self.text_label.grid()
            self.text_entry.grid()
        else:
            self.text_label.grid_remove()
            self.text_entry.grid_remove()

        if meta["supports_output"]:
            self.output_card.grid()
        else:
            self.output_card.grid_remove()

    def _select_input(self) -> None:
        title = "选择输入图片"
        path = filedialog.askopenfilename(title=title, filetypes=IMAGE_TYPES)
        if not path:
            return
        src = Path(path)
        self.input_var.set(str(src))
        if not self.output_dir_var.get().strip():
            self.output_dir_var.set(str(src.parent))
        if MODE_META[self.mode_var.get()]["supports_output"] and (not self._filename_dirty or not self.output_name_var.get()):
            self._set_default_output_name(src)
        self._load_preview(src)
        self._update_summary()

    def _select_second_input(self) -> None:
        path = filedialog.askopenfilename(title="选择第二张图", filetypes=IMAGE_TYPES)
        if path:
            self.second_input_var.set(path)

    def _select_third_input(self) -> None:
        path = filedialog.askopenfilename(title="选择第三张图", filetypes=IMAGE_TYPES)
        if path:
            self.third_input_var.set(path)

    def _select_output_dir(self) -> None:
        initial = self.output_dir_var.get().strip() or str(Path.home())
        path = filedialog.askdirectory(title="选择输出目录", initialdir=initial)
        if path:
            self.output_dir_var.set(path)

    def _clear_mode_inputs(self) -> None:
        self.input_var.set("")
        self.second_input_var.set("")
        self.third_input_var.set("")
        self.output_name_var.set("")
        self.hidden_text_var.set("")
        self.text_entry.delete("1.0", "end")
        self.text_result_var.set("")
        self._filename_dirty = False
        if self.mode_var.get() not in ("phantom", "prism", "split_channels"):
            self.key_var.set("")
        self.block_var.set("16")
        self.rounds_var.set("3")
        self._preview_image = None
        self.preview_label.configure(text="未选择图片", image=None)
        self.status_var.set("已清空当前模式")
        self.open_folder_button.configure(state=tk.DISABLED)
        self._update_summary()

    def _set_default_output_name(self, input_path: Path) -> None:
        suffix = MODE_META[self.mode_var.get()]["output_suffix"]
        self.output_name_var.set(f"{input_path.stem}{suffix}.png")
        self._filename_dirty = False

    def _on_filename_typed(self, _event: tk.Event) -> None:
        self._filename_dirty = True
        self._update_summary()

    def _load_preview(self, path: Path) -> None:
        try:
            image = Image.open(path)
            image.thumbnail((220, 220))
            self._preview_image = ctk.CTkImage(light_image=image.copy(), size=image.size)
            self.preview_label.configure(text="", image=self._preview_image)
        except Exception:
            self._preview_image = None
            self.preview_label.configure(text="无法预览", image=None)

    def _final_output_path(self) -> Path | None:
        output_dir = self.output_dir_var.get().strip()
        output_name = self.output_name_var.get().strip()
        if not output_dir or not output_name:
            return None
        path = Path(output_dir) / output_name
        if path.suffix.lower() != ".png":
            path = path.with_suffix(".png")
        return path

    def _update_summary(self) -> None:
        mode = self.mode_var.get()
        output_path = self._final_output_path()
        if MODE_META[mode]["supports_output"] and output_path:
            self.final_path_var.set(str(output_path))
        elif not MODE_META[mode]["supports_output"]:
            self.final_path_var.set("本模式直接显示结果，不写输出文件")
        else:
            self.final_path_var.set("尚未设置输出")

        if mode in ("encode", "decode"):
            self.params_value_var.set(f"密钥: {'已填' if self.key_var.get() else '未填'} / 分块 {self.block_var.get()} / 轮数 {self.rounds_var.get()}")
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

    def _validate(self) -> dict | None:
        mode = self.mode_var.get()
        meta = MODE_META[mode]
        input_path = Path(self.input_var.get().strip())
        second_input = Path(self.second_input_var.get().strip()) if meta["needs_second"] else None
        third_input = Path(self.third_input_var.get().strip()) if mode == "merge_channels" else None
        output_path = self._final_output_path() if meta["supports_output"] else None
        key = self.key_var.get()

        if not input_path.exists():
            messagebox.showerror("缺少输入", "请选择有效的输入图片。")
            return None
        if second_input is not None and not second_input.exists():
            messagebox.showerror("缺少第二张图", "请补充第二张图片。")
            return None
        if third_input is not None and not third_input.exists():
            messagebox.showerror("缺少第三张图", "请补充 B 通道图。")
            return None
        if meta["needs_key"] and not key:
            messagebox.showerror("缺少密钥", "请填写密钥。")
            return None

        block_size = 16
        rounds = 3
        if meta["needs_params"]:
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
        if meta["needs_text"]:
            text_payload = self.text_entry.get("1.0", "end").strip()
            if not text_payload:
                messagebox.showerror("缺少文本", "请填写要隐藏的文字。")
                return None

        if meta["supports_output"]:
            if output_path is None:
                if not self.output_dir_var.get().strip():
                    self.output_dir_var.set(str(input_path.parent))
                if not self.output_name_var.get().strip():
                    self._set_default_output_name(input_path)
                output_path = self._final_output_path()
            if output_path is None:
                messagebox.showerror("缺少输出", "请设置输出目录和文件名。")
                return None
            if any(ch in INVALID_FILENAME_CHARS for ch in output_path.name):
                messagebox.showerror("文件名错误", "文件名包含非法字符：<>:\"/\\|?*")
                return None
            if not output_path.parent.exists():
                messagebox.showerror("目录不存在", "输出目录不存在。")
                return None
            if output_path.exists() and not messagebox.askyesno("文件已存在", "输出文件已存在，是否覆盖？"):
                return None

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
        }

    def _start_process(self) -> None:
        values = self._validate()
        if values is None:
            return
        self._set_busy(True)
        threading.Thread(target=self._process, args=(values,), daemon=True).start()

    def _process(self, values: dict) -> None:
        mode = values["mode"]
        try:
            result_message = ""
            output_path = values["output_path"]

            if mode in ("encode", "decode"):
                process_image(mode, values["input_path"], output_path, values["key"], values["block_size"], values["rounds"])
                result_message = f"已保存：\n{output_path}"
            elif mode == "phantom":
                create_phantom_image(values["input_path"], values["second_input_path"], output_path)
                result_message = f"已保存：\n{output_path}"
            elif mode == "prism":
                create_prism_tank_image(values["input_path"], values["second_input_path"], output_path)
                result_message = f"已保存：\n{output_path}"
            elif mode == "hide_text":
                hide_text_in_image(values["input_path"], output_path, values["text_payload"], values["key"])
                result_message = f"文字已写入：\n{output_path}"
            elif mode == "read_text":
                text = extract_text_from_image(values["input_path"], values["key"])
                result_message = f"读取成功：\n{text}"
                self.after(0, self.text_result_var.set, text)
            elif mode == "split_channels":
                path = Path(values["output_path"])
                prefix = str(path.with_suffix(""))
                r_path, g_path, b_path = split_rgb_channels(values["input_path"], prefix)
                result_message = f"已输出：\n{r_path}\n{g_path}\n{b_path}"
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
            else:
                raise ValueError(f"未知模式: {mode}")

            self.after(0, self._finish_success, output_path or values["input_path"], result_message)
        except Exception as exc:
            self.after(0, self._finish_error, str(exc))

    def _set_busy(self, busy: bool) -> None:
        state = tk.DISABLED if busy else tk.NORMAL
        self.run_button.configure(state=state, text="处理中..." if busy else "开始处理")
        self.open_folder_button.configure(state=tk.DISABLED if busy else self.open_folder_button.cget("state"))
        self.status_var.set("处理中" if busy else self.status_var.get())

    def _finish_success(self, output_path: str, message: str) -> None:
        self.run_button.configure(state=tk.NORMAL, text="开始处理")
        self.open_folder_button.configure(state=tk.NORMAL)
        self.status_var.set("已完成")
        self.final_path_var.set(output_path)
        messagebox.showinfo("处理完成", message)

    def _finish_error(self, message: str) -> None:
        self.run_button.configure(state=tk.NORMAL, text="开始处理")
        self.status_var.set("处理失败")
        messagebox.showerror("处理失败", message)

    def _show_help(self) -> None:
        window = ctk.CTkToplevel(self)
        window.title("使用说明")
        window.geometry("700x620")
        window.configure(fg_color="#EEF3ED")
        window.transient(self)
        window.grab_set()

        ctk.CTkLabel(window, text="使用说明", text_color="#17211C", font=("Microsoft YaHei UI", 24, "bold")).pack(anchor="w", padx=24, pady=(20, 10))
        textbox = ctk.CTkTextbox(window, fg_color="#FFFFFF", text_color="#17211C", border_width=1, border_color="#D8E3D8", corner_radius=12, font=("Microsoft YaHei UI", 13))
        textbox.pack(fill="both", expand=True, padx=24, pady=(0, 16))
        textbox.insert("1.0", HELP_TEXT)
        textbox.configure(state=tk.DISABLED)
        ctk.CTkButton(window, text="知道了", command=window.destroy, height=40, fg_color="#0F766E", font=("Microsoft YaHei UI", 13, "bold")).pack(anchor="e", padx=24, pady=(0, 20))

    def _open_output_folder(self) -> None:
        output = self._final_output_path()
        folder = output.parent if output else Path(self.output_dir_var.get().strip() or ".")
        if folder.exists():
            os.startfile(folder)


def main() -> int:
    app = ConfuseImageApp()
    app.mainloop()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
