# -*- coding: utf-8 -*-
"""
文件输出管理器 - 生成各种格式的成书输出

支持格式:
- Markdown (.md)
- TXT (.txt)
- EPUB (.epub)
- PDF (.pdf)
"""
import os
import json
import re
from datetime import datetime

from src.utils.chapter_titles import extract_chapter_title
from src.utils.word_stats import strip_chapter_title_line
from typing import Dict, Any, List, Optional
from dataclasses import dataclass

@dataclass
class ChapterInfo:
    """章节信息"""
    volume: int
    chapter: int
    title: str
    content: str
    word_count: int
    file_path: str

class OutputManager:
    """文件输出管理器"""
    
    def __init__(self, project_dir: str, project_info: Dict[str, Any]):
        self.project_dir = project_dir
        self.project_info = project_info
        self.output_dir = os.path.join(project_dir, "成书")
        self.chapters_dir = os.path.join(project_dir, "章节")
        os.makedirs(self.output_dir, exist_ok=True)
    
    def _load_chapters(self) -> List[ChapterInfo]:
        """加载所有章节"""
        chapters = []
        
        if not os.path.exists(self.chapters_dir):
            return chapters
        
        for volume_name in sorted(os.listdir(self.chapters_dir)):
            volume_path = os.path.join(self.chapters_dir, volume_name)
            if not os.path.isdir(volume_path):
                continue
            
            # 解析卷号
            volume_match = re.search(r'卷(\d+)', volume_name)
            volume = int(volume_match.group(1)) if volume_match else 0
            
            for chapter_file in sorted(os.listdir(volume_path)):
                if not chapter_file.endswith('.md'):
                    continue
                
                file_path = os.path.join(volume_path, chapter_file)
                with open(file_path, "r", encoding="utf-8") as f:
                    content = f.read()
                
                # 解析章节号
                chapter_match = re.search(r'第(\d+)章', chapter_file)
                chapter = int(chapter_match.group(1)) if chapter_match else 0
                
                # 标题：统一走项目解析器（兼容「第一卷 第一章：X」「第005章 X」「# 第NNN章 X」三类历史写法，
                # 原来只认 `# 第\d+章`，导致 005-014 章标题退化成「第5章」、001-003 章退化成「第1章」）
                title = extract_chapter_title(content) or f"第{chapter}章"

                # 正文：有 ## 正文 标记取其内容；没有则整篇去掉首行标题行。
                # 导出模板会自己加「第N章 标题」，不剥离就会出现双标题/「第5章 第5章」
                body_match = re.search(r'## 正文\s*(.+?)(?=---|$)', content, re.DOTALL)
                body = body_match.group(1).strip() if body_match else strip_chapter_title_line(content).strip()
                
                chapters.append(ChapterInfo(
                    volume=volume,
                    chapter=chapter,
                    title=title,
                    content=body,
                    word_count=len(body),
                    file_path=file_path
                ))
        
        return sorted(chapters, key=lambda x: (x.volume, x.chapter))
    
    def _get_book_name(self) -> str:
        """获取书名"""
        book_file = os.path.join(self.project_dir, "book_name.json")
        if os.path.exists(book_file):
            with open(book_file, "r", encoding="utf-8") as f:
                data = json.load(f)
                return data.get("main_name", self.project_info.get("name", "未命名小说"))
        return self.project_info.get("name", "未命名小说")
    
    def _get_author(self) -> str:
        """获取作者名"""
        return self.project_info.get("author", "OpenNovel用户")
    
    def _get_team_info(self) -> str:
        """获取创作团队信息"""
        return """- 世界观架构师：世建
- 剧情策划师：情策
- 角色设计师：人设
- 主笔作家：笔墨
- 编辑校对：校审
- 科学顾问：科渊
- 历史顾问：史料"""
    
    def export_markdown(self) -> str:
        """导出Markdown格式"""
        book_name = self._get_book_name()
        author = self._get_author()
        chapters = self._load_chapters()
        
        # 计算总字数
        total_words = sum(c.word_count for c in chapters)
        
        # 构建内容
        content = f"""# 《{book_name}》

---

**作者**：{author}  
**类型**：{self.project_info.get('genre', '未分类')}  
**字数**：{total_words:,}字  
**状态**：{self.project_info.get('status', '创作中')}  

**创作团队**：
{self._get_team_info()}

**生成时间**：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

---

## 目录

"""
        
        # 生成目录
        current_volume = 0
        for chapter in chapters:
            if chapter.volume != current_volume:
                current_volume = chapter.volume
                content += f"\n### 卷{chapter.volume}\n\n"
            content += f"- [{chapter.title}](#第{chapter.chapter}章)\n"
        
        content += "\n---\n\n## 正文\n\n"
        
        # 添加章节内容
        for chapter in chapters:
            content += f"""<a id="第{chapter.chapter}章"></a>

## 第{chapter.chapter}章 {chapter.title}

{chapter.content}

---

"""
        
        # 添加落款
        content += f"""
---

*本作品由 OpenNovel (AI小说家) 协助完成*

*Agent版本：v1.0*

*平台：iFlow*

*生成日期：{datetime.now().strftime('%Y-%m-%d')}*

---

© 2026 OpenNovel | All Rights Reserved
"""
        
        # 保存文件
        output_path = os.path.join(self.output_dir, f"{book_name}-完整版.md")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
        
        return output_path
    
    def export_txt(self) -> str:
        """导出TXT格式"""
        book_name = self._get_book_name()
        author = self._get_author()
        chapters = self._load_chapters()
        
        total_words = sum(c.word_count for c in chapters)
        
        content = f"""《{book_name}》

作者：{author}
类型：{self.project_info.get('genre', '未分类')}
字数：{total_words:,}字
状态：{self.project_info.get('status', '创作中')}

生成时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}

{"="*50}

"""
        
        # 添加章节内容
        for chapter in chapters:
            content += f"""

第{chapter.chapter}章 {chapter.title}

{"-"*30}

{chapter.content}

{"="*50}

"""
        
        content += f"""
本作品由 OpenNovel (AI小说家) 协助完成
Agent版本：v1.0
平台：iFlow
生成日期：{datetime.now().strftime('%Y-%m-%d')}

© 2026 OpenNovel | All Rights Reserved
"""
        
        # 保存文件
        output_path = os.path.join(self.output_dir, f"{book_name}-完整版.txt")
        with open(output_path, "w", encoding="utf-8") as f:
            f.write(content)
        
        return output_path
    
    def export_epub(self) -> str:
        """导出EPUB格式"""
        try:
            from ebooklib import epub
        except ImportError:
            # 如果没有安装ebooklib，返回提示
            print("需要安装ebooklib: pip install ebooklib")
            return ""
        
        book_name = self._get_book_name()
        author = self._get_author()
        chapters = self._load_chapters()
        
        # 创建EPUB书籍
        book = epub.EpubBook()
        book.set_identifier(f"opennovel-{self.project_info.get('project_id', 'unknown')}")
        book.set_title(book_name)
        book.set_language('zh')
        book.add_author(author)
        
        # 添加元数据
        book.add_metadata('DC', 'description', f"由OpenNovel AI小说家协助创作")
        book.add_metadata('DC', 'date', datetime.now().strftime('%Y-%m-%d'))
        
        # 创建章节
        epub_chapters = []
        toc = []
        
        for chapter in chapters:
            # 创建章节文件名
            file_name = f"chapter_{chapter.chapter:03d}.xhtml"
            
            # 创建章节内容
            chapter_content = f"""<?xml version="1.0" encoding="UTF-8"?>
<!DOCTYPE html>
<html xmlns="http://www.w3.org/1999/xhtml">
<head><title>第{chapter.chapter}章</title></head>
<body>
<h1>第{chapter.chapter}章 {chapter.title}</h1>
{self._markdown_to_html(chapter.content)}
</body>
</html>
"""
            
            # 创建EpubHtml
            epub_chapter = epub.EpubHtml(
                title=f"第{chapter.chapter}章 {chapter.title}",
                file_name=file_name,
                content=chapter_content.encode('utf-8')
            )
            
            book.add_item(epub_chapter)
            epub_chapters.append(epub_chapter)
            toc.append(epub_chapter)
        
        # 设置目录
        book.toc = tuple(toc)
        
        # 添加导航
        book.add_item(epub.EpubNcx())
        book.add_item(epub.EpubNav())
        
        # 设置spine
        book.spine = ['nav'] + epub_chapters
        
        # 保存文件
        output_path = os.path.join(self.output_dir, f"{book_name}.epub")
        epub.write_epub(output_path, book, {})
        
        return output_path
    
    def _markdown_to_html(self, markdown_text: str) -> str:
        """简单Markdown转HTML"""
        html = markdown_text
        
        # 段落
        paragraphs = html.split('\n\n')
        html_paragraphs = []
        for p in paragraphs:
            p = p.strip()
            if p:
                html_paragraphs.append(f"<p>{p}</p>")
        
        html = '\n'.join(html_paragraphs)
        
        # 粗体
        html = re.sub(r'\*\*(.+?)\*\*', r'<strong>\1</strong>', html)
        # 斜体
        html = re.sub(r'\*(.+?)\*', r'<em>\1</em>', html)
        
        return html
    
    def export_pdf(self) -> str:
        """导出PDF格式"""
        try:
            from reportlab.lib.pagesizes import A4
            from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
            from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
            from reportlab.lib.units import cm
            from reportlab.pdfbase import pdfmetrics
            from reportlab.pdfbase.ttfonts import TTFont
        except ImportError:
            print("需要安装reportlab: pip install reportlab")
            return ""
        
        book_name = self._get_book_name()
        author = self._get_author()
        chapters = self._load_chapters()
        
        output_path = os.path.join(self.output_dir, f"{book_name}.pdf")
        
        # 创建PDF文档
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        # 获取样式
        styles = getSampleStyleSheet()
        
        # 尝试注册中文字体
        try:
            pdfmetrics.registerFont(TTFont('SimSun', 'simsun.ttc'))
            font_name = 'SimSun'
        except:
            font_name = 'Helvetica'
            print("警告：未找到中文字体，PDF可能无法正确显示中文")
        
        # 创建自定义样式
        title_style = ParagraphStyle(
            'Title',
            parent=styles['Title'],
            fontName=font_name,
            fontSize=24,
            spaceAfter=30
        )
        
        heading_style = ParagraphStyle(
            'Heading',
            parent=styles['Heading1'],
            fontName=font_name,
            fontSize=18,
            spaceAfter=12,
            spaceBefore=20
        )
        
        body_style = ParagraphStyle(
            'Body',
            parent=styles['Normal'],
            fontName=font_name,
            fontSize=12,
            leading=20,
            spaceAfter=12,
            firstLineIndent=24
        )
        
        # 构建内容
        story = []
        
        # 封面
        story.append(Spacer(1, 3*cm))
        story.append(Paragraph(f"《{book_name}》", title_style))
        story.append(Spacer(1, 1*cm))
        story.append(Paragraph(f"作者：{author}", body_style))
        story.append(Paragraph(f"类型：{self.project_info.get('genre', '未分类')}", body_style))
        total_words = sum(c.word_count for c in chapters)
        story.append(Paragraph(f"字数：{total_words:,}字", body_style))
        story.append(Spacer(1, 2*cm))
        story.append(Paragraph("本作品由 OpenNovel (AI小说家) 协助完成", body_style))
        story.append(PageBreak())
        
        # 章节内容
        for chapter in chapters:
            story.append(Paragraph(f"第{chapter.chapter}章 {chapter.title}", heading_style))
            story.append(Spacer(1, 0.5*cm))
            
            # 将正文分段
            paragraphs = chapter.content.split('\n')
            for p in paragraphs:
                p = p.strip()
                if p:
                    # 处理特殊字符
                    p = p.replace('&', '&amp;').replace('<', '&lt;').replace('>', '&gt;')
                    story.append(Paragraph(p, body_style))
            
            story.append(PageBreak())
        
        # 生成PDF
        doc.build(story)
        
        return output_path
    
    def export_all(self) -> Dict[str, str]:
        """导出所有格式"""
        results = {}
        
        print("正在导出 Markdown...")
        results['markdown'] = self.export_markdown()
        print(f"  ✓ {results['markdown']}")
        
        print("正在导出 TXT...")
        results['txt'] = self.export_txt()
        print(f"  ✓ {results['txt']}")
        
        print("正在导出 EPUB...")
        results['epub'] = self.export_epub()
        if results['epub']:
            print(f"  ✓ {results['epub']}")
        
        print("正在导出 PDF...")
        results['pdf'] = self.export_pdf()
        if results['pdf']:
            print(f"  ✓ {results['pdf']}")
        
        return results
