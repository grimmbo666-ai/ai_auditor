# -*- coding: utf-8 -*-
"""
Генератор PDF-отчётов (улучшенная версия)
"""

from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import cm
from reportlab.lib.colors import HexColor
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from typing import Dict
import os
import sys
from datetime import datetime
from pathlib import Path

class PDFReportGenerator:
    """Генерирует PDF-отчёт"""
    
    def __init__(self):
        # Регистрируем шрифт с кириллицей: bundled DejaVu -> Arial (Windows/macOS) -> DejaVu (Linux).
        # Helvetica кириллицу не поддерживает, поэтому это крайний fallback с предупреждением.
        self.font_name = 'Helvetica'
        candidates = []
        configured = os.environ.get("AI_AUDITOR_FONT_PATH")
        if configured:
            candidates.append(Path(configured))
        module_dir = Path(__file__).resolve().parent
        candidates.append(module_dir.parent / "fonts" / "DejaVuSans.ttf")
        meipass = getattr(sys, "_MEIPASS", None)
        if meipass:
            candidates.append(Path(meipass) / "fonts" / "DejaVuSans.ttf")
        candidates.extend([
            Path("C:/Windows/Fonts/arial.ttf"),
            Path("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf"),
            Path("/System/Library/Fonts/Supplemental/Arial.ttf"),
            Path("/Library/Fonts/Arial.ttf"),
        ])
        for font_path in candidates:
            if not font_path.exists():
                continue
            try:
                pdfmetrics.registerFont(TTFont('AuditFont', str(font_path)))
                bold_candidates = [
                    font_path.with_name(font_path.stem + "-Bold.ttf"),
                    font_path.with_name("arialbd.ttf"),
                    font_path.with_name("DejaVuSans-Bold.ttf"),
                ]
                for bold_path in bold_candidates:
                    if bold_path.exists():
                        try:
                            pdfmetrics.registerFont(TTFont('AuditFont-Bold', str(bold_path)))
                            pdfmetrics.registerFontFamily(
                                'AuditFont', normal='AuditFont', bold='AuditFont-Bold',
                                italic='AuditFont', boldItalic='AuditFont-Bold',
                            )
                        except Exception:
                            pass
                        break
                self.font_name = 'AuditFont'
                break
            except Exception as exc:
                print(f"[PDF] Font {font_path} failed to register: {exc}")
        if self.font_name == 'Helvetica':
            print("[PDF] WARNING: no Cyrillic TTF font found, falling back to Helvetica (Cyrillic will be broken)")
    
    def generate(self, report: Dict, output_path: str) -> str:
        """Генерирует PDF-отчёт"""
        doc = SimpleDocTemplate(
            output_path,
            pagesize=A4,
            rightMargin=2*cm,
            leftMargin=2*cm,
            topMargin=2*cm,
            bottomMargin=2*cm
        )
        
        styles = getSampleStyleSheet()
        
        # Кастомные стили
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            spaceAfter=30,
            fontName=self.font_name,
            textColor=HexColor('#1a1a1a'),
            alignment=1  # По центру
        )
        
        heading_style = ParagraphStyle(
            'CustomHeading',
            parent=styles['Heading2'],
            fontSize=16,
            spaceAfter=15,
            fontName=self.font_name,
            textColor=HexColor('#2563eb')
        )
        
        body_style = ParagraphStyle(
            'CustomBody',
            parent=styles['Normal'],
            fontSize=11,
            spaceAfter=10,
            fontName=self.font_name
        )
        
        small_style = ParagraphStyle(
            'Small',
            parent=styles['Normal'],
            fontSize=9,
            fontName=self.font_name,
            textColor=HexColor('#6b7280')
        )
        
        # Собираем элементы
        elements = []
        
        # Заголовок
        elements.append(Paragraph('Отчёт AI Auditor', title_style))
        elements.append(Paragraph(f'Файл: {report.get("file_name", "Неизвестно")}', body_style))
        elements.append(Paragraph(f'Дата: {datetime.now().strftime("%d.%m.%Y %H:%M")}', small_style))
        elements.append(Spacer(1, 20))
        
        # Оценка качества
        score = report.get('quality_score', 0)
        score_color = '#dc2626' if score < 5 else '#f59e0b' if score < 8 else '#10b981'
        elements.append(Paragraph(
            f'Оценка качества: {score}/10',
            ParagraphStyle('Score', parent=heading_style, textColor=HexColor(score_color), fontSize=20)
        ))
        elements.append(Spacer(1, 15))
        
        # Статистика
        elements.append(Paragraph('Статистика:', heading_style))
        
        issues = report.get('issues', [])
        critical_count = len([i for i in issues if i.get('severity') == 'critical'])
        warning_count = len([i for i in issues if i.get('severity') == 'warning'])
        info_count = len([i for i in issues if i.get('severity') == 'info'])
        
        stats_data = [
            ['Параметр', 'Значение'],
            ['Всего проблем', str(len(issues))],
            ['Критичных', str(critical_count)],
            ['Предупреждений', str(warning_count)],
            ['Информационных', str(info_count)],
        ]
        
        stats_table = Table(stats_data, colWidths=[10*cm, 5*cm])
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), HexColor('#2563eb')),
            ('TEXTCOLOR', (0, 0), (-1, 0), HexColor('#ffffff')),
            ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
            ('FONTNAME', (0, 0), (-1, -1), self.font_name),
            ('FONTSIZE', (0, 0), (-1, -1), 10),
            ('GRID', (0, 0), (-1, -1), 0.5, HexColor('#d1d5db')),
            ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
            ('TOPPADDING', (0, 0), (-1, -1), 8),
            ('BOTTOMPADDING', (0, 0), (-1, -1), 8),
            ('LEFTPADDING', (0, 0), (-1, -1), 10),
            ('ROWBACKGROUNDS', (0, 1), (-1, -1), [HexColor('#f9fafb'), HexColor('#ffffff')]),
        ]))
        
        elements.append(stats_table)
        elements.append(Spacer(1, 25))
        
        # Найденные проблемы
        elements.append(Paragraph('Найденные проблемы:', heading_style))
        
        if not issues:
            elements.append(Paragraph('Проблем не найдено. Документ соответствует требованиям!', body_style))
        else:
            for i, issue in enumerate(issues, 1):
                severity = issue.get('severity', 'info')
                desc = issue.get('description', '')
                suggestion = issue.get('suggestion', '')
                location = issue.get('location', '')
                
                # Иконка по типу
                if severity == 'critical':
                    icon = '[КРИТИЧНО]'
                    color = HexColor('#dc2626')
                elif severity == 'warning':
                    icon = '[ВНИМАНИЕ]'
                    color = HexColor('#f59e0b')
                else:
                    icon = '[ИНФО]'
                    color = HexColor('#3b82f6')
                
                elements.append(Paragraph(
                    f'{i}. {icon} {desc}',
                    ParagraphStyle('Issue', parent=body_style, textColor=color, fontSize=11, spaceAfter=5)
                ))
                
                if location:
                    elements.append(Paragraph(
                        f'   Расположение: {location}',
                        ParagraphStyle('Location', parent=small_style, leftIndent=20)
                    ))
                
                if suggestion:
                    elements.append(Paragraph(
                        f'   Рекомендация: {suggestion}',
                        ParagraphStyle('Suggestion', parent=body_style, fontSize=10, textColor=HexColor('#6b7280'), leftIndent=20)
                    ))
                
                elements.append(Spacer(1, 8))
        
        # Футер
        elements.append(Spacer(1, 30))
        elements.append(Paragraph(
            'Отчёт сгенерирован AI Auditor',
            ParagraphStyle('Footer', parent=body_style, fontSize=9, textColor=HexColor('#9ca3af'), alignment=1)
        ))
        
        # Строим PDF
        doc.build(elements)
        
        return output_path

def generate_pdf_report(data, output_path):
    '''Generate PDF report'''
    return PDFReportGenerator().generate(data, output_path)
