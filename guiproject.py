import tkinter as tk
from tkinter import ttk
from tkinter import scrolledtext
import serial
import serial.tools.list_ports
import threading
import time
from datetime import datetime

baudRate = 9600
target_max_mv = 3300

class ControllerApp:
    def __init__(self, master):
        self.master = master
        master.title("Il-Matto Controller")
        master.geometry("600x600")
        
        self.ser = None
        self.isConnected = False
        self.isRunning = True
        
        self.portVar = tk.StringVar(master)
        self.connectionStatus = tk.StringVar(master, value="Disconnected")
        self.currentVoltage = tk.StringVar(master, value="0000 mV")

        self.target_mv_input = tk.StringVar(master, value="1650")
        self.kp_input = tk.StringVar(master, value = "1.5")
        self.ki_input = tk.StringVar(master, value = "0.5")
        self.kd_input = tk.StringVar(master, value = "0.1")

        self.target_mv_input.trace_add("write", self.updateSliderFromEntry)

        self.createWidgets()
        master.protocol("WM_DELETE_WINDOW", self.on_closing)


    def getPorts(self):
        ports = serial.tools.list_ports.comports()
        return [port.device for port in ports]
    
    
    def sendCommand(self, commandChar, value):
        if self.isConnected and self.ser:
            commandStr = f"{commandChar}{value}\n"

            try:
                for char in commandStr:
                    self.ser.write(char.encode('utf-8')) 
                    time.sleep(0.06)

                self.logMessage(f"Sent: {commandStr.strip()}")

            except Exception as e:
                self.connectionStatus.set(f"TX Error: {e}")
                self.logMessage(f'Error sending: {e}')   

    
    def toggleConnection(self):
        if self.isConnected:
            self.disconnect()
        
        else:
            self.connect()

    
    def connect(self):
        port = self.portVar.get()
        if port in ("No Ports Found", ""):
            self.logMessage("Error: No COM port selected.")
            return 

        try:
            self.ser = serial.Serial(port, baudRate, timeout=1)
            self.isConnected = True
            self.connectionStatus.set(f"Connected to {port}")
            self.buttonConnect.config(text="Disconnect")
            self.logMessage(f"Successfully connected to {port}")

            self.rx_thread = threading.Thread(target=self.receiveData, daemon=True)
            self.rx_thread.start()
        
        except serial.SerialException as e:
            self.connectionStatus.set(f"Error: {e}")
            self.logMessage(f"Connection Failed: {e}")

        
    def disconnect(self):
        self.isRunning = False
        if self.ser:
            self.ser.close()
        self.isConnected = False
        self.connectionStatus.set("Disconnected")
        self.buttonConnect.config(text="Connect")
        self.logMessage("Disconnected from serial port.")


    def receiveData(self):
        while self.isConnected and self.isRunning:
            try:
                if self.ser.in_waiting > 0:
                    line = self.ser.readline().decode('utf-8').strip()
                    self.update(line)
            except serial.SerialException:
                self.master.after(0, self.disconnect)
                break
            except Exception:
                pass
            time.sleep(0.01)


    def update(self, dataLine):
        if "mV" in dataLine and "Target" not in dataLine:
            try:
                mvStr = dataLine.strip().replace('mV', '')
                mvVal = int(mvStr)
                self.master.after(0, self.currentVoltage.set, f"{mvVal} mV")
            except ValueError:
                pass

        elif "set to" in dataLine:
            self.master.after(0, self.logMessage, f"[Board]: {dataLine}")


    def updateEntryFromSlider(self, val):
        try:
            int_val = int(float(val))
            if self.target_mv_input.get() != str(int_val):
                self.target_mv_input.set(str(int_val))
        except ValueError:
            pass

    
    def updateSliderFromEntry(self, *args):
        text = self.target_mv_input.get()
        if text.isdigit():
            val = int(text)
            if 0 <= val <= target_max_mv:
                if abs(self.targetSlider.get() - val) > 1:
                    self.targetSlider.set(val)
    
    def sendTargetMv(self):
        if not self.isConnected:
            self.logMessage("Warning: Not connected.")
            return
        mvText = self.target_mv_input.get()
        try:
            mvVal = int(mvText)
            if 0 <= mvVal <= target_max_mv:
                self.sendCommand('S', mvVal)
            else:
                self.logMessage(f"Error: Target {mvVal}mV is out of range (0 - 3300mV)")
        except ValueError:
            self.logMessage("Error: Invalid target")

    
    def sendKp(self):
        if not self.isConnected:
            return
        self.sendCommand('P', self.kp_input.get())


    def sendKi(self):
        if not self.isConnected:
            return
        self.sendCommand('I', self.ki_input.get())


    def sendKd(self):
        if not self.isConnected:
            return
        self.sendCommand('D', self.kd_input.get())


    def logMessage(self, message):
        timestamp = datetime.now().strftime("%H:%M:%S")
        fullMsg = f"[{timestamp}] {message}\n"

        self.logWidget.config(state='normal')
        self.logWidget.insert(tk.END, fullMsg)
        self.logWidget.see(tk.END)
        self.logWidget.config(state='disabled')


    def on_closing(self):
        self.isRunning = False
        self.disconnect()
        self.master.destroy()
    

    def createWidgets(self):
        self.master.grid_columnconfigure(0, weight=1)
        self.master.grid_rowconfigure(3, weight=1)

        connectionFrame = ttk.LabelFrame(self.master, text="Connection")
        connectionFrame.grid(row=0, column=0, padx=10, pady=5, sticky="ew")
        self.setupConnWidget(connectionFrame)

        monitorFrame = ttk.LabelFrame(self.master, text="Voltage Reading")
        monitorFrame.grid(row=1, column=0, padx=10, pady=5, sticky="ew")
        self.setupMonitorWidget(monitorFrame)

        controlFrame = ttk.LabelFrame(self.master, text="Set Target mV and PID Loop Gains")
        controlFrame.grid(row=2, column=0, padx=10, pady=5, sticky="ew")
        self.setupControlWidget(controlFrame)

        logFrame = ttk.LabelFrame(self.master, text="Systen Logs")
        logFrame.grid(row=3, column=0, padx=10, pady=5, sticky="nsew")
        self.setupLogWidget(logFrame)

    
    def setupConnWidget(self, frame):
        ports = self.getPorts()
        if ports:
            self.portVar.set(ports[0])
        
        else:
            self.portVar.set("No Ports Found")

        ttk.Label(frame, text="Port:").grid(row=0, column=0, padx=10, pady=5, sticky="w")
        ttk.Combobox(frame, textvariable=self.portVar, values=ports, width=15).grid(row=0, column=1, padx=5, pady=5)

        self.buttonConnect = ttk.Button(frame, text="Connect", command=self.toggleConnection)
        self.buttonConnect.grid(row=0, column=2, padx=10, pady=5)

        ttk.Label(frame, textvariable=self.connectionStatus).grid(row=0, column=3, padx=10, pady=5, sticky="w")


    def setupMonitorWidget(self, frame):
        ttk.Label(frame, text="Measured Voltage Reading:").grid(row=0, column=0, padx=10, pady=10)
        ttk.Label(frame, textvariable=self.currentVoltage, font=("Arial", 15, "bold")).grid(row=0, column=1, padx=10, pady=10)


    def setupControlWidget(self, frame):
        ttk.Label(frame, text="Target (mV):").grid(row=0, column=0, padx=5, pady=5, sticky="e")
        ttk.Entry(frame, textvariable=self.target_mv_input, width=8).grid(row=0, column=1, padx=5, pady=5)
        ttk.Button(frame, text="Set S", command=self.sendTargetMv).grid(row=0, column=2, padx=5, pady=5, sticky="w")

        self.targetSlider = ttk.Scale(frame, from_=0, to=target_max_mv, orient='horizontal', command=self.updateEntryFromSlider)
        self.targetSlider.set(1650)
        self.targetSlider.grid(row=0, column=3, padx=10, pady=5, sticky="w")
        
        ttk.Label(frame, text="Kp:").grid(row=1, column=0, padx=5, pady=5, sticky="e")
        ttk.Entry(frame, textvariable=self.kp_input, width=6).grid(row=1, column=1, padx=5, pady=5)
        ttk.Button(frame, text="Set P", command=self.sendKp).grid(row=1, column=2, padx=5, pady=5, sticky="w")

        ttk.Label(frame, text="Ki:").grid(row=2, column=0, padx=5, pady=5, sticky="e")
        ttk.Entry(frame, textvariable=self.ki_input, width=6).grid(row=2, column=1, padx=5, pady=5)
        ttk.Button(frame, text="Set I", command=self.sendKi).grid(row=2, column=2, padx=5, pady=5, sticky="w")
        
        ttk.Label(frame, text="Kd:").grid(row=3, column=0, padx=5, pady=5, sticky="e")
        ttk.Entry(frame, textvariable=self.kd_input, width=6).grid(row=3, column=1, padx=5, pady=5)
        ttk.Button(frame, text="Set D", command=self.sendKd).grid(row=3, column=2, padx=5, pady=5, sticky="w")

    def setupLogWidget(self, frame):
        self.logWidget = scrolledtext.ScrolledText(frame, height=8, state='disabled')
        self.logWidget.pack(fill="both", expand=True, padx=5, pady=5)


def main():
    root = tk.Tk()
    app = ControllerApp(root)
    root.mainloop()

if __name__ == "__main__":
    main()
