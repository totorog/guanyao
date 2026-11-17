# 观爻视觉与动态素材

## 山水背景

- 项目文件：`web/assets/night-landscape.png`。
- 制作方式：Codex 内置 image_gen，2026-10-15 生成；未使用外部艺术家作品、参考图、商标或第三方素材。
- 用途：起卦区内的深色山水互动舞台；录入、解读与配置使用宣纸色阅读面板。金色流光、水纹、八卦旋转和铜钱选择由本项目代码实时绘制或控制。
- 本图为项目新生成的视觉素材，未替代原书扫描页或作为卜筮证据。

最终提示词：

> Create a cinematic ultra-wide website background painting, Chinese xuanhuan / classical ink landscape. Landscape 16:9 composition. A mysterious tranquil mountain lake at night, massive distant layers of misty Chinese ink-wash mountains on the far right and in the lower third, a tiny ancient pavilion tucked into the far right cliffs, a luminous warm golden moon in the upper right, subtle amber light reflected across still water. Deep charcoal jade black and desaturated teal palette, restrained metallic antique gold details, atmospheric volumetric fog. LEFT HALF and central upper area very dark and calm negative space for readable white UI typography; no text anywhere, no Chinese characters, no letters, no symbols, no diagrams, no logos, no framing. High-end game title screen environmental art meets elegant Chinese ink painting, detailed mist and rock brush texture, sophisticated dramatic lighting, wide open quiet water foreground across bottom, no people, no busy bright stars. The picture is a subdued background underneath an interactive gold bagua compass in the right half; reserve space for that compass, do not draw compass. Deliver wide high-resolution original artwork.

## 交互边界

- 八卦盘支持拖拽、左右键及Home归位，仅作交互展示，不生成或改变卦象。
- 铜钱由使用者按真实投掷逐枚选择正反，选齐后仍需点击“记录本次”；程序不会替用户随机投掷。
- 背景可暂停，尊重系统“减少动态效果”设置，页面隐藏时停止Canvas持续绘制。
- Canvas以30fps、像素比上限1.5运行，手机减少粒子数量。
