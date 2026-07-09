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
from datetime import datetime

class PDFReportGenerator:
    """Генерирует PDF-отчёт"""
    
    def __init__(self):
        # Регистрируем шрифт с поддержкой кириллицы
        font_path = "C:/Windows/Fonts/arial.ttf"
        if os.path.exists(font_path):
            pdfmetrics.registerFont(TTFont('Arial', font_path))
            self.font_name = 'Arial'
        else:
            self.font_name = 'Helvetica'
    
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
