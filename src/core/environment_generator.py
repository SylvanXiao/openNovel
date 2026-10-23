# -*- coding: utf-8 -*-
"""
环境描写生成器
根据场景类型，生成环境描写模板（视觉/听觉/嗅觉/触觉）
"""
from typing import Dict, List
from dataclasses import dataclass


@dataclass
class EnvironmentTemplate:
    """环境模板"""
    scene_type: str            # 场景类型
    template_text: str         # 模板文本
    sensory_details: Dict      # 感官细节
    tips: List[str]            # 写作技巧


class EnvironmentGenerator:
    """
    环境描写生成器
    
    支持的场景类型：
    1. 现代城市 - 都市夜景/繁华街道
    2. 古代森林 - 原始森林/深山老林
    3. 宏伟宫殿 - 皇家宫殿/修仙宗门
    4. 古战场 - 战场遗迹/硝烟弥漫
    """
    
    def __init__(self):
        self.templates = self._init_templates()
    
    def _init_templates(self) -> Dict[str, EnvironmentTemplate]:
        """初始化环境模板"""
        return {
            "city_night": EnvironmentTemplate(
                scene_type="都市夜景",
                template_text="""
夜幕降临，华灯初上。
{city_name}的街道上车水马龙，霓虹灯闪烁不停。
远处高楼大厦的玻璃幕墙反射着五彩斑斓的光芒，如同水晶宫殿一般。
空气中弥漫着汽车尾气和路边小吃摊的混合气味，人声鼎沸，热闹非凡。
                """,
                sensory_details={
                    "视觉": "霓虹灯闪烁/高楼灯火/车水马龙",
                    "听觉": "汽车喇叭声/人群喧闹/音乐声",
                    "嗅觉": "汽车尾气/路边小吃/香水味",
                    "触觉": "晚风微凉/人流拥挤",
                },
                tips=[
                    "从远景到近景，从整体到细节",
                    "多感官描写：不要只写看到的",
                    "加入动态元素：车流/人流/灯光变化",
                    "用环境烘托人物心情",
                ],
            ),
            "ancient_forest": EnvironmentTemplate(
                scene_type="原始森林",
                template_text="""
踏入森林，瞬间被浓浓的绿意包围。
参天古木遮天蔽日，只有斑驳的阳光透过树叶缝隙洒落下来。
脚下是厚厚的落叶层，踩上去沙沙作响。
四周静悄悄的，只能听到远处传来的鸟鸣和风吹过树叶的沙沙声。
空气中弥漫着泥土和青草的清香，还有一丝潮湿的霉味。
                """,
                sensory_details={
                    "视觉": "参天古木/斑驳阳光/绿意盎然",
                    "听觉": "鸟鸣声/风吹树叶/踩落叶声",
                    "嗅觉": "泥土清香/青草味/潮湿霉味",
                    "触觉": "阳光温暖/空气湿润/落叶柔软",
                },
                tips=[
                    "突出原始感和神秘感",
                    "用声音衬托安静（鸟鸣更显静）",
                    "加入植物细节：苔藓/藤蔓/野花",
                    "适当加入危险感：未知生物/黑暗角落",
                ],
            ),
            "grand_palace": EnvironmentTemplate(
                scene_type="宏伟宫殿",
                template_text="""
踏入大殿，眼前豁然开朗。
殿内金碧辉煌，巨大的盘龙柱直撑穹顶，足有十数人之高。
地面上铺着洁白如玉的汉白玉砖，光可鉴人。
头顶是璀璨夺目的夜明珠吊灯，光芒柔和而庄严。
空气中弥漫着淡淡的檀香，庄严肃穆，令人不由得屏住呼吸。
                """,
                sensory_details={
                    "视觉": "金碧辉煌/盘龙巨柱/汉白玉地",
                    "听觉": "寂静无声/轻微回声",
                    "嗅觉": "檀香缭绕/熏香味",
                    "触觉": "空气微凉/地砖光滑",
                },
                tips=[
                    "突出宏伟感和威严感",
                    "用数字体现规模：十数人高/百步宽",
                    "用安静衬托庄严",
                    "适当加入细节：浮雕/壁画/香炉",
                ],
            ),
            "battlefield": EnvironmentTemplate(
                scene_type="古战场",
                template_text="""
放眼望去，满目疮痍。
大地被鲜血染成了暗红色，到处都是折断的兵器和破损的旗帜。
黑烟从远处升起，空气中弥漫着浓重的血腥味和焦糊味。
风卷着沙尘呼啸而过，呜呜作响，如同亡灵在哭泣。
地上横七竖八地躺着尸体，惨烈无比。
                """,
                sensory_details={
                    "视觉": "鲜血染红/折断兵器/黑烟滚滚",
                    "听觉": "风声呼啸/远处哀嚎",
                    "嗅觉": "血腥味/焦糊味/烟尘味",
                    "触觉": "风沙扑面/空气灼热",
                },
                tips=[
                    "突出惨烈和悲壮感",
                    "用环境渲染气氛",
                    "不要太血腥，点到为止",
                    "用环境衬托人物的心情",
                ],
            ),
        }
    
    def generate_environment(self, scene_type: str, **kwargs) -> Dict:
        """
        生成环境描写
        
        Args:
            scene_type: 场景类型（city_night/ancient_forest/grand_palace/battlefield）
            
        Returns:
            环境描写模板
        """
        template = self.templates.get(scene_type)
        if not template:
            return {"error": f"不支持的场景类型: {scene_type}"}
        
        text = template.template_text.strip()
        
        # 填充可选参数
        for key, value in kwargs.items():
            text = text.replace("{" + key + "}", str(value))
        
        return {
            "scene_type": template.scene_type,
            "template": text,
            "sensory_details": template.sensory_details,
            "tips": template.tips,
        }
    
    def list_scene_types(self) -> List[Dict]:
        """列出所有场景类型"""
        return [
            {"id": k, "name": v.scene_type}
            for k, v in self.templates.items()
        ]
