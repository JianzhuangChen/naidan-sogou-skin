# 奶蛋 · 搜狗输入法皮肤

> 芥末黄的奶蛋陪你打字～「我没法解释，因为我只是一只奶蛋」

![预览](dist/preview.png)

一款以表情包角色**奶蛋**为主角的搜狗输入法 **PC 版**皮肤。皮肤里的奶蛋全部取自奶蛋原版表情动图，逐帧挑选后抠图，不是重画的。

| 往前探 | 嘿嘿笑 | 抱肚大笑 | 生气叉腰 | 偷偷瞄 | 歪头皱眉 | 转身背影 |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| <img src="dist/stickers/naidan_lean.png" width="90"> | <img src="dist/stickers/naidan_laugh.png" width="90"> | <img src="dist/stickers/naidan_biglaugh.png" width="90"> | <img src="dist/stickers/naidan_angry.png" width="90"> | <img src="dist/stickers/naidan_glance.png" width="90"> | <img src="dist/stickers/naidan_frown.png" width="90"> | <img src="dist/stickers/naidan_back.png" width="90"> |

## 皮肤效果

- **横排候选栏**：右侧站着一只往前探的奶蛋
- **竖排候选框**：抱肚大笑的奶蛋从右下角探出头
- **状态栏**：最左边是嘿嘿笑的奶蛋，后面 6 个按钮依次是中/英、中英文标点、全/半角、软键盘、换肤、菜单
- **配色**：从原图取色，奶油色底配芥末黄描边；拼音为棕色，首选词为奶蛋眼睛的蓝绿色

## 下载

打开仓库的 [`dist/`](dist) 目录，下载皮肤文件：

| 文件 | 说明 |
|---|---|
| [`奶蛋.ssf`](dist/奶蛋.ssf) | **推荐先用这个**（zip 格式皮肤包） |
| [`奶蛋_新版格式.ssf`](dist/奶蛋_新版格式.ssf) | 上一个装不上时再试这个（加密格式皮肤包） |
| [`stickers/`](dist/stickers) | 7 张透明背景的奶蛋表情 PNG，可以单独当表情用 |

> 也可以点仓库首页右上角的 **Code → Download ZIP** 下载全部文件。

## 安装与使用

### Windows · 搜狗拼音输入法

1. **安装**：双击下载好的 `奶蛋.ssf`，搜狗会自动识别并应用皮肤。
   - 如果双击没反应，在搜狗状态栏上点右键 → **更换皮肤**，在皮肤管理界面里找到“本地导入/添加本地皮肤”一类的入口，选择这个 `.ssf` 文件。
2. **装不上怎么办**：如果提示皮肤无效，换成 `奶蛋_新版格式.ssf` 再试一次。
3. **横排 / 竖排**：皮肤两种排列都支持。在搜狗的 **属性设置 → 外观** 中切换候选项的横排或竖排，即可看到不同的奶蛋。
4. **换回原来的皮肤**：同样在 **更换皮肤** 里选择其他皮肤即可。

> 不同版本的搜狗输入法菜单名称可能略有出入，以实际界面为准。

### Linux · Fcitx / Fcitx5

