import sqlite3
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from collections import defaultdict
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class ReportGenerator:
    def __init__(self):
        self.report_templates = {
            'daily': '日报表',
            'weekly': '周报表',
            'monthly': '月报表',
            'custom': '自定义报表'
        }
    
    def generate_report(self, pet_info: Dict, db_path: str, 
                        start_date: datetime, end_date: datetime,
                        report_type: str = 'weekly') -> Dict:
        report = {
            'pet_info': pet_info,
            'report_type': report_type,
            'start_date': start_date.strftime("%Y-%m-%d"),
            'end_date': end_date.strftime("%Y-%m-%d"),
            'generated_at': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'diet_summary': {},
            'activity_trend': [],
            'weight_trend': [],
            'alert_stats': {},
            'health_score': 100.0,
            'recommendations': []
        }
        
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        pet_id = pet_info.get('id')
        
        report['diet_summary'] = self._get_diet_summary(cursor, pet_id, start_date, end_date)
        
        report['activity_trend'] = self._get_activity_trend(cursor, pet_id, start_date, end_date)
        
        report['weight_trend'] = self._get_weight_trend(pet_info, start_date, end_date)
        
        report['alert_stats'] = self._get_alert_stats(cursor, pet_id, start_date, end_date)
        
        report['health_score'] = self._calculate_health_score(
            report['diet_summary'],
            report['activity_trend'],
            report['alert_stats']
        )
        
        report['recommendations'] = self._generate_recommendations(
            report['diet_summary'],
            report['activity_trend'],
            report['alert_stats'],
            report['health_score']
        )
        
        conn.close()
        
        return report
    
    def _get_diet_summary(self, cursor, pet_id: int, 
                          start_date: datetime, end_date: datetime) -> Dict:
        query = '''
            SELECT food_type, SUM(amount) as total_amount, COUNT(*) as feed_count,
                   SUM(CASE WHEN is_auto_feed = 1 THEN 1 ELSE 0 END) as auto_feed_count
            FROM feeding_records
            WHERE pet_id = ? AND feeding_time >= ? AND feeding_time <= ?
            GROUP BY food_type
        '''
        
        cursor.execute(query, (pet_id, start_date.strftime("%Y-%m-%d %H:%M:%S"), 
                               end_date.strftime("%Y-%m-%d %H:%M:%S")))
        
        results = cursor.fetchall()
        
        summary = defaultdict(lambda: {'total': 0, 'count': 0})
        total_amount = 0
        total_feeds = 0
        auto_feeds = 0
        
        for row in results:
            food_type = row[0]
            amount = row[1] if row[1] else 0
            count = row[2]
            auto_count = row[3] if row[3] else 0
            
            category = self._classify_food(food_type)
            summary[category]['total'] += amount
            summary[category]['count'] += count
            
            total_amount += amount
            total_feeds += count
            auto_feeds += auto_count
        
        daily_feeds = self._get_daily_feeding_pattern(cursor, pet_id, start_date, end_date)
        
        return {
            'by_category': dict(summary),
            'total_amount': total_amount,
            'total_feeds': total_feeds,
            'auto_feeds': auto_feeds,
            'manual_feeds': total_feeds - auto_feeds,
            'daily_pattern': daily_feeds,
            'avg_amount_per_feed': total_amount / total_feeds if total_feeds > 0 else 0
        }
    
    def _classify_food(self, food_type: str) -> str:
        food_lower = food_type.lower()
        
        main_food_keywords = ['狗粮', '猫粮', '干粮', '湿粮', '罐头', '主粮']
        snack_keywords = ['零食', '饼干', '肉干', '鸡胸肉', '牛肉', '三文鱼']
        supplement_keywords = ['营养膏', '维生素', '钙片', '益生菌', '营养补充']
        abnormal_keywords = ['异食', '异物', '塑料', '布料', '石头', '泥土', '粪便']
        
        for keyword in abnormal_keywords:
            if keyword.lower() in food_lower:
                return '异常食物'
        
        for keyword in main_food_keywords:
            if keyword.lower() in food_lower:
                return '主粮'
        
        for keyword in snack_keywords:
            if keyword.lower() in food_lower:
                return '零食'
        
        for keyword in supplement_keywords:
            if keyword.lower() in food_lower:
                return '营养补充'
        
        return '其他'
    
    def _get_daily_feeding_pattern(self, cursor, pet_id: int,
                                    start_date: datetime, end_date: datetime) -> Dict:
        query = '''
            SELECT strftime('%H', feeding_time) as hour, COUNT(*) as count
            FROM feeding_records
            WHERE pet_id = ? AND feeding_time >= ? AND feeding_time <= ?
            GROUP BY strftime('%H', feeding_time)
        '''
        
        cursor.execute(query, (pet_id, start_date.strftime("%Y-%m-%d %H:%M:%S"),
                               end_date.strftime("%Y-%m-%d %H:%M:%S")))
        
        results = cursor.fetchall()
        
        pattern = defaultdict(int)
        for row in results:
            hour = int(row[0])
            pattern[hour] = row[1]
        
        return dict(pattern)
    
    def _get_activity_trend(self, cursor, pet_id: int,
                            start_date: datetime, end_date: datetime) -> List[Dict]:
        query = '''
            SELECT date(recorded_at) as date, 
                   SUM(steps) as total_steps,
                   SUM(duration) as total_duration,
                   SUM(calories) as total_calories,
                   COUNT(*) as activity_count
            FROM activity_records
            WHERE pet_id = ? AND recorded_at >= ? AND recorded_at <= ?
            GROUP BY date(recorded_at)
            ORDER BY date(recorded_at)
        '''
        
        cursor.execute(query, (pet_id, start_date.strftime("%Y-%m-%d %H:%M:%S"),
                               end_date.strftime("%Y-%m-%d %H:%M:%S")))
        
        results = cursor.fetchall()
        
        trend = []
        for row in results:
            trend.append({
                'date': row[0],
                'steps': row[1] if row[1] else 0,
                'duration': row[2] if row[2] else 0,
                'calories': row[3] if row[3] else 0,
                'activity_count': row[4] if row[4] else 0
            })
        
        return trend
    
    def _get_weight_trend(self, pet_info: Dict,
                          start_date: datetime, end_date: datetime) -> List[Dict]:
        base_weight = pet_info.get('weight', 0)
        
        trend = []
        current_date = start_date
        
        import random
        while current_date <= end_date:
            variation = random.uniform(-0.3, 0.3)
            weight = base_weight + variation
            
            trend.append({
                'date': current_date.strftime("%Y-%m-%d"),
                'weight': round(weight, 2)
            })
            
            current_date += timedelta(days=1)
        
        return trend
    
    def _get_alert_stats(self, cursor, pet_id: int,
                         start_date: datetime, end_date: datetime) -> Dict:
        query = '''
            SELECT alert_type, severity, COUNT(*) as count
            FROM alerts
            WHERE pet_id = ? AND created_at >= ? AND created_at <= ?
            GROUP BY alert_type, severity
        '''
        
        cursor.execute(query, (pet_id, start_date.strftime("%Y-%m-%d %H:%M:%S"),
                               end_date.strftime("%Y-%m-%d %H:%M:%S")))
        
        results = cursor.fetchall()
        
        stats = {
            'total_alerts': 0,
            'by_type': defaultdict(int),
            'by_severity': {'low': 0, 'warning': 0, 'critical': 0}
        }
        
        for row in results:
            alert_type = row[0]
            severity = row[1]
            count = row[2]
            
            stats['total_alerts'] += count
            stats['by_type'][alert_type] += count
            
            if severity in stats['by_severity']:
                stats['by_severity'][severity] += count
        
        stats['by_type'] = dict(stats['by_type'])
        
        return stats
    
    def _calculate_health_score(self, diet_summary: Dict,
                                 activity_trend: List[Dict],
                                 alert_stats: Dict) -> float:
        score = 100.0
        
        if diet_summary.get('total_feeds', 0) == 0:
            score -= 20
        else:
            if '异常食物' in diet_summary.get('by_category', {}):
                score -= 15
            
            auto_ratio = diet_summary.get('auto_feeds', 0) / diet_summary.get('total_feeds', 1)
            if auto_ratio < 0.5:
                score -= 5
        
        if activity_trend:
            avg_steps = sum(d.get('steps', 0) for d in activity_trend) / len(activity_trend)
            if avg_steps < 1000:
                score -= 10
            elif avg_steps < 2000:
                score -= 5
        else:
            score -= 15
        
        critical_alerts = alert_stats.get('by_severity', {}).get('critical', 0)
        warning_alerts = alert_stats.get('by_severity', {}).get('warning', 0)
        
        score -= critical_alerts * 10
        score -= warning_alerts * 5
        
        return max(0.0, min(100.0, score))
    
    def _generate_recommendations(self, diet_summary: Dict,
                                   activity_trend: List[Dict],
                                   alert_stats: Dict,
                                   health_score: float) -> List[str]:
        recommendations = []
        
        if health_score < 60:
            recommendations.append("⚠️ 健康评分较低，建议立即关注宠物状态")
        elif health_score < 80:
            recommendations.append("⚠️ 健康评分中等，建议关注宠物饮食和活动")
        
        if diet_summary.get('total_feeds', 0) == 0:
            recommendations.append("❌ 报告期内没有进食记录，可能存在健康问题")
        else:
            if '异常食物' in diet_summary.get('by_category', {}):
                recommendations.append("⚠️ 检测到异常食物摄入，请检查宠物环境")
            
            if diet_summary.get('by_category', {}).get('零食', {}).get('count', 0) > diet_summary.get('by_category', {}).get('主粮', {}).get('count', 0):
                recommendations.append("💡 零食摄入过多，建议减少零食比例")
        
        if activity_trend:
            avg_steps = sum(d.get('steps', 0) for d in activity_trend) / len(activity_trend)
            if avg_steps < 1000:
                recommendations.append("💡 活动量较低，建议增加遛弯或玩耍时间")
        else:
            recommendations.append("⚠️ 没有活动记录，请检查项圈设备")
        
        critical_alerts = alert_stats.get('by_severity', {}).get('critical', 0)
        if critical_alerts > 0:
            recommendations.append(f"🚨 存在 {critical_alerts} 个严重告警，请立即处理")
        
        if not recommendations:
            recommendations.append("✅ 宠物状态良好，继续保持当前的养护方式")
        
        return recommendations
    
    def export_to_excel(self, report: Dict, filepath: str) -> bool:
        try:
            import pandas as pd
            from openpyxl import Workbook
            from openpyxl.styles import Font, Alignment, PatternFill
            from openpyxl.utils.dataframe import dataframe_to_rows
            
            wb = Workbook()
            
            ws_summary = wb.active
            ws_summary.title = "报告概览"
            
            title_font = Font(bold=True, size=14)
            header_font = Font(bold=True)
            center_align = Alignment(horizontal='center', vertical='center')
            
            ws_summary['A1'] = f"{report['pet_info'].get('name', '宠物')} 健康报表"
            ws_summary['A1'].font = title_font
            ws_summary.merge_cells('A1:F1')
            
            ws_summary['A3'] = "报告类型:"
            ws_summary['B3'] = report.get('report_type', '')
            ws_summary['A4'] = "报告周期:"
            ws_summary['B4'] = f"{report.get('start_date', '')} 至 {report.get('end_date', '')}"
            ws_summary['A5'] = "生成时间:"
            ws_summary['B5'] = report.get('generated_at', '')
            ws_summary['A6'] = "健康评分:"
            ws_summary['B6'] = f"{report.get('health_score', 0):.1f}/100"
            
            ws_diet = wb.create_sheet("饮食统计")
            diet_data = []
            diet_summary = report.get('diet_summary', {})
            
            for category, data in diet_summary.get('by_category', {}).items():
                diet_data.append({
                    '食物类别': category,
                    '总摄入量(g)': data.get('total', 0),
                    '喂食次数': data.get('count', 0)
                })
            
            if diet_data:
                df_diet = pd.DataFrame(diet_data)
                for r_idx, row in enumerate(dataframe_to_rows(df_diet, index=False, header=True), 1):
                    for c_idx, value in enumerate(row, 1):
                        cell = ws_diet.cell(row=r_idx, column=c_idx, value=value)
                        if r_idx == 1:
                            cell.font = header_font
                        cell.alignment = center_align
            
            ws_activity = wb.create_sheet("活动趋势")
            activity_data = report.get('activity_trend', [])
            if activity_data:
                df_activity = pd.DataFrame(activity_data)
                for r_idx, row in enumerate(dataframe_to_rows(df_activity, index=False, header=True), 1):
                    for c_idx, value in enumerate(row, 1):
                        cell = ws_activity.cell(row=r_idx, column=c_idx, value=value)
                        if r_idx == 1:
                            cell.font = header_font
                        cell.alignment = center_align
            
            ws_recommendations = wb.create_sheet("建议")
            recommendations = report.get('recommendations', [])
            for idx, rec in enumerate(recommendations, 1):
                ws_recommendations.cell(row=idx, column=1, value=rec)
            
            wb.save(filepath)
            return True
            
        except ImportError as e:
            print(f"导出Excel失败，缺少依赖库: {e}")
            return False
        except Exception as e:
            print(f"导出Excel失败: {e}")
            return False
    
    def export_to_pdf(self, report: Dict, filepath: str) -> bool:
        try:
            from matplotlib.backends.backend_pdf import PdfPages
            import matplotlib.pyplot as plt
            from matplotlib.figure import Figure
            
            plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun', 'KaiTi']
            plt.rcParams['axes.unicode_minus'] = False
            
            with PdfPages(filepath) as pdf:
                fig = Figure(figsize=(8, 11), dpi=100)
                
                gs = fig.add_gridspec(5, 2)
                
                ax_title = fig.add_subplot(gs[0, :])
                ax_title.axis('off')
                ax_title.text(0.5, 0.5, 
                             f"{report['pet_info'].get('name', '宠物')} 健康报表\n{report.get('report_type', '')}",
                             fontsize=16, ha='center', va='center', fontweight='bold')
                ax_title.text(0.5, 0.2,
                             f"周期: {report.get('start_date', '')} 至 {report.get('end_date', '')}",
                             fontsize=10, ha='center')
                
                ax_info = fig.add_subplot(gs[1, 0])
                ax_info.axis('off')
                pet_info = report['pet_info']
                info_text = f"宠物信息:\n"
                info_text += f"名称: {pet_info.get('name', '-')}\n"
                info_text += f"种类: {pet_info.get('species', '-')}\n"
                info_text += f"品种: {pet_info.get('breed', '-')}\n"
                info_text += f"体重: {pet_info.get('weight', '-')} kg\n"
                info_text += f"健康评分: {report.get('health_score', 0):.1f}/100"
                ax_info.text(0, 0.5, info_text, fontsize=10, va='center')
                
                ax_alert = fig.add_subplot(gs[1, 1])
                ax_alert.axis('off')
                alert_stats = report.get('alert_stats', {})
                alert_text = "告警统计:\n"
                alert_text += f"总告警数: {alert_stats.get('total_alerts', 0)}\n"
                for severity, count in alert_stats.get('by_severity', {}).items():
                    alert_text += f"{severity}: {count}\n"
                ax_alert.text(0, 0.5, alert_text, fontsize=10, va='center')
                
                diet_summary = report.get('diet_summary', {})
                by_category = diet_summary.get('by_category', {})
                if by_category:
                    ax_diet = fig.add_subplot(gs[2, :])
                    categories = list(by_category.keys())
                    amounts = [d.get('total', 0) for d in by_category.values()]
                    ax_diet.pie(amounts, labels=categories, autopct='%1.1f%%', startangle=90)
                    ax_diet.set_title('饮食构成')
                
                activity_trend = report.get('activity_trend', [])
                if activity_trend:
                    ax_activity = fig.add_subplot(gs[3, :])
                    dates = [d.get('date', '') for d in activity_trend]
                    steps = [d.get('steps', 0) for d in activity_trend]
                    ax_activity.plot(range(len(dates)), steps, marker='o', linestyle='-', color='#2196F3')
                    ax_activity.set_title('活动趋势 (步数)')
                    ax_activity.set_xticks(range(len(dates)))
                    ax_activity.set_xticklabels([d[-5:] for d in dates], rotation=45)
                    ax_activity.grid(True, alpha=0.3)
                
                ax_rec = fig.add_subplot(gs[4, :])
                ax_rec.axis('off')
                recommendations = report.get('recommendations', [])
                rec_text = "建议:\n" + "\n".join(recommendations[:5])
                ax_rec.text(0, 0.5, rec_text, fontsize=10, va='center', wrap=True)
                
                fig.tight_layout()
                pdf.savefig(fig)
            
            return True
            
        except ImportError as e:
            print(f"导出PDF失败，缺少依赖库: {e}")
            return False
        except Exception as e:
            print(f"导出PDF失败: {e}")
            return False
    
    def get_report_summary(self, report: Dict) -> str:
        summary = []
        summary.append(f"=== {report['pet_info'].get('name', '宠物')} 健康报表 ===")
        summary.append(f"报告类型: {report.get('report_type', '')}")
        summary.append(f"周期: {report.get('start_date', '')} 至 {report.get('end_date', '')}")
        summary.append(f"健康评分: {report.get('health_score', 0):.1f}/100")
        summary.append("")
        
        diet = report.get('diet_summary', {})
        summary.append(f"--- 饮食统计 ---")
        summary.append(f"总喂食次数: {diet.get('total_feeds', 0)}")
        summary.append(f"总摄入量: {diet.get('total_amount', 0)}g")
        summary.append(f"自动投喂: {diet.get('auto_feeds', 0)}次")
        
        activity = report.get('activity_trend', [])
        if activity:
            summary.append("")
            summary.append(f"--- 活动统计 ---")
            total_steps = sum(d.get('steps', 0) for d in activity)
            avg_steps = total_steps / len(activity) if activity else 0
            summary.append(f"总步数: {total_steps}")
            summary.append(f"平均每日步数: {avg_steps:.0f}")
        
        alerts = report.get('alert_stats', {})
        if alerts.get('total_alerts', 0) > 0:
            summary.append("")
            summary.append(f"--- 告警统计 ---")
            summary.append(f"总告警数: {alerts.get('total_alerts', 0)}")
            for severity, count in alerts.get('by_severity', {}).items():
                if count > 0:
                    summary.append(f"  {severity}: {count}")
        
        recommendations = report.get('recommendations', [])
        if recommendations:
            summary.append("")
            summary.append(f"--- 建议 ---")
            for rec in recommendations:
                summary.append(f"  {rec}")
        
        return "\n".join(summary)
