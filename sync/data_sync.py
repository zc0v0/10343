import sqlite3
import json
import time
import random
from datetime import datetime, timedelta
from typing import List, Dict, Optional
from dataclasses import asdict
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from models.pet import ActivityRecord, FeedingRecord

class DataSynchronizer:
    def __init__(self, db_path: str):
        self.db_path = db_path
        self.sync_interval = 300
        self.last_sync_time = None
    
    def sync_collar_data(self, collar_id: Optional[str]) -> List[ActivityRecord]:
        if not collar_id:
            return []
        
        print(f"正在同步项圈数据: {collar_id}")
        
        records = self._generate_mock_activity_data(collar_id)
        
        for record in records:
            self._save_activity_record(record)
        
        self.last_sync_time = datetime.now()
        print(f"项圈数据同步完成，共 {len(records)} 条记录")
        
        return records
    
    def sync_feeder_data(self, feeder_id: Optional[str]) -> List[FeedingRecord]:
        if not feeder_id:
            return []
        
        print(f"正在同步喂食器数据: {feeder_id}")
        
        records = self._generate_mock_feeding_data(feeder_id)
        
        for record in records:
            self._save_feeding_record(record)
        
        print(f"喂食器数据同步完成，共 {len(records)} 条记录")
        
        return records
    
    def _generate_mock_activity_data(self, collar_id: str) -> List[ActivityRecord]:
        records = []
        
        now = datetime.now()
        
        for i in range(random.randint(1, 3)):
            activity_types = ["散步", "奔跑", "玩耍", "休息", "日常活动"]
            activity_type = random.choice(activity_types)
            
            if activity_type == "休息":
                duration = random.randint(30, 120)
                steps = random.randint(0, 50)
                calories = random.randint(5, 20)
            elif activity_type == "散步":
                duration = random.randint(20, 60)
                steps = random.randint(1000, 3000)
                calories = random.randint(50, 150)
            elif activity_type == "奔跑":
                duration = random.randint(10, 30)
                steps = random.randint(2000, 5000)
                calories = random.randint(100, 250)
            elif activity_type == "玩耍":
                duration = random.randint(15, 45)
                steps = random.randint(1500, 4000)
                calories = random.randint(80, 200)
            else:
                duration = random.randint(60, 180)
                steps = random.randint(500, 2000)
                calories = random.randint(30, 100)
            
            record_time = now - timedelta(minutes=i*30)
            
            records.append(ActivityRecord(
                id=None,
                pet_id=0,
                activity_type=activity_type,
                duration=float(duration),
                steps=steps,
                calories=float(calories),
                recorded_at=record_time.strftime("%Y-%m-%d %H:%M:%S")
            ))
        
        return records
    
    def _generate_mock_feeding_data(self, feeder_id: str) -> List[FeedingRecord]:
        records = []
        
        now = datetime.now()
        
        now_hour = now.hour
        if 7 <= now_hour <= 9:
            records.append(FeedingRecord(
                id=None,
                pet_id=0,
                food_type="狗粮",
                amount=150.0,
                unit="g",
                feeding_time=now.strftime("%Y-%m-%d %H:%M:%S"),
                is_auto_feed=True,
                notes="自动投喂 - 早餐"
            ))
        elif 17 <= now_hour <= 19:
            records.append(FeedingRecord(
                id=None,
                pet_id=0,
                food_type="狗粮",
                amount=200.0,
                unit="g",
                feeding_time=now.strftime("%Y-%m-%d %H:%M:%S"),
                is_auto_feed=True,
                notes="自动投喂 - 晚餐"
            ))
        
        if random.random() < 0.3:
            records.append(FeedingRecord(
                id=None,
                pet_id=0,
                food_type="零食",
                amount=50.0,
                unit="g",
                feeding_time=now.strftime("%Y-%m-%d %H:%M:%S"),
                is_auto_feed=False,
                notes="手动投喂 - 零食"
            ))
        
        return records
    
    def _save_activity_record(self, record: ActivityRecord) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO activity_records (pet_id, activity_type, duration, steps, calories, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                record.pet_id,
                record.activity_type,
                record.duration,
                record.steps,
                record.calories,
                record.recorded_at
            ))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"保存活动记录失败: {e}")
            return False
    
    def _save_feeding_record(self, record: FeedingRecord) -> bool:
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                INSERT INTO feeding_records (pet_id, food_type, amount, unit, feeding_time, is_auto_feed, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                record.pet_id,
                record.food_type,
                record.amount,
                record.unit,
                record.feeding_time,
                1 if record.is_auto_feed else 0,
                record.notes
            ))
            
            conn.commit()
            conn.close()
            return True
        except Exception as e:
            print(f"保存喂食记录失败: {e}")
            return False
    
    def get_sync_status(self) -> Dict:
        return {
            "last_sync_time": self.last_sync_time.strftime("%Y-%m-%d %H:%M:%S") if self.last_sync_time else None,
            "sync_interval_seconds": self.sync_interval,
            "db_path": self.db_path
        }
    
    def manual_sync(self, pet_id: int, collar_id: Optional[str] = None, feeder_id: Optional[str] = None) -> Dict:
        results = {
            "activity_records": [],
            "feeding_records": [],
            "timestamp": datetime.now().isoformat()
        }
        
        if collar_id:
            activity_records = self.sync_collar_data(collar_id)
            for record in activity_records:
                record.pet_id = pet_id
                self._save_activity_record(record)
            results["activity_records"] = [asdict(r) for r in activity_records]
        
        if feeder_id:
            feeding_records = self.sync_feeder_data(feeder_id)
            for record in feeding_records:
                record.pet_id = pet_id
                self._save_feeding_record(record)
            results["feeding_records"] = [asdict(r) for r in feeding_records]
        
        return results
