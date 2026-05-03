import threading
import platform
import subprocess
import os
import sys
from datetime import datetime
from typing import Dict, List, Optional, Callable
from collections import deque
import tkinter as tk
from tkinter import messagebox

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

class AlertManager:
    SEVERITY_COLORS = {
        'low': '#2196F3',
        'warning': '#FF9800',
        'critical': '#F44336'
    }
    
    SEVERITY_LABELS = {
        'low': '低',
        'warning': '警告',
        'critical': '严重'
    }
    
    def __init__(self, max_history: int = 100):
        self.alert_history = deque(maxlen=max_history)
        self.unread_alerts = deque(maxlen=max_history)
        self.callbacks = []
        self.system_notification_enabled = True
    
    def register_callback(self, callback: Callable):
        self.callbacks.append(callback)
    
    def unregister_callback(self, callback: Callable):
        if callback in self.callbacks:
            self.callbacks.remove(callback)
    
    def create_alert(self, pet_name: str, alert_type: str, message: str, 
                     severity: str = 'warning') -> Dict:
        alert = {
            'pet_name': pet_name,
            'alert_type': alert_type,
            'message': message,
            'severity': severity,
            'created_at': datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            'is_read': False,
            'id': len(self.alert_history)
        }
        
        self.alert_history.append(alert)
        self.unread_alerts.append(alert)
        
        for callback in self.callbacks:
            try:
                callback(alert)
            except Exception as e:
                print(f"告警回调执行错误: {e}")
        
        return alert
    
    def show_alert_notification(self, alert_type: str, message: str, pet_name: str = ''):
        title = f"【{alert_type}】"
        full_message = f"宠物: {pet_name}\n{message}" if pet_name else message
        
        if self.system_notification_enabled:
            self._show_system_notification(title, full_message)
        
        self._show_tkinter_notification(title, full_message)
    
    def _show_system_notification(self, title: str, message: str):
        system = platform.system()
        
        try:
            if system == 'Windows':
                self._show_windows_notification(title, message)
            elif system == 'Darwin':
                self._show_mac_notification(title, message)
            elif system == 'Linux':
                self._show_linux_notification(title, message)
        except Exception as e:
            print(f"系统通知显示失败: {e}")
    
    def _show_windows_notification(self, title: str, message: str):
        try:
            import winsound
            import ctypes
            
            ctypes.windll.user32.MessageBoxW(0, message, title, 0x40 | 0x1)
            
            try:
                winsound.MessageBeep(winsound.MB_ICONEXCLAMATION)
            except:
                pass
        except ImportError:
            pass
    
    def _show_mac_notification(self, title: str, message: str):
        try:
            script = f'''
            display notification "{message}" with title "{title}" sound name "default"
            '''
            subprocess.run(['osascript', '-e', script], check=False)
        except:
            pass
    
    def _show_linux_notification(self, title: str, message: str):
        try:
            subprocess.run([
                'notify-send',
                '-i', 'dialog-warning',
                title,
                message
            ], check=False)
        except:
            pass
    
    def _show_tkinter_notification(self, title: str, message: str):
        try:
            notification = tk.Toplevel()
            notification.title(title)
            notification.geometry("400x200")
            notification.configure(bg='#FFF3E0')
            notification.attributes('-topmost', True)
            
            screen_width = notification.winfo_screenwidth()
            screen_height = notification.winfo_screenheight()
            x = screen_width - 450
            y = screen_height - 250
            notification.geometry(f"400x200+{x}+{y}")
            
            title_label = tk.Label(
                notification,
                text=title,
                font=('Arial', 14, 'bold'),
                bg='#FFF3E0',
                fg='#E65100'
            )
            title_label.pack(pady=10)
            
            message_label = tk.Label(
                notification,
                text=message,
                font=('Arial', 11),
                bg='#FFF3E0',
                wraplength=350,
                justify='left'
            )
            message_label.pack(pady=10, padx=20)
            
            def close_notification():
                notification.destroy()
            
            close_btn = tk.Button(
                notification,
                text="关闭",
                command=close_notification,
                bg='#FF9800',
                fg='white',
                font=('Arial', 10, 'bold')
            )
            close_btn.pack(pady=10)
            
            notification.after(10000, close_notification)
            
        except Exception as e:
            print(f"Tkinter通知显示失败: {e}")
    
    def mark_as_read(self, alert_id: int) -> bool:
        for alert in self.alert_history:
            if alert.get('id') == alert_id:
                alert['is_read'] = True
                return True
        
        for alert in self.unread_alerts:
            if alert.get('id') == alert_id:
                alert['is_read'] = True
                return True
        
        return False
    
    def mark_all_as_read(self):
        for alert in self.alert_history:
            alert['is_read'] = True
        
        for alert in self.unread_alerts:
            alert['is_read'] = True
        
        self.unread_alerts.clear()
    
    def get_unread_count(self) -> int:
        return sum(1 for alert in self.unread_alerts if not alert.get('is_read', True))
    
    def get_recent_alerts(self, count: int = 10) -> List[Dict]:
        recent = list(self.alert_history)[-count:]
        recent.reverse()
        return recent
    
    def get_alerts_by_severity(self, severity: str) -> List[Dict]:
        return [alert for alert in self.alert_history if alert.get('severity') == severity]
    
    def get_alerts_by_type(self, alert_type: str) -> List[Dict]:
        return [alert for alert in self.alert_history if alert.get('alert_type') == alert_type]
    
    def get_alert_statistics(self) -> Dict:
        if not self.alert_history:
            return {
                'total': 0,
                'unread': 0,
                'by_severity': {'low': 0, 'warning': 0, 'critical': 0},
                'by_type': {}
            }
        
        stats = {
            'total': len(self.alert_history),
            'unread': self.get_unread_count(),
            'by_severity': {'low': 0, 'warning': 0, 'critical': 0},
            'by_type': {}
        }
        
        for alert in self.alert_history:
            severity = alert.get('severity', 'warning')
            if severity in stats['by_severity']:
                stats['by_severity'][severity] += 1
            
            alert_type = alert.get('alert_type', '未知')
            if alert_type not in stats['by_type']:
                stats['by_type'][alert_type] = 0
            stats['by_type'][alert_type] += 1
        
        return stats
    
    def clear_history(self):
        self.alert_history.clear()
        self.unread_alerts.clear()
    
    def export_alerts(self, filepath: str) -> bool:
        try:
            import json
            with open(filepath, 'w', encoding='utf-8') as f:
                json.dump({
                    'export_time': datetime.now().isoformat(),
                    'alerts': list(self.alert_history)
                }, f, ensure_ascii=False, indent=2)
            return True
        except Exception as e:
            print(f"导出告警历史失败: {e}")
            return False
    
    def import_alerts(self, filepath: str) -> bool:
        try:
            import json
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                alerts = data.get('alerts', [])
                for alert in alerts:
                    self.alert_history.append(alert)
                    if not alert.get('is_read', False):
                        self.unread_alerts.append(alert)
            return True
        except Exception as e:
            print(f"导入告警历史失败: {e}")
            return False
