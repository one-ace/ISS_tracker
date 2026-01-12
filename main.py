
import requests
import smtplib
import threading
import time
from datetime import datetime
from email.message import EmailMessage
import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox



def iss_is_overhead(lat, lng, deg_range=5):
    try:
        r = requests.get("http://api.open-notify.org/iss-now.json", timeout=10)
        r.raise_for_status()
        data = r.json()
        iss_lon = float(data["iss_position"]["longitude"])
        iss_lat = float(data["iss_position"]["latitude"])
        return (lat - deg_range) <= iss_lat <= (lat + deg_range) and (lng - deg_range) <= iss_lon <= (lng + deg_range)
    except Exception as e:
        raise RuntimeError(f"ISS API error: {e}")

def is_night_time(lat, lng):

    try:
        params = {"lat": lat, "lng": lng, "formatted": 0}
        r = requests.get("https://api.sunrise-sunset.org/json", params=params, timeout=10)
        r.raise_for_status()
        data = r.json()
        sunrise_utc = datetime.fromisoformat(data["results"]["sunrise"])
        sunset_utc = datetime.fromisoformat(data["results"]["sunset"])
        sunrise_local = sunrise_utc.astimezone()
        sunset_local = sunset_utc.astimezone()
        now_local = datetime.now().astimezone()
        return now_local >= sunset_local or now_local <= sunrise_local
    except Exception as e:
        raise RuntimeError(f"Sunrise-sunset API error: {e}")

def send_email(smtp_server, smtp_port, email_from, password, email_to, subject, body):
    try:
        msg = EmailMessage()
        msg["From"] = email_from
        msg["To"] = email_to
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(smtp_server, smtp_port, timeout=20) as conn:
            conn.ehlo()
            conn.starttls()
            conn.login(email_from, password)
            conn.send_message(msg)
    except Exception as e:
        raise RuntimeError(f"SMTP error: {e}")

