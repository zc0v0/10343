import tkinter as tk
from tkinter import ttk, messagebox
import threading
from datetime import datetime, timedelta
import sqlite3
import json
import os
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
from matplotlib import font_manager as fm
import matplotlib.pyplot as plt
import pandas as pd
import numpy as np

from models.pet import Pet, HealthRecord, FeedingRecord, ActivityRecord
from sync.data_sync import DataSynchronizer
from analysis.diet_classifier import DietClassifier
from analysis.anomaly_detector import AnomalyDetector
from alerts.alert_manager import AlertManager
from reports.report_generator import ReportGenerator

plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun', 'KaiTi']
plt.rcParams['axes.unicode_minus'] = False

class PetCard(ttk.Frame):
    def __init__(self, parent, pet_data, on_click, **kwargs):
        super().__init__(parent, **kwargs)
        self.pet_data = pet_data
        self.on_click = on_click
        
        self.configure(relief=tk.RAISED, borderwidth=2)
        
        self.create_widgets()
        self._bind_click_events()
    
    def _bind_click_to_all(self, widget):
        widget.bind("<Button-1>", self.on_click_event)
        widget.bind("<Enter>", self.on_enter)
        widget.bind("<Leave>", self.on_leave)
        for child in widget.winfo_children():
            self._bind_click_to_all(child)
    
    def _bind_click_events(self):
        self.bind("<Enter>", self.on_enter)
        self.bind("<Leave>", self.on_leave)
        self.bind("<Button-1>", self.on_click_event)
        
        for widget in self.winfo_children():
            self._bind_click_to_all(widget)
    
    def create_widgets(self):
        name = self.pet_data.get('name', '未知')
        species = self.pet_data.get('species', '')
        breed = self.pet_data.get('breed', '')
        
        name_frame = ttk.Frame(self)
        name_frame.pack(fill=tk.X, padx=10, pady=5)
        
        name_label = tk.Label(name_frame, text=name, font=('Arial', 14, 'bold'))
        name_label.pack(side=tk.LEFT)
        
        species_label = tk.Label(name_frame, text=f"({species})", font=('Arial', 10))
        species_label.pack(side=tk.LEFT, padx=(5, 0))
        
        if breed:
            breed_label = tk.Label(self, text=f"品种: {breed}", font=('Arial', 9))
            breed_label.pack(fill=tk.X, padx=10)
        
        weight = self.pet_data.get('weight', '-')
        weight_label = tk.Label(self, text=f"体重: {weight} kg", font=('Arial', 9))
        weight_label.pack(fill=tk.X, padx=10)
        
        status_frame = ttk.Frame(self)
        status_frame.pack(fill=tk.X, padx=10, pady=5)
        
        status_color = self.get_status_color()
        status_dot = tk.Label(status_frame, text="●", fg=status_color, font=('Arial', 12))
        status_dot.pack(side=tk.LEFT)
        
        status_text = self.get_status_text()
        status_label = tk.Label(status_frame, text=status_text, font=('Arial', 9))
        status_label.pack(side=tk.LEFT, padx=(5, 0))
    
    def get_status_color(self):
        return "#4CAF50"
    
    def get_status_text(self):
        return "状态良好"
    
    def on_enter(self, event):
        self.configure(relief=tk.SUNKEN)
    
    def on_leave(self, event):
        self.configure(relief=tk.RAISED)
    
    def on_click_event(self, event):
        if self.on_click:
            self.on_click(self.pet_data)

