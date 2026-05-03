from dataclasses import dataclass
from datetime import datetime
from typing import Optional, List

@dataclass
class Pet:
    id: Optional[int]
    name: str
    species: str
    breed: Optional[str]
    birth_date: Optional[str]
    gender: Optional[str]
    weight: Optional[float]
    collar_id: Optional[str]
    feeder_id: Optional[str]
    created_at: Optional[str] = None
    
    def calculate_age(self) -> Optional[int]:
        if not self.birth_date:
            return None
        try:
            birth = datetime.strptime(self.birth_date, "%Y-%m-%d")
            today = datetime.now()
            age = today.year - birth.year
            if (today.month, today.day) < (birth.month, birth.day):
                age -= 1
            return age
        except ValueError:
            return None
    
    def get_weight_status(self) -> str:
        if not self.weight:
            return "未知"
        
        if self.species == "狗":
            if self.weight < 5:
                return "偏轻"
            elif self.weight < 10:
                return "正常"
            elif self.weight < 25:
                return "正常"
            elif self.weight < 40:
                return "偏重"
            else:
                return "过重"
        elif self.species == "猫":
            if self.weight < 2:
                return "偏轻"
            elif self.weight < 4:
                return "正常"
            elif self.weight < 6:
                return "偏重"
            else:
                return "过重"
        return "未知"

@dataclass
class HealthRecord:
    id: Optional[int]
    pet_id: int
    record_type: str
    value: str
    unit: Optional[str]
    recorded_at: str
    notes: Optional[str]
    
    @classmethod
    def from_dict(cls, data: dict) -> 'HealthRecord':
        return cls(
            id=data.get('id'),
            pet_id=data['pet_id'],
            record_type=data['record_type'],
            value=data['value'],
            unit=data.get('unit'),
            recorded_at=data.get('recorded_at', datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            notes=data.get('notes')
        )
    
    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'pet_id': self.pet_id,
            'record_type': self.record_type,
            'value': self.value,
            'unit': self.unit,
            'recorded_at': self.recorded_at,
            'notes': self.notes
        }

@dataclass
class FeedingRecord:
    id: Optional[int]
    pet_id: int
    food_type: str
    amount: float
    unit: str
    feeding_time: str
    is_auto_feed: bool
    notes: Optional[str]
    
    @classmethod
    def from_dict(cls, data: dict) -> 'FeedingRecord':
        return cls(
            id=data.get('id'),
            pet_id=data['pet_id'],
            food_type=data['food_type'],
            amount=data['amount'],
            unit=data.get('unit', 'g'),
            feeding_time=data.get('feeding_time', datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            is_auto_feed=data.get('is_auto_feed', False),
            notes=data.get('notes')
        )
    
    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'pet_id': self.pet_id,
            'food_type': self.food_type,
            'amount': self.amount,
            'unit': self.unit,
            'feeding_time': self.feeding_time,
            'is_auto_feed': self.is_auto_feed,
            'notes': self.notes
        }

@dataclass
class ActivityRecord:
    id: Optional[int]
    pet_id: int
    activity_type: str
    duration: float
    steps: int
    calories: float
    recorded_at: str
    
    @classmethod
    def from_dict(cls, data: dict) -> 'ActivityRecord':
        return cls(
            id=data.get('id'),
            pet_id=data['pet_id'],
            activity_type=data.get('activity_type', '日常活动'),
            duration=data.get('duration', 0),
            steps=data.get('steps', 0),
            calories=data.get('calories', 0),
            recorded_at=data.get('recorded_at', datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
        )
    
    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'pet_id': self.pet_id,
            'activity_type': self.activity_type,
            'duration': self.duration,
            'steps': self.steps,
            'calories': self.calories,
            'recorded_at': self.recorded_at
        }

@dataclass
class Alert:
    id: Optional[int]
    pet_id: int
    alert_type: str
    message: str
    severity: str
    created_at: str
    is_read: bool
    
    SEVERITY_LOW = 'low'
    SEVERITY_WARNING = 'warning'
    SEVERITY_CRITICAL = 'critical'
    
    TYPE_ABNORMAL_EATING = '异食行为'
    TYPE_NO_EATING = '绝食行为'
    TYPE_ACTIVITY_DROP = '运动骤降'
    TYPE_WEIGHT_CHANGE = '体重异常'
    TYPE_DEVICE_OFFLINE = '设备离线'
    
    @classmethod
    def from_dict(cls, data: dict) -> 'Alert':
        return cls(
            id=data.get('id'),
            pet_id=data['pet_id'],
            alert_type=data['alert_type'],
            message=data['message'],
            severity=data.get('severity', cls.SEVERITY_WARNING),
            created_at=data.get('created_at', datetime.now().strftime("%Y-%m-%d %H:%M:%S")),
            is_read=data.get('is_read', False)
        )
    
    def to_dict(self) -> dict:
        return {
            'id': self.id,
            'pet_id': self.pet_id,
            'alert_type': self.alert_type,
            'message': self.message,
            'severity': self.severity,
            'created_at': self.created_at,
            'is_read': self.is_read
        }
    
    def get_severity_label(self) -> str:
        if self.severity == self.SEVERITY_LOW:
            return "低"
        elif self.severity == self.SEVERITY_WARNING:
            return "警告"
        elif self.severity == self.SEVERITY_CRITICAL:
            return "严重"
        return "未知"
    
    def get_severity_color(self) -> str:
        if self.severity == self.SEVERITY_LOW:
            return "#2196F3"
        elif self.severity == self.SEVERITY_WARNING:
            return "#FF9800"
        elif self.severity == self.SEVERITY_CRITICAL:
            return "#F44336"
        return "#9E9E9E"