可以用开源工具 [ssfconv](https://github.com/fkxxyz/ssfconv) 把 `.ssf` 转换成 Fcitx 皮肤：

```bash
# Fcitx5
mkdir -p ~/.local/share/fcitx5/themes/
./ssfconv -t fcitx5 奶蛋.ssf ~/.local/share/fcitx5/themes/naidan

# Fcitx（默认输出格式即为 fcitx）
mkdir -p ~/.config/fcitx/skin/
./ssfconv 奶蛋.ssf ~/.config/fcitx/skin/naidan
```

转换后在 Fcitx 设置里选择 `naidan` 主题。

### 手机版

本皮肤只适用于电脑版，**不支持**手机版搜狗输入法（手机端皮肤格式不同）。

## 自定义

### 调整皮肤配置

皮肤源文件都在 [`dist/naidan_skin/`](dist/naidan_skin) 里，其中 `skin.ini` 是配置文件（UTF-16 编码）：

- **文字压到奶蛋身上 / 离边框太近**：调整 `[Scheme_H1]` 或 `[Scheme_V1]` 下的 `pinyin_marge` 和 `zhongwen_marge`，四个数字依次是上、下、左、右的边距（像素）。
- **背景拉伸后变形**：调整 `layout_horizontal` / `layout_vertical`，后两个数字表示两端不参与拉伸的像素宽度。
- **改字体、字号、颜色**：修改 `[Display]` 下的 `font_ch`、`font_size`、`*_color`（颜色为 `0xBBGGRR`，注意是蓝绿红顺序）。

改完后可以用搜狗官方的皮肤编辑器打开整个文件夹重新导出，或者直接运行生成脚本。

### 重新生成皮肤

```bash
pip install pillow pycryptodome numpy
python3 build_skin.py
```

`build_skin.py` 会读取 `assets/cutouts/` 里的奶蛋抠图，生成背景、按钮图标、预览图和贴纸，再打包成两个 `.ssf`。想换成别的表情，修改脚本中 `make_horizontal`、`make_vertical`、`make_statusbar` 里用到的表情名即可。

### 抠一张新的表情

抠图没有用任何 AI 模型，用的是 OpenCV 的 GrabCut 算法，配合人工标注的轮廓：

1. 把原始动图放进 `sources/`（这个目录不入库）。
2. 用 `tools/grid.py` 给某一帧画上坐标网格，方便标注：
   ```bash
   python3 tools/grid.py sources/xxx.webp <帧号> grid.png
   ```
3. 在 `tools/specs.json` 里加一项：`outer` 是框住整只奶蛋的外轮廓，`inner` 是肯定属于奶蛋的内轮廓，可选的 `bg` 用来强制排除背景（比如背后的柱子、地上的影子）。
4. 运行抠图，结果输出到 `assets/cutouts/cut_<name>.png`，同时生成一张 `check.png` 检查图（粉色底）：
   ```bash
   pip install opencv-python-headless numpy pillow
   python3 tools/gc.py tools/specs.json assets/cutouts <name>
   ```

## 素材来源

奶蛋原图均来自 [奶蛙Hub · 奶蛋系列](https://naiwahub.com/zh/series/nai-dan)：

| 表情 | 原图页面 | 原始出处 |
|---|---|---|
| 往前探 | [community-naiwa-402289cf0cd2](https://naiwahub.com/zh/memes/community-naiwa-402289cf0cd2) | 百度贴吧 |
| 嘿嘿笑、抱肚大笑 | [dot-naiwa-1079](https://naiwahub.com/zh/memes/dot-naiwa-1079) | qiubiaoqing.com |
| 生气叉腰 | [github-naiwa-803c3f01fceb](https://naiwahub.com/zh/memes/github-naiwa-803c3f01fceb) | [musemantic/NaiLoong](https://github.com/musemantic/NaiLoong) |
| 偷偷瞄 | [community-naiwa-e6e840bc03bd](https://naiwahub.com/zh/memes/community-naiwa-e6e840bc03bd) | 百度贴吧 |
| 歪头皱眉 | [community-naiwa-32bb5bf44bcd](https://naiwahub.com/zh/memes/community-naiwa-32bb5bf44bcd) | 百度贴吧 |
| 转身背影 | [dot-naiwa-1081](https://naiwahub.com/zh/memes/dot-naiwa-1081) | qiubiaoqing.com |
| （参考）左右扭动 | [dot-naiwa-1076](https://naiwahub.com/zh/memes/dot-naiwa-1076) | qiubiaoqing.com |

以上页面均标注“作者暂未核实，权利归相应权利人”。

## 许可证

- **代码**（`build_skin.py`、`tools/`）基于 [MIT 协议](LICENSE) 开源。
- **奶蛋形象及由其抠出、合成的图片**（`assets/cutouts/`、`dist/` 下含奶蛋的图片和皮肤包）**不适用 MIT 协议**，版权归原作者所有，本仓库仅供个人学习和非商业使用。如果你是权利人并希望移除，请提 [Issue](https://github.com/JianzhuangChen/naidan-sogou-skin/issues)。

## 说明

两种 `.ssf` 打包格式是参照 [ssfconv](https://github.com/fkxxyz/ssfconv) 的解包逻辑实现的，尚未在所有版本的搜狗输入法上实测。遇到装不上或显示错位的问题，欢迎提 [Issue](https://github.com/JianzhuangChen/naidan-sogou-skin/issues)。
