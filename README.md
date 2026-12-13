# 奶蛋 · 搜狗输入法皮肤

> 圆滚滚的奶蛋陪你打字～「我没法解释，因为我只是一只奶蛋」

![预览](dist/preview.png)

一款以表情包角色**奶蛋**为主角的搜狗输入法 **PC 版**皮肤。

皮肤里的奶蛋**不是抠图，也不是照着描的**：先从奶蛋原版表情里提炼出体型比例、五官位置、配色和材质，建成一个参数化 3D 模型，再用程序渲染出各种表情。轮廓由数学曲面生成并做了超采样抗锯齿，边缘圆润、没有毛边。

| 微笑 | 哈哈大笑 | 生气 | 偷偷瞄 | 歪头撇嘴 | 困了 | 抬头看 | 转身背影 |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| <img src="dist/stickers/naidan_smile.png" width="80"> | <img src="dist/stickers/naidan_laugh.png" width="80"> | <img src="dist/stickers/naidan_angry.png" width="80"> | <img src="dist/stickers/naidan_glance.png" width="80"> | <img src="dist/stickers/naidan_frown.png" width="80"> | <img src="dist/stickers/naidan_sleepy.png" width="80"> | <img src="dist/stickers/naidan_curious.png" width="80"> | <img src="dist/stickers/naidan_back.png" width="80"> |

## 皮肤效果

- **横排候选栏**：右侧站着一只微笑的奶蛋
- **竖排候选框**：哈哈大笑的奶蛋从右下角探出头
- **状态栏**：最左边是奶蛋头像，后面 6 个按钮依次是中/英、中英文标点、全/半角、软键盘、换肤、菜单
- **配色**：奶油色底配芥末黄描边；拼音为棕色，首选词为奶蛋眼睛的绿色

## 下载

打开仓库的 [`dist/`](dist) 目录，下载皮肤文件：

| 文件 | 说明 |
|---|---|
| [`奶蛋.ssf`](dist/奶蛋.ssf) | **推荐先用这个**（zip 格式皮肤包） |
| [`奶蛋_新版格式.ssf`](dist/奶蛋_新版格式.ssf) | 上一个装不上时再试这个（加密格式皮肤包） |
| [`stickers/`](dist/stickers) | 8 张透明背景的奶蛋表情 PNG（256 px 高），可以单独当表情用 |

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
python3 tools/naidan_model.py      # 渲染奶蛋各表情到 assets/model/（约 1 分钟/张）
python3 build_skin.py              # 生成皮肤素材、预览图、贴纸，并打包两个 .ssf
```

## 奶蛋模型

[`tools/naidan_model.py`](tools/naidan_model.py) 是一个纯 numpy 写的小型光线步进渲染器，不依赖任何 AI 模型或外部服务。

### 从参考图提炼的核心特征

| 特征 | 参数 |
|---|---|
| 体型 | 上窄下宽的软糖形：两个椭球平滑融合，最宽处约在自上而下 55%，宽高比约 1.05 |
| 眼睛 | 位于自上而下约 30%，两眼中心各距中线约 15% 身宽；黑瞳孔 + 柔和的绿色虹膜 + 高光，眼窝微凹 |
| 嘴 | 紧挨在眼睛下方（约 40%），宽约 20% 身宽，细线微笑、两端收细 |
| 小部件 | 两侧斜向下的小短手、底部两只小圆脚、背后一个小尾巴 |
| 材质 | 哑光芥末黄：亮部 ≈ `#E8BC58`，中间调 ≈ `#CE9C2C`，暗部 ≈ `#7A520E`；带环境光遮蔽和底部暖色反光 |

### 新增或修改表情

表情就是一组参数，定义在 `naidan_model.py` 末尾的 `EXPRESSIONS` 里，例如：

```python
"laugh": dict(mouth="open", eye_mode="happy", squash=0.93, arm_in=0.6, ...),
```

常用参数：

| 参数 | 作用 |
|---|---|
| `eye_mode` | `open` 睁眼 / `happy` 笑眯眼 / `closed` 闭眼 / `angry` 生气眼缝 / `squint` 半眯 |
| `pupil` | 瞳孔偏移 `(x, y)`，用来做“偷瞄”“抬头看” |
| `mouth` | `smile` / `line` / `frown` / `crooked`（撇嘴）/ `open`（张嘴大笑）/ `o` |
| `yaw` / `roll` / `pitch` | 转身、歪头、抬头（弧度） |
| `squash` | 竖向压扁（蹲下、大笑） |
| `arm_angle` / `arm_in` | 小手角度、向身前收拢的程度 |

只渲染某几个表情：`python3 tools/naidan_model.py assets/model laugh angry`。调试时可以设 `NAIDAN_SIZE=240 NAIDAN_SS=2` 加快速度。

## 许可证

本项目代码与渲染出的图片基于 [MIT 协议](LICENSE) 开源。

“奶蛋”角色形象的创意归原作者所有。本项目中的奶蛋是参考原版表情自行建模渲染的同人作品，没有使用原图像素；仅供个人学习和非商业使用。参考素材来自 [奶蛙Hub · 奶蛋系列](https://naiwahub.com/zh/series/nai-dan)。

## 说明

两种 `.ssf` 打包格式是参照 [ssfconv](https://github.com/fkxxyz/ssfconv) 的解包逻辑实现的，尚未在所有版本的搜狗输入法上实测。遇到装不上或显示错位的问题，欢迎提 [Issue](https://github.com/JianzhuangChen/naidan-sogou-skin/issues)。
