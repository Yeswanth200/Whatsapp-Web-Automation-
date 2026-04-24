import customtkinter as ctk
import tkinter as tk
from tkinter import filedialog
import threading
import os
import pandas as pd
from caption_backend import (
    initialize_drivers, send_messages_to_contacts,
    get_driver_pool, close_drivers
)

class App(ctk.CTk):
    def __init__(self):
        super().__init__()

        self.title("WhatsApp Messaging Bot")
        self.geometry("1100x750")

        self.grid_columnconfigure(1, weight=1)
        self.grid_rowconfigure(0, weight=1)

        self.sidebar_frame = ctk.CTkFrame(self, width=140, corner_radius=0)
        self.sidebar_frame.grid(row=0, column=0, rowspan=4, sticky="nsew")
        self.sidebar_frame.grid_rowconfigure(4, weight=1)

        self.logo_label = ctk.CTkLabel(self.sidebar_frame, text="Navigation", font=ctk.CTkFont(size=20, weight="bold"))
        self.logo_label.grid(row=0, column=0, padx=20, pady=(20, 10))

        self.messaging_button = ctk.CTkButton(self.sidebar_frame, text="Sender", command=self.messaging_page_button_event, fg_color="purple")
        self.messaging_button.grid(row=1, column=0, padx=20, pady=10)

        self.dashboard_button = ctk.CTkButton(self.sidebar_frame, text="Dashboard", command=self.dashboard_page_button_event, fg_color="purple")
        self.dashboard_button.grid(row=2, column=0, padx=20, pady=10)

        self.theme_mode_label = ctk.CTkLabel(self.sidebar_frame, text="Theme:", anchor="w")
        self.theme_mode_label.grid(row=5, column=0, padx=20, pady=(10, 0))
        self.theme_mode_optionemenu = ctk.CTkOptionMenu(self.sidebar_frame, values=["Dark", "Light", "System"], command=self.change_theme_mode_event)
        self.theme_mode_optionemenu.grid(row=6, column=0, padx=20, pady=(10, 20))

        self.messaging_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")
        self.dashboard_frame = ctk.CTkFrame(self, corner_radius=0, fg_color="transparent")

        self.messaging_frame.grid_columnconfigure(0, weight=1)
        self.messaging_frame.grid_columnconfigure(1, weight=1)

        self.file_upload_frame = ctk.CTkFrame(self.messaging_frame)
        self.file_upload_frame.grid(row=0, column=0, columnspan=2, padx=20, pady=20, sticky="ew")
        self.upload_button = ctk.CTkButton(self.file_upload_frame, text="Upload CSV", command=self.upload_csv, fg_color="purple")
        self.upload_button.pack(side="left", padx=20, pady=10)
        self.selected_file_label = ctk.CTkLabel(self.file_upload_frame, text="Selected: None")
        self.selected_file_label.pack(side="left", padx=20, pady=10)

        # NEW: Image upload button
        self.upload_image_button = ctk.CTkButton(self.file_upload_frame, text="Upload Image (Optional)", command=self.upload_image, fg_color="blue")
        self.upload_image_button.pack(side="left", padx=20, pady=10)
        self.selected_image_label = ctk.CTkLabel(self.file_upload_frame, text="Image: None")
        self.selected_image_label.pack(side="left", padx=20, pady=10)

        self.message_box = ctk.CTkTextbox(self.messaging_frame, height=150)
        self.message_box.grid(row=1, column=0, columnspan=2, padx=20, pady=10, sticky="ew")
        self.message_box.insert("0.0", "Hej {name}!")

        self.controls_frame = ctk.CTkFrame(self.messaging_frame)
        self.controls_frame.grid(row=2, column=0, columnspan=2, padx=20, pady=10, sticky="ew")

        self.profiles_label = ctk.CTkLabel(self.controls_frame, text="Profiles:")
        self.profiles_label.pack(side="left", padx=(10, 5), pady=10)
        self.profiles_entry = ctk.CTkEntry(self.controls_frame, width=40)
        self.profiles_entry.pack(side="left", pady=10)
        self.profiles_entry.insert(0, "1")

        self.init_button = ctk.CTkButton(self.controls_frame, text="Initialize", command=self.initialize_profiles_threaded, fg_color="purple")
        self.init_button.pack(side="left", padx=10, pady=10)

        self.ready_button = ctk.CTkButton(self.controls_frame, text="I'm Ready!", state="disabled", fg_color="green", command=self.im_ready)
        self.ready_button.pack(side="left", padx=10, pady=10)

        self.max_msg_label = ctk.CTkLabel(self.controls_frame, text="Max Msgs:")
        self.max_msg_label.pack(side="left", padx=(20, 5), pady=10)
        self.max_msg_entry = ctk.CTkEntry(self.controls_frame, width=40)
        self.max_msg_entry.pack(side="left", pady=10)
        self.max_msg_entry.insert(0, "100")

        self.min_delay_label = ctk.CTkLabel(self.controls_frame, text="Min Delay (s):")
        self.min_delay_label.pack(side="left", padx=(20, 5), pady=10)
        self.min_delay_entry = ctk.CTkEntry(self.controls_frame, width=40)
        self.min_delay_entry.pack(side="left", pady=10)
        self.min_delay_entry.insert(0, "8")

        self.max_delay_label = ctk.CTkLabel(self.controls_frame, text="Max Delay (s):")
        self.max_delay_label.pack(side="left", padx=(10, 5), pady=10)
        self.max_delay_entry = ctk.CTkEntry(self.controls_frame, width=40)
        self.max_delay_entry.pack(side="left", pady=10)
        self.max_delay_entry.insert(0, "15")

        self.send_button = ctk.CTkButton(self.controls_frame, text="Send", state="disabled", command=self.send_messages_threaded, fg_color="purple")
        self.send_button.pack(side="left", padx=10, pady=10)
        
        self.stop_button = ctk.CTkButton(self.controls_frame, text="Stop", state="disabled", command=self.stop_sending, fg_color="red")
        self.stop_button.pack(side="left", padx=10, pady=10)

        self.progress_frame = ctk.CTkFrame(self.messaging_frame)
        self.progress_frame.grid(row=3, column=0, columnspan=2, padx=20, pady=10, sticky="ew")

        self.progressbar = ctk.CTkProgressBar(self.progress_frame)
        self.progressbar.pack(side="left", fill="x", expand=True, padx=10, pady=10)
        self.progressbar.set(0)

        self.status_label = ctk.CTkLabel(self.progress_frame, text="Sent: 0 | Success: 0 | Failed: 0")
        self.status_label.pack(side="left", padx=10, pady=10)

        self.status_log = ctk.CTkTextbox(self.messaging_frame, height=150)
        self.status_log.grid(row=4, column=0, columnspan=2, padx=20, pady=20, sticky="nsew")
        self.messaging_frame.grid_rowconfigure(4, weight=1)

        self.dashboard_frame.grid_columnconfigure(0, weight=1)
        self.dashboard_frame.grid_rowconfigure(0, weight=1)
        self.dashboard_frame.grid_rowconfigure(1, weight=1)
        self.dashboard_frame.grid_rowconfigure(2, weight=1)

        self.sent_frame = ctk.CTkFrame(self.dashboard_frame)
        self.sent_frame.grid(row=0, column=0, padx=50, pady=20, sticky="nsew")
        self.sent_label = ctk.CTkLabel(self.sent_frame, text="Total Messages Sent", font=ctk.CTkFont(size=20))
        self.sent_label.pack(pady=(20,10))
        self.sent_value = ctk.CTkLabel(self.sent_frame, text="0", font=ctk.CTkFont(size=50, weight="bold"))
        self.sent_value.pack(pady=(0,20))

        self.success_frame = ctk.CTkFrame(self.dashboard_frame)
        self.success_frame.grid(row=1, column=0, padx=50, pady=20, sticky="nsew")
        self.success_label = ctk.CTkLabel(self.success_frame, text="Successful Responses", font=ctk.CTkFont(size=20))
        self.success_label.pack(pady=(20,10))
        self.success_value = ctk.CTkLabel(self.success_frame, text="0", font=ctk.CTkFont(size=50, weight="bold"))
        self.success_value.pack(pady=(0,20))

        self.failed_frame = ctk.CTkFrame(self.dashboard_frame)
        self.failed_frame.grid(row=2, column=0, padx=50, pady=20, sticky="nsew")
        self.failed_label = ctk.CTkLabel(self.failed_frame, text="Failed Responses", font=ctk.CTkFont(size=20))
        self.failed_label.pack(pady=(20,10))
        self.failed_value = ctk.CTkLabel(self.failed_frame, text="0", font=ctk.CTkFont(size=50, weight="bold"))
        self.failed_value.pack(pady=(0,20))

        self.select_frame_by_name("messaging")

        self.csv_path = None
        self.image_path = None  # NEW
        self.contacts_df = None
        self.sent_count = 0
        self.success_count = 0
        self.failed_count = 0
        
        self.stop_event = threading.Event()

    def upload_csv(self):
        self.csv_path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if self.csv_path:
            self.selected_file_label.configure(text=f"Selected: {os.path.basename(self.csv_path)}")
            self.log_status(f"Loaded {self.csv_path}")
            try:
                self.contacts_df = pd.read_csv(self.csv_path, skipinitialspace=True, dtype={'number': str}, encoding='latin-1')
                self.contacts_df.columns = self.contacts_df.columns.str.strip()
                self.contacts_df.columns = self.contacts_df.columns.str.lower()
                name_aliases = ['name', 'names']
                number_aliases = ['number', 'phone number', 'phone', 'mobile', 'whatsapp number']
                name_col = next((col for col in self.contacts_df.columns if col in name_aliases), None)
                number_col = next((col for col in self.contacts_df.columns if col in number_aliases), None)
                if not name_col or not number_col:
                    raise ValueError("CSV must contain columns for 'Name' and 'Number'/'Phone Number'.")
                rename_dict = {}
                if name_col != 'name':
                    rename_dict[name_col] = 'name'
                if number_col != 'phone number':
                    rename_dict[number_col] = 'phone number'
                if rename_dict:
                    self.contacts_df.rename(columns=rename_dict, inplace=True)
                self.contacts_df.dropna(subset=['name', 'phone number'], inplace=True)
                self.log_status(f"Found {len(self.contacts_df)} valid contacts.")
            except Exception as e:
                self.log_status(f"Error reading or processing CSV: {e}")
                self.contacts_df = None

    def upload_image(self):
        """NEW: Upload image file"""
        self.image_path = filedialog.askopenfilename(
            filetypes=[
                ("Image files", "*.jpg *.jpeg *.png *.gif *.bmp"),
                ("All files", "*.*")
            ]
        )
        if self.image_path:
            self.selected_image_label.configure(text=f"Image: {os.path.basename(self.image_path)}")
            self.log_status(f"Image loaded: {self.image_path}")
        else:
            self.selected_image_label.configure(text="Image: None")

    def initialize_profiles_threaded(self):
        threading.Thread(target=self.initialize_profiles, daemon=True).start()

    def initialize_profiles(self):
        try:
            num_profiles = int(self.profiles_entry.get())
            self.log_status(f"Initializing {num_profiles} Chrome profiles...")
            initialize_drivers(num_profiles)
            self.log_status("All profiles initialized. Please scan QR codes if needed.")
            self.log_status("Once all profiles are ready, click 'I'm Ready!'.")
            self.ready_button.configure(state="normal")
        except Exception as e:
            self.log_status(f"Error initializing profiles: {e}")

    def im_ready(self):
        self.log_status("User confirmed profiles are ready. You can now send messages.")
        self.send_button.configure(state="normal")
        self.ready_button.configure(state="disabled")

    def send_messages_threaded(self):
        self.stop_event.clear()
        threading.Thread(target=self.send_messages, daemon=True).start()

    def stop_sending(self):
        self.log_status("Stop request received. Halting after the current message...")
        self.stop_event.set()
        self.stop_button.configure(state="disabled")

    def send_messages(self):
        if not self.csv_path or self.contacts_df is None:
            self.log_status("Error: Please upload a CSV file first.")
            return

        try:
            message_template = self.message_box.get("1.0", "end-1c")
            max_messages = int(self.max_msg_entry.get())

            try:
                min_delay = float(self.min_delay_entry.get())
                max_delay = float(self.max_delay_entry.get())
            except ValueError:
                self.log_status("Error: Delay values must be valid numbers.")
                return

            if min_delay >= max_delay:
                self.log_status("Error: Min delay must be less than max delay.")
                return
            
            self.log_status("Starting to send messages...")
            if self.image_path:
                self.log_status(f"Will attach image: {os.path.basename(self.image_path)}")
            
            self.send_button.configure(state="disabled")
            self.stop_button.configure(state="normal")

            total_messages = len(self.contacts_df)
            
            def progress_callback(name, status):
                if self.winfo_exists():
                    self.after(0, self.update_progress, name, status, total_messages)

            # Pass image_path to backend
            send_messages_to_contacts(
                self.contacts_df,
                message_template,
                max_messages,
                progress_callback,
                self.stop_event,
                min_delay,
                max_delay,
                self.image_path  # NEW
            )
            
            if self.stop_event.is_set():
                self.log_status("Message sending was stopped by the user.")
            else:
                self.log_status("Finished sending all messages.")
            close_drivers()

        except Exception as e:
            self.log_status(f"An error occurred while sending messages: {e}")
        finally:
            if self.winfo_exists():
                self.send_button.configure(state="normal")
                self.stop_button.configure(state="disabled")

    def update_progress(self, name, status, total_messages):
        self.sent_count += 1
        if status == "success":
            self.success_count += 1
            self.log_status(f"Successfully sent to {name}")
        else:
            self.failed_count += 1
            self.log_status(f"Failed to send to {name}")

        progress_float = self.sent_count / total_messages
        self.progressbar.set(progress_float)

        status_text = f"Sent: {self.sent_count} | Success: {self.success_count} | Failed: {self.failed_count}"
        self.status_label.configure(text=status_text)
        
        self.sent_value.configure(text=str(self.sent_count))
        self.success_value.configure(text=str(self.success_count))
        self.failed_value.configure(text=str(self.failed_count))

    def log_status(self, message):
        self.status_log.insert("end", f"{message}\n")
        self.status_log.see("end")

    def select_frame_by_name(self, name):
        self.messaging_button.configure(fg_color=("gray75", "gray25") if name == "messaging" else "transparent")
        self.dashboard_button.configure(fg_color=("gray75", "gray25") if name == "dashboard" else "transparent")

        if name == "messaging":
            self.messaging_frame.grid(row=0, column=1, sticky="nsew")
        else:
            self.messaging_frame.grid_forget()
        if name == "dashboard":
            self.dashboard_frame.grid(row=0, column=1, sticky="nsew")
        else:
            self.dashboard_frame.grid_forget()

    def messaging_page_button_event(self):
        self.select_frame_by_name("messaging")

    def dashboard_page_button_event(self):
        self.select_frame_by_name("dashboard")

    def change_theme_mode_event(self, new_theme_mode: str):
        ctk.set_appearance_mode(new_theme_mode)

if __name__ == "__main__":
    ctk.set_appearance_mode("Dark")
    ctk.set_default_color_theme("blue")
    app = App()
    app.mainloop()