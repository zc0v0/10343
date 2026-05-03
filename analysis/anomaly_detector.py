from typing import List, Dict, Tuple, Optional
from datetime import datetime, timedelta
from collections import defaultdict
import statistics
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class AnomalyDetector:
    ABNORMAL_FOOD_KEYWORDS = [
        '异食', '异物', '塑料', '布料', '石头', '泥土', '粪便',
        '垃圾', '纸', '木头', '金属', '玻璃', '化学'
    ]
    
    ACTIVITY_DROP_THRESHOLD = 0.5
    NO_EATING_DAYS_THRESHOLD = 2
    MIN_RECORD_COUNT = 3
    
    def __init__(self):
        self.baseline_activity = {}
        self.baseline_diet = {}
    
    def detect_diet_anomalies(self, diet_records: List[Dict]) -> List[Dict]:
        anomalies = []
        
        if not diet_records:
            return anomalies
        
        abnormal_foods = self._detect_abnormal_food(diet_records)
        for food in abnormal_foods:
            anomalies.append({
                'type': '异食行为',
                'severity': 'warning',
                'message': f'检测到异常食物摄入: {food["food_type"]}',
                'details': food
            })
        
        no_eating_anomaly = self._detect_no_eating(diet_records)
        if no_eating_anomaly:
            anomalies.append(no_eating_anomaly)
        
        irregular_eating_anomaly = self._detect_irregular_eating(diet_records)
        if irregular_eating_anomaly:
            anomalies.append(irregular_eating_anomaly)
        
        return anomalies
    
    def detect_activity_anomalies(self, activity_records: List[Dict]) -> List[Dict]:
        anomalies = []
        
        if not activity_records:
            return anomalies
        
        activity_drop_anomaly = self._detect_activity_drop(activity_records)
        if activity_drop_anomaly:
            anomalies.append(activity_drop_anomaly)
        
        prolonged_inactivity_anomaly = self._detect_prolonged_inactivity(activity_records)
        if prolonged_inactivity_anomaly:
            anomalies.append(prolonged_inactivity_anomaly)
        
        abnormal_high_activity = self._detect_abnormal_high_activity(activity_records)
        if abnormal_high_activity:
            anomalies.append(abnormal_high_activity)
        
        return anomalies
    
    def _detect_abnormal_food(self, diet_records: List[Dict]) -> List[Dict]:
        abnormal_foods = []
        
        for record in diet_records:
            food_type = record.get('food_type', '').lower()
            
            for keyword in self.ABNORMAL_FOOD_KEYWORDS:
                if keyword.lower() in food_type:
                    abnormal_foods.append({
                        'food_type': record.get('food_type', ''),
                        'time': record.get('time', ''),
                        'amount': record.get('amount', 0),
                        'keyword': keyword
                    })
                    break
        
        return abnormal_foods
    
    def _detect_no_eating(self, diet_records: List[Dict]) -> Optional[Dict]:
        now = datetime.now()
        
        if not diet_records:
            return {
                'type': '绝食风险',
                'severity': 'critical',
                'message': '没有检测到任何进食记录',
                'details': {'days_without_eating': '未知'}
            }
        
        latest_meal_time = None
        
        for record in diet_records:
            meal_time = self._parse_time(record.get('time', ''))
            if meal_time:
                if latest_meal_time is None or meal_time > latest_meal_time:
                    latest_meal_time = meal_time
        
        if latest_meal_time:
            days_since_last_meal = (now - latest_meal_time).total_seconds() / (24 * 3600)
            
            if days_since_last_meal >= self.NO_EATING_DAYS_THRESHOLD:
                severity = 'critical' if days_since_last_meal >= 3 else 'warning'
                return {
                    'type': '绝食风险',
                    'severity': severity,
                    'message': f'已经{days_since_last_meal:.1f}天没有检测到进食',
                    'details': {
                        'days_since_last_meal': days_since_last_meal,
                        'last_meal_time': latest_meal_time.strftime("%Y-%m-%d %H:%M:%S")
                    }
                }
        
        return None
    
    def _detect_irregular_eating(self, diet_records: List[Dict]) -> Optional[Dict]:
        if len(diet_records) < self.MIN_RECORD_COUNT:
            return None
        
        eating_hours = []
        for record in diet_records:
            meal_time = self._parse_time(record.get('time', ''))
            if meal_time:
                eating_hours.append(meal_time.hour)
        
        if len(eating_hours) < self.MIN_RECORD_COUNT:
            return None
        
        eating_hours.sort()
        time_gaps = []
        
        for i in range(1, len(eating_hours)):
            gap = eating_hours[i] - eating_hours[i-1]
            if gap < 0:
                gap += 24
            time_gaps.append(gap)
        
        if not time_gaps:
            return None
        
        avg_gap = sum(time_gaps) / len(time_gaps)
        
        if avg_gap < 2:
            return {
                'type': '进食频率异常',
                'severity': 'warning',
                'message': f'进食间隔过短，平均间隔仅{avg_gap:.1f}小时',
                'details': {'average_gap_hours': avg_gap, 'time_gaps': time_gaps}
            }
        elif avg_gap > 12:
            return {
                'type': '进食频率异常',
                'severity': 'warning',
                'message': f'进食间隔过长，平均间隔{avg_gap:.1f}小时',
                'details': {'average_gap_hours': avg_gap, 'time_gaps': time_gaps}
            }
        
        return None
    
    def _detect_activity_drop(self, activity_records: List[Dict]) -> Optional[Dict]:
        if len(activity_records) < self.MIN_RECORD_COUNT:
            return None
        
        daily_steps = defaultdict(list)
        
        for record in activity_records:
            record_time = self._parse_time(record.get('time', ''))
            steps = record.get('steps', 0)
            
            if record_time and steps:
                date_key = record_time.date()
                daily_steps[date_key].append(steps)
        
        if len(daily_steps) < 2:
            return None
        
        daily_total_steps = {}
        for date, steps_list in daily_steps.items():
            daily_total_steps[date] = sum(steps_list)
        
        sorted_dates = sorted(daily_total_steps.keys())
        
        if len(sorted_dates) < 2:
            return None
        
        baseline_dates = sorted_dates[:-1]
        baseline_steps = [daily_total_steps[date] for date in baseline_dates]
        
        if not baseline_steps:
            return None
        
        avg_baseline = sum(baseline_steps) / len(baseline_steps)
        latest_date = sorted_dates[-1]
        latest_steps = daily_total_steps[latest_date]
        
        if avg_baseline > 0:
            drop_ratio = (avg_baseline - latest_steps) / avg_baseline
            
            if drop_ratio >= self.ACTIVITY_DROP_THRESHOLD:
                severity = 'critical' if drop_ratio >= 0.7 else 'warning'
                return {
                    'type': '运动骤降',
                    'severity': severity,
                    'message': f'活动量相比基准下降了{drop_ratio*100:.1f}%',
                    'details': {
                        'baseline_avg_steps': avg_baseline,
                        'latest_steps': latest_steps,
                        'drop_ratio': drop_ratio,
                        'latest_date': latest_date.isoformat()
                    }
                }
        
        return None
    
    def _detect_prolonged_inactivity(self, activity_records: List[Dict]) -> Optional[Dict]:
        if not activity_records:
            return None
        
        low_activity_records = []
        for record in activity_records:
            steps = record.get('steps', 0)
            duration = record.get('duration', 0)
            
            if steps < 100 and duration > 60:
                low_activity_records.append(record)
        
        if len(low_activity_records) >= 3:
            return {
                'type': '持续低活动',
                'severity': 'warning',
                'message': f'检测到{len(low_activity_records)}次长时间低活动状态',
                'details': {'low_activity_count': len(low_activity_records)}
            }
        
        return None
    
    def _detect_abnormal_high_activity(self, activity_records: List[Dict]) -> Optional[Dict]:
        if len(activity_records) < self.MIN_RECORD_COUNT:
            return None
        
        all_steps = [r.get('steps', 0) for r in activity_records if r.get('steps', 0) > 0]
        
        if len(all_steps) < self.MIN_RECORD_COUNT:
            return None
        
        try:
            avg_steps = statistics.mean(all_steps)
            std_steps = statistics.stdev(all_steps) if len(all_steps) > 1 else 0
            
            threshold = avg_steps + 2 * std_steps
            
            high_activity_records = []
            for record in activity_records:
                steps = record.get('steps', 0)
                if steps > threshold:
                    high_activity_records.append(record)
            
            if high_activity_records:
                return {
                    'type': '异常高活动',
                    'severity': 'low',
                    'message': f'检测到{len(high_activity_records)}次异常高活动状态，可能是兴奋或焦虑',
                    'details': {
                        'high_activity_count': len(high_activity_records),
                        'threshold_steps': threshold,
                        'avg_steps': avg_steps
                    }
                }
        except statistics.StatisticsError:
            pass
        
        return None
    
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
    
    def detect_comprehensive_anomalies(self, diet_records: List[Dict], activity_records: List[Dict]) -> Dict:
        diet_anomalies = self.detect_diet_anomalies(diet_records)
        activity_anomalies = self.detect_activity_anomalies(activity_records)
        
        all_anomalies = diet_anomalies + activity_anomalies
        
        critical_count = sum(1 for a in all_anomalies if a.get('severity') == 'critical')
        warning_count = sum(1 for a in all_anomalies if a.get('severity') == 'warning')
        low_count = sum(1 for a in all_anomalies if a.get('severity') == 'low')
        
        overall_status = 'normal'
        if critical_count > 0:
            overall_status = 'critical'
        elif warning_count > 0:
            overall_status = 'warning'
        
        return {
            'overall_status': overall_status,
            'critical_count': critical_count,
            'warning_count': warning_count,
            'low_count': low_count,
            'diet_anomalies': diet_anomalies,
            'activity_anomalies': activity_anomalies,
            'all_anomalies': all_anomalies,
            'timestamp': datetime.now().isoformat()
        }
    
    def get_health_score(self, diet_records: List[Dict], activity_records: List[Dict]) -> float:
        score = 100.0
        
        diet_anomalies = self.detect_diet_anomalies(diet_records)
        activity_anomalies = self.detect_activity_anomalies(activity_records)
        
        for anomaly in diet_anomalies + activity_anomalies:
            severity = anomaly.get('severity', 'low')
            if severity == 'critical':
                score -= 20
            elif severity == 'warning':
                score -= 10
            else:
                score -= 5
        
        if diet_records:
            daily_meals = defaultdict(list)
            for record in diet_records:
                meal_time = self._parse_time(record.get('time', ''))
                if meal_time:
                    daily_meals[meal_time.date()].append(record)
            
            if daily_meals:
                avg_meals_per_day = sum(len(m) for m in daily_meals.values()) / len(daily_meals)
                if 2 <= avg_meals_per_day <= 4:
                    score += 5
        
        if activity_records:
            all_steps = [r.get('steps', 0) for r in activity_records if r.get('steps', 0) > 0]
            if all_steps:
                avg_steps = sum(all_steps) / len(all_steps)
                if avg_steps > 2000:
                    score += 5
        
        return max(0.0, min(100.0, score))