class PetDetailPage(ttk.Frame):
    def __init__(self, parent, pet_data, db_path, data_synchronizer, 
                 diet_classifier, anomaly_detector, alert_manager, report_generator,
                 on_back, **kwargs):
        super().__init__(parent, **kwargs)
        self.pet_data = pet_data
        self.db_path = db_path
        self.data_synchronizer = data_synchronizer
        self.diet_classifier = diet_classifier
        self.anomaly_detector = anomaly_detector
        self.alert_manager = alert_manager
        self.report_generator = report_generator
        self.on_back = on_back
        
        self.create_widgets()
        self.load_data()
    
    def create_widgets(self):
        header_frame = ttk.Frame(self)
        header_frame.pack(fill=tk.X, padx=10, pady=10)
        
        back_btn = ttk.Button(header_frame, text="← 返回", command=self.on_back)
        back_btn.pack(side=tk.LEFT)
        
        name = self.pet_data.get('name', '未知')
        title_label = tk.Label(header_frame, text=f"{name} - 详情", font=('Arial', 18, 'bold'))
        title_label.pack(side=tk.LEFT, padx=20)
        
        quick_actions_frame = ttk.LabelFrame(header_frame, text="快速操作")
        quick_actions_frame.pack(side=tk.RIGHT, padx=10)
        
        ttk.Button(quick_actions_frame, text="同步数据", command=self.sync_data).pack(side=tk.LEFT, padx=5)
        ttk.Button(quick_actions_frame, text="添加喂食", command=self.add_feeding).pack(side=tk.LEFT, padx=5)
        ttk.Button(quick_actions_frame, text="生成报表", command=self.generate_report).pack(side=tk.LEFT, padx=5)
        
        info_frame = ttk.LabelFrame(self, text="宠物信息", padding=10)
        info_frame.pack(fill=tk.X, padx=10, pady=5)
        
        info_fields = [
            ("name", "名称:"),
            ("species", "种类:"),
            ("breed", "品种:"),
            ("birth_date", "出生日期:"),
            ("gender", "性别:"),
            ("weight", "体重(kg):"),
            ("collar_id", "项圈ID:"),
            ("feeder_id", "喂食器ID:")
        ]
        
        for i, (field, label) in enumerate(info_fields):
            row = i // 2
            col = (i % 2) * 2
            ttk.Label(info_frame, text=label).grid(row=row, column=col, sticky=tk.W, padx=5, pady=5)
            value = self.pet_data.get(field, '-')
            if value is None:
                value = '-'
            ttk.Label(info_frame, text=str(value)).grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=5)
        
        self.notebook = ttk.Notebook(self)
        self.notebook.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.overview_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.overview_tab, text="📊 概况")
        
        self.diet_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.diet_tab, text="🍖 饮食记录")
        
        self.activity_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.activity_tab, text="🏃 活动记录")
        
        self.alerts_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.alerts_tab, text="⚠️ 告警中心")
        
        self.reports_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.reports_tab, text="📋 健康报表")
        
        self.init_overview_tab()
        self.init_diet_tab()
        self.init_activity_tab()
        self.init_alerts_tab()
        self.init_reports_tab()
    
    def init_overview_tab(self):
        charts_frame = ttk.Frame(self.overview_tab)
        charts_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.weight_fig = Figure(figsize=(5, 4), dpi=100)
        self.weight_ax = self.weight_fig.add_subplot(111)
        self.weight_canvas = FigureCanvasTkAgg(self.weight_fig, master=charts_frame)
        self.weight_canvas.get_tk_widget().pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=5)
        
        self.activity_fig = Figure(figsize=(5, 4), dpi=100)
        self.activity_ax = self.activity_fig.add_subplot(111)
        self.activity_canvas = FigureCanvasTkAgg(self.activity_fig, master=charts_frame)
        self.activity_canvas.get_tk_widget().pack(side=tk.RIGHT, fill=tk.BOTH, expand=True, padx=5)
    
    def init_diet_tab(self):
        control_frame = ttk.Frame(self.diet_tab)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(control_frame, text="添加喂食记录", command=self.add_feeding).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="分析饮食模式", command=self.analyze_diet).pack(side=tk.LEFT, padx=5)
        
        tree_frame = ttk.Frame(self.diet_tab)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        columns = ("time", "food_type", "amount", "unit", "is_auto")
        self.diet_tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        self.diet_tree.heading("time", text="时间")
        self.diet_tree.heading("food_type", text="食物类型")
        self.diet_tree.heading("amount", text="数量")
        self.diet_tree.heading("unit", text="单位")
        self.diet_tree.heading("is_auto", text="自动投喂")
        
        self.diet_tree.column("time", width=150)
        self.diet_tree.column("food_type", width=150)
        self.diet_tree.column("amount", width=100)
        self.diet_tree.column("unit", width=80)
        self.diet_tree.column("is_auto", width=100)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.diet_tree.yview)
        self.diet_tree.configure(yscrollcommand=scrollbar.set)
        
        self.diet_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    def init_activity_tab(self):
        control_frame = ttk.Frame(self.activity_tab)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(control_frame, text="同步活动数据", command=self.sync_data).pack(side=tk.LEFT, padx=5)
        
        tree_frame = ttk.Frame(self.activity_tab)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        columns = ("time", "activity_type", "duration", "steps", "calories")
        self.activity_tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        self.activity_tree.heading("time", text="时间")
        self.activity_tree.heading("activity_type", text="活动类型")
        self.activity_tree.heading("duration", text="时长(分钟)")
        self.activity_tree.heading("steps", text="步数")
        self.activity_tree.heading("calories", text="消耗卡路里")
        
        self.activity_tree.column("time", width=150)
        self.activity_tree.column("activity_type", width=150)
        self.activity_tree.column("duration", width=100)
        self.activity_tree.column("steps", width=100)
        self.activity_tree.column("calories", width=120)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.activity_tree.yview)
        self.activity_tree.configure(yscrollcommand=scrollbar.set)
        
        self.activity_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
    
    def init_alerts_tab(self):
        control_frame = ttk.Frame(self.alerts_tab)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(control_frame, text="标记所有已读", command=self.mark_all_alerts_read).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="刷新告警", command=self.load_alerts).pack(side=tk.LEFT, padx=5)
        
        tree_frame = ttk.Frame(self.alerts_tab)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        columns = ("time", "alert_type", "message", "severity", "is_read")
        self.alerts_tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        self.alerts_tree.heading("time", text="时间")
        self.alerts_tree.heading("alert_type", text="告警类型")
        self.alerts_tree.heading("message", text="消息")
        self.alerts_tree.heading("severity", text="严重程度")
        self.alerts_tree.heading("is_read", text="已读")
        
        self.alerts_tree.column("time", width=150)
        self.alerts_tree.column("alert_type", width=120)
        self.alerts_tree.column("message", width=300)
        self.alerts_tree.column("severity", width=80)
        self.alerts_tree.column("is_read", width=60)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.alerts_tree.yview)
        self.alerts_tree.configure(yscrollcommand=scrollbar.set)
        
        self.alerts_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        self.alerts_tree.bind('<Double-1>', self.on_alert_double_click)
    
    def init_reports_tab(self):
        control_frame = ttk.Frame(self.reports_tab)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Label(control_frame, text="报表类型:").pack(side=tk.LEFT, padx=5)
        self.report_type_var = tk.StringVar(value="周报表")
        report_types = ["日报表", "周报表", "月报表", "自定义"]
        self.report_type_combo = ttk.Combobox(control_frame, textvariable=self.report_type_var, values=report_types, state="readonly", width=15)
        self.report_type_combo.pack(side=tk.LEFT, padx=5)
        
        ttk.Button(control_frame, text="生成报表", command=self.generate_report).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="导出PDF", command=self.export_report_pdf).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="导出Excel", command=self.export_report_excel).pack(side=tk.LEFT, padx=5)
        
        report_frame = ttk.Frame(self.reports_tab)
        report_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.report_fig = Figure(figsize=(10, 6), dpi=100)
        self.report_canvas = FigureCanvasTkAgg(self.report_fig, master=report_frame)
        self.report_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
    
    def load_data(self):
        self.load_feeding_records()
        self.load_activity_records()
        self.load_alerts()
        self.update_charts()
    
    def load_feeding_records(self):
        for item in self.diet_tree.get_children():
            self.diet_tree.delete(item)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT feeding_time, food_type, amount, unit, is_auto_feed
            FROM feeding_records
            WHERE pet_id = ?
            ORDER BY feeding_time DESC
        ''', (self.pet_data["id"],))
        records = cursor.fetchall()
        conn.close()
        
        for record in records:
            is_auto = "是" if record[4] else "否"
            self.diet_tree.insert("", tk.END, values=(record[0], record[1], record[2], record[3], is_auto))
    
    def load_activity_records(self):
        for item in self.activity_tree.get_children():
            self.activity_tree.delete(item)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT recorded_at, activity_type, duration, steps, calories
            FROM activity_records
            WHERE pet_id = ?
            ORDER BY recorded_at DESC
        ''', (self.pet_data["id"],))
        records = cursor.fetchall()
        conn.close()
        
        for record in records:
            self.activity_tree.insert("", tk.END, values=record)
    
    def load_alerts(self):
        for item in self.alerts_tree.get_children():
            self.alerts_tree.delete(item)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT created_at, alert_type, message, severity, is_read
            FROM alerts
            WHERE pet_id = ?
            ORDER BY created_at DESC
        ''', (self.pet_data["id"],))
        alerts = cursor.fetchall()
        conn.close()
        
        for alert in alerts:
            is_read = "是" if alert[4] else "否"
            self.alerts_tree.insert("", tk.END, values=(alert[0], alert[1], alert[2], alert[3], is_read))
    
    def update_charts(self):
        self.weight_ax.clear()
        self.weight_ax.set_title("体重趋势")
        self.weight_ax.set_xlabel("日期")
        self.weight_ax.set_ylabel("体重 (kg)")
        
        dates = []
        weights = []
        base_weight = self.pet_data.get("weight", 0)
        for i in range(7):
            date = (datetime.now() - timedelta(days=6-i)).strftime("%m-%d")
            dates.append(date)
            weights.append(base_weight + np.random.uniform(-0.5, 0.5))
        
        self.weight_ax.plot(dates, weights, marker='o', linestyle='-', color='#2196F3')
        self.weight_ax.grid(True, alpha=0.3)
        self.weight_canvas.draw()
        
        self.activity_ax.clear()
        self.activity_ax.set_title("每日活动量")
        self.activity_ax.set_xlabel("日期")
        self.activity_ax.set_ylabel("步数")
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT date(recorded_at) as date, SUM(steps) as total_steps
            FROM activity_records
            WHERE pet_id = ?
            GROUP BY date(recorded_at)
            ORDER BY date(recorded_at)
        ''', (self.pet_data["id"],))
        activity_data = cursor.fetchall()
        conn.close()
        
        if activity_data:
            dates = [row[0][5:] for row in activity_data]
            steps = [row[1] for row in activity_data]
            self.activity_ax.bar(dates, steps, color='#4CAF50', alpha=0.7)
            self.activity_ax.grid(True, alpha=0.3, axis='y')
        
        self.activity_canvas.draw()
    
    def sync_data(self):
        def sync_task():
            self.data_synchronizer.sync_collar_data(self.pet_data.get("collar_id"))
            self.data_synchronizer.sync_feeder_data(self.pet_data.get("feeder_id"))
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO activity_records (pet_id, activity_type, duration, steps, calories, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                self.pet_data["id"],
                "日常活动",
                45,
                3200,
                180,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
            conn.commit()
            conn.close()
            
            self.check_for_anomalies()
            
            self.after(0, lambda: messagebox.showinfo("同步完成", "设备数据同步成功！"))
            self.after(0, self.load_activity_records)
            self.after(0, self.update_charts)
        
        thread = threading.Thread(target=sync_task)
        thread.start()
        messagebox.showinfo("同步中", "正在同步设备数据，请稍候...")
    
    def add_feeding(self):
        dialog = tk.Toplevel(self)
        dialog.title("添加喂食记录")
        dialog.geometry("400x300")
        dialog.transient(self)
        dialog.grab_set()
        
        fields = [
            ("food_type", "食物类型:"),
            ("amount", "数量:"),
            ("unit", "单位:"),
            ("notes", "备注:")
        ]
        
        entries = {}
        for i, (field, label) in enumerate(fields):
            frame = ttk.Frame(dialog)
            frame.pack(fill=tk.X, padx=10, pady=5)
            ttk.Label(frame, text=label, width=15).pack(side=tk.LEFT)
            entry = ttk.Entry(frame)
            entry.pack(side=tk.RIGHT, fill=tk.X, expand=True)
            entries[field] = entry
        
        auto_frame = ttk.Frame(dialog)
        auto_frame.pack(fill=tk.X, padx=10, pady=5)
        auto_var = tk.BooleanVar()
        ttk.Checkbutton(auto_frame, text="自动投喂", variable=auto_var).pack(side=tk.LEFT)
        
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, padx=10, pady=20)
        
        def save_feeding():
            food_type = entries["food_type"].get().strip()
            amount_str = entries["amount"].get().strip()
            
            if not food_type:
                messagebox.showwarning("验证失败", "请输入食物类型")
                return
            
            if not amount_str:
                messagebox.showwarning("验证失败", "请输入数量")
                return
            
            try:
                amount = float(amount_str)
                if amount <= 0:
                    messagebox.showwarning("验证失败", "数量必须大于0")
                    return
            except ValueError:
                messagebox.showwarning("验证失败", "数量必须是有效的数字")
                return
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO feeding_records (pet_id, food_type, amount, unit, feeding_time, is_auto_feed, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                self.pet_data["id"],
                food_type,
                amount,
                entries["unit"].get() or "g",
                datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
                1 if auto_var.get() else 0,
                entries["notes"].get()
            ))
            conn.commit()
            conn.close()
            self.load_feeding_records()
            dialog.destroy()
        
        ttk.Button(btn_frame, text="保存", command=save_feeding).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)
    
    def analyze_diet(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT feeding_time, food_type, amount
            FROM feeding_records
            WHERE pet_id = ?
            ORDER BY feeding_time
        ''', (self.pet_data["id"],))
        records = cursor.fetchall()
        conn.close()
        
        if not records:
            messagebox.showinfo("提示", "没有饮食记录可供分析")
            return
        
        diet_data = []
        for record in records:
            diet_data.append({
                'time': record[0],
                'food_type': record[1],
                'amount': record[2]
            })
        
        classified = self.diet_classifier.classify_diet(diet_data)
        
        dialog = tk.Toplevel(self)
        dialog.title("饮食模式分析")
        dialog.geometry("500x400")
        dialog.transient(self)
        
        text = tk.Text(dialog, wrap=tk.WORD, padx=10, pady=10)
        text.pack(fill=tk.BOTH, expand=True)
        
        result_text = f"=== {self.pet_data['name']} 饮食模式分析 ===\n\n"
        result_text += f"记录总数: {len(records)}\n\n"
        
        food_stats = {}
        for record in records:
            food = record[1]
            amount = record[2]
            if food not in food_stats:
                food_stats[food] = {'count': 0, 'total': 0}
            food_stats[food]['count'] += 1
            food_stats[food]['total'] += amount if amount else 0
        
        result_text += "食物类型统计:\n"
        for food, stats in food_stats.items():
            result_text += f"  {food}: {stats['count']}次, 总计 {stats['total']}g\n"
        
        anomalies = self.anomaly_detector.detect_diet_anomalies(diet_data)
        if anomalies:
            result_text += "\n\n⚠️ 检测到饮食异常:\n"
            for anomaly in anomalies:
                result_text += f"  - {anomaly['type']}: {anomaly['message']}\n"
        
        text.insert(tk.END, result_text)
        text.config(state=tk.DISABLED)
    
    def check_for_anomalies(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            SELECT feeding_time, food_type, amount
            FROM feeding_records
            WHERE pet_id = ?
            ORDER BY feeding_time DESC
            LIMIT 10
        ''', (self.pet_data["id"],))
        diet_records = cursor.fetchall()
        
        cursor.execute('''
            SELECT recorded_at, steps, duration
            FROM activity_records
            WHERE pet_id = ?
            ORDER BY recorded_at DESC
            LIMIT 10
        ''', (self.pet_data["id"],))
        activity_records = cursor.fetchall()
        
        conn.close()
        
        if diet_records:
            diet_data = [{'time': r[0], 'food_type': r[1], 'amount': r[2]} for r in diet_records]
            diet_anomalies = self.anomaly_detector.detect_diet_anomalies(diet_data)
            for anomaly in diet_anomalies:
                self.create_alert(anomaly['type'], anomaly['message'], anomaly.get('severity', 'warning'))
        
        if activity_records:
            activity_data = [{'time': r[0], 'steps': r[1], 'duration': r[2]} for r in activity_records]
            activity_anomalies = self.anomaly_detector.detect_activity_anomalies(activity_data)
            for anomaly in activity_anomalies:
                self.create_alert(anomaly['type'], anomaly['message'], anomaly.get('severity', 'warning'))
    
    def create_alert(self, alert_type, message, severity='warning'):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO alerts (pet_id, alert_type, message, severity, created_at, is_read)
            VALUES (?, ?, ?, ?, ?, 0)
        ''', (
            self.pet_data["id"],
            alert_type,
            message,
            severity,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
        conn.close()
        
        self.alert_manager.show_alert_notification(alert_type, message, self.pet_data['name'])
        self.after(0, self.load_alerts)
    
    def mark_all_alerts_read(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("UPDATE alerts SET is_read = 1 WHERE pet_id = ?", (self.pet_data["id"],))
        conn.commit()
        conn.close()
        self.load_alerts()
        messagebox.showinfo("提示", "所有告警已标记为已读")
    
    def on_alert_double_click(self, event):
        selection = self.alerts_tree.selection()
        if selection:
            item = selection[0]
            values = self.alerts_tree.item(item, 'values')
            if values:
                messagebox.showinfo("告警详情", f"时间: {values[0]}\n类型: {values[1]}\n消息: {values[2]}\n严重程度: {values[3]}")
    
    def generate_report(self):
        report_type = self.report_type_var.get()
        
        end_date = datetime.now()
        if report_type == "日报表":
            start_date = end_date - timedelta(days=1)
        elif report_type == "周报表":
            start_date = end_date - timedelta(weeks=1)
        elif report_type == "月报表":
            start_date = end_date - timedelta(days=30)
        else:
            start_date = end_date - timedelta(weeks=1)
        
        report = self.report_generator.generate_report(
            self.pet_data,
            self.db_path,
            start_date,
            end_date,
            report_type
        )
        
        self.report_fig.clear()
        gs = self.report_fig.add_gridspec(2, 2)
        
        ax1 = self.report_fig.add_subplot(gs[0, 0])
        diet_summary = report.get('diet_summary', {})
        by_category = diet_summary.get('by_category', {})
        if by_category:
            categories = list(by_category.keys())
            amounts = [v.get('total', 0) for v in by_category.values()]
            if sum(amounts) > 0:
                ax1.pie(amounts, labels=categories, autopct='%1.1f%%', startangle=90)
                ax1.set_title("饮食构成")
        
        ax2 = self.report_fig.add_subplot(gs[0, 1])
        activity_trend = report.get('activity_trend', [])
        if activity_trend:
            dates = [d.get('date', '') for d in activity_trend]
            steps = [d.get('steps', 0) for d in activity_trend]
            ax2.plot(range(len(dates)), steps, marker='o', linestyle='-', color='#2196F3')
            ax2.set_title("活动趋势")
            ax2.set_xlabel("日期")
            ax2.set_ylabel("步数")
            ax2.set_xticks(range(len(dates)))
            ax2.set_xticklabels([d[-5:] for d in dates], rotation=45)
            ax2.grid(True, alpha=0.3)
        
        ax3 = self.report_fig.add_subplot(gs[1, 0])
        weight_trend = report.get('weight_trend', [])
        if weight_trend:
            dates = [d.get('date', '') for d in weight_trend]
            weights = [d.get('weight', 0) for d in weight_trend]
            ax3.plot(range(len(dates)), weights, marker='s', linestyle='-', color='#E91E63')
            ax3.set_title("体重趋势")
            ax3.set_xlabel("日期")
            ax3.set_ylabel("体重 (kg)")
            ax3.set_xticks(range(len(dates)))
            ax3.set_xticklabels([d[-5:] for d in dates], rotation=45)
            ax3.grid(True, alpha=0.3)
        
        ax4 = self.report_fig.add_subplot(gs[1, 1])
        alert_stats = report.get('alert_stats', {})
        by_severity = alert_stats.get('by_severity', {})
        if by_severity:
            severities = list(by_severity.keys())
            counts = list(by_severity.values())
            colors = ['#F44336' if s == 'critical' else '#FF9800' if s == 'warning' else '#2196F3' for s in severities]
            ax4.bar(severities, counts, color=colors, alpha=0.7)
            ax4.set_title("告警统计")
            ax4.set_ylabel("数量")
        
        self.report_fig.tight_layout()
        self.report_canvas.draw()
        
        messagebox.showinfo("报表生成", f"{report_type}已生成，请查看下方图表")
    
    def export_report_pdf(self):
        try:
            from matplotlib.backends.backend_pdf import PdfPages
            
            filename = f"{self.pet_data['name']}_健康报表_{datetime.now().strftime('%Y%m%d')}.pdf"
            filepath = os.path.join('reports', filename)
            
            with PdfPages(filepath) as pdf:
                self.report_fig.savefig(pdf, format='pdf', bbox_inches='tight')
                
                d = pdf.infodict()
                d['Title'] = f"{self.pet_data['name']} 健康报表"
                d['Author'] = '宠物健康档案系统'
                d['Subject'] = '宠物健康分析报表'
            
            messagebox.showinfo("导出成功", f"报表已导出到: {filepath}")
        except ImportError:
            messagebox.showwarning("提示", "请安装 matplotlib 以支持PDF导出")
    
    def export_report_excel(self):
        try:
            filename = f"{self.pet_data['name']}_健康报表_{datetime.now().strftime('%Y%m%d')}.xlsx"
            filepath = os.path.join('reports', filename)
            
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                pet_data = {
                    '项目': ['名称', '种类', '品种', '出生日期', '性别', '当前体重(kg)', '项圈ID', '喂食器ID'],
                    '值': [
                        self.pet_data.get('name', '-'),
                        self.pet_data.get('species', '-'),
                        self.pet_data.get('breed', '-'),
                        self.pet_data.get('birth_date', '-'),
                        self.pet_data.get('gender', '-'),
                        self.pet_data.get('weight', '-'),
                        self.pet_data.get('collar_id', '-'),
                        self.pet_data.get('feeder_id', '-')
                    ]
                }
                pd.DataFrame(pet_data).to_excel(writer, sheet_name='宠物信息', index=False)
                
                conn = sqlite3.connect(self.db_path)
                feeding_df = pd.read_sql_query('''
                    SELECT feeding_time as '时间', food_type as '食物类型', amount as '数量', unit as '单位', 
                           CASE WHEN is_auto_feed = 1 THEN '是' ELSE '否' END as '自动投喂'
                    FROM feeding_records
                    WHERE pet_id = ?
                    ORDER BY feeding_time DESC
                ''', conn, params=(self.pet_data["id"],))
                conn.close()
                feeding_df.to_excel(writer, sheet_name='喂食记录', index=False)
                
                conn = sqlite3.connect(self.db_path)
                activity_df = pd.read_sql_query('''
                    SELECT recorded_at as '时间', activity_type as '活动类型', duration as '时长(分钟)', 
                           steps as '步数', calories as '消耗卡路里'
                    FROM activity_records
                    WHERE pet_id = ?
                    ORDER BY recorded_at DESC
                ''', conn, params=(self.pet_data["id"],))
                conn.close()
                activity_df.to_excel(writer, sheet_name='活动记录', index=False)
                
                conn = sqlite3.connect(self.db_path)
                alerts_df = pd.read_sql_query('''
                    SELECT created_at as '时间', alert_type as '告警类型', message as '消息', 
                           severity as '严重程度', CASE WHEN is_read = 1 THEN '是' ELSE '否' END as '已读'
                    FROM alerts
                    WHERE pet_id = ?
                    ORDER BY created_at DESC
                ''', conn, params=(self.pet_data["id"],))
                conn.close()
                alerts_df.to_excel(writer, sheet_name='告警记录', index=False)
            
            messagebox.showinfo("导出成功", f"报表已导出到: {filepath}")
        except ImportError:
            messagebox.showwarning("提示", "请安装 pandas 和 openpyxl 以支持Excel导出")

class MainPage(ttk.Frame):
    def __init__(self, parent, db_path, data_synchronizer, diet_classifier, 
                 anomaly_detector, alert_manager, report_generator, on_pet_select=None, **kwargs):
        super().__init__(parent, **kwargs)
        self.db_path = db_path
        self.data_synchronizer = data_synchronizer
        self.diet_classifier = diet_classifier
        self.anomaly_detector = anomaly_detector
        self.alert_manager = alert_manager
        self.report_generator = report_generator
        self.on_pet_select = on_pet_select
        
        self.create_widgets()
        self.load_pets()
    
    def create_widgets(self):
        header_frame = ttk.Frame(self)
        header_frame.pack(fill=tk.X, padx=10, pady=10)
        
        title_label = tk.Label(header_frame, text="🐾 宠物健康档案与智能投喂系统", font=('Arial', 20, 'bold'))
        title_label.pack(side=tk.LEFT)
        
        quick_actions_frame = ttk.LabelFrame(header_frame, text="快速操作")
        quick_actions_frame.pack(side=tk.RIGHT, padx=10)
        
        ttk.Button(quick_actions_frame, text="➕ 添加宠物", command=self.show_add_pet_dialog).pack(side=tk.LEFT, padx=5)
        ttk.Button(quick_actions_frame, text="🔄 同步所有数据", command=self.sync_all_data).pack(side=tk.LEFT, padx=5)
        ttk.Button(quick_actions_frame, text="ℹ️ 关于", command=self.show_about).pack(side=tk.LEFT, padx=5)
        
        stats_frame = ttk.Frame(self)
        stats_frame.pack(fill=tk.X, padx=10, pady=5)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM pets")
        pet_count = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM alerts WHERE is_read = 0")
        unread_alerts = cursor.fetchone()[0]
        conn.close()
        
        pet_stats = ttk.LabelFrame(stats_frame, text="我的宠物")
        pet_stats.pack(side=tk.LEFT, fill=tk.X, expand=True, padx=5)
        tk.Label(pet_stats, text=f"共 {pet_count} 只宠物", font=('Arial', 12)).pack(pady=10)
        
        alert_stats = ttk.LabelFrame(stats_frame, text="未读告警")
        alert_stats.pack(side=tk.RIGHT, fill=tk.X, expand=True, padx=5)
        alert_color = "#F44336" if unread_alerts > 0 else "#4CAF50"
        tk.Label(alert_stats, text=f"{unread_alerts} 条", font=('Arial', 12), fg=alert_color).pack(pady=10)
        
        pets_container = ttk.LabelFrame(self, text="我的宠物", padding=10)
        pets_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        self.canvas = tk.Canvas(pets_container)
        scrollbar = ttk.Scrollbar(pets_container, orient="vertical", command=self.canvas.yview)
        self.scrollable_frame = ttk.Frame(self.canvas)
        
        self.scrollable_frame.bind(
            "<Configure>",
            lambda e: self.canvas.configure(scrollregion=self.canvas.bbox("all"))
        )
        
        self.canvas.create_window((0, 0), window=self.scrollable_frame, anchor="nw")
        self.canvas.configure(yscrollcommand=scrollbar.set)
        
        self.canvas.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        self.pet_cards = []
    
    def load_pets(self):
        for widget in self.scrollable_frame.winfo_children():
            widget.destroy()
        
        self.pet_cards = []
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, species, breed, birth_date, gender, weight, collar_id, feeder_id FROM pets")
        pets = cursor.fetchall()
        conn.close()
        
        if not pets:
            empty_label = tk.Label(self.scrollable_frame, text="还没有添加宠物，点击上方\"添加宠物\"按钮开始", 
                                   font=('Arial', 14), fg='#999')
            empty_label.pack(pady=50)
            return
        
        for i, pet in enumerate(pets):
            pet_data = {
                "id": pet[0],
                "name": pet[1],
                "species": pet[2],
                "breed": pet[3],
                "birth_date": pet[4],
                "gender": pet[5],
                "weight": pet[6],
                "collar_id": pet[7],
                "feeder_id": pet[8]
            }
            
            row = i // 3
            col = i % 3
            
            card_frame = ttk.Frame(self.scrollable_frame, padding=10)
            card_frame.grid(row=row, column=col, padx=10, pady=10, sticky="nsew")
            
            pet_card = PetCard(card_frame, pet_data, self.on_pet_click)
            pet_card.pack(fill=tk.BOTH, expand=True)
            
            self.pet_cards.append(pet_card)
        
        for i in range(3):
            self.scrollable_frame.grid_columnconfigure(i, weight=1)
    
    def on_pet_click(self, pet_data):
        if self.on_pet_select:
            self.on_pet_select(pet_data)
    
    def show_add_pet_dialog(self):
        dialog = tk.Toplevel(self)
        dialog.title("添加宠物")
        dialog.geometry("450x450")
        dialog.transient(self)
        dialog.grab_set()
        
        tk.Label(dialog, text="添加新宠物", font=('Arial', 14, 'bold')).pack(pady=10)
        
        fields = [
            ("name", "名称:", True, "请输入宠物名称"),
            ("species", "种类:", True, "请输入种类（如：狗、猫）"),
            ("breed", "品种:", False, ""),
            ("birth_date", "出生日期 (YYYY-MM-DD):", False, ""),
            ("gender", "性别:", False, ""),
            ("weight", "体重 (kg):", False, ""),
            ("collar_id", "项圈ID:", False, ""),
            ("feeder_id", "喂食器ID:", False, "")
        ]
        
        entries = {}
        for field, label, required, placeholder in fields:
            frame = ttk.Frame(dialog)
            frame.pack(fill=tk.X, padx=20, pady=5)
            
            label_text = label + (" *" if required else "")
            ttk.Label(frame, text=label_text, width=20).pack(side=tk.LEFT)
            
            entry = ttk.Entry(frame)
            entry.pack(side=tk.RIGHT, fill=tk.X, expand=True)
            entries[field] = entry
            
            if required:
                entry.config(foreground='#333')
        
        hint_label = tk.Label(dialog, text="* 为必填项", font=('Arial', 9), fg='#F44336')
        hint_label.pack(pady=5)
        
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, padx=20, pady=20)
        
        def save_pet():
            validation_errors = []
            
            name = entries["name"].get().strip()
            if not name:
                validation_errors.append("请输入宠物名称")
            
            species = entries["species"].get().strip()
            if not species:
                validation_errors.append("请输入宠物种类")
            
            weight = None
            weight_str = entries["weight"].get().strip()
            if weight_str:
                try:
                    weight = float(weight_str)
                    if weight <= 0:
                        validation_errors.append("体重必须大于0")
                except ValueError:
                    validation_errors.append("体重必须是有效的数字")
            
            birth_date = entries["birth_date"].get().strip()
            if birth_date:
                try:
                    datetime.strptime(birth_date, "%Y-%m-%d")
                except ValueError:
                    validation_errors.append("出生日期格式错误，请使用 YYYY-MM-DD 格式")
            
            if validation_errors:
                error_message = "\n".join(validation_errors)
                messagebox.showwarning("验证失败", error_message)
                return
            
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO pets (name, species, breed, birth_date, gender, weight, collar_id, feeder_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                name,
                species,
                entries["breed"].get().strip(),
                birth_date if birth_date else None,
                entries["gender"].get().strip(),
                weight,
                entries["collar_id"].get().strip(),
                entries["feeder_id"].get().strip(),
                datetime.now().isoformat()
            ))
            conn.commit()
            conn.close()
            
            messagebox.showinfo("成功", f"宠物 \"{name}\" 添加成功！")
            self.load_pets()
            dialog.destroy()
        
        ttk.Button(btn_frame, text="保存", command=save_pet).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)
    
    def sync_all_data(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, collar_id, feeder_id FROM pets")
        pets = cursor.fetchall()
        conn.close()
        
        if not pets:
            messagebox.showinfo("提示", "没有宠物需要同步")
            return
        
        def sync_task():
            for pet in pets:
                pet_id, name, collar_id, feeder_id = pet
                
                if collar_id:
                    self.data_synchronizer.sync_collar_data(collar_id)
                if feeder_id:
                    self.data_synchronizer.sync_feeder_data(feeder_id)
                
                conn = sqlite3.connect(self.db_path)
                cursor = conn.cursor()
                cursor.execute('''
                    INSERT INTO activity_records (pet_id, activity_type, duration, steps, calories, recorded_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                ''', (
                    pet_id,
                    "日常活动",
                    30 + random.randint(0, 30),
                    2000 + random.randint(0, 2000),
                    100 + random.randint(0, 100),
                    datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                ))
                conn.commit()
                conn.close()
            
            self.after(0, lambda: messagebox.showinfo("同步完成", "所有宠物数据同步成功！"))
            self.after(0, self.load_pets)
        
        import random
        thread = threading.Thread(target=sync_task)
        thread.start()
        messagebox.showinfo("同步中", "正在同步所有宠物数据，请稍候...")
    
    def show_about(self):
        messagebox.showinfo("关于", "宠物健康档案与智能投喂系统 v1.0\n\n功能包括：\n- 宠物健康档案管理\n- 项圈与喂食器数据同步\n- 饮食分类与分析\n- 异常检测与告警\n- 健康报表导出")

class PetHealthApp:
    def __init__(self, root):
        self.root = root
        self.root.title("宠物健康档案与智能投喂系统")
        self.root.geometry("1200x800")
        self.root.configure(bg='#f0f0f0')
        
        self.init_database()
        
        self.data_synchronizer = DataSynchronizer(self.db_path)
        self.diet_classifier = DietClassifier()
        self.anomaly_detector = AnomalyDetector()
        self.alert_manager = AlertManager()
        self.report_generator = ReportGenerator()
        
        self.current_pet = None
        self.main_page = None
        self.detail_page = None
        
        self.create_menu()
        self.show_main_page()
        
        self.start_background_sync()
    
    def init_database(self):
        self.db_path = os.path.join('data', 'pet_health.db')
        os.makedirs('data', exist_ok=True)
        os.makedirs('reports', exist_ok=True)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS pets (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                species TEXT,
                breed TEXT,
                birth_date TEXT,
                gender TEXT,
                weight REAL,
                collar_id TEXT,
                feeder_id TEXT,
                created_at TEXT
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS health_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER,
                record_type TEXT,
                value TEXT,
                unit TEXT,
                recorded_at TEXT,
                notes TEXT,
                FOREIGN KEY (pet_id) REFERENCES pets (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS feeding_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER,
                food_type TEXT,
                amount REAL,
                unit TEXT,
                feeding_time TEXT,
                is_auto_feed INTEGER,
                notes TEXT,
                FOREIGN KEY (pet_id) REFERENCES pets (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS activity_records (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER,
                activity_type TEXT,
                duration REAL,
                steps INTEGER,
                calories REAL,
                recorded_at TEXT,
                FOREIGN KEY (pet_id) REFERENCES pets (id)
            )
        ''')
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS alerts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                pet_id INTEGER,
                alert_type TEXT,
                message TEXT,
                severity TEXT,
                created_at TEXT,
                is_read INTEGER,
                FOREIGN KEY (pet_id) REFERENCES pets (id)
            )
        ''')
        
        conn.commit()
        conn.close()
        
        self.check_and_add_sample_data()
    
    def check_and_add_sample_data(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM pets")
        count = cursor.fetchone()[0]
        conn.close()
        
        if count == 0:
            self.add_sample_pet()
    
    def add_sample_pet(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO pets (name, species, breed, birth_date, gender, weight, collar_id, feeder_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', ("豆豆", "狗", "金毛", "2022-03-15", "公", 25.5, "COLLAR001", "FEEDER001", datetime.now().isoformat()))
        
        pet_id = cursor.lastrowid
        
        for i in range(7):
            date = (datetime.now() - timedelta(days=6-i)).strftime("%Y-%m-%d")
            cursor.execute('''
                INSERT INTO feeding_records (pet_id, food_type, amount, unit, feeding_time, is_auto_feed, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (pet_id, "狗粮", 150, "g", f"{date} 08:00:00", 1, "早餐"))
            cursor.execute('''
                INSERT INTO feeding_records (pet_id, food_type, amount, unit, feeding_time, is_auto_feed, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (pet_id, "狗粮", 200, "g", f"{date} 18:00:00", 1, "晚餐"))
        
        for i in range(7):
            date = (datetime.now() - timedelta(days=6-i)).strftime("%Y-%m-%d")
            cursor.execute('''
                INSERT INTO activity_records (pet_id, activity_type, duration, steps, calories, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (pet_id, "散步", 30, 2500 + i*100, 150, f"{date} 15:00:00"))
        
        conn.commit()
        conn.close()
    
    def create_menu(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="返回主界面", command=self.show_main_page)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self.show_about)
    
    def show_main_page(self):
        if self.detail_page:
            self.detail_page.pack_forget()
        
        self.main_page = MainPage(
            self.root,
            self.db_path,
            self.data_synchronizer,
            self.diet_classifier,
            self.anomaly_detector,
            self.alert_manager,
            self.report_generator,
            on_pet_select=self.show_pet_detail
        )
        self.main_page.pack(fill=tk.BOTH, expand=True)
        
        self.current_pet = None
    
    def show_pet_detail(self, pet_data):
        if self.main_page:
            self.main_page.pack_forget()
        
        self.current_pet = pet_data
        
        self.detail_page = PetDetailPage(
            self.root,
            pet_data,
            self.db_path,
            self.data_synchronizer,
            self.diet_classifier,
            self.anomaly_detector,
            self.alert_manager,
            self.report_generator,
            self.show_main_page
        )
        self.detail_page.pack(fill=tk.BOTH, expand=True)
    
    def start_background_sync(self):
        def background_sync():
            import time
            while True:
                time.sleep(300)
                if self.current_pet:
                    try:
                        self.data_synchronizer.sync_collar_data(self.current_pet.get("collar_id"))
                        self.data_synchronizer.sync_feeder_data(self.current_pet.get("feeder_id"))
                    except Exception as e:
                        print(f"后台同步错误: {e}")
        
        thread = threading.Thread(target=background_sync, daemon=True)
        thread.start()
    
    def show_about(self):
        messagebox.showinfo("关于", "宠物健康档案与智能投喂系统 v1.0\n\n功能包括：\n- 宠物健康档案管理\n- 项圈与喂食器数据同步\n- 饮食分类与分析\n- 异常检测与告警\n- 健康报表导出")

def main():
    root = tk.Tk()
    app = PetHealthApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
