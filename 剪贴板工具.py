import tkinter as tk
from tkinter import ttk
import pyperclip
import sqlite3
import time
import threading
import keyboard
from pystray import Icon, MenuItem, Menu
from PIL import Image
import os
from datetime import datetime

# ===================== 配置区（自己随便改） =====================
MAX_HISTORY = 150  # 最大保存条数，超过自动删最旧非固定记录
HOTKEY_SHOW = "win+shift+v"  # 呼出窗口快捷键
DB_NAME = "clipboard_history.db"  # 本地数据库文件
WINDOW_WIDTH = 600
WINDOW_HEIGHT = 400
# ==============================================================

# 全局变量
current_clip_content = ""
root = None
tree = None
icon = None
tray_thread = None

# 数据库初始化
def init_db():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute('''
    CREATE TABLE IF NOT EXISTS clipboard (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        content TEXT NOT NULL,
        copy_time TIMESTAMP NOT NULL,
        is_fixed INTEGER DEFAULT 0
    )
    ''')
    conn.commit()
    conn.close()

# 新增一条剪贴记录
def add_clip_record(content: str):
    if not content.strip():
        return
    global current_clip_content
    if content == current_clip_content:
        return  # 重复复制同内容不重复入库
    current_clip_content = content

    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    cur.execute("INSERT INTO clipboard (content, copy_time) VALUES (?, ?)", (content, now))

    # 超出上限，删除最早的非固定记录
    cur.execute("SELECT COUNT(*) FROM clipboard")
    total = cur.fetchone()[0]
    if total > MAX_HISTORY:
        need_del = total - MAX_HISTORY
        cur.execute('''
            DELETE FROM clipboard WHERE id IN (
                SELECT id FROM clipboard WHERE is_fixed=0 ORDER BY id ASC LIMIT ?
            )
        ''', (need_del,))
    conn.commit()
    conn.close()
    refresh_treeview()

# 监听剪贴板循环
def clipboard_listener():
    global current_clip_content
    current_clip_content = pyperclip.paste()
    while True:
        try:
            new_content = pyperclip.paste()
            if new_content != current_clip_content:
                add_clip_record(new_content)
                current_clip_content = new_content
        except Exception as e:
            pass
        time.sleep(0.3)

# 刷新列表数据
def refresh_treeview():
    if not tree:
        return
    # 清空列表
    for item in tree.get_children():
        tree.delete(item)
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    # 固定的放最上面，新的往下排
    cur.execute("SELECT id, content, copy_time, is_fixed FROM clipboard ORDER BY is_fixed DESC, id DESC")
    rows = cur.fetchall()
    conn.close()
    for row in rows:
        cid, content, ctime, fixed = row
        show_text = content[:60] + "..." if len(content) > 60 else content
        tag = "fixed" if fixed else "normal"
        tree.insert("", "end", iid=str(cid), values=(ctime, show_text, "✅固定" if fixed else ""), tags=(tag,))
    tree.tag_configure("fixed", background="#fff2cc")

# 点击条目粘贴
def on_item_click(event):
    selected = tree.selection()
    if not selected:
        return
    cid = selected[0]
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT content FROM clipboard WHERE id=?", (cid,))
    res = cur.fetchone()
    conn.close()
    if res:
        pyperclip.copy(res[0])
        root.withdraw()  # 粘贴后自动隐藏窗口

# 右键菜单：固定/取消固定、删除
def right_click_menu(event):
    selected = tree.selection()
    if not selected:
        return
    cid = selected[0]
    menu = tk.Menu(root, tearoff=0)
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("SELECT is_fixed FROM clipboard WHERE id=?", (cid,))
    fixed = cur.fetchone()[0]
    conn.close()

    def toggle_fix():
        new_fix = 0 if fixed else 1
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("UPDATE clipboard SET is_fixed=? WHERE id=?", (new_fix, cid))
        conn.commit()
        conn.close()
        refresh_treeview()

    def delete_item():
        conn = sqlite3.connect(DB_NAME)
        cur = conn.cursor()
        cur.execute("DELETE FROM clipboard WHERE id=?", (cid,))
        conn.commit()
        conn.close()
        refresh_treeview()

    menu.add_command(label="固定/取消固定", command=toggle_fix)
    menu.add_command(label="删除本条", command=delete_item)
    menu.post(event.x_root, event.y_root)

# 呼出主窗口
def show_window():
    root.deiconify()
    root.lift()
    root.focus_force()
    refresh_treeview()

# 隐藏窗口
def hide_window():
    root.withdraw()

# 托盘图标逻辑
def setup_tray():
    def quit_app(icon_item):
        icon.stop()
        os._exit(0)

    menu = Menu(
        MenuItem("打开剪贴板", lambda: root.after(0, show_window)),
        MenuItem("退出程序", quit_app)
    )
    # 生成空白托盘图标
    img = Image.new("RGB", (64, 64), color=(30, 136, 229))
    global icon
    icon = Icon("ClipboardManager", img, "自制剪贴板", menu)
    icon.run()

# 构建GUI界面
def create_gui():
    global root, tree
    root = tk.Tk()
    root.title("自制安全剪贴板管理器")
    root.geometry(f"{WINDOW_WIDTH}x{WINDOW_HEIGHT}")
    root.withdraw()  # 默认启动隐藏

    # 关闭按钮改为隐藏，不退出程序
    def close_event():
        hide_window()
    root.protocol("WM_DELETE_WINDOW", close_event)

    # 顶部工具栏
    toolbar = ttk.Frame(root)
    toolbar.pack(fill="x", padx=5, pady=5)
    ttk.Button(toolbar, text="刷新", command=refresh_treeview).pack(side="left", padx=2)
    ttk.Button(toolbar, text="清空所有非固定记录", command=lambda: clear_unfixed()).pack(side="left", padx=2)

    # 表格
    cols = ("time", "content", "fixed")
    tree = ttk.Treeview(root, columns=cols, show="headings")
    tree.heading("time", text="复制时间")
    tree.heading("content", text="剪贴内容预览")
    tree.heading("fixed", text="状态")
    tree.column("time", width=140)
    tree.column("content", width=380)
    tree.column("fixed", width=60)
    tree.pack(fill="both", expand=True, padx=5, pady=5)

    # 绑定事件
    tree.bind("<Button-1>", on_item_click)
    tree.bind("<Button-3>", right_click_menu)

    refresh_treeview()
    root.mainloop()

# 清空所有非固定记录
def clear_unfixed():
    conn = sqlite3.connect(DB_NAME)
    cur = conn.cursor()
    cur.execute("DELETE FROM clipboard WHERE is_fixed=0")
    conn.commit()
    conn.close()
    refresh_treeview()

# 全局快捷键注册
def register_hotkey():
    keyboard.add_hotkey(HOTKEY_SHOW, lambda: root.after(0, show_window))

if __name__ == "__main__":
    # 初始化数据库
    init_db()
    # 启动剪贴监听后台线程
    listen_thread = threading.Thread(target=clipboard_listener, daemon=True)
    listen_thread.start()
    # 托盘线程
    tray_thread = threading.Thread(target=setup_tray, daemon=True)
    tray_thread.start()
    # 创建GUI + 快捷键
    create_gui()
    register_hotkey()