class ISSNotifierApp(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("ISS Notifier")
        self.resizable(False, False)
        self._stop_event = threading.Event()
        self._thread = None

        self._create_widgets()
        self._layout_widgets()

    def _create_widgets(self):
        self.frame_inputs = ttk.Frame(self)

        self.lbl_email = ttk.Label(self.frame_inputs, text="Your Email:")
        self.var_email = tk.StringVar()
        self.ent_email = ttk.Entry(self.frame_inputs, textvariable=self.var_email, width=30)

        self.lbl_password = ttk.Label(self.frame_inputs, text="App Password:")
        self.var_password = tk.StringVar()
        self.ent_password = ttk.Entry(self.frame_inputs, textvariable=self.var_password, width=30, show="*")

        self.lbl_lat = ttk.Label(self.frame_inputs, text="Latitude:")
        self.var_lat = tk.StringVar(value="27.1751")
        self.ent_lat = ttk.Entry(self.frame_inputs, textvariable=self.var_lat, width=12)

        self.lbl_lng = ttk.Label(self.frame_inputs, text="Longitude:")
        self.var_lng = tk.StringVar(value="78.0421")  # example default
        self.ent_lng = ttk.Entry(self.frame_inputs, textvariable=self.var_lng, width=12)

        self.lbl_interval = ttk.Label(self.frame_inputs, text="Interval (sec):")
        self.var_interval = tk.IntVar(value=60)
        self.spin_interval = ttk.Spinbox(self.frame_inputs, from_=15, to=3600, increment=5, textvariable=self.var_interval, width=8)

        self.btn_start = ttk.Button(self.frame_inputs, text="Start", command=self.start_monitoring)
        self.btn_stop = ttk.Button(self.frame_inputs, text="Stop", command=self.stop_monitoring, state="disabled")
        self.btn_check_now = ttk.Button(self.frame_inputs, text="Check Now", command=self.manual_check)

        self.status_var = tk.StringVar(value="Idle")
        self.lbl_status = ttk.Label(self, textvariable=self.status_var, font=("Segoe UI", 10, "bold"))

        self.log = scrolledtext.ScrolledText(self, width=60, height=15, state="disabled", wrap="word")
        self.lbl_hint = ttk.Label(self, text="Use an App Password (recommended). Gmail SMTP: smtp.gmail.com:587")

    def _layout_widgets(self):
        p = {"padx": 6, "pady": 6}
        self.frame_inputs.grid(row=0, column=0, sticky="ew", **p)

        self.lbl_email.grid(row=0, column=0, sticky="w")
        self.ent_email.grid(row=0, column=1, columnspan=3, sticky="w")

        self.lbl_password.grid(row=1, column=0, sticky="w")
        self.ent_password.grid(row=1, column=1, columnspan=3, sticky="w")

        self.lbl_lat.grid(row=2, column=0, sticky="w")
        self.ent_lat.grid(row=2, column=1, sticky="w")
        self.lbl_lng.grid(row=2, column=2, sticky="w")
        self.ent_lng.grid(row=2, column=3, sticky="w")

        self.lbl_interval.grid(row=3, column=0, sticky="w")
        self.spin_interval.grid(row=3, column=1, sticky="w")

        self.btn_start.grid(row=4, column=0, sticky="ew", pady=(8,0))
        self.btn_stop.grid(row=4, column=1, sticky="ew", pady=(8,0))
        self.btn_check_now.grid(row=4, column=2, sticky="ew", pady=(8,0))

        self.lbl_hint.grid(row=2, column=4, padx=(12,0))
        self.lbl_status.grid(row=1, column=0, columnspan=2, sticky="w", padx=8)
        self.log.grid(row=2, column=0, columnspan=4, rowspan=2, padx=8, pady=(8,8))

    def log_message(self, msg):
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        self.log.configure(state="normal")
        self.log.insert("end", f"[{now}] {msg}\n")
        self.log.see("end")
        self.log.configure(state="disabled")

    def start_monitoring(self):
        try:
            lat = float(self.var_lat.get())
            lng = float(self.var_lng.get())
            interval = int(self.var_interval.get())
            email = self.var_email.get().strip()
            password = self.var_password.get().strip()
            if not email or not password:
                messagebox.showwarning("Missing info", "Please enter email and app password.")
                return
        except ValueError:
            messagebox.showerror("Invalid input", "Please ensure latitude, longitude and interval are numeric.")
            return

        if self._thread and self._thread.is_alive():
            messagebox.showinfo("Already running", "Monitor is already running.")
            return

        self._stop_event.clear()
        self.btn_start.config(state="disabled")
        self.btn_stop.config(state="normal")
        self.status_var.set("Monitoring started")
        self.log_message("Monitoring started")
        self._thread = threading.Thread(target=self._monitor_loop, daemon=True)
        self._thread.start()

    def stop_monitoring(self):
        self._stop_event.set()
        self.btn_stop.config(state="disabled")
        self.btn_start.config(state="normal")
        self.status_var.set("Stopping... (will stop after current check)")
        self.log_message("Stop requested.")

    def manual_check(self):

        t = threading.Thread(target=self._do_check_and_notify, daemon=True)
        t.start()

    def _monitor_loop(self):
        try:
            interval = int(self.var_interval.get())
            while not self._stop_event.is_set():
                start_time = time.time()
                self._do_check_and_notify()
                elapsed = time.time() - start_time
                wait = max(0, interval - elapsed)
                for _ in range(int(wait)):
                    if self._stop_event.is_set():
                        break
                    time.sleep(1)
                if wait - int(wait) > 0 and not self._stop_event.is_set():
                    time.sleep(wait - int(wait))
        finally:
            self._stop_event.clear()
            self.btn_start.config(state="normal")
            self.btn_stop.config(state="disabled")
            self.status_var.set("Idle")
            self.log_message("Monitoring stopped.")

    def _do_check_and_notify(self):
        try:
            lat = float(self.var_lat.get())
            lng = float(self.var_lng.get())
            email = self.var_email.get().strip()
            password = self.var_password.get().strip()
            smtp_server = "smtp.gmail.com"
            smtp_port = 587
        except Exception as e:
            self.log_message(f"Invalid settings: {e}")
            return

        self.status_var.set("Checking...")
        self.log_message("Performing check...")

        try:
            overhead = iss_is_overhead(lat, lng)
        except Exception as e:
            self.log_message(str(e))
            self.status_var.set("Error (ISS)")
            return

        try:
            night = is_night_time(lat, lng)
        except Exception as e:
            self.log_message(str(e))
            self.status_var.set("Error (Sun)")
            return

        if overhead and night:
            self.log_message("ISS overhead AND it's night. Sending email...")
            try:
                send_email(
                    smtp_server=smtp_server,
                    smtp_port=smtp_port,
                    email_from=email,
                    password=password,
                    email_to=email,
                    subject="Look up — ISS Overhead",
                    body=f"The ISS is currently overhead at approx lat {lat}, lon {lng}. Look up!"
                )
                self.log_message("Email sent successfully.")
                self.status_var.set("Alert sent")
            except Exception as e:
                self.log_message(f"Failed to send email: {e}")
                self.status_var.set("Email failed")
        else:
            msg = "No alert — "
            msg += "ISS overhead? " + ("Yes" if overhead else "No") + "; "
            msg += "Night? " + ("Yes" if night else "No")
            self.log_message(msg)
            self.status_var.set("Checked - no alert")

def main():
    app = ISSNotifierApp()
    app.mainloop()

if __name__ == "__main__":
    main()
