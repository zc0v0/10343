from typing import List, Dict, Tuple, Optional
from datetime import datetime, timedelta
from collections import defaultdict
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class DietClassifier:
    FOOD_CATEGORIES = {
        '狗粮': '主粮',
        '猫粮': '主粮',
        '干粮': '主粮',
        '湿粮': '主粮',
        '罐头': '主粮',
        '零食': '零食',
        '饼干': '零食',
        '肉干': '零食',
        '鸡胸肉': '零食',
        '牛肉': '零食',
        '三文鱼': '零食',
        '蔬菜': '辅食',
        '水果': '辅食',
        '奶酪': '辅食',
        '酸奶': '辅食',
        '营养膏': '营养补充',
        '维生素': '营养补充',
        '钙片': '营养补充',
        '益生菌': '营养补充',
        '异食': '异常',
        '异物': '异常',
        '塑料': '异常',
        '布料': '异常',
        '石头': '异常',
        '泥土': '异常',
        '粪便': '异常',
    }
    
    NORMAL_FOOD_TYPES = ['主粮', '零食', '辅食', '营养补充']
    ABNORMAL_FOOD_TYPES = ['异常']
    
    def __init__(self):
        self.food_history = defaultdict(list)
    
    def classify_diet(self, diet_records: List[Dict]) -> Dict[str, List[Dict]]:
        classified = {
            'normal': [],
            'abnormal': [],
            'unknown': []
        }
        
        for record in diet_records:
            food_type = record.get('food_type', '')
            category = self._get_food_category(food_type)
            
            record_with_category = {**record, 'category': category}
            
            if category in self.NORMAL_FOOD_TYPES:
                classified['normal'].append(record_with_category)
            elif category in self.ABNORMAL_FOOD_TYPES:
                classified['abnormal'].append(record_with_category)
            else:
                classified['unknown'].append(record_with_category)
        
        return classified
    
    def _get_food_category(self, food_type: str) -> str:
        food_lower = food_type.lower()
        
        for key, category in self.FOOD_CATEGORIES.items():
            if key.lower() in food_lower or food_lower in key.lower():
                return category
        
        return '未知'
    
    def analyze_diet_pattern(self, diet_records: List[Dict]) -> Dict:
        if not diet_records:
            return {
                'total_meals': 0,
                'food_types': {},
                'eating_times': [],
                'average_amount_per_meal': 0,
                'irregular_eating': False,
                'abnormal_foods': []
            }
        
        classified = self.classify_diet(diet_records)
        
        food_type_stats = defaultdict(lambda: {'count': 0, 'total_amount': 0})
        eating_times = []
        abnormal_foods = []
        total_amount = 0
        
        for record in diet_records:
            food_type = record.get('food_type', '')
            amount = record.get('amount', 0)
            time = record.get('time', '')
            
            food_type_stats[food_type]['count'] += 1
            food_type_stats[food_type]['total_amount'] += amount if amount else 0
            total_amount += amount if amount else 0
            
            if time:
                eating_times.append(time)
            
            category = self._get_food_category(food_type)
            if category in self.ABNORMAL_FOOD_TYPES:
                abnormal_foods.append({
                    'food_type': food_type,
                    'time': time,
                    'amount': amount
                })
        
        eating_hours = []
        for time_str in eating_times:
            try:
                if ' ' in time_str:
                    time_part = time_str.split(' ')[1]
                    hour = int(time_part.split(':')[0])
                else:
                    hour = int(time_str.split(':')[0])
                eating_hours.append(hour)
            except:
                pass
        
        irregular_eating = False
        if eating_hours:
            eating_hours.sort()
            if len(eating_hours) >= 2:
                time_gaps = []
                for i in range(1, len(eating_hours)):
                    gap = eating_hours[i] - eating_hours[i-1]
                    if gap < 0:
                        gap += 24
                    time_gaps.append(gap)
                
                if time_gaps:
                    avg_gap = sum(time_gaps) / len(time_gaps)
                    if avg_gap < 2 or avg_gap > 12:
                        irregular_eating = True
        
        return {
            'total_meals': len(diet_records),
            'food_types': dict(food_type_stats),
            'eating_times': eating_times,
            'eating_hours': eating_hours,
            'total_amount': total_amount,
            'average_amount_per_meal': total_amount / len(diet_records) if diet_records else 0,
            'irregular_eating': irregular_eating,
            'abnormal_foods': abnormal_foods,
            'normal_count': len(classified['normal']),
            'abnormal_count': len(classified['abnormal']),
            'unknown_count': len(classified['unknown'])
        }
    
    def detect_eating_disorders(self, diet_records: List[Dict], days: int = 7) -> List[Dict]:
        disorders = []
        
        if not diet_records:
            return disorders
        
        now = datetime.now()
        cutoff_time = now - timedelta(days=days)
        
        recent_meals = []
        for record in diet_records:
            try:
                meal_time = self._parse_time(record.get('time', ''))
                if meal_time and meal_time >= cutoff_time:
                    recent_meals.append(record)
            except:
                recent_meals.append(record)
        
        if len(recent_meals) == 0:
            disorders.append({
                'type': '绝食风险',
                'severity': 'critical',
                'message': f'在过去{days}天内没有检测到任何进食记录',
                'details': {}
            })
            return disorders
        
        daily_meals = defaultdict(list)
        for meal in recent_meals:
            try:
                meal_time = self._parse_time(meal.get('time', ''))
                if meal_time:
                    date_key = meal_time.date()
                    daily_meals[date_key].append(meal)
            except:
                pass
        
        if daily_meals:
            dates = sorted(daily_meals.keys())
            if dates:
                latest_date = dates[-1]
                days_since_last_meal = (now.date() - latest_date).days
                
                if days_since_last_meal >= 2:
                    disorders.append({
                        'type': '绝食风险',
                        'severity': 'critical',
                        'message': f'已经{days_since_last_meal}天没有检测到进食',
                        'details': {'days_since_last_meal': days_since_last_meal}
                    })
        
        daily_meal_counts = [len(meals) for meals in daily_meals.values()]
        if daily_meal_counts:
            avg_meals_per_day = sum(daily_meal_counts) / len(daily_meal_counts)
            
            if avg_meals_per_day < 1:
                disorders.append({
                    'type': '进食量过少',
                    'severity': 'warning',
                    'message': f'平均每天进食次数低于正常水平: {avg_meals_per_day:.1f}次/天',
                    'details': {'avg_meals_per_day': avg_meals_per_day}
                })
        
        classified = self.classify_diet(recent_meals)
        if classified['abnormal']:
            for abnormal_meal in classified['abnormal']:
                disorders.append({
                    'type': '异食行为',
                    'severity': 'warning',
                    'message': f'检测到异常食物摄入: {abnormal_meal.get("food_type", "未知")}',
                    'details': abnormal_meal
                })
        
        return disorders
    
    def _parse_time(self, time_str: str) -> Optional[datetime]:
        if not time_str:
            return None
        
        formats = [
            "%Y-%m-%d %H:%M:%S",
            "%Y-%m-%d %H:%M",
            "%Y/%m/%d %H:%M:%S",
            "%Y/%m/%d %H:%M",
            "%Y-%m-%d",
            "%Y/%m/%d",
        ]
        
        for fmt in formats:
            try:
                return datetime.strptime(time_str, fmt)
            except ValueError:
                continue
        
        return None
    
    def get_nutrition_analysis(self, diet_records: List[Dict]) -> Dict:
        nutrition_stats = {
            'main_food': {'count': 0, 'amount': 0},
            'snacks': {'count': 0, 'amount': 0},
            'supplements': {'count': 0, 'amount': 0},
            'abnormal': {'count': 0, 'amount': 0}
        }
        
        classified = self.classify_diet(diet_records)
        
        for record in classified['normal']:
            category = record.get('category', '')
            amount = record.get('amount', 0)
            
            if category == '主粮':
                nutrition_stats['main_food']['count'] += 1
                nutrition_stats['main_food']['amount'] += amount if amount else 0
            elif category == '零食':
                nutrition_stats['snacks']['count'] += 1
                nutrition_stats['snacks']['amount'] += amount if amount else 0
            elif category in ['辅食', '营养补充']:
                nutrition_stats['supplements']['count'] += 1
                nutrition_stats['supplements']['amount'] += amount if amount else 0
        
        for record in classified['abnormal']:
            amount = record.get('amount', 0)
            nutrition_stats['abnormal']['count'] += 1
            nutrition_stats['abnormal']['amount'] += amount if amount else 0
        
        total_amount = (
            nutrition_stats['main_food']['amount'] +
            nutrition_stats['snacks']['amount'] +
            nutrition_stats['supplements']['amount']
        )
        
        if total_amount > 0:
            nutrition_stats['main_food_ratio'] = nutrition_stats['main_food']['amount'] / total_amount
            nutrition_stats['snacks_ratio'] = nutrition_stats['snacks']['amount'] / total_amount
            nutrition_stats['supplements_ratio'] = nutrition_stats['supplements']['amount'] / total_amount
        else:
            nutrition_stats['main_food_ratio'] = 0
            nutrition_stats['snacks_ratio'] = 0
            nutrition_stats['supplements_ratio'] = 0
        
        nutrition_stats['is_balanced'] = (
            nutrition_stats['main_food_ratio'] >= 0.6 and
            nutrition_stats['snacks_ratio'] <= 0.3 and
            nutrition_stats['abnormal']['count'] == 0
        )
        
        return nutrition_stats
