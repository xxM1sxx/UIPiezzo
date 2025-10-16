import tkinter as tk
from tkinter import ttk, filedialog, messagebox
import serial
import serial.tools.list_ports
import pandas as pd
from datetime import datetime
import threading
import time
import os
import sv_ttk  # Modern theme for tkinter
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
from matplotlib.figure import Figure
import matplotlib.animation as animation
from collections import deque
import numpy as np

class SerialReaderApp:
    def __init__(self, root):
        self.root = root
        self.root.title("Serial Data Reader - Arduino/ESP32")
        self.root.geometry("1000x700")
        self.root.minsize(800, 600)
        
        # Apply modern theme
        sv_ttk.set_theme("dark")
        
        # Configure style
        self.style = ttk.Style()
        self.style.configure('TButton', font=('Segoe UI', 10))
        self.style.configure('TLabel', font=('Segoe UI', 10))
        self.style.configure('TLabelframe', font=('Segoe UI', 11, 'bold'))
        self.style.configure('TLabelframe.Label', font=('Segoe UI', 11, 'bold'))
        
        # Define colors
        self.colors = {
            'primary': '#007bff',
            'success': '#28a745',
            'danger': '#dc3545',
            'warning': '#ffc107',
            'info': '#17a2b8'
        }
        
        # Serial Communication
        self.serial_port = None
        self.is_reading = False
        self.data_buffer = []
        self.received_data = []
        
        # Graph data for real-time plotting
        self.max_data_points = 1000  # Maximum points to display
        self.time_data = deque(maxlen=self.max_data_points)
        self.voltage_data = deque(maxlen=self.max_data_points)
        self.adc_data = deque(maxlen=self.max_data_points)
        
        # Graph variables
        self.fig = None
        self.ax = None
        self.canvas = None
        self.line = None
        self.animation = None
        
        # Performance optimization variables
        self.update_counter = 0
        self.update_interval = 5  # Update graph every 5 data points
        self.last_update_time = 0
        self.min_update_interval = 0.05  # Minimum 50ms between updates (20 FPS max)
        self.data_buffer_batch = []  # Buffer for batching data updates
        
        # Timestamp tracking for relative time (starting from 0)
        self.start_timestamp = None  # First timestamp received
        self.relative_time_enabled = True  # Enable relative time calculation
        
        # Arduino actual timestamp tracking
        self.arduino_timestamps = deque(maxlen=self.max_data_points)  # Store actual Arduino timestamps
        
        # Common baud rates
        self.baud_rates = [9600,115200]
        
        self.setup_gui()
        self.root.protocol("WM_DELETE_WINDOW", self.on_closing)

    def on_closing(self):
        if self.serial_port and self.serial_port.is_open:
            self.is_reading = False
            time.sleep(0.1)  # Give time for thread to stop
            self.serial_port.close()
            print("Serial port closed.")
        self.root.destroy()
        
    def setup_gui(self):
        # Main container
        main_container = ttk.Frame(self.root)
        main_container.pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        main_container.columnconfigure(0, weight=1)
        main_container.columnconfigure(1, weight=4)  # Give more space to graph
        main_container.rowconfigure(0, weight=1)
        
        # Control Panel
        self.setup_control_panel(main_container)
        
        # Graph Panel (no data panel)
        self.setup_graph_panel(main_container)
        
        # Status Bar
        self.setup_status_bar()
        
        # Initialize ports after status bar is set up
        self.refresh_ports()
        
    def setup_control_panel(self, parent):
        # Control Frame
        control_frame = ttk.LabelFrame(parent, text="Control Panel", padding=10)
        control_frame.grid(row=0, column=0, padx=10, pady=5, sticky="nsew")
        
        # Connection Section
        conn_frame = ttk.LabelFrame(control_frame, text="Serial Connection", padding=10)
        conn_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # Port Selection
        ttk.Label(conn_frame, text="Port:").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        self.port_var = tk.StringVar()
        self.port_combo = ttk.Combobox(conn_frame, textvariable=self.port_var, width=15, state="readonly")
        self.port_combo.grid(row=0, column=1, padx=5, pady=5, sticky="w")
        
        # Refresh Ports Button
        self.refresh_btn = ttk.Button(conn_frame, text="Refresh", command=self.refresh_ports, width=10)
        self.refresh_btn.grid(row=0, column=2, padx=5, pady=5)
        
        # Baud Rate Selection
        ttk.Label(conn_frame, text="Baud Rate:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        self.baud_var = tk.StringVar(value="9600")
        self.baud_combo = ttk.Combobox(conn_frame, textvariable=self.baud_var, width=15, state="readonly")
        self.baud_combo['values'] = self.baud_rates
        self.baud_combo.grid(row=1, column=1, padx=5, pady=5, sticky="w")
        
        # Connect Button
        self.connect_btn = ttk.Button(conn_frame, text="Connect", command=self.toggle_connection, width=10)
        self.connect_btn.grid(row=1, column=2, padx=5, pady=5)
        
        # Data Control Section
        data_control_frame = ttk.LabelFrame(control_frame, text="Data Control", padding=10)
        data_control_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # Start/Stop Reading
        self.start_btn = ttk.Button(data_control_frame, text="Start Reading", 
                                   command=self.start_reading, width=12, state=tk.DISABLED)
        self.start_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        self.stop_btn = ttk.Button(data_control_frame, text="Stop Reading", 
                                  command=self.stop_reading, width=12, state=tk.DISABLED)
        self.stop_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        # Clear Data
        self.clear_btn = ttk.Button(data_control_frame, text="Clear Data", 
                                   command=self.clear_data, width=12)
        self.clear_btn.pack(side=tk.LEFT, padx=5, pady=5)
        
        # Save Data Section
        save_frame = ttk.LabelFrame(control_frame, text="Save Data", padding=10)
        save_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.save_excel_btn = ttk.Button(save_frame, text="Save as Excel Data", 
                                        command=self.save_data_excel_only, width=15)
        self.save_excel_btn.pack(pady=2)
        
        self.save_graph_btn = ttk.Button(save_frame, text="Save Graph Image", 
                                        command=self.save_graph_image, width=15)
        self.save_graph_btn.pack(pady=2)
        
        # Data Statistics
        stats_frame = ttk.LabelFrame(control_frame, text="Statistics", padding=10)
        stats_frame.pack(fill=tk.X, padx=5, pady=5)
        
        self.data_count_var = tk.StringVar(value="Data Points: 0")
        ttk.Label(stats_frame, textvariable=self.data_count_var).pack(pady=2)
        
        self.reading_status_var = tk.StringVar(value="Status: Idle")
        ttk.Label(stats_frame, textvariable=self.reading_status_var).pack(pady=2)
        
        # Performance Settings
        perf_frame = ttk.LabelFrame(control_frame, text="Performance Settings", padding=10)
        perf_frame.pack(fill=tk.X, padx=5, pady=5)
        
        # Update Interval Setting
        ttk.Label(perf_frame, text="Update Interval:").grid(row=0, column=0, padx=5, pady=2, sticky="e")
        self.update_interval_var = tk.StringVar(value=str(self.update_interval))
        update_interval_combo = ttk.Combobox(perf_frame, textvariable=self.update_interval_var, 
                                           width=10, state="readonly")
        update_interval_combo['values'] = ['1', '3', '5', '10', '15', '20']
        update_interval_combo.grid(row=0, column=1, padx=5, pady=2, sticky="w")
        update_interval_combo.bind('<<ComboboxSelected>>', self.on_update_interval_changed)
        
        ttk.Label(perf_frame, text="data points").grid(row=0, column=2, padx=5, pady=2, sticky="w")
        
        # FPS Limit Setting
        ttk.Label(perf_frame, text="Max FPS:").grid(row=1, column=0, padx=5, pady=2, sticky="e")
        self.fps_var = tk.StringVar(value="20")
        fps_combo = ttk.Combobox(perf_frame, textvariable=self.fps_var, 
                                width=10, state="readonly")
        fps_combo['values'] = ['10', '15', '20', '30', '60']
        fps_combo.grid(row=1, column=1, padx=5, pady=2, sticky="w")
        fps_combo.bind('<<ComboboxSelected>>', self.on_fps_changed)
        
        ttk.Label(perf_frame, text="fps").grid(row=1, column=2, padx=5, pady=2, sticky="w")
        
    def setup_graph_panel(self, parent):
        # Graph Display Frame
        graph_frame = ttk.LabelFrame(parent, text="Tremor Detection Waveform", padding=10)
        graph_frame.grid(row=0, column=1, padx=10, pady=5, sticky="nsew")
        
        # Create matplotlib figure with performance optimizations
        self.fig = Figure(figsize=(10, 8), dpi=100, facecolor='#2b2b2b')
        self.fig.patch.set_facecolor('#2b2b2b')
        self.ax = self.fig.add_subplot(111, facecolor='#2b2b2b')
        
        # Performance optimizations for matplotlib
        self.fig.canvas.toolbar_visible = False
        
        # Configure plot appearance
        self.ax.set_xlabel('Arduino Time (s)', color='white')
        self.ax.set_ylabel('Voltage (V)', color='white')
        self.ax.set_title('Piezo Sensor Voltage Waveform', color='white', fontsize=14)
        self.ax.grid(True, alpha=0.3, color='gray')
        self.ax.tick_params(colors='white')
        
        # Set axis limits for voltage range 0-3.3V
        self.ax.set_xlim(0, 10)  # Initial time window
        self.ax.set_ylim(0, 3.3)  # Voltage range 0-3.3V
        
        # Set custom tick marks for voltage (every 0.2V)
        import numpy as np
        voltage_ticks = np.arange(0, 3.5, 0.2)  # 0, 0.2, 0.4, ..., 3.2, 3.4
        # Ensure 3.3V is included in the ticks
        voltage_ticks = np.append(voltage_ticks[voltage_ticks <= 3.2], 3.3)
        self.ax.set_yticks(voltage_ticks)
        self.ax.set_yticklabels([f'{v:.1f}' for v in voltage_ticks])
        
        # Create line plot with performance optimizations
        self.line, = self.ax.plot([], [], 'cyan', linewidth=2, label='Piezo Voltage', animated=True)
        self.ax.legend(loc='upper right', facecolor='#2b2b2b', edgecolor='white', labelcolor='white')
        
        # Create canvas with optimizations
        self.canvas = FigureCanvasTkAgg(self.fig, graph_frame)
        self.canvas.draw()
        self.canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True)
        
        # Store background for blitting optimization
        self.background = None
        
        # Add navigation toolbar
        toolbar_frame = ttk.Frame(graph_frame)
        toolbar_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.toolbar = NavigationToolbar2Tk(self.canvas, toolbar_frame)
        self.toolbar.update()
        
        # Graph control buttons
        control_frame = ttk.Frame(graph_frame)
        control_frame.pack(fill=tk.X, pady=(5, 0))
        
        self.clear_graph_btn = ttk.Button(control_frame, text="Clear Graph", 
                                         command=self.clear_graph, width=12)
        self.clear_graph_btn.pack(side=tk.LEFT, padx=5)
        
        self.pause_graph_btn = ttk.Button(control_frame, text="Pause Graph", 
                                         command=self.toggle_graph_pause, width=12)
        self.pause_graph_btn.pack(side=tk.LEFT, padx=5)
        
        # Graph state
        self.graph_paused = False
        
    def clear_graph(self):
        """Clear graph data"""
        self.time_data.clear()
        self.voltage_data.clear()
        self.adc_data.clear()
        self.line.set_data([], [])
        self.canvas.draw()
        
    def toggle_graph_pause(self):
        """Toggle graph pause state"""
        self.graph_paused = not self.graph_paused
        if self.graph_paused:
            self.pause_graph_btn.config(text="Resume Graph")
        else:
            self.pause_graph_btn.config(text="Pause Graph")
        
    def update_graph(self):
        """Update graph with new data using optimized rendering"""
        import time
        
        # Check if enough time has passed since last update (frame rate limiting)
        current_time = time.time()
        if current_time - self.last_update_time < self.min_update_interval:
            return
        
        if not self.graph_paused and len(self.time_data) > 0:
            # Convert deque to numpy arrays for better performance
            import numpy as np
            times = np.array(self.time_data)
            voltages = np.array(self.voltage_data)
            arduino_times = np.array(self.arduino_timestamps)
            
            # Update line data
            self.line.set_data(times, voltages)
            
            # Auto-scale x-axis to show data from 0 (left side) with a sliding window
            if len(times) > 0:
                max_time = times[-1]  # Use last element instead of max() for better performance
                
                # Always show from 0 on the left, with a window that grows or slides
                if max_time <= 10:
                    # If data is less than 10 seconds, show from 0 to 10 seconds
                    self.ax.set_xlim(0, 10)
                    # Create custom x-axis labels showing Arduino timestamps in seconds
                    x_ticks = np.arange(0, 11, 2)  # Every 2 seconds
                    x_labels = []
                    for tick in x_ticks:
                        # Find closest Arduino timestamp for this relative time
                        if len(arduino_times) > 0:
                            closest_idx = np.argmin(np.abs(times - tick))
                            if closest_idx < len(arduino_times):
                                arduino_time = arduino_times[closest_idx]  # Keep in seconds
                                x_labels.append(f'{arduino_time:.1f}s')
                            else:
                                x_labels.append(f'{tick:.0f}s')
                        else:
                            x_labels.append(f'{tick:.0f}s')
                    self.ax.set_xticks(x_ticks)
                    self.ax.set_xticklabels(x_labels)
                else:
                    # If data is more than 10 seconds, show a sliding 10-second window
                    # but always keep 0 visible on the left when possible
                    window_start = max(0, max_time - 10)
                    self.ax.set_xlim(window_start, max_time + 1)
                    # Create custom x-axis labels for sliding window in seconds
                    x_ticks = np.arange(window_start, max_time + 1, 2)  # Every 2 seconds
                    x_labels = []
                    for tick in x_ticks:
                        # Find closest Arduino timestamp for this relative time
                        if len(arduino_times) > 0:
                            closest_idx = np.argmin(np.abs(times - tick))
                            if closest_idx < len(arduino_times):
                                arduino_time = arduino_times[closest_idx]  # Keep in seconds
                                x_labels.append(f'{arduino_time:.1f}s')
                            else:
                                x_labels.append(f'{tick:.0f}s')
                        else:
                            x_labels.append(f'{tick:.0f}s')
                    self.ax.set_xticks(x_ticks)
                    self.ax.set_xticklabels(x_labels)
            
            # Only update y-axis limits and ticks if they haven't been set
            if not hasattr(self, '_y_axis_configured'):
                # Keep voltage range fixed at 0-3.3V (no auto-scaling for y-axis)
                self.ax.set_ylim(0, 3.3)
                
                # Set voltage tick marks once
                voltage_ticks = np.arange(0, 3.5, 0.2)  # 0, 0.2, 0.4, ..., 3.2, 3.4
                # Ensure 3.3V is included in the ticks
                voltage_ticks = np.append(voltage_ticks[voltage_ticks <= 3.2], 3.3)
                self.ax.set_yticks(voltage_ticks)
                self._y_axis_configured = True
            
            # Use blit for faster rendering
            if not hasattr(self, '_background') or self._background is None:
                self._background = self.canvas.copy_from_bbox(self.ax.bbox)
            
            # Restore background and draw only the line
            self.canvas.restore_region(self._background)
            self.ax.draw_artist(self.line)
            self.canvas.blit(self.ax.bbox)
            
            # Update last update time
            self.last_update_time = current_time
        
    def setup_status_bar(self):
        # Status bar
        status_frame = ttk.Frame(self.root)
        status_frame.pack(fill=tk.X, side=tk.BOTTOM)
        
        self.connection_status_var = tk.StringVar(value="Not Connected")
        self.connection_status_label = ttk.Label(status_frame, textvariable=self.connection_status_var)
        self.connection_status_label.pack(side=tk.LEFT, padx=10, pady=5)
        
        # Separator
        ttk.Separator(status_frame, orient=tk.VERTICAL).pack(side=tk.LEFT, fill=tk.Y, padx=5)
        
        self.port_status_var = tk.StringVar(value="No Port Selected")
        self.port_status_label = ttk.Label(status_frame, textvariable=self.port_status_var)
        self.port_status_label.pack(side=tk.LEFT, padx=10, pady=5)
        
    def refresh_ports(self):
        """Refresh available serial ports"""
        ports = [port.device for port in serial.tools.list_ports.comports()]
        self.port_combo['values'] = ports
        if ports:
            self.port_combo.set(ports[0])
            self.port_status_var.set(f"Available Ports: {len(ports)}")
        else:
            self.port_status_var.set("No Ports Available")
            
    def toggle_connection(self):
        """Connect or disconnect from serial port"""
        if self.serial_port is None or not self.serial_port.is_open:
            try:
                port = self.port_var.get()
                baud = int(self.baud_var.get())
                
                if not port:
                    messagebox.showerror("Error", "Please select a port")
                    return
                
                self.serial_port = serial.Serial(
                    port=port,
                    baudrate=baud,
                    timeout=1,
                    write_timeout=1
                )
                
                self.connect_btn.config(text="Disconnect")
                self.start_btn.config(state=tk.NORMAL)
                self.connection_status_var.set(f"Connected to {port} @ {baud}")
                self.port_status_var.set(f"Port: {port} | Baud: {baud}")
                
                # Disable port and baud selection when connected
                self.port_combo.config(state=tk.DISABLED)
                self.baud_combo.config(state=tk.DISABLED)
                self.refresh_btn.config(state=tk.DISABLED)
                
            except Exception as e:
                messagebox.showerror("Connection Error", f"Failed to connect: {str(e)}")
                self.connection_status_var.set("Connection Failed")
        else:
            # Disconnect
            self.stop_reading()
            self.serial_port.close()
            self.serial_port = None
            
            self.connect_btn.config(text="Connect")
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.DISABLED)
            self.connection_status_var.set("Not Connected")
            self.port_status_var.set("Disconnected")
            
            # Re-enable port and baud selection
            self.port_combo.config(state="readonly")
            self.baud_combo.config(state="readonly")
            self.refresh_btn.config(state=tk.NORMAL)
            
    def start_reading(self):
        """Start reading data from serial port"""
        if self.serial_port and self.serial_port.is_open:
            # Reset timestamp reference for relative time calculation
            self.start_timestamp = None
            
            # Send START command to Arduino
            try:
                self.serial_port.write(b'START\n')
                print("START command sent to Arduino")
            except Exception as e:
                print(f"Failed to send START command: {e}")
                
            self.is_reading = True
            self.start_btn.config(state=tk.DISABLED)
            self.stop_btn.config(state=tk.NORMAL)
            self.reading_status_var.set("Status: Reading...")
            
            # Start reading thread
            self.read_thread = threading.Thread(target=self.read_serial_data, daemon=True)
            self.read_thread.start()
            
    def stop_reading(self):
        """Stop reading data from serial port"""
        # Send STOP command to Arduino
        if self.serial_port and self.serial_port.is_open:
            try:
                self.serial_port.write(b'STOP\n')
                print("STOP command sent to Arduino")
            except Exception as e:
                print(f"Failed to send STOP command: {e}")
                
        self.is_reading = False
        self.start_btn.config(state=tk.NORMAL)
        self.stop_btn.config(state=tk.DISABLED)
        self.reading_status_var.set("Status: Stopped")
        
    def read_serial_data(self):
        """Read data from serial port in separate thread"""
        while self.is_reading and self.serial_port and self.serial_port.is_open:
            try:
                if self.serial_port.in_waiting > 0:
                    # Read line from serial
                    raw_data = self.serial_port.readline().decode('utf-8', errors='ignore').strip()
                    
                    if raw_data:
                        # Check for status messages from Arduino
                        if raw_data.startswith("STATUS:"):
                            status = raw_data.split(":")[1]
                            print(f"Arduino status: {status}")
                            if status == "STARTED":
                                self.root.after(0, lambda: self.reading_status_var.set("Status: Arduino Started"))
                            elif status == "STOPPED":
                                self.root.after(0, lambda: self.reading_status_var.set("Status: Arduino Stopped"))
                            elif status == "RESET":
                                self.root.after(0, lambda: self.reading_status_var.set("Status: Arduino Reset"))
                            continue
                        
                        # Skip Arduino ready messages and command info
                        if ("Arduino Piezzo Reader Ready" in raw_data or 
                            "Commands:" in raw_data or 
                            "Timestamp counter reset" in raw_data):
                            print(f"Arduino info: {raw_data}")
                            continue
                        
                        timestamp = datetime.now().strftime("%H:%M:%S.%f")[:-3]
                        
                        # Store data
                        data_entry = {
                            'timestamp': timestamp,
                            'raw_data': raw_data
                        }
                        self.received_data.append(data_entry)
                        
                        # Parse CSV data for graph (format: Timestamp(ms),Voltage(V),ADC_Value)
                        self.parse_csv_data(raw_data)
                        
                        # Update GUI in main thread
                        self.root.after(0, self.update_data_display, timestamp, raw_data)
                        
                time.sleep(0.01)  # Small delay to prevent excessive CPU usage
                
            except Exception as e:
                print(f"Error reading serial data: {e}")
                self.root.after(0, self.handle_read_error, str(e))
                break
                
    def update_data_display(self, timestamp, raw_data):
        """Update data display in main thread"""
        # Update statistics
        self.data_count_var.set(f"Data Points: {len(self.received_data)}")
        
        # Graph update is now handled by batch processing in _process_data_batch()
        # No need to call update_graph() here to avoid redundant updates
            
    def handle_read_error(self, error_msg):
        """Handle read errors in main thread"""
        messagebox.showerror("Read Error", f"Error reading data: {error_msg}")
        self.stop_reading()
        
    def clear_data(self):
        """Clear all received data"""
        result = messagebox.askyesno("Clear Data", "Are you sure you want to clear all data?")
        if result:
            self.received_data.clear()
            
            # Reset displays
            self.data_count_var.set("Data Points: 0")
            
            # Reset timestamp reference for relative time calculation
            self.start_timestamp = None
            
            # Clear graph data
            self.clear_graph()
            
            # Send reset command to Arduino to restart timestamp counter
            if self.serial_port and self.serial_port.is_open:
                try:
                    self.serial_port.write(b'RESET\n')
                    print("Reset command sent to Arduino")
                except Exception as e:
                    print(f"Failed to send reset command: {e}")
            
    def parse_csv_data(self, raw_data):
        """Parse CSV data from serial and update graph data"""
        try:
            # Skip header line
            if raw_data.startswith("Timestamp(ms)") or raw_data.startswith("Time"):
                return
                
            # Parse CSV format: Timestamp(ms),Voltage(V),ADC_Value
            parts = raw_data.split(',')
            if len(parts) >= 2:
                # Extract timestamp and voltage
                timestamp_ms = float(parts[0])
                voltage = float(parts[1])
                
                # Convert timestamp from milliseconds to seconds
                timestamp_s = timestamp_ms / 1000.0
                
                # Calculate relative timestamp (starting from 0)
                if self.start_timestamp is None:
                    # Set the first timestamp as the reference point
                    self.start_timestamp = timestamp_s
                    relative_timestamp = 0.0
                else:
                    # Calculate relative time from the start
                    relative_timestamp = timestamp_s - self.start_timestamp
                
                # Add to buffer for batching
                self.data_buffer_batch.append({
                    'timestamp': relative_timestamp,  # Use relative timestamp for graph positioning
                    'arduino_timestamp': timestamp_s,  # Store actual Arduino timestamp
                    'voltage': voltage,
                    'adc': int(parts[2]) if len(parts) >= 3 else None
                })
                
                # Update counter and check if we should update graph
                self.update_counter += 1
                
                # Process batch when we have enough data points or enough time has passed
                if self.update_counter >= self.update_interval:
                    self._process_data_batch()
                    self.update_counter = 0
                
        except (ValueError, IndexError) as e:
            # Skip invalid data lines
            pass
    
    def _process_data_batch(self):
        """Process batched data points for graph update"""
        if not self.data_buffer_batch:
            return
            
        # Add all batched data to graph data structures
        for data_point in self.data_buffer_batch:
            self.time_data.append(data_point['timestamp'])
            self.voltage_data.append(data_point['voltage'])
            self.arduino_timestamps.append(data_point['arduino_timestamp'])  # Store Arduino timestamp
            if data_point['adc'] is not None:
                self.adc_data.append(data_point['adc'])
        
        # Clear the batch buffer
        self.data_buffer_batch.clear()
        
        # Update graph once for all batched data
        self.update_graph()
            
    def save_data_excel_only(self):
        """Save received data to Excel file (data only, no chart)"""
        if not self.received_data:
            messagebox.showwarning("No Data", "No data to save. Please collect some data first.")
            return
            
        try:
            # Ask for save location
            filename = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
                title="Save Data as Excel"
            )
            
            if filename:
                import pandas as pd
                
                # Create DataFrame from received data
                df = pd.DataFrame(self.received_data)
                
                # Also create processed data
                processed_data = []
                for entry in self.received_data:
                    try:
                        raw_data = entry['raw_data']
                        if not raw_data.startswith("Timestamp(ms)") and not raw_data.startswith("Time"):
                            parts = raw_data.split(',')
                            if len(parts) >= 2:
                                timestamp_ms = float(parts[0])
                                voltage = float(parts[1])
                                adc = int(parts[2]) if len(parts) >= 3 else None
                                
                                processed_data.append({
                                    'Timestamp_ms': timestamp_ms,
                                    'Timestamp_s': timestamp_ms / 1000.0,
                                    'Voltage_V': voltage,
                                    'ADC_Value': adc
                                })
                    except (ValueError, IndexError):
                        continue
                
                processed_df = pd.DataFrame(processed_data)
                
                # Create Excel workbook with data sheets only
                with pd.ExcelWriter(filename, engine='openpyxl') as writer:
                    # Save raw data
                    df.to_excel(writer, sheet_name='Raw Data', index=False)
                    
                    # Save processed data
                    if not processed_df.empty:
                        processed_df.to_excel(writer, sheet_name='Processed Data', index=False)
                        
                        # Add data summary sheet
                        workbook = writer.book
                        summary_sheet = workbook.create_sheet('Data Summary')
                        
                        # Calculate statistics
                        min_voltage = processed_df['Voltage_V'].min()
                        max_voltage = processed_df['Voltage_V'].max()
                        avg_voltage = processed_df['Voltage_V'].mean()
                        min_time = processed_df['Timestamp_s'].min()
                        max_time = processed_df['Timestamp_s'].max()
                        duration = max_time - min_time
                        data_points = len(processed_df)
                        
                        # Write summary information
                        summary_data = [
                            ['Data Summary', ''],
                            ['', ''],
                            ['Time Range:', ''],
                            ['Start Time (s)', f'{min_time:.3f}'],
                            ['End Time (s)', f'{max_time:.3f}'],
                            ['Duration (s)', f'{duration:.3f}'],
                            ['', ''],
                            ['Voltage Range:', ''],
                            ['Minimum Voltage (V)', f'{min_voltage:.4f}'],
                            ['Maximum Voltage (V)', f'{max_voltage:.4f}'],
                            ['Average Voltage (V)', f'{avg_voltage:.4f}'],
                            ['Voltage Range (V)', f'{max_voltage - min_voltage:.4f}'],
                            ['', ''],
                            ['Data Info:', ''],
                            ['Total Data Points', str(data_points)],
                            ['Sampling Rate (approx)', f'{data_points/duration:.1f} Hz' if duration > 0 else 'N/A']
                        ]
                        
                        for row_idx, (label, value) in enumerate(summary_data, 1):
                            summary_sheet.cell(row=row_idx, column=1, value=label)
                            summary_sheet.cell(row=row_idx, column=2, value=value)
                        
                        # Format the summary sheet
                        summary_sheet.column_dimensions['A'].width = 25
                        summary_sheet.column_dimensions['B'].width = 20
                
                messagebox.showinfo("Success", f"Data saved successfully to:\n{filename}\n\nSheets created:\n- Raw Data\n- Processed Data\n- Data Summary")
                
        except ImportError:
            messagebox.showerror("Missing Library", "pandas library is required for Excel export.\nPlease install it using: pip install pandas openpyxl")
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save Excel file: {str(e)}")

    def save_graph_image(self):
        """Save current matplotlib graph as image file"""
        if not self.received_data:
            messagebox.showwarning("No Data", "No data to save. Please collect some data first.")
            return
            
        try:
            # Ask for save location
            filename = filedialog.asksaveasfilename(
                defaultextension=".png",
                filetypes=[("PNG files", "*.png"), ("JPEG files", "*.jpg"), ("All files", "*.*")],
                title="Save Graph as Image"
            )
            
            if filename:
                import matplotlib.pyplot as plt
                import numpy as np
                
                # Process data for plotting
                processed_data = []
                for entry in self.received_data:
                    try:
                        raw_data = entry['raw_data']
                        if not raw_data.startswith("Timestamp(ms)") and not raw_data.startswith("Time"):
                            parts = raw_data.split(',')
                            if len(parts) >= 2:
                                timestamp_ms = float(parts[0])
                                voltage = float(parts[1])
                                
                                processed_data.append({
                                    'time': timestamp_ms / 1000.0,  # Convert to seconds
                                    'voltage': voltage
                                })
                    except (ValueError, IndexError):
                        continue
                
                if not processed_data:
                    messagebox.showwarning("No Valid Data", "No valid data found for plotting.")
                    return
                
                # Extract time and voltage arrays
                times = [d['time'] for d in processed_data]
                voltages = [d['voltage'] for d in processed_data]
                
                # Create a new clean figure
                plt.style.use('default')  # Use default matplotlib style
                fig, ax = plt.subplots(figsize=(10, 6))
                
                # Plot the data with clean styling
                ax.plot(times, voltages, linewidth=2, color='#1f77b4', alpha=0.8)
                
                # Set labels and title
                ax.set_xlabel('time (s)', fontsize=12)
                ax.set_ylabel('voltage (mV)', fontsize=12)
                ax.set_title('Voltage vs Time', fontsize=14, pad=20)
                
                # Add grid
                ax.grid(True, alpha=0.3, linestyle='-', linewidth=0.5)
                
                # Set axis limits with some padding
                if times and voltages:
                    time_range = max(times) - min(times)
                    voltage_range = max(voltages) - min(voltages)
                    
                    ax.set_xlim(min(times) - time_range * 0.02, max(times) + time_range * 0.02)
                    ax.set_ylim(min(voltages) - voltage_range * 0.05, max(voltages) + voltage_range * 0.05)
                
                # Clean up the plot appearance
                ax.spines['top'].set_visible(True)
                ax.spines['right'].set_visible(True)
                ax.spines['left'].set_linewidth(0.5)
                ax.spines['bottom'].set_linewidth(0.5)
                ax.spines['top'].set_linewidth(0.5)
                ax.spines['right'].set_linewidth(0.5)
                
                # Set tick parameters
                ax.tick_params(axis='both', which='major', labelsize=10, width=0.5)
                ax.tick_params(axis='both', which='minor', width=0.5)
                
                # Tight layout
                plt.tight_layout()
                
                # Save the figure with high quality
                fig.savefig(filename, dpi=300, bbox_inches='tight', 
                           facecolor='white', edgecolor='none')
                
                # Close the figure to free memory
                plt.close(fig)
                
                messagebox.showinfo("Success", f"Graph saved successfully to:\n{filename}")
                
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save graph image: {str(e)}")

    def save_data_excel(self):
        """Save received data to Excel file with embedded graph"""
        if not self.received_data:
            messagebox.showwarning("No Data", "No data to save. Please collect some data first.")
            return
            
        try:
            # Ask for save location
            filename = filedialog.asksaveasfilename(
                defaultextension=".xlsx",
                filetypes=[("Excel files", "*.xlsx"), ("All files", "*.*")],
                title="Save Data as Excel with Graph"
            )
            
            if filename:
                import openpyxl
                from openpyxl.chart import LineChart, Reference
                import pandas as pd
                
                # Create DataFrame from received data
                df = pd.DataFrame(self.received_data)
                
                # Also create processed data for graphing
                processed_data = []
                for entry in self.received_data:
                    try:
                        raw_data = entry['raw_data']
                        if not raw_data.startswith("Timestamp(ms)") and not raw_data.startswith("Time"):
                            parts = raw_data.split(',')
                            if len(parts) >= 2:
                                timestamp_ms = float(parts[0])
                                voltage = float(parts[1])
                                adc = int(parts[2]) if len(parts) >= 3 else None
                                
                                processed_data.append({
                                    'Timestamp_ms': timestamp_ms,
                                    'Timestamp_s': timestamp_ms / 1000.0,
                                    'Voltage_V': voltage,
                                    'ADC_Value': adc
                                })
                    except (ValueError, IndexError):
                        continue
                
                processed_df = pd.DataFrame(processed_data)
                
                # Create Excel workbook with multiple sheets
                with pd.ExcelWriter(filename, engine='openpyxl') as writer:
                    # Save raw data
                    df.to_excel(writer, sheet_name='Raw Data', index=False)
                    
                    # Save processed data
                    if not processed_df.empty:
                        processed_df.to_excel(writer, sheet_name='Processed Data', index=False)
                    
                    # Get workbook and worksheet for chart
                    workbook = writer.book
                    
                    if not processed_df.empty:
                        # Create chart sheet
                        chart_sheet = workbook.create_sheet('Graph')
                        
                        # Create line chart
                        chart = LineChart()
                        chart.title = "Piezo Sensor: Time vs Voltage"
                        chart.style = 2  # Use a cleaner style
                        chart.y_axis.title = 'Voltage (V)'
                        chart.x_axis.title = 'Time (seconds)'
                        
                        # Get processed data worksheet
                        data_sheet = workbook['Processed Data']
                        
                        # Define data range for chart
                        data_rows = len(processed_df) + 1  # +1 for header
                        
                        # Add voltage data series (Y-axis)
                        voltage_data = Reference(data_sheet, min_col=3, min_row=1, max_col=3, max_row=data_rows)
                        # Add time data series (X-axis)
                        time_data = Reference(data_sheet, min_col=2, min_row=2, max_col=2, max_row=data_rows)
                        
                        chart.add_data(voltage_data, titles_from_data=True)
                        chart.set_categories(time_data)
                        
                        # Customize chart appearance for better readability
                        chart.width = 25  # Wider chart
                        chart.height = 15  # Taller chart
                        
                        # Configure Y-axis (Voltage) for better visibility
                        chart.y_axis.scaling.min = 0  # Start from 0V
                        chart.y_axis.majorGridlines = True
                        chart.y_axis.minorGridlines = True
                        
                        # Configure X-axis (Time) for better visibility
                        chart.x_axis.majorGridlines = True
                        chart.x_axis.tickLblPos = "low"
                        
                        # Improve line appearance
                        if chart.series:
                            series = chart.series[0]
                            series.graphicalProperties.line.width = 25000  # Thicker line (in EMUs)
                            series.smooth = True  # Smooth line
                        
                        # Add chart to chart sheet
                        chart_sheet.add_chart(chart, "A1")
                        
                        # Add data summary for better understanding
                        summary_sheet = workbook.create_sheet('Data Summary')
                        
                        # Calculate statistics
                        if not processed_df.empty:
                            min_voltage = processed_df['Voltage_V'].min()
                            max_voltage = processed_df['Voltage_V'].max()
                            avg_voltage = processed_df['Voltage_V'].mean()
                            min_time = processed_df['Timestamp_s'].min()
                            max_time = processed_df['Timestamp_s'].max()
                            duration = max_time - min_time
                            data_points = len(processed_df)
                            
                            # Write summary information
                            summary_data = [
                                ['Data Summary', ''],
                                ['', ''],
                                ['Time Range:', ''],
                                ['Start Time (s)', f'{min_time:.3f}'],
                                ['End Time (s)', f'{max_time:.3f}'],
                                ['Duration (s)', f'{duration:.3f}'],
                                ['', ''],
                                ['Voltage Range:', ''],
                                ['Minimum Voltage (V)', f'{min_voltage:.4f}'],
                                ['Maximum Voltage (V)', f'{max_voltage:.4f}'],
                                ['Average Voltage (V)', f'{avg_voltage:.4f}'],
                                ['Voltage Range (V)', f'{max_voltage - min_voltage:.4f}'],
                                ['', ''],
                                ['Data Info:', ''],
                                ['Total Data Points', str(data_points)],
                                ['Sampling Rate (approx)', f'{data_points/duration:.1f} Hz' if duration > 0 else 'N/A']
                            ]
                            
                            for row_idx, (label, value) in enumerate(summary_data, 1):
                                summary_sheet.cell(row=row_idx, column=1, value=label)
                                summary_sheet.cell(row=row_idx, column=2, value=value)
                            
                            # Format the summary sheet
                            summary_sheet.column_dimensions['A'].width = 25
                            summary_sheet.column_dimensions['B'].width = 20
                
                messagebox.showinfo("Success", f"Data and graph saved successfully to:\n{filename}\n\nSheets created:\n- Raw Data\n- Processed Data\n- Graph (Excel Chart)\n- Data Summary (Statistics)")
                
        except ImportError:
            messagebox.showerror("Missing Library", "openpyxl library is required for Excel export.\nPlease install it using: pip install openpyxl")
        except Exception as e:
            messagebox.showerror("Save Error", f"Failed to save Excel file: {str(e)}")

    def on_update_interval_changed(self, event=None):
        """Handle update interval change"""
        try:
            new_interval = int(self.update_interval_var.get())
            self.update_interval = new_interval
            print(f"Update interval changed to: {new_interval} data points")
        except ValueError:
            pass
    
    def on_fps_changed(self, event=None):
        """Handle FPS limit change"""
        try:
            new_fps = int(self.fps_var.get())
            self.min_update_interval = 1.0 / new_fps
            print(f"FPS limit changed to: {new_fps} fps (min interval: {self.min_update_interval:.3f}s)")
        except ValueError:
            pass

def main():
    root = tk.Tk()
    app = SerialReaderApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()