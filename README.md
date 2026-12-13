# 奶蛋 · 搜狗输入法皮肤

黄澄澄的奶蛋陪你打字～「我没法解释，因为我只是一只奶蛋」

![预览](dist/preview.png)

奶油色底、蛋黄色描边，点缀小星星和粉色爱心。奶蛋形象为代码原创绘制（黄色蛋形、绿色圆眼、小嘴）。

## 安装（搜狗输入法 PC 版）

1. 下载 `dist/奶蛋.ssf`，双击安装。
2. 如果提示皮肤无效，改用 `dist/奶蛋_新版格式.ssf`。
3. 仍无法安装时，可用搜狗皮肤编辑器打开 `dist/naidan_skin/` 重新导出。

> 两种 `.ssf` 打包格式是根据开源工具 [ssfconv](https://github.com/fkxxyz/ssfconv) 的解析逻辑实现的，尚未在搜狗输入法中实测。

## 内容

| 文件 | 说明 |
|---|---|
| `dist/奶蛋.ssf` | zip 格式皮肤包 |
| `dist/奶蛋_新版格式.ssf` | 加密格式皮肤包 |
| `dist/naidan_skin/` | 源文件：`skin.ini` + 横排/竖排候选框、状态栏及按钮图标 |
| `dist/naidan_*.png` | 4 张奶蛋表情（微笑 / 大笑 / 眨眼 / 困了），256×256 透明 PNG |
| `build_skin.py` | 生成脚本 |

## 重新生成

```bash
pip install pillow pycryptodome
python3 build_skin.py
```

文字边距、拉伸区域等可在 `skin.ini` 中调整：`pinyin_marge`、`zhongwen_marge`、`layout_horizontal`。
