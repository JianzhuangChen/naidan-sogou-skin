# 奶蛋 · 搜狗输入法皮肤

> 圆滚滚的奶蛋陪你打字～「我没法解释，因为我只是一只奶蛋」

![预览](dist/preview.png)

一款以表情包角色**奶蛋**为主角的搜狗输入法 **PC 版**皮肤。

皮肤里的奶蛋**不是抠图，也不是照着描的**：先从奶蛋原版表情里提炼出体型比例、五官位置、配色和材质，建成一个参数化 3D 模型；再用 7 个原版 GIF 的**全部 288 帧**逐帧拟合、修正模型参数，最后用程序渲染出各种表情。手、脚、眼睛、嘴都是真实的 3D 几何体，轮廓做了超采样抗锯齿，边缘圆润、没有毛边。

| 微笑 | 嘿嘿笑 | 哈哈大笑 | 生气 | 偷偷瞄 | 歪头撇嘴 | 困了 | 抬头看 | 转身背影 |
|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|:---:|
| <img src="dist/stickers/naidan_smile.png" width="72"> | <img src="dist/stickers/naidan_grin.png" width="72"> | <img src="dist/stickers/naidan_laugh.png" width="72"> | <img src="dist/stickers/naidan_angry.png" width="72"> | <img src="dist/stickers/naidan_glance.png" width="72"> | <img src="dist/stickers/naidan_frown.png" width="72"> | <img src="dist/stickers/naidan_sleepy.png" width="72"> | <img src="dist/stickers/naidan_curious.png" width="72"> | <img src="dist/stickers/naidan_back.png" width="72"> |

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
| [`stickers/`](dist/stickers) | 9 张透明背景的奶蛋表情 PNG（256 px 高），可以单独当表情用 |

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
python3 tools/naidan_model.py      # 渲染奶蛋各表情到 assets/model/（约 2 分钟/张）
python3 build_skin.py              # 生成皮肤素材、预览图、贴纸，并打包两个 .ssf
```

## 奶蛋模型

[`tools/naidan_model.py`](tools/naidan_model.py) 是一个纯 numpy 写的小型光线步进渲染器，不依赖任何 AI 模型或外部服务。奶蛋的每个部件都是 SDF（有向距离场）几何体：

| 部件 | 做法 |
|---|---|
| 身体 | 上下两个椭球平滑融合成上窄下宽的软糖形，底部可单独压平 |
| 手 | 从身体两侧中段斜向下伸出的扁平小短鳍；可切换叉腰、抱肚子等姿势 |
| 脚 | 藏在身体下方、略靠前的两只小圆墩，和身体平滑相连 |
| 眼睛 | 嵌在身体里的玻璃珠：黑瞳孔 + 浅绿虹膜 + 镜面高光，四周一圈肉褶眼窝 |
| 嘴 | 在身体上雕出的浅沟；笑的时候张开：嘴腔、上唇肉卷、舌头都是几何体 |
| 生气 | 斜向下压在眼睛上的眉肉 |
| 材质 | 哑光芥末黄：亮部 ≈ `#EABE5A`，中间调 ≈ `#CE9C2C`，暗部 ≈ `#7A520E`；带环境光遮蔽和底部暖色反光 |

### 用原版 GIF 逐帧拟合

为了尽可能还原，模型的体型参数不是手调的，而是用奶蛋原版 7 个 GIF 的全部 288 帧拟合出来的：

1. **参考帧预处理**（[`tools/refs.py`](tools/refs.py)）：逐帧提取奶蛋的轮廓、眼睛和嘴的位置；背后与身体同色的柱子区域标为“不计分”。
2. **逐帧拟合姿态**（[`tools/fit.py`](tools/fit.py)）：每一帧都拟合缩放、位置、歪头、转身、俯仰、压扁、小手角度，误差 = 1 − 轮廓重合度（IoU）+ 五官位置偏差。
3. **优化共享体型**：固定各帧姿态，优化身体、手、脚、五官位置等 21 个共享参数；交替进行直到收敛。
4. **逐帧对比图**（[`tools/compare_frames.py`](tools/compare_frames.py)）：每一帧都生成“原图 / 按拟合姿态渲染”并排对比，人工逐张检查。

