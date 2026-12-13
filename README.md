# 奶蛋 · 搜狗输入法皮肤

> 黄澄澄的奶蛋陪你打字～「我没法解释，因为我只是一只奶蛋」

![预览](dist/preview.png)

一款奶油黄配色的搜狗输入法 **PC 版** 皮肤。奶油色底、蛋黄色描边，点缀小星星和粉色爱心，候选框里蹲着一只绿眼睛的奶蛋。

| 微笑 | 大笑 | 眨眼 | 困了 |
|:---:|:---:|:---:|:---:|
| <img src="dist/naidan_smile.png" width="96"> | <img src="dist/naidan_laugh.png" width="96"> | <img src="dist/naidan_wink.png" width="96"> | <img src="dist/naidan_sleepy.png" width="96"> |

## 特色

- **横排候选栏**：右侧站着一只微笑的奶蛋
- **竖排候选框**：右下角有一只眨眼的奶蛋
- **状态栏**：最左边是奶蛋头像，后面是 6 个按钮：中/英、中英文标点、全/半角、软键盘、换肤、菜单
- **配色**：拼音为棕色，候选词为深棕，首选词为奶蛋眼睛的绿色

## 下载

打开仓库的 [`dist/`](dist) 目录，下载皮肤文件：

| 文件 | 说明 |
|---|---|
| [`奶蛋.ssf`](dist/奶蛋.ssf) | **推荐先用这个**（zip 格式皮肤包） |
| [`奶蛋_新版格式.ssf`](dist/奶蛋_新版格式.ssf) | 上一个装不上时再试这个（加密格式皮肤包） |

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

皮肤的源文件都在 [`dist/naidan_skin/`](dist/naidan_skin) 里：

| 文件 | 作用 |
|---|---|
| `skin.ini` | 皮肤配置：名称、字体、颜色、边距、按钮位置（UTF-16 编码） |
| `bg_h.png` | 横排候选栏背景 |
| `bg_v.png` | 竖排候选框背景 |
| `status.png` | 状态栏背景 |
| `cn.png` `en.png` 等 | 状态栏按钮图标 |

**常见调整**（修改 `skin.ini`）：

- 文字压到奶蛋身上 / 离边框太近：调整 `[Scheme_H1]` 或 `[Scheme_V1]` 下的 `pinyin_marge` 和 `zhongwen_marge`，四个数字依次是上、下、左、右的边距（像素）。
- 背景拉伸后变形：调整 `layout_horizontal` / `layout_vertical`，后两个数字表示两端不参与拉伸的像素宽度。
- 改字体、字号、颜色：修改 `[Display]` 下的 `font_ch`、`font_size`、`*_color`（颜色为 `0xBBGGRR`，注意是蓝绿红顺序）。

改完后可以用搜狗官方的皮肤编辑器打开整个文件夹重新导出，或者直接运行下面的生成脚本。

### 用脚本重新生成

所有图片都是 `build_skin.py` 用代码绘制的。可以在脚本开头修改配色常量（如 `EGG`、`CREAM`、`EYE`），或者修改绘制函数，然后重新生成：

```bash
pip install pillow pycryptodome
python3 build_skin.py
```

运行后会重新输出 `dist/` 目录下的所有文件，包括两个 `.ssf` 皮肤包和预览图。

## 说明

- 两种 `.ssf` 打包格式是参照 [ssfconv](https://github.com/fkxxyz/ssfconv) 的解包逻辑实现的，尚未在所有版本的搜狗输入法上实测。遇到装不上或显示错位的问题，欢迎提 [Issue](https://github.com/JianzhuangChen/naidan-sogou-skin/issues)。
- 皮肤中的奶蛋形象由代码原创绘制，没有使用网络上的现成表情图。“奶蛋”这个角色名称及形象概念来自网络表情包文化，相关权利归原作者所有。

## 许可证

本项目基于 [MIT 协议](LICENSE) 开源。
