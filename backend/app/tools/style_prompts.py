"""Rendering prompt helpers for standard and easter-egg visual styles."""
from __future__ import annotations

from typing import Any

EASTER_EGG_STYLE_NAMES = {"赛博朋克", "科幻星舰", "魔法森林"}


def is_easter_egg_style(style: str | None) -> bool:
    return bool(style and style.strip() in EASTER_EGG_STYLE_NAMES)


def style_render_instruction(style: str | None) -> str:
    style_name = style or "现代简约"
    if not is_easter_egg_style(style_name):
        return (
            f"目标效果图风格为{style_name},"
            "整体保持真实可落地的家装展示效果,"
            "同时升级房间软装和可移动家具: 更有质感的床品/沙发/柜体/窗帘/地毯/绿植/灯具,"
            "材质更高级,色彩更协调,空间更整洁,像样板间或设计师方案图,"
            "允许替换老旧、廉价或杂乱的家具和布艺,但不要改变承重墙、窗洞数量、房间功能、原始窗洞结构和基本布局,"
        )

    return (
        f"目标效果图风格为彩蛋模式: {style_name},"
        "只需要严格保留真实窗户结构、窗洞外轮廓、窗户宽高比例、安装位置、窗框和玻璃分格逻辑,"
        "其他可移动物件、软装、灯光氛围、墙面装饰、摆件、家具造型和窗外风景可以有想象力得完全改变,"
        "窗外景观允许改成与主题匹配的趣味场景,例如霓虹未来城市、星舰舷窗外太空、发光魔法森林等,"
        "室内可以加入主题化道具和视觉元素,例如全息屏、悬浮灯带、星云光影、魔法微光、异世界植物等,"
        "整体要好玩、有记忆点、有高级视觉质感"
    )


def structure_lock_instruction(
    *,
    selected_type: str | None = None,
    window_shape: str | None = None,
    scene: str | None = None,
    size: Any = None,
) -> str:
    """Prompt segment that keeps image-to-image renders faithful to the source geometry."""
    size_text = _size_lock_text(size)
    shape_text = f"原图识别窗洞结构为{window_shape}," if window_shape else ""
    scene_text = f"空间为{scene}," if scene else ""
    type_text = selected_type or "定制门窗"
    return (
        f"{scene_text}{shape_text}"
        "以用户上传的原图为唯一结构参考,生成同一机位、同一焦段、同一裁切比例的效果图,"
        "必须保持原图构图: 左侧墙面、床/沙发边缘、右侧书桌/柜体、窗帘、灯具、地面线和窗外视线的相对位置不变,"
        "把原照片里的窗洞当作不可移动的几何 mask 区域,"
        "严格锁定窗洞外轮廓、四个角点、中心点、上下左右边界、面积占墙面比例和透视消失点,"
        "严格保留窗洞在整面墙上的相对位置: 距左墙、右墙、天花、地面、窗台、侧墙和顶部梁的视觉距离都不变,"
        "不要把窗洞居中、上移、下移、左移、右移,不要拉宽、拉高、压扁、缩小或放大,"
        "严格保留原房间户型结构、墙体边界、墙面阴角阳角、地面交线、洞口位置、主要透视和采光方向,"
        "严格保留原窗洞类型: 平面窗保持平面窗,飘窗/凸窗必须保持内凹窗洞、左右侧墙、顶部梁、窗台板、台面深度和凹凸关系,"
        "转角窗保持转角角度,弧形或异形窗保持原洞口轮廓,"
        "如果原图是飘窗或带窗台的深洞口,新窗只能安装在原来的后侧窗面位置,不能把它改成与墙面齐平的落地窗或大玻璃幕墙,"
        "不要把一种窗洞结构改成另一种,不要改变窗洞进深、窗台高度、窗台板宽度、侧墙厚度、顶部梁高度和包边结构,"
        f"{size_text}"
        f"将原窗洞内准确安装为{type_text},"
        "只允许在原窗洞内部替换窗框、玻璃、密封胶条和型材质感,"
        "允许按所选窗型轻微调整窗框分格,但必须贴合原洞口比例,不得改变外轮廓、窗台结构和墙体开口,"
        "窗扇默认关闭展示,不要画出向室内打开的大窗扇,不要新增无法解释的开启扇,"
        "外框尺寸和墙体开口不重绘,型材必须严丝合缝贴合原洞口边界,"
    )


def structure_negative_prompt() -> str:
    return (
        "不要改变原始房间结构,不要改变原图构图和相机视角,不要改变透视消失点,"
        "不要新增多余窗洞,不要扭曲墙面,不要错误透视,不要低质卡通风格,"
        "不要低清晰度,不要水印,不要文字,不要廉价塑料感,不要杂乱堆物,不要脏污破损,"
        "不要遮挡门窗主体,不要让窗框变形,不要改变原有窗洞类型,"
        "不要把平面窗改成飘窗,不要把飘窗改成平面窗,不要把深窗洞改成浅窗洞,不要把转角窗拉直,"
        "不要抹掉原有窗台板,不要抹掉飘窗台面,不要改变窗洞进深和凹凸关系,"
        "不要把飘窗改成落地窗,不要把窗台改成地面,不要改成整墙玻璃,不要改成全景玻璃幕墙,"
        "不要新增超大向内打开窗扇,不要画打开状态的窗扇,不要用分格变化破坏原洞口比例和窗台结构,"
        "不要改变窗洞宽高比,不要改变窗洞面积占墙面比例,不要放大窗户,不要缩小窗户,"
        "不要移动窗户位置,不要把窗户居中,不要上移下移左移右移,"
        "不要改变窗洞到左右墙、天花、地面、窗台、侧墙和顶部梁的距离,"
        "不要重画整面墙,不要改墙体边界,不要改变墙面阴角阳角和地面交线,"
        "不要移动床、书桌、柜体、窗帘、吊灯和墙边参照物的位置"
    )


def _size_lock_text(size: Any) -> str:
    width = getattr(size, "width_cm", None)
    height = getattr(size, "height_cm", None)
    if not width or not height:
        return ""
    aspect = width / height
    if aspect < 0.9:
        orientation = "竖向偏高"
    elif aspect > 1.1:
        orientation = "横向偏宽"
    else:
        orientation = "接近方形"
    return (
        f"洞口实际尺寸约 {width}cm x {height}cm,"
        f"宽高比约 {aspect:.2f},属于{orientation}洞口,"
        "渲染后的门窗外框必须保持这个宽高比、视觉朝向和原图边界,"
    )