最终拟合结果（五官误差按两眼间距归一化）：

| 原版 GIF | 帧数 | 轮廓 IoU | 眼睛位置误差 | 嘴位置误差 |
|---|---:|---:|---:|---:|
| 左右扭动 | 39 | 0.929 | 1.7% | 0.8% |
| 偷偷瞄 | 45 | 0.947 | 3.6% | 4.2% |
| 歪头皱眉 | 17 | 0.932 | 9.5% | 2.6% |
| 生气叉腰 | 57 | 0.889 | 3.3% | 5.5% |
| 抱肚大笑 | 30 | 0.940 | — | 1.1% |
| 往前探 | 24 | 0.900 | 20%* | 1.9% |
| 摇晃转身 | 76 | 0.890 | 10%* | 3.9% |
| **全部** | **288** | **0.913** | **6.3%** | **3.2%** |

\* 主要来自栽倒、翻滚的帧（眼睛只露出一部分）。IoU 低于 0.85 的 20 帧中有 17 帧是“摇晃转身”里侧滚的过程，原图中身体被挤压变形并带运动模糊，刚体模型无法完全表达。

复现方法（原版 GIF 需自行下载到 `sources/`，不随仓库分发）：

```bash
pip install numpy scipy pillow
python3 tools/refs.py sources refs.npy                          # 预处理全部参考帧
python3 tools/fit.py shape refs.npy shape.json                  # 优化体型参数
python3 tools/fit.py frames refs.npy shape.json fits.npy        # 用该体型拟合全部帧
python3 tools/compare_frames.py refs.npy fits.npy shape.json cmp  # 生成逐帧对比图
```

### 新增或修改表情

表情就是一组参数，定义在 `naidan_model.py` 末尾的 `EXPRESSIONS` 里，例如：

```python
"laugh": dict(mouth="open", eye_mode="none", squash=0.94, arm_pose="belly", mouth_y=0.40, ...),
```

常用参数：

| 参数 | 作用 |
|---|---|
| `eye_mode` | `open` 睁眼 / `happy` 笑眯眼 / `closed` 闭眼 / `angry` 生气眼缝 / `none` 被挤没 |
| `gaze` / `sclera` | 视线方向 `(x, y)`；是否露出眼白（“偷瞄”用） |
| `mouth` | `smile` / `line` / `frown` / `crooked`（撇嘴）/ `grin`（微张）/ `open`（张嘴大笑）/ `o` |
| `open_hw` / `open_depth` / `open_lip` | 张嘴的半宽、深度、上唇厚度 |
| `yaw` / `roll` / `pitch` | 转身、歪头、抬头（弧度） |
| `squash` | 竖向压扁（蹲下、大笑） |
| `arm_pose` / `arm_angle` | 小手姿势（`side` / `hips` / `belly`）与角度 |

只渲染某几个表情：`python3 tools/naidan_model.py assets/model laugh angry`。调试时可以设 `NAIDAN_SIZE=240 NAIDAN_SS=2` 加快速度。

## 许可证

本项目代码与渲染出的图片基于 [MIT 协议](LICENSE) 开源。

“奶蛋”角色形象的创意归原作者所有。本项目中的奶蛋是参考原版表情自行建模渲染的同人作品，没有使用原图像素；仅供个人学习和非商业使用。参考素材来自 [奶蛙Hub · 奶蛋系列](https://naiwahub.com/zh/series/nai-dan)。

## 说明

两种 `.ssf` 打包格式是参照 [ssfconv](https://github.com/fkxxyz/ssfconv) 的解包逻辑实现的，尚未在所有版本的搜狗输入法上实测。遇到装不上或显示错位的问题，欢迎提 [Issue](https://github.com/JianzhuangChen/naidan-sogou-skin/issues)。
