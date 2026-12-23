import csv
import queue
import threading
import time
import tkinter as tk
from datetime import datetime
from tkinter import messagebox, ttk

import matplotlib.pyplot as plt
import serial
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

PORT = "COM3"
BAUD = 115200
WARNING_TH = 1.5
CRITICAL_TH = 3.0
MAX_POINTS = 100


class VibrationGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Poultry Fan Vibration Monitor")
        self.root.geometry("860x560")

        self.data_queue = queue.Queue()
        self.running = False
        self.ser = None
        self.last_alert_status = "NORMAL"
        self.last_alert_time = 0.0

        self.times = []
        self.rms_values = []
        self.log_rows = []

        self._build_ui()
        self.root.after(100, self._poll_queue)

    def _build_ui(self):
        top = ttk.Frame(self.root, padding=10)
        top.pack(fill=tk.X)

        self.btn_connect = ttk.Button(top, text="Connect COM3", command=self.toggle_connection)
        self.btn_connect.pack(side=tk.LEFT, padx=(0, 8))

        self.btn_save = ttk.Button(top, text="Save CSV", command=self.save_csv)
        self.btn_save.pack(side=tk.LEFT, padx=(0, 16))

        self.lbl_rms = ttk.Label(top, text="RMS: --", font=("Segoe UI", 13, "bold"))
        self.lbl_rms.pack(side=tk.LEFT, padx=(0, 16))

        self.lbl_status = tk.Label(
            top, text="DISCONNECTED", font=("Segoe UI", 12, "bold"), bg="#e5e7eb", fg="#111827", padx=10, pady=3
        )
        self.lbl_status.pack(side=tk.LEFT)

        fig, self.ax = plt.subplots(figsize=(8, 4.2))
        self.ax.set_title("Real-time Vibration RMS")
        self.ax.set_ylabel("RMS (m/s²)")
        self.ax.set_xlabel("Samples")
        self.ax.axhline(WARNING_TH, color="orange", linestyle="--", label="WARNING (1.5)")
        self.ax.axhline(CRITICAL_TH, color="red", linestyle="--", label="CRITICAL (3.0)")
        self.ax.legend(loc="upper right")
        (self.line,) = self.ax.plot([], [], color="#2563eb", linewidth=2)

        canvas = FigureCanvasTkAgg(fig, master=self.root)
        canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=(0, 10))
        self.canvas = canvas

    def toggle_connection(self):
        if not self.running:
            try:
                self.ser = serial.Serial(PORT, BAUD, timeout=1)
                self.running = True
                self.btn_connect.config(text="Disconnect")
                self.lbl_status.config(text="NORMAL", bg="#dcfce7", fg="#166534")
                threading.Thread(target=self._serial_reader, daemon=True).start()
            except Exception as exc:
                messagebox.showerror("Serial Error", f"เปิด {PORT} ไม่ได้:\n{exc}")
        else:
            self.running = False
            if self.ser and self.ser.is_open:
                self.ser.close()
            self.btn_connect.config(text="Connect COM3")
            self.lbl_status.config(text="DISCONNECTED", bg="#e5e7eb", fg="#111827")

    def _serial_reader(self):
        while self.running and self.ser and self.ser.is_open:
            try:
                raw = self.ser.readline().decode("utf-8", errors="ignore").strip()
                if raw.startswith("RMS:") and ",STATUS:" in raw:
                    parts = raw.split(",")
                    rms_val = float(parts[0].replace("RMS:", ""))
                    status = parts[1].replace("STATUS:", "").strip()
                    self.data_queue.put((datetime.now().strftime("%H:%M:%S"), rms_val, status))
            except Exception:
                break

    def _poll_queue(self):
        updated = False
        while not self.data_queue.empty():
            ts, rms_val, status = self.data_queue.get_nowait()
            self.times.append(ts)
            self.rms_values.append(rms_val)
            self.log_rows.append([ts, rms_val, status])
            if len(self.times) > MAX_POINTS:
                self.times.pop(0)
                self.rms_values.pop(0)

            self.lbl_rms.config(text=f"RMS: {rms_val:.3f}")
            self._apply_status_style(status, rms_val)
            updated = True

        if updated:
            x = list(range(len(self.rms_values)))
            self.line.set_data(x, self.rms_values)
            self.ax.set_xlim(0, max(MAX_POINTS - 1, len(x)))
            top_y = max([CRITICAL_TH + 1.0] + self.rms_values)
            self.ax.set_ylim(0, top_y)
            self.canvas.draw_idle()

        self.root.after(100, self._poll_queue)

    def _apply_status_style(self, status: str, rms_val: float):
        styles = {
            "NORMAL": ("#dcfce7", "#166534"),
            "WARNING": ("#fef3c7", "#92400e"),
            "CRITICAL": ("#fee2e2", "#991b1b"),
        }
        bg, fg = styles.get(status, ("#e5e7eb", "#111827"))
        self.lbl_status.config(text=status, bg=bg, fg=fg)

        now = time.time()
        if status in ("WARNING", "CRITICAL") and (
            status != self.last_alert_status or now - self.last_alert_time > 10
        ):
            self.last_alert_status = status
            self.last_alert_time = now
            self.root.bell()
            messagebox.showwarning(f"Vibration {status}", f"ตรวจพบการสั่นสะเทือนระดับ {status}\nRMS: {rms_val:.3f}")
        elif status == "NORMAL":
            self.last_alert_status = "NORMAL"

    def save_csv(self):
        if not self.log_rows:
            messagebox.showinfo("Export CSV", "ยังไม่มีข้อมูลให้บันทึก")
            return
        filename = f"vibration_log_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        with open(filename, "w", newline="", encoding="utf-8") as f:
            writer = csv.writer(f)
            writer.writerow(["timestamp", "rms", "status"])
            writer.writerows(self.log_rows)
        messagebox.showinfo("Export CSV", f"บันทึกไฟล์ {filename} แล้ว")


if __name__ == "__main__":
    root = tk.Tk()
    app = VibrationGUI(root)
    root.mainloop()