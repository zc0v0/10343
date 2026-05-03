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

# 导入自定义模块
from models.pet import Pet, HealthRecord, FeedingRecord, ActivityRecord
from sync.data_sync import DataSynchronizer
from analysis.diet_classifier import DietClassifier
from analysis.anomaly_detector import AnomalyDetector
from alerts.alert_manager import AlertManager
from reports.report_generator import ReportGenerator

# 设置matplotlib中文显示
plt.rcParams['font.sans-serif'] = ['SimHei', 'Microsoft YaHei', 'SimSun', 'KaiTi']
plt.rcParams['axes.unicode_minus'] = False

class PetHealthApp:
    def __init__(self, root):
        self.root = root
        self.root.title("宠物健康档案与智能投喂系统")
        self.root.geometry("1200x800")
        self.root.configure(bg='#f0f0f0')
        
        # 初始化数据库
        self.init_database()
        
        # 初始化组件
        self.data_synchronizer = DataSynchronizer(self.db_path)
        self.diet_classifier = DietClassifier()
        self.anomaly_detector = AnomalyDetector()
        self.alert_manager = AlertManager()
        self.report_generator = ReportGenerator()
        
        # 当前选中的宠物
        self.current_pet = None
        
        # 创建GUI
        self.create_menu()
        self.create_main_layout()
        
        # 启动后台同步线程
        self.start_background_sync()
    
    def init_database(self):
        self.db_path = os.path.join('data', 'pet_health.db')
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 创建宠物表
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
        
        # 创建健康记录表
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
        
        # 创建喂食记录表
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
        
        # 创建活动记录表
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
        
        # 创建告警表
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
    
    def create_menu(self):
        menubar = tk.Menu(self.root)
        self.root.config(menu=menubar)
        
        # 文件菜单
        file_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="文件", menu=file_menu)
        file_menu.add_command(label="导出健康报表", command=self.export_health_report)
        file_menu.add_separator()
        file_menu.add_command(label="退出", command=self.root.quit)
        
        # 工具菜单
        tools_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="工具", menu=tools_menu)
        tools_menu.add_command(label="同步设备数据", command=self.sync_data_manually)
        tools_menu.add_command(label="添加宠物", command=self.show_add_pet_dialog)
        
        # 帮助菜单
        help_menu = tk.Menu(menubar, tearoff=0)
        menubar.add_cascade(label="帮助", menu=help_menu)
        help_menu.add_command(label="关于", command=self.show_about)
    
    def create_main_layout(self):
        # 主框架
        main_frame = ttk.Frame(self.root)
        main_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 左侧面板 - 宠物列表
        left_frame = ttk.LabelFrame(main_frame, text="我的宠物", padding=10)
        left_frame.pack(side=tk.LEFT, fill=tk.Y, padx=(0, 10))
        
        # 宠物列表
        self.pet_listbox = tk.Listbox(left_frame, width=30, height=20)
        self.pet_listbox.pack(fill=tk.BOTH, expand=True)
        self.pet_listbox.bind('<<ListboxSelect>>', self.on_pet_select)
        
        # 添加宠物按钮
        add_pet_btn = ttk.Button(left_frame, text="添加宠物", command=self.show_add_pet_dialog)
        add_pet_btn.pack(fill=tk.X, pady=(10, 0))
        
        # 右侧面板 - 主要内容
        right_frame = ttk.Frame(main_frame)
        right_frame.pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
        
        # 选项卡
        self.notebook = ttk.Notebook(right_frame)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # 选项卡1: 宠物概况
        self.overview_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.overview_tab, text="宠物概况")
        
        # 选项卡2: 饮食记录
        self.diet_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.diet_tab, text="饮食记录")
        
        # 选项卡3: 活动记录
        self.activity_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.activity_tab, text="活动记录")
        
        # 选项卡4: 告警中心
        self.alerts_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.alerts_tab, text="告警中心")
        
        # 选项卡5: 健康报表
        self.reports_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.reports_tab, text="健康报表")
        
        # 初始化各选项卡
        self.init_overview_tab()
        self.init_diet_tab()
        self.init_activity_tab()
        self.init_alerts_tab()
        self.init_reports_tab()
        
        # 加载宠物列表
        self.load_pet_list()
    
    def init_overview_tab(self):
        # 宠物信息显示
        info_frame = ttk.LabelFrame(self.overview_tab, text="宠物信息", padding=10)
        info_frame.pack(fill=tk.X, padx=10, pady=10)
        
        # 创建信息标签
        self.pet_info_labels = {}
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
            value_label = ttk.Label(info_frame, text="-")
            value_label.grid(row=row, column=col+1, sticky=tk.W, padx=5, pady=5)
            self.pet_info_labels[field] = value_label
        
        # 图表区域
        charts_frame = ttk.Frame(self.overview_tab)
        charts_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 体重趋势图
        self.weight_fig = Figure(figsize=(5, 4), dpi=100)
        self.weight_ax = self.weight_fig.add_subplot(111)
        self.weight_canvas = FigureCanvasTkAgg(self.weight_fig, master=charts_frame)
        self.weight_canvas.get_tk_widget().pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        
        # 活动量图表
        self.activity_fig = Figure(figsize=(5, 4), dpi=100)
        self.activity_ax = self.activity_fig.add_subplot(111)
        self.activity_canvas = FigureCanvasTkAgg(self.activity_fig, master=charts_frame)
        self.activity_canvas.get_tk_widget().pack(side=tk.RIGHT, fill=tk.BOTH, expand=True)
    
    def init_diet_tab(self):
        # 控制按钮区
        control_frame = ttk.Frame(self.diet_tab)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(control_frame, text="添加喂食记录", command=self.add_feeding_record).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="分析饮食模式", command=self.analyze_diet_pattern).pack(side=tk.LEFT, padx=5)
        
        # 饮食记录表格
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
        # 控制按钮区
        control_frame = ttk.Frame(self.activity_tab)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(control_frame, text="同步活动数据", command=self.sync_activity_data).pack(side=tk.LEFT, padx=5)
        
        # 活动记录表格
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
        # 控制按钮区
        control_frame = ttk.Frame(self.alerts_tab)
        control_frame.pack(fill=tk.X, padx=10, pady=10)
        
        ttk.Button(control_frame, text="标记所有已读", command=self.mark_all_alerts_read).pack(side=tk.LEFT, padx=5)
        ttk.Button(control_frame, text="刷新告警", command=self.load_alerts).pack(side=tk.LEFT, padx=5)
        
        # 告警列表
        tree_frame = ttk.Frame(self.alerts_tab)
        tree_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        columns = ("time", "pet_name", "alert_type", "message", "severity", "is_read")
        self.alerts_tree = ttk.Treeview(tree_frame, columns=columns, show="headings")
        self.alerts_tree.heading("time", text="时间")
        self.alerts_tree.heading("pet_name", text="宠物")
        self.alerts_tree.heading("alert_type", text="告警类型")
        self.alerts_tree.heading("message", text="消息")
        self.alerts_tree.heading("severity", text="严重程度")
        self.alerts_tree.heading("is_read", text="已读")
        
        self.alerts_tree.column("time", width=150)
        self.alerts_tree.column("pet_name", width=100)
        self.alerts_tree.column("alert_type", width=120)
        self.alerts_tree.column("message", width=300)
        self.alerts_tree.column("severity", width=80)
        self.alerts_tree.column("is_read", width=60)
        
        scrollbar = ttk.Scrollbar(tree_frame, orient=tk.VERTICAL, command=self.alerts_tree.yview)
        self.alerts_tree.configure(yscrollcommand=scrollbar.set)
        
        self.alerts_tree.pack(side=tk.LEFT, fill=tk.BOTH, expand=True)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        
        # 绑定双击事件
        self.alerts_tree.bind('<Double-1>', self.on_alert_double_click)
    
    def init_reports_tab(self):
        # 控制按钮区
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
        
        # 报表显示区域
        report_frame = ttk.Frame(self.reports_tab)
        report_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # 报表图表
        self.report_fig = Figure(figsize=(10, 6), dpi=100)
        self.report_canvas = FigureCanvasTkAgg(self.report_fig, master=report_frame)
        self.report_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
    
    def load_pet_list(self):
        self.pet_listbox.delete(0, tk.END)
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, name, species FROM pets")
        pets = cursor.fetchall()
        conn.close()
        
        for pet in pets:
            self.pet_listbox.insert(tk.END, f"{pet[1]} ({pet[2]})")
        
        # 如果没有宠物，添加示例宠物
        if not pets:
            self.add_sample_pet()
    
    def add_sample_pet(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        cursor.execute('''
            INSERT INTO pets (name, species, breed, birth_date, gender, weight, collar_id, feeder_id, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        ''', ("豆豆", "狗", "金毛", "2022-03-15", "公", 25.5, "COLLAR001", "FEEDER001", datetime.now().isoformat()))
        
        pet_id = cursor.lastrowid
        
        # 添加示例喂食记录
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
        
        # 添加示例活动记录
        for i in range(7):
            date = (datetime.now() - timedelta(days=6-i)).strftime("%Y-%m-%d")
            cursor.execute('''
                INSERT INTO activity_records (pet_id, activity_type, duration, steps, calories, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (pet_id, "散步", 30, 2500 + i*100, 150, f"{date} 15:00:00"))
        
        conn.commit()
        conn.close()
        
        self.load_pet_list()
    
    def on_pet_select(self, event):
        selection = self.pet_listbox.curselection()
        if selection:
            index = selection[0]
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute("SELECT id, name, species, breed, birth_date, gender, weight, collar_id, feeder_id FROM pets")
            pets = cursor.fetchall()
            conn.close()
            
            if index < len(pets):
                pet = pets[index]
                self.current_pet = {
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
                self.update_pet_info()
                self.load_feeding_records()
                self.load_activity_records()
                self.load_alerts()
                self.update_charts()
    
    def update_pet_info(self):
        if self.current_pet:
            for field, label in self.pet_info_labels.items():
                value = self.current_pet.get(field, "-")
                if value is None:
                    value = "-"
                label.config(text=str(value))
    
    def load_feeding_records(self):
        for item in self.diet_tree.get_children():
            self.diet_tree.delete(item)
        
        if self.current_pet:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT feeding_time, food_type, amount, unit, is_auto_feed
                FROM feeding_records
                WHERE pet_id = ?
                ORDER BY feeding_time DESC
            ''', (self.current_pet["id"],))
            records = cursor.fetchall()
            conn.close()
            
            for record in records:
                is_auto = "是" if record[4] else "否"
                self.diet_tree.insert("", tk.END, values=(record[0], record[1], record[2], record[3], is_auto))
    
    def load_activity_records(self):
        for item in self.activity_tree.get_children():
            self.activity_tree.delete(item)
        
        if self.current_pet:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                SELECT recorded_at, activity_type, duration, steps, calories
                FROM activity_records
                WHERE pet_id = ?
                ORDER BY recorded_at DESC
            ''', (self.current_pet["id"],))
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
            SELECT a.created_at, p.name, a.alert_type, a.message, a.severity, a.is_read
            FROM alerts a
            JOIN pets p ON a.pet_id = p.id
            ORDER BY a.created_at DESC
        ''')
        alerts = cursor.fetchall()
        conn.close()
        
        for alert in alerts:
            is_read = "是" if alert[5] else "否"
            self.alerts_tree.insert("", tk.END, values=(alert[0], alert[1], alert[2], alert[3], alert[4], is_read))
    
    def update_charts(self):
        if not self.current_pet:
            return
        
        # 更新体重趋势图
        self.weight_ax.clear()
        self.weight_ax.set_title("体重趋势")
        self.weight_ax.set_xlabel("日期")
        self.weight_ax.set_ylabel("体重 (kg)")
        
        # 模拟体重数据
        dates = []
        weights = []
        base_weight = self.current_pet["weight"]
        for i in range(7):
            date = (datetime.now() - timedelta(days=6-i)).strftime("%m-%d")
            dates.append(date)
            weights.append(base_weight + np.random.uniform(-0.5, 0.5))
        
        self.weight_ax.plot(dates, weights, marker='o', linestyle='-', color='#2196F3')
        self.weight_ax.grid(True, alpha=0.3)
        self.weight_canvas.draw()
        
        # 更新活动量图表
        self.activity_ax.clear()
        self.activity_ax.set_title("每日活动量")
        self.activity_ax.set_xlabel("日期")
        self.activity_ax.set_ylabel("步数")
        
        # 获取活动数据
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT date(recorded_at) as date, SUM(steps) as total_steps
            FROM activity_records
            WHERE pet_id = ?
            GROUP BY date(recorded_at)
            ORDER BY date(recorded_at)
        ''', (self.current_pet["id"],))
        activity_data = cursor.fetchall()
        conn.close()
        
        if activity_data:
            dates = [row[0][5:] for row in activity_data]
            steps = [row[1] for row in activity_data]
            self.activity_ax.bar(dates, steps, color='#4CAF50', alpha=0.7)
            self.activity_ax.grid(True, alpha=0.3, axis='y')
        
        self.activity_canvas.draw()
    
    def show_add_pet_dialog(self):
        dialog = tk.Toplevel(self.root)
        dialog.title("添加宠物")
        dialog.geometry("400x400")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 表单字段
        fields = [
            ("name", "名称:"),
            ("species", "种类:"),
            ("breed", "品种:"),
            ("birth_date", "出生日期 (YYYY-MM-DD):"),
            ("gender", "性别:"),
            ("weight", "体重 (kg):"),
            ("collar_id", "项圈ID:"),
            ("feeder_id", "喂食器ID:")
        ]
        
        entries = {}
        for i, (field, label) in enumerate(fields):
            frame = ttk.Frame(dialog)
            frame.pack(fill=tk.X, padx=10, pady=5)
            ttk.Label(frame, text=label, width=20).pack(side=tk.LEFT)
            entry = ttk.Entry(frame)
            entry.pack(side=tk.RIGHT, fill=tk.X, expand=True)
            entries[field] = entry
        
        # 按钮
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, padx=10, pady=20)
        
        def save_pet():
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO pets (name, species, breed, birth_date, gender, weight, collar_id, feeder_id, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (
                entries["name"].get(),
                entries["species"].get(),
                entries["breed"].get(),
                entries["birth_date"].get(),
                entries["gender"].get(),
                float(entries["weight"].get()) if entries["weight"].get() else None,
                entries["collar_id"].get(),
                entries["feeder_id"].get(),
                datetime.now().isoformat()
            ))
            conn.commit()
            conn.close()
            self.load_pet_list()
            dialog.destroy()
        
        ttk.Button(btn_frame, text="保存", command=save_pet).pack(side=tk.LEFT, padx=5)
        ttk.Button(btn_frame, text="取消", command=dialog.destroy).pack(side=tk.RIGHT, padx=5)
    
    def add_feeding_record(self):
        if not self.current_pet:
            messagebox.showwarning("提示", "请先选择一个宠物")
            return
        
        dialog = tk.Toplevel(self.root)
        dialog.title("添加喂食记录")
        dialog.geometry("400x300")
        dialog.transient(self.root)
        dialog.grab_set()
        
        # 表单字段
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
        
        # 自动投喂复选框
        auto_frame = ttk.Frame(dialog)
        auto_frame.pack(fill=tk.X, padx=10, pady=5)
        auto_var = tk.BooleanVar()
        ttk.Checkbutton(auto_frame, text="自动投喂", variable=auto_var).pack(side=tk.LEFT)
        
        # 按钮
        btn_frame = ttk.Frame(dialog)
        btn_frame.pack(fill=tk.X, padx=10, pady=20)
        
        def save_feeding():
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            cursor.execute('''
                INSERT INTO feeding_records (pet_id, food_type, amount, unit, feeding_time, is_auto_feed, notes)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', (
                self.current_pet["id"],
                entries["food_type"].get(),
                float(entries["amount"].get()) if entries["amount"].get() else None,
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
    
    def analyze_diet_pattern(self):
        if not self.current_pet:
            messagebox.showwarning("提示", "请先选择一个宠物")
            return
        
        # 获取饮食数据
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            SELECT feeding_time, food_type, amount
            FROM feeding_records
            WHERE pet_id = ?
            ORDER BY feeding_time
        ''', (self.current_pet["id"],))
        records = cursor.fetchall()
        conn.close()
        
        if not records:
            messagebox.showinfo("提示", "没有饮食记录可供分析")
            return
        
        # 分类饮食
        diet_data = []
        for record in records:
            diet_data.append({
                'time': record[0],
                'food_type': record[1],
                'amount': record[2]
            })
        
        classified = self.diet_classifier.classify_diet(diet_data)
        
        # 显示分析结果
        dialog = tk.Toplevel(self.root)
        dialog.title("饮食模式分析")
        dialog.geometry("500x400")
        dialog.transient(self.root)
        
        text = tk.Text(dialog, wrap=tk.WORD, padx=10, pady=10)
        text.pack(fill=tk.BOTH, expand=True)
        
        result_text = f"=== {self.current_pet['name']} 饮食模式分析 ===\n\n"
        result_text += f"记录总数: {len(records)}\n\n"
        
        # 统计各类食物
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
        
        # 检查异常
        anomalies = self.anomaly_detector.detect_diet_anomalies(diet_data)
        if anomalies:
            result_text += "\n\n⚠️ 检测到饮食异常:\n"
            for anomaly in anomalies:
                result_text += f"  - {anomaly['type']}: {anomaly['message']}\n"
        
        text.insert(tk.END, result_text)
        text.config(state=tk.DISABLED)
    
    def sync_data_manually(self):
        if not self.current_pet:
            messagebox.showwarning("提示", "请先选择一个宠物")
            return
        
        def sync_task():
            # 模拟同步项圈数据
            self.data_synchronizer.sync_collar_data(self.current_pet["collar_id"])
            # 模拟同步喂食器数据
            self.data_synchronizer.sync_feeder_data(self.current_pet["feeder_id"])
            
            # 添加模拟数据
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # 添加新的活动记录
            cursor.execute('''
                INSERT INTO activity_records (pet_id, activity_type, duration, steps, calories, recorded_at)
                VALUES (?, ?, ?, ?, ?, ?)
            ''', (
                self.current_pet["id"],
                "日常活动",
                45,
                3200,
                180,
                datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            ))
            
            conn.commit()
            conn.close()
            
            # 检查异常
            self.check_for_anomalies()
            
            # 更新UI
            self.root.after(0, lambda: messagebox.showinfo("同步完成", "设备数据同步成功！"))
            self.root.after(0, self.load_activity_records)
            self.root.after(0, self.update_charts)
        
        thread = threading.Thread(target=sync_task)
        thread.start()
        messagebox.showinfo("同步中", "正在同步设备数据，请稍候...")
    
    def sync_activity_data(self):
        self.sync_data_manually()
    
    def check_for_anomalies(self):
        if not self.current_pet:
            return
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        
        # 获取最近的饮食记录
        cursor.execute('''
            SELECT feeding_time, food_type, amount
            FROM feeding_records
            WHERE pet_id = ?
            ORDER BY feeding_time DESC
            LIMIT 10
        ''', (self.current_pet["id"],))
        diet_records = cursor.fetchall()
        
        # 获取最近的活动记录
        cursor.execute('''
            SELECT recorded_at, steps, duration
            FROM activity_records
            WHERE pet_id = ?
            ORDER BY recorded_at DESC
            LIMIT 10
        ''', (self.current_pet["id"],))
        activity_records = cursor.fetchall()
        
        conn.close()
        
        # 检测饮食异常
        if diet_records:
            diet_data = [{'time': r[0], 'food_type': r[1], 'amount': r[2]} for r in diet_records]
            diet_anomalies = self.anomaly_detector.detect_diet_anomalies(diet_data)
            for anomaly in diet_anomalies:
                self.create_alert(anomaly['type'], anomaly['message'], anomaly.get('severity', 'warning'))
        
        # 检测活动异常
        if activity_records:
            activity_data = [{'time': r[0], 'steps': r[1], 'duration': r[2]} for r in activity_records]
            activity_anomalies = self.anomaly_detector.detect_activity_anomalies(activity_data)
            for anomaly in activity_anomalies:
                self.create_alert(anomaly['type'], anomaly['message'], anomaly.get('severity', 'warning'))
    
    def create_alert(self, alert_type, message, severity='warning'):
        if not self.current_pet:
            return
        
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute('''
            INSERT INTO alerts (pet_id, alert_type, message, severity, created_at, is_read)
            VALUES (?, ?, ?, ?, ?, 0)
        ''', (
            self.current_pet["id"],
            alert_type,
            message,
            severity,
            datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        ))
        conn.commit()
        conn.close()
        
        # 显示告警通知
        self.alert_manager.show_alert_notification(alert_type, message, self.current_pet['name'])
        
        # 刷新告警列表
        self.root.after(0, self.load_alerts)
    
    def mark_all_alerts_read(self):
        conn = sqlite3.connect(self.db_path)
        cursor = conn.cursor()
        cursor.execute("UPDATE alerts SET is_read = 1")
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
                messagebox.showinfo("告警详情", f"时间: {values[0]}\n宠物: {values[1]}\n类型: {values[2]}\n消息: {values[3]}\n严重程度: {values[4]}")
    
    def generate_report(self):
        if not self.current_pet:
            messagebox.showwarning("提示", "请先选择一个宠物")
            return
        
        report_type = self.report_type_var.get()
        
        # 确定时间范围
        end_date = datetime.now()
        if report_type == "日报表":
            start_date = end_date - timedelta(days=1)
        elif report_type == "周报表":
            start_date = end_date - timedelta(weeks=1)
        elif report_type == "月报表":
            start_date = end_date - timedelta(days=30)
        else:
            # 自定义 - 使用最近7天
            start_date = end_date - timedelta(weeks=1)
        
        # 生成报告
        report = self.report_generator.generate_report(
            self.current_pet,
            self.db_path,
            start_date,
            end_date,
            report_type
        )
        
        # 更新报表图表
        self.report_fig.clear()
        
        # 创建子图
        gs = self.report_fig.add_gridspec(2, 2)
        
        # 饮食统计
        ax1 = self.report_fig.add_subplot(gs[0, 0])
        if report['diet_summary']:
            food_types = list(report['diet_summary'].keys())
            amounts = [v['total'] for v in report['diet_summary'].values()]
            ax1.pie(amounts, labels=food_types, autopct='%1.1f%%', startangle=90)
            ax1.set_title("饮食构成")
        
        # 活动趋势
        ax2 = self.report_fig.add_subplot(gs[0, 1])
        if report['activity_trend']:
            dates = [d['date'] for d in report['activity_trend']]
            steps = [d['steps'] for d in report['activity_trend']]
            ax2.plot(dates, steps, marker='o', linestyle='-', color='#2196F3')
            ax2.set_title("活动趋势")
            ax2.set_xlabel("日期")
            ax2.set_ylabel("步数")
            ax2.tick_params(axis='x', rotation=45)
        
        # 体重趋势
        ax3 = self.report_fig.add_subplot(gs[1, 0])
        if report['weight_trend']:
            dates = [d['date'] for d in report['weight_trend']]
            weights = [d['weight'] for d in report['weight_trend']]
            ax3.plot(dates, weights, marker='s', linestyle='-', color='#E91E63')
            ax3.set_title("体重趋势")
            ax3.set_xlabel("日期")
            ax3.set_ylabel("体重 (kg)")
            ax3.tick_params(axis='x', rotation=45)
        
        # 告警统计
        ax4 = self.report_fig.add_subplot(gs[1, 1])
        if report['alert_stats']:
            alert_types = list(report['alert_stats'].keys())
            counts = list(report['alert_stats'].values())
            colors = ['#F44336' if t == 'critical' else '#FF9800' if t == 'warning' else '#2196F3' for t in alert_types]
            ax4.bar(alert_types, counts, color=colors, alpha=0.7)
            ax4.set_title("告警统计")
            ax4.set_ylabel("数量")
        
        self.report_fig.tight_layout()
        self.report_canvas.draw()
        
        messagebox.showinfo("报表生成", f"{report_type}已生成，请查看下方图表")
    
    def export_report_pdf(self):
        if not self.current_pet:
            messagebox.showwarning("提示", "请先选择一个宠物")
            return
        
        try:
            from matplotlib.backends.backend_pdf import PdfPages
            
            filename = f"{self.current_pet['name']}_健康报表_{datetime.now().strftime('%Y%m%d')}.pdf"
            filepath = os.path.join('reports', filename)
            
            with PdfPages(filepath) as pdf:
                # 保存当前图表
                self.report_fig.savefig(pdf, format='pdf', bbox_inches='tight')
                
                # 添加元数据
                d = pdf.infodict()
                d['Title'] = f"{self.current_pet['name']} 健康报表"
                d['Author'] = '宠物健康档案系统'
                d['Subject'] = '宠物健康分析报表'
            
            messagebox.showinfo("导出成功", f"报表已导出到: {filepath}")
        except ImportError:
            messagebox.showwarning("提示", "请安装 matplotlib 以支持PDF导出")
    
    def export_report_excel(self):
        if not self.current_pet:
            messagebox.showwarning("提示", "请先选择一个宠物")
            return
        
        try:
            filename = f"{self.current_pet['name']}_健康报表_{datetime.now().strftime('%Y%m%d')}.xlsx"
            filepath = os.path.join('reports', filename)
            
            # 创建Excel写入器
            with pd.ExcelWriter(filepath, engine='openpyxl') as writer:
                # 宠物信息
                pet_data = {
                    '项目': ['名称', '种类', '品种', '出生日期', '性别', '当前体重(kg)', '项圈ID', '喂食器ID'],
                    '值': [
                        self.current_pet.get('name', '-'),
                        self.current_pet.get('species', '-'),
                        self.current_pet.get('breed', '-'),
                        self.current_pet.get('birth_date', '-'),
                        self.current_pet.get('gender', '-'),
                        self.current_pet.get('weight', '-'),
                        self.current_pet.get('collar_id', '-'),
                        self.current_pet.get('feeder_id', '-')
                    ]
                }
                pd.DataFrame(pet_data).to_excel(writer, sheet_name='宠物信息', index=False)
                
                # 喂食记录
                conn = sqlite3.connect(self.db_path)
                feeding_df = pd.read_sql_query('''
                    SELECT feeding_time as '时间', food_type as '食物类型', amount as '数量', unit as '单位', 
                           CASE WHEN is_auto_feed = 1 THEN '是' ELSE '否' END as '自动投喂'
                    FROM feeding_records
                    WHERE pet_id = ?
                    ORDER BY feeding_time DESC
                ''', conn, params=(self.current_pet["id"],))
                conn.close()
                feeding_df.to_excel(writer, sheet_name='喂食记录', index=False)
                
                # 活动记录
                conn = sqlite3.connect(self.db_path)
                activity_df = pd.read_sql_query('''
                    SELECT recorded_at as '时间', activity_type as '活动类型', duration as '时长(分钟)', 
                           steps as '步数', calories as '消耗卡路里'
                    FROM activity_records
                    WHERE pet_id = ?
                    ORDER BY recorded_at DESC
                ''', conn, params=(self.current_pet["id"],))
                conn.close()
                activity_df.to_excel(writer, sheet_name='活动记录', index=False)
                
                # 告警记录
                conn = sqlite3.connect(self.db_path)
                alerts_df = pd.read_sql_query('''
                    SELECT a.created_at as '时间', a.alert_type as '告警类型', a.message as '消息', 
                           a.severity as '严重程度', CASE WHEN a.is_read = 1 THEN '是' ELSE '否' END as '已读'
                    FROM alerts a
                    WHERE a.pet_id = ?
                    ORDER BY a.created_at DESC
                ''', conn, params=(self.current_pet["id"],))
                conn.close()
                alerts_df.to_excel(writer, sheet_name='告警记录', index=False)
            
            messagebox.showinfo("导出成功", f"报表已导出到: {filepath}")
        except ImportError:
            messagebox.showwarning("提示", "请安装 pandas 和 openpyxl 以支持Excel导出")
    
    def export_health_report(self):
        self.generate_report()
        self.export_report_excel()
    
    def start_background_sync(self):
        def background_sync():
            import time
            while True:
                # 每5分钟同步一次
                time.sleep(300)  # 300秒 = 5分钟
                if self.current_pet:
                    try:
                        self.data_synchronizer.sync_collar_data(self.current_pet.get("collar_id"))
                        self.data_synchronizer.sync_feeder_data(self.current_pet.get("feeder_id"))
                        self.check_for_anomalies()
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
